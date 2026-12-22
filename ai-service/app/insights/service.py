"""Turns engine output, ML predictions and sensor rules into cards a farmer can read (and hear).

Rules this module keeps:
  * The irrigation engine (soil, crop, weather) decides how much water. ML never overrides it.
  * ML appears only as a labelled trend or pattern check, with a plain-language confidence.
  * A missing sensor or a model that is not ready is said in words, never shown as a blank or a raw error.
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime
from typing import Any

from app.api.errors import ServiceError
from app.core.client import CoreClient, CoreError
from app.i18n import units as u
from app.insights.text import T, pretty, tx
from app.ml.features import IST, parse_ts
from app.ml.schemas import AnomalyRequest, PredictRequest
from app.ml.service import MLService

log = logging.getLogger(__name__)


def _metric(key: str, label: str, value: str, raw: float | None = None) -> dict[str, Any]:
    return {"key": key, "label": label, "value": value, "raw": raw}


def _card(kind: str, tone: str, headline: str, detail: str = "", **extra: Any) -> dict[str, Any]:
    card = {"kind": kind, "tone": tone, "headline": headline, "detail": detail, "metrics": [], "how": [],
            "notes": [], "confidence": None, "method": "engine", "gauge": None, "model": None, "needs": None}
    card.update(extra)
    card["spoken"] = " ".join(x for x in (headline.rstrip(".") + ".", detail, *card["how"][:0]) if x).strip()
    return card


def _confidence(level: str, lang: str, why: str = "") -> dict[str, str]:
    return {"level": level, "label": tx(f"conf_{level}", lang), "why": why}


class InsightService:
    def __init__(self, core: CoreClient, ml: MLService, reports: Any) -> None:
        self.core, self.ml, self.reports = core, ml, reports

    # ------------------------------------------------------------------------------------------ entry points
    async def zone(self, farm_id: int, zone_id: int, lang: str) -> dict[str, Any]:
        zones = await self.core.zones(farm_id)
        zone = next((z for z in zones if z["zoneId"] == zone_id), None)
        if zone is None:
            raise ServiceError("NOT_FOUND", "That plot is not part of this farm.", 404)
        recs = await self.core.recommendations(farm_id)
        rec = next((r for r in recs["zones"] if r["zoneId"] == zone_id), {})
        builders = {"advice": self._advice(zone, rec, lang), "soil": self._soil(zone, rec, lang),
                    "water": self._water(farm_id, zone, rec, lang), "sensor": self._sensor(zone, lang)}
        done = await asyncio.gather(*builders.values(), return_exceptions=True)
        cards: dict[str, Any] = {}
        for (name, _), result in zip(builders.items(), done, strict=True):
            if isinstance(result, BaseException):
                log.warning("insight card %s failed: %s: %s", name, type(result).__name__, result)
                result = _card(name, "unknown", tx("unavailable", lang), str(getattr(result, "message", "") or ""))
            cards[name] = result
        return {"farmId": farm_id, "zoneId": zone_id, "zoneName": zone["name"], "crop": zone.get("crop"),
                "language": lang, "cards": cards, "generatedAt": datetime.now(IST).isoformat(timespec="seconds"),
                "dataProvenance": recs.get("dataProvenance")}

    async def week(self, farm_id: int, lang: str) -> dict[str, Any]:
        r = await self.reports.weekly(farm_id, lang, use_llm=False)
        s = r["stats"]
        rain = s.get("rainMm")
        metrics = [_metric("water", tx("m_water_used", lang), f"{pretty(s['waterUsedM3'], 1)} m³", s["waterUsedM3"]),
                   _metric("rain", tx("m_rain_week", lang), "—" if rain is None else f"{u.num(rain)} {tx('unit_mm', lang)}", rain),
                   _metric("runs", tx("m_runs", lang), str(s.get("irrigationEvents", 0)), s.get("irrigationEvents", 0))]
        card = _card("week", "good", tx("week_head", lang), r["narrative"], metrics=metrics, method="engine")
        card["tips"] = r["recommendations"]
        card["spoken"] = " ".join([r["narrative"], *r["recommendations"][:2]])
        return {"farmId": farm_id, "language": lang, "card": card, "weekStart": r["weekStart"]}

    # ------------------------------------------------------------------------------------------------ advice
    async def _advice(self, zone: dict, rec: dict, lang: str) -> dict[str, Any]:
        name = zone["name"]
        status = rec.get("adviceStatus") or ("IRRIGATE" if rec.get("irrigationRequired") else "NOT_NEEDED")
        if not rec:
            status = "UNKNOWN"
        facts = rec.get("explanationFacts") or {}
        head_key = {"IRRIGATE": "adv_irrigate", "NOT_NEEDED": "adv_no", "SENSOR_UNAVAILABLE": "adv_nosensor",
                    "ZONE_INACTIVE": "adv_inactive", "INVALID_CONFIGURATION": "adv_invalid"}.get(status, "adv_unknown")
        tone = {"IRRIGATE": "act" if rec.get("priority") == "HIGH" else "watch", "NOT_NEEDED": "good"}.get(status, "unknown")
        reasons = [u.reason(c, lang, facts) for c in rec.get("reasonCodes", [])]
        litres = float(rec.get("requiredWaterLitres") or (rec.get("requiredWaterM3") or 0) * 1000)
        moisture = facts.get("soilMoisturePct", rec.get("soilMoisturePct"))
        metrics: list[dict[str, Any]] = []
        if moisture is not None:
            metrics.append(_metric("moisture", tx("m_moisture", lang), f"{u.num(round(float(moisture), 1))}%", float(moisture)))
        if status == "IRRIGATE" and litres:
            metrics.append(_metric("litres", tx("m_needed", lang), f"{pretty(litres)} {tx('unit_l', lang)}", litres))
            if rec.get("runtimeMinutes"):
                metrics.append(_metric("pump", tx("m_pump", lang), u.duration(rec["runtimeMinutes"], lang), rec["runtimeMinutes"]))
        et0, kc = facts.get("et0Mm"), facts.get("kc")
        etc = float(et0) * float(kc) if et0 is not None and kc else None
        if etc is not None:
            metrics.append(_metric("heat", tx("m_et", lang), f"{u.num(round(etc, 1))} {tx('unit_mm', lang)}", etc))
        if facts.get("rainfallMm") is not None:
            metrics.append(_metric("rain", tx("m_rain", lang), f"{u.num(float(facts['rainfallMm']))} {tx('unit_mm', lang)}", float(facts["rainfallMm"])))
        stage = facts.get("growthStage")
        if stage and f"stage_{stage}" in T:
            metrics.append(_metric("stage", tx("m_stage", lang), tx(f"stage_{stage}", lang)))
        how: list[str] = []
        taw, raw, dep = facts.get("totalAvailableWaterMm"), facts.get("readilyAvailableWaterMm"), facts.get("currentDepletionMm")
        if None not in (taw, raw, dep) and status in ("IRRIGATE", "NOT_NEEDED"):
            how.append(tx("how_taw", lang, taw=u.num(round(float(taw)))))
            if status == "IRRIGATE":
                how.append(tx("how_used_hot", lang, dep=u.num(round(float(dep))), etc=u.num(round(etc or 0, 1))))
                how.append(tx("how_stress", lang, raw=u.num(round(float(raw)))))
            else:
                how.append(tx("how_fine", lang, raw=u.num(round(float(raw)))))
        return _card("advice", tone, tx(head_key, lang, name=name), " ".join(reasons), metrics=metrics, how=how,
                     confidence=_confidence("high", lang, tx("conf_rules", lang)) if status in ("IRRIGATE", "NOT_NEEDED") else None,
                     method="engine", priority=rec.get("priority"))

    # --------------------------------------------------------------------------------------- soil forecast
    async def _trigger_pct(self, zone: dict) -> float | None:
        """Moisture (%) at which this crop starts to be stressed, from the catalogue. None if unknown."""
        try:
            soils, crops = await asyncio.gather(self.core.soils(), self.core.crops())
            soil = next(s for s in soils if str(s["soilType"]).upper() == str(zone.get("soilType", "")).upper())
            crop = next(c for c in crops if c["name"].lower() == str(zone.get("crop", "")).lower())
            fc, pwp, p = float(soil["fieldCapacity"]), float(soil["permanentWiltingPoint"]), float(crop["allowableDepletion"])
            return round((fc - p * (fc - pwp)) * 100, 1)
        except (StopIteration, KeyError, TypeError, ValueError, CoreError):
            return None

    async def _soil(self, zone: dict, rec: dict, lang: str) -> dict[str, Any]:
        try:
            r = await self.ml.predict("soil_moisture", PredictRequest(zoneId=zone["zoneId"]))
        except ServiceError as e:
            if e.status == 404:
                raise
            hours = re.search(r"got ([\d.]+) h", e.message)
            if hours:
                detail = tx("soil_wait_hours", lang, hours=u.num(round(float(hours.group(1)), 1)))
            elif "No soil-moisture readings" in e.message or "No readings" in e.message:
                detail = tx("soil_wait_none", lang)
            else:
                detail = tx("soil_wait_hours", lang, hours="0")
            return _card("soil", "unknown", tx("soil_wait_head", lang), detail, method="ml", needs="history",
                         hoursHave=float(hours.group(1)) if hours else 0.0)
        now, then, change = r["currentSoilMoisturePct"], r["predictedSoilMoisturePct"], r["predictedChange"]
        trigger = await self._trigger_pct(zone)
        engine_needed = rec.get("adviceStatus") == "IRRIGATE" or (rec.get("adviceStatus") is None and rec.get("irrigationRequired"))
        if engine_needed or (trigger is not None and now <= trigger):
            tone, head = "act", tx("soil_dry_now", lang)
        elif abs(change) < 1:
            tone, head = "good", tx("soil_steady", lang)
        elif change < 0:
            head = tx("soil_drop", lang, x=u.num(round(abs(change), 1)))
            tone = ("act" if then <= trigger else "watch" if then <= trigger + 3 else "good") if trigger is not None \
                else ("watch" if change <= -3 else "good")
        else:
            tone, head = "good", tx("soil_rise", lang, x=u.num(round(change, 1)))
        detail = tx("soil_detail", lang, now=u.num(round(now, 1)), then=u.num(round(then, 1)))
        if tone == "act" and engine_needed:
            detail += tx("soil_detail_dry", lang)
        elif tone == "watch":
            detail += tx("soil_watch", lang)
        level = "low" if r.get("warnings") else "medium"
        card = _card("soil", tone, head, detail, method="ml",
                     metrics=[_metric("now", tx("m_now", lang), f"{u.num(round(now, 1))}%", now),
                              _metric("then", tx("m_in24", lang), f"{u.num(round(then, 1))}%", then),
                              _metric("change", tx("m_change", lang), f"{'+' if change > 0 else ''}{u.num(round(change, 1))}", change)],
                     confidence=_confidence(level, lang, tx("soil_why_low", lang)),
                     gauge={"now": now, "then": then, "trigger": trigger})
        card["spoken"] = f"{head}. {detail}"
        return card

    # ------------------------------------------------------------------------------------------ water use
    async def _water(self, farm_id: int, zone: dict, rec: dict, lang: str) -> dict[str, Any]:
        status = rec.get("adviceStatus") or ("IRRIGATE" if rec.get("irrigationRequired") else "NOT_NEEDED")
        litres = float(rec.get("requiredWaterLitres") or (rec.get("requiredWaterM3") or 0) * 1000)
        minutes = rec.get("runtimeMinutes")
        metrics: list[dict[str, Any]] = []
        if status == "IRRIGATE" and litres > 0:
            tone = "act" if rec.get("priority") == "HIGH" else "watch"
            head = tx("water_yes", lang, litres=pretty(litres))
            detail = tx("water_detail_yes", lang, duration=u.duration(minutes, lang)) if minutes else tx("water_detail_yes_vol", lang)
            metrics.append(_metric("litres", tx("m_needed", lang), f"{pretty(litres)} {tx('unit_l', lang)}", litres))
            if minutes:
                metrics.append(_metric("pump", tx("m_pump", lang), u.duration(minutes, lang), minutes))
            try:
                budget = await self.core.budget(farm_id)
                stored = float(budget["availableM3"]) * 1000
                if stored > 0:
                    share = litres / stored * 100
                    metrics.append(_metric("share", tx("m_share", lang), f"{u.num(round(share, 1))}%", share))
            except (CoreError, KeyError, TypeError, ValueError):
                pass
        elif status == "NOT_NEEDED":
            tone, head, detail = "good", tx("water_no", lang), tx("water_detail_no", lang)
        else:
            tone, head, detail = "unknown", tx("water_wait", lang), tx("water_detail_wait", lang)
        card = _card("water", tone, head, detail, metrics=metrics, method="engine",
                     confidence=_confidence("high", lang, tx("conf_rules", lang)) if status in ("IRRIGATE", "NOT_NEEDED") else None)
        try:
            r = await self.ml.predict("water_demand", PredictRequest(zoneId=zone["zoneId"]))
            past, nxt = float(r["past24hL"]), float(r["predictedNext24hL"])
            if past <= 1:
                text = tx("water_model_none", lang)
            else:
                ratio = nxt / past
                text = tx("water_model_same" if 0.85 <= ratio <= 1.15 else "water_model_more" if ratio > 1.15 else "water_model_less", lang)
            card["model"] = {"label": tx("water_model_label", lang), "text": text,
                             "confidence": _confidence("low", lang, tx("water_model_why", lang))}
        except (ServiceError, CoreError):
            card["model"] = None  # not enough history yet: the engine number above stands on its own
        return card

    # ------------------------------------------------------------------------------------- sensor health
    async def _sensor(self, zone: dict, lang: str) -> dict[str, Any]:
        zone_id = zone["zoneId"]
        data = await self.core.readings(zone_id, 24)
        rows = [r for r in data.get("readings", []) if r.get("soilMoisturePct") is not None and (r.get("ts") or r.get("recordedAt"))]
        if not rows:
            return _card("sensor", "unknown", tx("sensor_none", lang), tx("sensor_none_detail", lang), method="rules", needs="reading")
        stamped = sorted(((parse_ts(r.get("ts") or r["recordedAt"]), float(r["soilMoisturePct"])) for r in rows), key=lambda x: x[0])
        last_at, last_value = stamped[-1]
        age_min = max(0, int((datetime.now(IST) - last_at).total_seconds() // 60))
        values = [v for _, v in stamped]
        verdict = await self.ml.anomaly(AnomalyRequest(zoneId=zone_id))
        label = verdict["label"]
        issues = []
        for hit in verdict.get("rules", []):
            if hit["rule"] == "stale":
                issues.append(tx("rule_stale", lang, minutes=age_min))
            else:
                issues.append(tx(f"rule_{hit['rule']}", lang))
        tone = {"OK": "good", "SUSPECT": "watch", "FAILED": "act"}.get(label, "unknown")
        head = tx({"OK": "sensor_ok", "SUSPECT": "sensor_suspect", "FAILED": "sensor_failed"}.get(label, "sensor_ok"), lang)
        ago = tx("ago_min", lang, n=age_min) if age_min < 90 else tx("ago_hr", lang, n=round(age_min / 60))
        metrics = [_metric("last", tx("m_last", lang), f"{u.num(round(last_value, 1))}% · {ago}", last_value),
                   _metric("count", tx("m_count", lang), str(len(stamped)), len(stamped)),
                   _metric("range", tx("m_range", lang), f"{u.num(round(min(values), 1))}–{u.num(round(max(values), 1))}%")]
        return _card("sensor", tone, head, " ".join(issues) if issues else tx("sensor_ok_detail", lang), metrics=metrics,
                     method="rules", notes=[tx("sensor_note", lang)], issues=issues,
                     confidence=_confidence("medium", lang))
