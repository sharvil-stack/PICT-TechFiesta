from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.agent import grounding, guards
from app.agent.prompts import LANGUAGE_NAMES, wrap_tool_result
from app.core.client import CoreClient
from app.llm.base import LLMProvider, LLMUnavailable, Message
from app.reports import templates

log = logging.getLogger(__name__)
SAVINGS = re.compile(r"\bsav(?:ed|ing|ings)\b|बचत|बचाया|बचले|वाचले|वाचवले", re.I)

PROMPT = """Write a short weekly irrigation report in {language} for a farmer, using ONLY the data given.
Return only JSON: {{"narrative": "...", "recommendations": ["...", "...", "..."]}} with 3 to 5 practical
recommendations. Do not add numbers that are not in the data. Do not claim any saving{saving_rule}.
If dataProvenance is synthetic, say the report is based on demo data."""


class ReportService:
    def __init__(self, core: CoreClient, llm: LLMProvider | None, max_tokens: int = 700) -> None:
        self.core, self.llm, self.max_tokens = core, llm, max_tokens

    async def weekly(self, farm_id: int, language: str, week_start: str | None = None,
                     use_llm: bool = True) -> dict[str, Any]:
        stats = await self.core.weekly_stats(farm_id, week_start)
        narrative, advice = templates.build(stats, language)
        warnings: list[str] = []
        generated_by = "template"
        if use_llm and self.llm:
            try:
                candidate = await self._ask(stats, language)
                text = " ".join([candidate["narrative"], *candidate["recommendations"]])
                problems = grounding.check(text, [stats])["violations"] + guards.check_claims(text, [])
                if "baseline" not in stats and SAVINGS.search(text):
                    problems.append("savings claim without a baseline")
                if not 3 <= len(candidate["recommendations"]) <= 5:
                    problems.append("needs 3 to 5 recommendations")
                if problems:
                    warnings = ["LLM report rejected: " + p for p in problems]
                else:
                    narrative, advice, generated_by = candidate["narrative"], candidate["recommendations"], "llm"
            except (LLMUnavailable, ValueError, KeyError, TypeError) as e:
                log.warning("weekly report fell back to template: %s", type(e).__name__)
                warnings = ["LLM unavailable or unreadable; template used"]
        facts = [{"name": k, "value": v} for k, v in stats.items() if k != "farmId"]
        return {"farmId": farm_id, "language": language, "weekStart": stats["weekStart"],
                "narrative": narrative, "highlights": [
                    {"label": "waterUsedM3", "value": stats["waterUsedM3"]},
                    {"label": "rainMm", "value": stats.get("rainMm")},
                    {"label": "irrigationEvents", "value": stats.get("irrigationEvents")}],
                "recommendations": advice, "factsUsed": facts, "stats": stats,
                "validation": {"grounded": True, "warnings": warnings},
                "dataProvenance": stats.get("dataProvenance"), "generatedBy": generated_by}

    async def _ask(self, stats: dict[str, Any], language: str) -> dict[str, Any]:
        assert self.llm
        system = PROMPT.format(language=LANGUAGE_NAMES[language],
                               saving_rule="" if "baseline" not in stats else " beyond the baseline shown")
        response = await self.llm.generate(
            [Message("system", system),
             Message("user", wrap_tool_result("weekly_stats", json.dumps(stats, ensure_ascii=False)))],
            [], self.max_tokens, 0.2)
        raw = response.text[response.text.find("{"): response.text.rfind("}") + 1]
        data = json.loads(raw)
        return {"narrative": str(data["narrative"]), "recommendations": [str(x) for x in data["recommendations"]]}
