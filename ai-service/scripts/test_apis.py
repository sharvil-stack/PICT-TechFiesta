"""Call every API of the running service and print PASS/FAIL with a short answer.

  python scripts/test_apis.py                       # service on http://localhost:8000
  python scripts/test_apis.py --base http://host:8000 --key <AI_SERVICE_API_KEY>

Voice round trip: it speaks a question with /v1/voice/tts, then sends that audio to /v1/voice/ask.
Needs the backend and the mock core running, and your keys in .env.
"""
from __future__ import annotations

import argparse
import base64
import sys

import httpx

results: list[tuple[str, bool, str]] = []


def run(name: str, fn) -> object:
    try:
        out, note = fn()
        results.append((name, True, note))
        print(f"PASS  {name:34} {note[:90]}")
        return out
    except Exception as e:  # report every failure and keep going
        results.append((name, False, str(e)))
        print(f"FAIL  {name:34} {str(e)[:160]}")
        return None


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8000")
    p.add_argument("--key", default="")
    a = p.parse_args()
    http = httpx.Client(base_url=a.base, timeout=60, headers={"X-API-Key": a.key} if a.key else {})

    def call(method: str, path: str, **kw):
        r = http.request(method, path, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:200]}")
        return r.json()

    def chat(message: str, session: str, lang: str = "auto"):
        d = call("POST", "/v1/chat", json={"sessionId": session, "farmId": 1, "language": lang, "message": message})
        return d, f"[{d['language']}] {d['reply']}  tools={[t['tool'] for t in d['toolTrace']]}"

    ready = run("GET  /ready", lambda: (lambda d: (d, f"{d['providers']} core={d['coreReachable']}"))(call("GET", "/ready")))
    if ready and not ready["coreReachable"]:
        print("\nThe core is not reachable. Start the mock core first (scripts/run_mock_core).")
        return 1
    run("POST /v1/chat (English plan)", lambda: chat("Do I need to water the cane tonight?", "t1", "en"))
    run("POST /v1/chat (Marathi plan)", lambda: chat("आज रात्री उसाला पाणी द्यायचं का?", "t2", "mr"))
    run("POST /v1/chat (Hindi explain)", lambda: chat("क्यों? बारिश नहीं होगी क्या?", "t3", "hi"))
    run("POST /v1/chat (what-if)", lambda: chat("What if the borewell water drops by half?", "t4", "en"))
    run("POST /v1/chat (report rain)", lambda: chat("It rained about 10 mm today", "t5", "en"))

    def start_then_cancel():
        d, _ = chat("Start the onion zone for 30 minutes.", "t6", "en")
        assert d["pendingAction"], "no confirmation card was produced"
        out = call("POST", "/v1/chat/confirm", json={"sessionId": "t6", "actionId": d["pendingAction"]["actionId"],
                                                    "decision": "cancel"})
        return out, f"{d['reply']} -> {out['reply']}"
    run("POST /v1/chat + /v1/chat/confirm", start_then_cancel)
    run("POST /v1/chat (STOP)", lambda: chat("stop", "t7", "en"))
    run("POST /v1/explain/recommendation", lambda: (lambda d: (d, d["text"]))(
        call("POST", "/v1/explain/recommendation", json={"farmId": 1, "zoneId": 1, "language": "mr"})))
    run("POST /v1/ml/soil-moisture/predict", lambda: (lambda d: (d, f"{d['currentSoilMoisturePct']} -> "
                                                              f"{d['predictedSoilMoisturePct']}  {d['warnings']}"))(
        call("POST", "/v1/ml/soil-moisture/predict", json={"zoneId": 1})))
    run("POST /v1/ml/water-demand/predict", lambda: (lambda d: (d, f"next 24h {d['predictedNext24hL']} L"))(
        call("POST", "/v1/ml/water-demand/predict", json={"zoneId": 2})))
    run("POST /v1/ml/sensor-anomaly/score", lambda: (lambda d: (d, f"{d['label']} {d['reasons']}"))(
        call("POST", "/v1/ml/sensor-anomaly/score", json={"zoneId": 1})))
    run("GET  /v1/ml/models", lambda: (lambda d: (d, f"{len(d['models'])} models, errors={d['errors']}"))(
        call("GET", "/v1/ml/models")))
    run("POST /v1/reports/weekly", lambda: (lambda d: (d, f"{d['generatedBy']}: {d['narrative']}"))(
        call("POST", "/v1/reports/weekly", json={"farmId": 1, "language": "mr"})))
    run("GET  /v1/demo/overview", lambda: (lambda d: (d, f"{len(d['zones'])} zones"))(call("GET", "/v1/demo/overview")))
    run("GET  /v1/demo/simulate", lambda: (lambda d: (d, str([z["verdict"]["label"] for z in d["zones"]])))(
        call("GET", "/v1/demo/simulate", params={"days": 1})))

    def tts():
        d = call("POST", "/v1/voice/tts", json={"text": "Do I need to water the cane tonight?", "language": "en"})
        audio = base64.b64decode(d["audio"]["base64"])
        open("tts_test.mp3", "wb").write(audio)
        return audio, f"{len(audio)} bytes saved to tts_test.mp3 (provider {d['audio']['provider']})"
    audio = run("POST /v1/voice/tts", tts)

    def stt():
        r = http.post("/v1/voice/stt", data={"language": "en"}, files={"audio": ("q.mp3", audio, "audio/mpeg")})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:200]}")
        return r.json(), f"heard: {r.json()['transcript']}"
    if audio:
        run("POST /v1/voice/stt", stt)

        def ask():
            r = http.post("/v1/voice/ask", data={"sessionId": "t8", "farmId": "1", "language": "en"},
                          files={"audio": ("q.mp3", audio, "audio/mpeg")})
            if r.status_code >= 400:
                raise RuntimeError(f"{r.status_code} {r.text[:200]}")
            d = r.json()
            return d, f"heard '{d['transcript']}' -> {d['reply']} (audio: {bool(d['audio'])})"
        run("POST /v1/voice/ask (round trip)", ask)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
