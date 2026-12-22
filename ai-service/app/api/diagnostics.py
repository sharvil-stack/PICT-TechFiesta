from __future__ import annotations

import shutil
import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import Services, services
from app.llm.base import LLMUnavailable, Message
from app.ml.schemas import PredictRequest
from app.simulation import generate

router = APIRouter(prefix="/v1")


@router.get("/diagnostics")
async def diagnostics(s: Services = Depends(services)) -> dict[str, Any]:
    """Real end-to-end probes of everything the AI service depends on, with a fix hint for each failure."""
    checks: list[dict[str, Any]] = []

    async def run(key: str, label: str, fn: Callable[[], Awaitable[tuple[str, str, str]]]) -> None:
        started = time.perf_counter()
        try:
            status, detail, fix = await fn()
        except Exception as e:  # a probe must report, never crash the page
            status, detail, fix = "fail", f"{type(e).__name__}: {e}"[:300], ""
        checks.append({"key": key, "label": label, "status": status, "detail": detail, "fix": fix,
                       "ms": round((time.perf_counter() - started) * 1000)})

    async def core() -> tuple[str, str, str]:
        ok = await s.core.reachable()
        return ("ok", f"reachable at {s.settings.core_base_url}", "") if ok else \
            ("fail", f"nothing answers at {s.settings.core_base_url}", "Start Spring Boot: .\\mvnw.cmd spring-boot:run")

    async def models() -> tuple[str, str, str]:
        reg = s.ml.registry
        if reg.errors:
            return "fail", "; ".join(f"{k}: {v}" for k, v in reg.errors.items()), "Reinstall requirements.txt (exact numpy/pandas/scikit-learn versions)."
        return "ok", f"{len(reg.models)} models loaded: {', '.join(reg.models)}", ""

    async def ml_selftest() -> tuple[str, str, str]:
        rows = [r for r in generate(2, 7, []) if r["zoneId"] == 1]
        r = await s.ml.predict("soil_moisture", PredictRequest(readings=rows, irrigationEvents=[], analogSector=4))
        w = await s.ml.predict("water_demand", PredictRequest(readings=rows, irrigationEvents=[], analogSector=4))
        return "ok", (f"soil model: {r['currentSoilMoisturePct']}% now, {r['predictedSoilMoisturePct']}% in 24 h; "
                      f"water model: {w['predictedNext24hL']} L"), ""

    async def llm() -> tuple[str, str, str]:
        c = s.settings
        if s.agent.llm is None:
            return "warn", "LLM_PROVIDER=mock: chat answers use fixed templates", "Set LLM_PROVIDER=groq and GROQ_API_KEY in .env for free-form answers."
        try:
            r = await s.agent.llm.generate([Message("system", "Reply with the single word OK."), Message("user", "ping")], [], 8, 0.0)
        except LLMUnavailable as e:
            hint = "Check GROQ_API_KEY and https://console.groq.com/ limits." if "401" in str(e) or "429" in str(e) else \
                "If it says tool_use_failed or model, try GROQ_MODEL=llama-3.1-8b-instant."
            return "fail", f"{c.llm_provider}: {e}", hint
        return "ok", f"{c.llm_provider} answered: {r.text[:40]!r}", ""

    async def stt() -> tuple[str, str, str]:
        p = s.voice.stt
        if p.name == "mock":
            return "warn", "STT_PROVIDER=mock: microphone input is not transcribed", "Set STT_PROVIDER=groq in .env."
        check = getattr(p, "check", None)
        if check is None:
            return "ok", f"provider {p.name} (no live probe available)", ""
        ok, detail = await check()
        return ("ok", detail, "") if ok else ("fail", detail, "Check GROQ_API_KEY.")

    async def tts() -> tuple[str, str, str]:
        p = s.voice.tts
        if p.name == "mock":
            return "warn", "TTS_PROVIDER=mock: replies are silent", "Set TTS_PROVIDER=edge in .env."
        out = {}
        for lang in ("en", "hi", "mr"):
            spoken = await s.voice.speak("ok" if lang == "en" else "ठीक है", lang)
            out[lang] = bool(spoken)
        if all(out.values()):
            return "ok", f"{p.name} spoke English, Hindi and Marathi", ""
        bad = ", ".join(k for k, v in out.items() if not v)
        return "fail", f"{p.name} could not speak: {bad}", "Needs internet. Voice names: EDGE_VOICE_EN / _HI / _MR in .env."

    async def ffmpeg() -> tuple[str, str, str]:
        path = shutil.which("ffmpeg")
        return ("ok", path, "") if path else ("warn", "ffmpeg not installed", "Optional: browser audio (webm) is sent straight to Groq, so voice still works.")

    await run("core", "Spring Boot core", core)
    await run("models", "ML models loaded", models)
    await run("ml", "ML self-test (synthetic data)", ml_selftest)
    await run("llm", "Chat model", llm)
    await run("stt", "Speech to text", stt)
    await run("tts", "Text to speech", tts)
    await run("ffmpeg", "Audio converter", ffmpeg)
    worst = "fail" if any(c["status"] == "fail" for c in checks) else "warn" if any(c["status"] == "warn" for c in checks) else "ok"
    return {"status": worst, "checks": checks, "providers": {"llm": s.settings.llm_provider, "stt": s.settings.stt_provider,
                                                            "tts": s.settings.tts_provider}}
