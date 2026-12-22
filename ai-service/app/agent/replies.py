"""Deterministic replies built only from tool results."""
from __future__ import annotations

import logging
from typing import Any

from app.i18n import units as u

log = logging.getLogger(__name__)

Result = dict[str, Any]


def render(tool: str, r: Result, lang: str) -> str:
    """Never raises: a malformed tool result becomes 'I cannot see that', not a 500."""
    try:
        return _render(tool, r, lang)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        log.exception("could not render tool=%s", tool)
        return u.msg("cannot_see", lang)


def _render(tool: str, r: Result, lang: str) -> str:
    if r.get("error"):
        if r["error"] == "CORE_UNAVAILABLE":
            return u.msg("core_down", lang)
        if r["error"] == "DURATION_REQUIRED":
            return u.msg("ask_duration", lang)
        if r["error"] == "ZONE_REQUIRED":
            return u.msg("which_zone", lang)
        if r["error"] == "CORE_REJECTED":
            return rejected(r, lang)
        return u.msg("cannot_see", lang)
    return RENDERERS[tool](r, lang)


def rejected(r: Result, lang: str) -> str:
    codes = r.get("reasonCodes") or []
    why = u.reason(codes[0], lang) if codes else r.get("message", "")
    return u.msg("rejected", lang, reason=why)


def _plan_line(z: Result, lang: str) -> str:
    name = z.get("name") or f"#{z.get('zoneId')}"
    status = z.get("adviceStatus")
    if status == "SENSOR_UNAVAILABLE":
        return u.msg("plan_no_sensor", lang, name=name)
    if status == "ZONE_INACTIVE":
        return u.msg("plan_inactive", lang, name=name)
    if status == "INVALID_CONFIGURATION":
        return u.msg("plan_invalid", lang, name=name)
    if not z.get("irrigationRequired"):
        return u.msg("plan_no", lang, name=name)
    minutes = z.get("runtimeMinutes")
    litres = (z.get("requiredWaterM3") or 0) * 1000
    if z.get("plannedStart") and minutes:
        return u.msg("plan_yes", lang, name=name, time=u.clock(z["plannedStart"], lang),
                     duration=u.duration(minutes, lang))
    if minutes and litres:
        return u.msg("plan_yes_now", lang, name=name, litres=u.litres(litres), duration=u.duration(minutes, lang))
    if litres:
        return u.msg("plan_yes_vol", lang, name=name, litres=u.litres(litres))
    return u.msg("plan_no", lang, name=name)


def _plan(r: Result, lang: str) -> str:
    zones = r.get("zones") or []
    if not zones:
        return u.msg("no_plots", lang)
    blocked = [z for z in zones if z.get("adviceStatus") in ("SENSOR_UNAVAILABLE", "ZONE_INACTIVE", "INVALID_CONFIGURATION")]
    needed = [z for z in zones if z.get("irrigationRequired")]
    if len(zones) == 1:
        shown = zones
    elif needed:
        shown = needed
    elif blocked:
        shown = blocked[:2]
    else:
        shown = []
    lines = [_plan_line(z, lang) for z in shown[:4]] or [u.msg("plan_none_all", lang)]
    if r.get("source") == "cache":
        lines.insert(0, u.msg("cached", lang, age=r["cacheAgeMinutes"]))
    if any(z.get("sensorHealth") not in (None, "OK", "UNKNOWN") for z in zones):
        lines.append(u.reason("SENSOR_SUSPECT", lang))
    return " ".join(lines)


def _explain(r: Result, lang: str) -> str:
    return " ".join(u.reason(c, lang, r.get("facts")) for c in r["reasonCodes"][:2])


def _status(r: Result, lang: str) -> str:
    state, litres = r["state"], u.num(r.get("deliveredVolumeL") or 0)
    name = r["name"]
    if state == "FAULTED":
        return u.msg("status_faulted", lang, name=name, reason=u.reason(r.get("fault") or "GENERIC", lang))
    key = {"RUNNING": "status_running", "COMMANDED": "status_commanded",
           "VALVE_CONFIRMED": "status_valve", "ABORTED": "status_stopped"}.get(state)
    if state in ("COMPLETED", "DELIVERY_MEASURED") and (r.get("deliveredVolumeL") or 0) > 0:
        key = "status_completed"
    return u.msg(key or "status_idle", lang, name=name, litres=litres)


def _whatif(r: Result, lang: str) -> str:
    pct = u.num(r["budgetPercent"])
    if not r["unmetM3"]:
        return u.msg("whatif_enough", lang, pct=pct)
    text = u.msg("whatif", lang, pct=pct, name=r["priorityZone"], unmet=u.num(r["unmetM3"]))
    return " ".join([text] + [u.reason(c, lang) for c in r["reasonCodes"][:1]])


def _alerts(r: Result, lang: str) -> str:
    if not r["alerts"]:
        return u.msg("no_alerts", lang)
    def why(a: Result) -> str:
        known = u.load("reasons")
        code = a.get("type")
        return u.reason(code, lang) if code in known else str(a.get("message") or a.get("title") or "")

    return " ".join(u.msg("alert_line", lang, name=a.get("name") or "", reason=why(a)) for a in r["alerts"][:2])


def _ml(r: Result, lang: str) -> str:
    if r["kind"] == "sensor_anomaly":
        return u.msg(f"sensor_{r['label'].lower()}", lang, name=r["name"])
    if r["kind"] == "soil_moisture":
        value = f"{u.num(r['predictedSoilMoisturePct'])}%"
    else:
        value = f"{u.num(r['predictedNext24hL'])} L"
    return u.msg("ml_estimate", lang, name=r["name"], value=value)


def _swap(r: Result, lang: str) -> str:
    times = [u.clock(a["start"], lang) for a in r["alternatives"]]
    return u.msg("swap_propose", lang, name=r["name"], time=times[0], other=times[-1])


RENDERERS = {
    "get_farm_overview": lambda r, lang: ", ".join(z["name"] for z in r["zones"]),
    "get_today_plan": _plan,
    "explain_recommendation": _explain,
    "get_zone_status": _status,
    "get_water_budget": lambda r, lang: u.msg("budget", lang, used=u.num(r["usedM3"]),
                                              available=u.num(r["availableM3"])),
    "run_what_if": _whatif,
    "get_alerts": _alerts,
    "get_irrigation_history": lambda r, lang: u.msg("history", lang, name=r["name"],
                                                    litres=u.num(r["totalVolumeL"]), days=r["days"]),
    "get_ml_estimate": _ml,
    "get_weekly_report": lambda r, lang: " ".join([r["narrative"], *r["recommendations"][:1]]),
    "report_rain": lambda r, lang: u.msg("rain_noted", lang, mm=u.num(r["rainMm"])),
    "propose_start_irrigation": lambda r, lang: u.msg("start_propose", lang, name=r["name"],
                                                      duration=u.duration(r["durationMinutes"], lang)),
    "propose_swap_turn": _swap,
    "stop_irrigation": lambda r, lang: (u.msg("stop_failed", lang) if r.get("failed")
                                        else u.msg("stopped", lang, names=", ".join(r["stopped"]))),
}
