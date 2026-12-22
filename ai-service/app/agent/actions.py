"""Two-step actions: propose, farmer confirms, core validates."""
from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from app.agent import replies
from app.agent.sessions import PendingAction, Session
from app.api.errors import ServiceError
from app.core.client import CoreClient, CoreError
from app.i18n import units as u

log = logging.getLogger(__name__)


def propose(session: Session, kind: str, args: dict[str, Any], summary: str, token: str,
            ttl: int) -> PendingAction:
    now = time.time()
    session.pending = PendingAction(actionId=uuid.uuid4().hex, type=kind, args=args, summary=summary,
                                    token=token, createdAt=now, expiresAt=now + ttl)
    return session.pending


async def decide(core: CoreClient, session: Session, action_id: str | None, confirm: bool,
                 lang: str) -> tuple[str, str]:
    """Return (status, reply). Status: executed, rejected, cancelled, expired."""
    action = session.pending
    if not action or action.status != "pending" or (action_id and action.actionId != action_id):
        raise ServiceError("ACTION_EXPIRED", u.msg("expired", lang), 409)
    session.pending = None  # consumed before any await: it can never run twice
    if time.time() > action.expiresAt:
        return "expired", u.msg("expired", lang)
    if not confirm:
        return "cancelled", u.msg("cancelled", lang)
    a = action.args
    log.info("confirmed action type=%s zone=%s", action.type, a.get("zoneId"))
    try:
        if action.type == "start":
            await core.command(a["zoneId"], "START", a["durationMinutes"], action.token)
            return "executed", u.msg("started", lang, name=a["name"])
        await core.swap_confirm(a["zoneId"], a["alternativeId"], action.token)
        return "executed", u.msg("swapped", lang, name=a["name"], time=u.clock(a["start"], lang))
    except CoreError as e:
        if e.code == "CORE_REJECTED":
            return "rejected", replies.rejected({"reasonCodes": e.reason_codes, "message": e.message}, lang)
        # Outcome unknown: say so, never retry silently.
        return "rejected", u.msg("core_down", lang)
