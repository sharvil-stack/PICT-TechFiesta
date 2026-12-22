"""One chat turn: fast paths, tool loop, verification."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from app.agent import actions, grounding, guards, intents, prompts, replies
from app.agent.sessions import Session, Store, session_key
from app.agent.tool_schemas import READ_TOOLS, declarations
from app.agent.tools import Context, Toolbox
from app.api.errors import ServiceError
from app.config import Settings
from app.core.client import CoreClient, CoreError, incoming_auth
from app.i18n import units as u
from app.llm.base import LLMProvider, LLMUnavailable, Message
from app.llm.mock import MockLLM
from app.ml.service import MLService
from app.voice.langdetect import detect

log = logging.getLogger(__name__)
MAX_ITERATIONS = 5
# The reply for these is always the template, so confirmation wording can never be lost.
TEMPLATE_ONLY = {"propose_start_irrigation", "propose_swap_turn", "stop_irrigation"}


class Orchestrator:
    def __init__(self, settings: Settings, core: CoreClient, ml: MLService, reports: Any,
                 store: Store, llm: LLMProvider | None) -> None:
        self.s, self.core, self.ml, self.reports = settings, core, ml, reports
        self.store, self.llm = store, llm
        self._locks: dict[str, asyncio.Lock] = {}
        self._stopped: dict[str, float] = {}

    def _lock(self, key: str) -> asyncio.Lock:
        return self._locks.setdefault(key, asyncio.Lock())

    async def _language(self, requested: str, message: str, session: Session) -> str:
        if requested != "auto":
            return requested
        found = detect(message) or session.language
        if found:
            return found
        try:
            preferred = (await self.core.farm(session.farmId)).get("language")
        except CoreError:
            preferred = None
        return preferred if preferred in u.LANGS else self.s.default_language

    def _load(self, session_id: str, farm_id: int) -> Session:
        key = session_key(session_id, farm_id, incoming_auth.get())
        return self.store.get(key) or Session(key=key, farmId=farm_id)

    def _drop_stale(self, session: Session) -> None:
        """A proposal is void once it expires or once STOP was pressed after it."""
        p = session.pending
        if p and (p.createdAt <= self._stopped.get(session.key, 0.0)):
            session.pending = None

    def _context(self, session: Session, farm_id: int, zone_id: int | None, lang: str) -> Context:
        return Context(self.core, self.ml, self.reports, session, farm_id, zone_id, lang,
                       self.s.pending_action_ttl_s)

    async def chat(self, session_id: str, farm_id: int, message: str, language: str = "auto",
                   zone_id: int | None = None) -> dict[str, Any]:
        message = message.strip()[:1000]
        key = session_key(session_id, farm_id, incoming_auth.get())
        if intents.is_stop(message):
            return await self._stop(session_id, farm_id, key, message, language, zone_id)
        async with self._lock(key):
            session = self._load(session_id, farm_id)
            self._drop_stale(session)
            lang = await self._language(language, message, session)
            session.language = lang
            ctx = self._context(session, farm_id, zone_id, lang)
            degraded, results = False, []
            answer = intents.yes_no(message)
            if session.pending and answer is not None:
                if answer and not session.pending.asked and time.time() <= session.pending.expiresAt:
                    # Something else was said in between: read the proposal back before acting.
                    reply, session.pending.asked = session.pending.summary, True
                else:
                    details = dict(session.pending.args)
                    status, reply = await actions.decide(self.core, session, None, answer, lang)
                    results = [("confirmation", {"status": status, **details})]
            elif answer is not None:
                reply = u.msg("nothing_pending", lang)
            elif intents.is_greeting(message):
                reply = u.msg("greeting", lang)
            else:
                before = session.pending.actionId if session.pending else None
                try:
                    reply, results, degraded = await self._agent(Toolbox(ctx), session, message, zone_id)
                except (ServiceError, CoreError):
                    raise
                except Exception:  # last line of defence: the farmer gets a sentence, never a 500
                    log.exception("chat turn crashed")
                    reply, results, degraded = u.msg("cannot_see", lang), [], True
                if session.pending and session.pending.actionId == before:
                    session.pending.asked = False
                self._drop_stale(session)
            session.add(message, reply)
            self.store.save(session)
        return self._response(session, reply, lang, ctx.trace, results, degraded)

    async def _stop(self, session_id: str, farm_id: int, key: str, message: str, language: str,
                    zone_id: int | None) -> dict[str, Any]:
        """STOP never waits for another turn, a language lookup or a confirmation."""
        self._stopped[key] = time.time()
        session = self._load(session_id, farm_id)
        lang = language if language != "auto" else detect(message) or session.language or self.s.default_language
        ctx = self._context(session, farm_id, zone_id, lang)
        result = await Toolbox(ctx).run("stop_irrigation", {})
        reply = replies.render("stop_irrigation", result, lang)
        session.pending, session.language = None, lang
        if not self._lock(key).locked():  # an in-flight turn owns the record; its proposal is void anyway
            session.add(message, reply)
            self.store.save(session)
        return self._response(session, reply, lang, ctx.trace, [("stop_irrigation", result)],
                              bool(result.get("failed")))

    @staticmethod
    def _response(session: Session, reply: str, lang: str, trace: list, results: list,
                  degraded: bool) -> dict[str, Any]:
        p = session.pending
        pending = None if not p or time.time() > p.expiresAt else {"actionId": p.actionId, "type": p.type, "summary": p.summary,
                                      "expiresAt": p.expiresAt}
        return {"sessionId": session.key.split("|")[0], "reply": reply, "language": lang,
                "toolTrace": trace, "pendingAction": pending,
                "facts": [{"tool": n, "data": r} for n, r in results],
                "degraded": degraded or any(r.get("source") == "cache" or r.get("error") == "CORE_UNAVAILABLE"
                                            for _, r in results)}

    async def _agent(self, box: Toolbox, session: Session, message: str,
                     zone_id: int | None) -> tuple[str, list, bool]:
        lang = box.c.lang
        offline = MockLLM(lang=lang)
        llm, degraded = self.llm or offline, False
        system = prompts.SYSTEM.format(language=prompts.LANGUAGE_NAMES[lang], zone=zone_id or "none",
                                       summary=session.summary or "none")
        messages = [Message("system", system)]
        messages += [Message(t["role"], t["content"]) for t in session.turns]
        messages.append(Message("user", message))
        results: list[tuple[str, dict]] = []
        text, retried = "", False
        for _ in range(MAX_ITERATIONS + 1):
            try:
                response = await llm.generate(messages, declarations(), self.s.llm_max_output_tokens,
                                              self.s.llm_temperature)
            except LLMUnavailable as e:
                log.warning("LLM unavailable: %s", e)
                box.c.trace.append({"tool": "llm", "args": {}, "ok": False, "ms": 0, "error": str(e)[:240]})
                if results:
                    return self._template(results, lang), results, True
                llm, degraded = offline, True
                continue
            if not response.tool_calls:
                text = response.text
                if text == u.msg("out_of_scope", lang) and not results:
                    return text, results, degraded
                problems = (grounding.check(text, [r for _, r in results])["violations"]
                            + guards.check_claims(text, results))
                if text and not problems:
                    break
                if retried or llm is offline:
                    log.warning("reply rejected by verifier: %s", problems)
                    text = self._template(results, lang)
                    break
                retried = True
                messages += [Message("assistant", text, raw=response.raw),
                             Message("user", "Your answer was rejected: " + "; ".join(problems)
                                     + ". Answer again using only the tool data.")]
                continue
            messages.append(Message("assistant", response.text, response.tool_calls, raw=response.raw))
            calls = response.tool_calls[:6]
            reads = [c for c in calls if c.name in READ_TOOLS]
            done = dict(zip(map(id, reads), await asyncio.gather(*[box.run(c.name, c.args) for c in reads]), strict=False))
            for call in response.tool_calls:
                if call in calls:
                    result = done[id(call)] if id(call) in done else await box.run(call.name, call.args)
                else:
                    result = {"error": "TOO_MANY_CALLS", "message": "Call fewer tools."}
                results.append((call.name, result))
                body = json.dumps(result, ensure_ascii=False, default=str)
                messages.append(Message("tool", prompts.wrap_tool_result(call.name, body),
                                        tool_call_id=call.id, name=call.name, data=result))
            fixed = [(n, r) for n, r in results if n in TEMPLATE_ONLY]
            if fixed:
                return self._template(fixed, lang), results, degraded
        else:
            text = self._template(results, lang)
        return text, results, degraded

    @staticmethod
    def _template(results: list[tuple[str, dict]], lang: str) -> str:
        usable = [(n, r) for n, r in results if n in replies.RENDERERS]
        if not usable:
            return u.msg("cannot_see", lang)
        good = [(n, r) for n, r in usable if "error" not in r] or usable[-1:]
        return " ".join(dict.fromkeys(replies.render(n, r, lang) for n, r in good[-2:]))

    async def confirm(self, session_id: str, action_id: str, confirm: bool,
                      farm_id: int | None = None) -> dict[str, Any]:
        identity = incoming_auth.get()
        for key in self.store.keys_for(session_id):
            session = self.store.get(key)
            if (not session or not session.pending or session.pending.actionId != action_id
                    or key != session_key(session_id, session.farmId, identity)):
                continue
            async with self._lock(key):
                session = self.store.get(key)
                assert session
                self._drop_stale(session)
                lang = session.language or self.s.default_language
                status, reply = await actions.decide(self.core, session, action_id, confirm, lang)
                session.add("yes" if confirm else "no", reply)
                self.store.save(session)
            return {"sessionId": session_id, "status": status, "reply": reply, "language": lang}
        lang = self.s.default_language
        raise ServiceError("ACTION_EXPIRED", u.msg("expired", lang), 409)
