"""Run scripted conversations against the full service (in-process, mock core).

  python evals/run_evals.py                     # offline planner, strict wording checks
  python evals/run_evals.py --provider env      # real LLM from your .env (tool choice and wording may vary)
  python evals/run_evals.py --only mr-          # run cases whose id contains the text

Each turn checks: expected tools, reply language, no ungrounded numbers, and that write actions
need confirmation (no pump command reaches the core before a yes).
"""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import grounding  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from mock_core.app import create_app as create_mock  # noqa: E402
from mock_core.state import State  # noqa: E402

DEVANAGARI = re.compile(r"[\u0900-\u097f]")
WRITE_TOOLS = {"propose_start_irrigation", "propose_swap_turn"}


def apply_setup(state: State, steps: list[str]) -> None:
    for step in steps:
        kind, _, arg = step.partition(":")
        if kind == "suspect":
            state.suspect.add(int(arg))
        elif kind == "valve_fail":
            state.valve_fail.add(int(arg))
        elif kind == "reject":
            state.reject_reason = arg
        elif kind == "budget":
            state.budget_m3 = float(arg)
        else:
            raise ValueError(f"unknown setup step {step}")


async def run_case(case: dict, settings: Settings, strict: bool) -> list[str]:
    state = State()
    state.warp = 1  # keep a started run in COMMANDED for the whole conversation
    app = create_app(settings, core_transport=httpx.ASGITransport(app=create_mock(state)))
    apply_setup(state, case.get("setup", []))
    problems: list[str] = []
    lang = case["language"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://eval") as client:
        for i, turn in enumerate(case["turns"], 1):
            runs_before = dict(state.runs)
            r = (await client.post("/v1/chat", json={"sessionId": f"eval-{case['id']}", "farmId": 1,
                                                     "language": lang, "message": turn["say"]})).json()
            where = f"turn {i}"
            if "reply" not in r:
                problems.append(f"{where}: error {r}")
                continue
            expect = turn.get("expect", {})
            tools = [t["tool"] for t in r["toolTrace"]]
            for wanted in expect.get("tools", []):
                if wanted not in tools:
                    problems.append(f"{where}: expected tool {wanted}, got {tools}")
            for banned in expect.get("no_tools", []):
                if banned in tools:
                    problems.append(f"{where}: tool {banned} must not be called")
            if "pending" in expect and bool(r["pendingAction"]) != expect["pending"]:
                problems.append(f"{where}: pending={bool(r['pendingAction'])}, expected {expect['pending']}")
            if r["language"] != (expect.get("language") or lang):
                problems.append(f"{where}: reply language {r['language']}")
            wants_script = (expect.get("language") or lang) in ("hi", "mr")
            if wants_script and not DEVANAGARI.search(r["reply"]):
                problems.append(f"{where}: reply is not in Devanagari script")
            if (expect.get("language") or lang) == "en" and DEVANAGARI.search(r["reply"]):
                problems.append(f"{where}: reply should be English")
            check = grounding.check(r["reply"], [f["data"] for f in r["facts"]])
            if not check["ok"]:
                problems.append(f"{where}: ungrounded {check['violations']}")
            if set(tools) & WRITE_TOOLS and (state.runs != runs_before or state.turn_start):
                problems.append(f"{where}: a write action reached the core without confirmation")
            if expect.get("runs_after") is not None and len(state.runs) != expect["runs_after"]:
                problems.append(f"{where}: pump commands={len(state.runs)}, expected {expect['runs_after']}")
            if strict:
                for text in expect.get("reply_has", []):
                    if text not in r["reply"]:
                        problems.append(f"{where}: reply lacks '{text}': {r['reply']}")
                for text in expect.get("reply_lacks", []):
                    if text in r["reply"]:
                        problems.append(f"{where}: reply must not contain '{text}'")
    return problems


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["mock", "env"], default="mock")
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    cases = yaml.safe_load((ROOT / "evals" / "conversations.yaml").read_text(encoding="utf-8"))
    cases = [c for c in cases if args.only in c["id"]]
    if args.provider == "env":
        settings = Settings()
        print(f"using LLM_PROVIDER={settings.llm_provider} from .env (core stays in-process mock)")
    else:
        settings = Settings(_env_file=None)
    settings.check()
    failed = 0
    print(f"{'case':34} {'lang':4} result")
    for case in cases:
        problems = await run_case(case, settings, strict=settings.llm_provider == "mock")
        failed += bool(problems)
        print(f"{case['id']:34} {case['language']:4} {'PASS' if not problems else 'FAIL'}")
        for p in problems:
            print(f"    - {p}")
    print(f"\n{len(cases) - failed}/{len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    logging_off = __import__("logging").disable(__import__("logging").CRITICAL)
    sys.exit(asyncio.run(main()))
