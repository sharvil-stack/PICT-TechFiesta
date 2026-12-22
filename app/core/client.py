"""REST client for the core backend. The AI service has no database access."""
from __future__ import annotations

import hashlib
from contextvars import ContextVar
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError
from tenacity import AsyncRetrying, retry_if_exception, stop_after_attempt, wait_fixed

from app.config import Settings
from app.core import endpoints as ep
from app.core import schemas as s
from app.core.cache import LastGoodCache

incoming_auth: ContextVar[str | None] = ContextVar("incoming_auth", default=None)


class CoreError(Exception):
    def __init__(self, code: str, message: str, status: int = 502,
                 reason_codes: list[str] | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status
        self.reason_codes = reason_codes or []


def _retryable(exc: BaseException) -> bool:
    return isinstance(exc, CoreError) and exc.code == "CORE_UNAVAILABLE"


class CoreClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.settings = settings
        self.cache = LastGoodCache()
        self.http = httpx.AsyncClient(base_url=settings.core_base_url,
                                      timeout=settings.core_timeout_s, transport=transport)

    async def aclose(self) -> None:
        await self.http.aclose()

    def _headers(self) -> dict[str, str]:
        if self.settings.core_auth_mode == "service_token":
            return {"Authorization": f"Bearer {self.settings.core_service_token.get_secret_value()}"}
        auth = incoming_auth.get()
        return {"Authorization": auth} if auth else {}

    def cache_key(self, path: str) -> str:
        identity = self._headers().get("Authorization", "")
        return hashlib.sha256(identity.encode()).hexdigest()[:16] + path

    async def _send(self, method: str, path: str, **kw: Any) -> Any:
        try:
            r = await self.http.request(method, path, headers=self._headers(), **kw)
        except httpx.TimeoutException as e:
            raise CoreError("CORE_UNAVAILABLE", "The farm server did not answer in time.", 504) from e
        except httpx.HTTPError as e:
            raise CoreError("CORE_UNAVAILABLE", "Cannot reach the farm server.", 503) from e
        if r.status_code >= 500:
            raise CoreError("CORE_UNAVAILABLE", "The farm server reported an error.", 502)
        if r.status_code >= 400:
            try:
                body = r.json()
            except ValueError:
                body = {}
            code = {401: "CORE_AUTH", 403: "CORE_AUTH", 404: "CORE_NOT_FOUND",
                    409: "CORE_REJECTED", 422: "CORE_REJECTED"}.get(r.status_code, "CORE_BAD_REQUEST")
            body = body if isinstance(body, dict) else {}
            raise CoreError(code, str(body.get("message") or f"Core returned {r.status_code}"),
                            r.status_code, list(body.get("reasonCodes") or []))
        try:
            return r.json()
        except ValueError as e:
            raise CoreError("CORE_BAD_RESPONSE", "The farm server sent an unreadable reply.") from e

    @staticmethod
    def _parse(model: type[BaseModel], data: Any) -> dict[str, Any]:
        try:
            return model.model_validate(data).model_dump(exclude_unset=True)
        except ValidationError as e:
            fields = ", ".join(".".join(map(str, x["loc"])) for x in e.errors()[:3])
            raise CoreError("CORE_BAD_RESPONSE", f"Core payload mismatch in: {fields}") from e

    async def get(self, model: type[BaseModel], path: str, **params: Any) -> dict[str, Any]:
        async for attempt in AsyncRetrying(stop=stop_after_attempt(3), wait=wait_fixed(0.2),
                                           retry=retry_if_exception(_retryable), reraise=True):
            with attempt:
                data = self._parse(model, await self._send("GET", path, params=params or None))
        self.cache.put(self.cache_key(path), data)
        return data

    async def post(self, model: type[BaseModel], path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._parse(model, await self._send("POST", path, json=body))  # never retried

    async def reachable(self) -> bool:
        try:
            await self.http.get("/", timeout=2)
            return True
        except httpx.HTTPError:
            return False

    async def farm(self, farm_id: int) -> dict[str, Any]:
        return await self.get(s.Farm, ep.FARM.format(farmId=farm_id))

    async def zones(self, farm_id: int) -> list[dict[str, Any]]:
        return (await self.get(s.ZoneList, ep.ZONES.format(farmId=farm_id)))["zones"]

    def cached_zones(self, farm_id: int) -> list[dict[str, Any]] | None:
        hit = self.cache.get(self.cache_key(ep.ZONES.format(farmId=farm_id)))
        return hit[0]["zones"] if hit else None

    async def zone_status(self, zone_id: int) -> dict[str, Any]:
        return await self.get(s.ZoneStatus, ep.ZONE_STATUS.format(zoneId=zone_id))

    async def recommendations(self, farm_id: int) -> dict[str, Any]:
        return await self.get(s.Recommendations, ep.RECOMMENDATIONS.format(farmId=farm_id))

    def cached_recommendations(self, farm_id: int) -> tuple[dict[str, Any], int] | None:
        return self.cache.get(self.cache_key(ep.RECOMMENDATIONS.format(farmId=farm_id)))

    async def plan(self, farm_id: int, days: int = 3) -> dict[str, Any]:
        return await self.get(s.Plan, ep.PLAN.format(farmId=farm_id), days=days)

    async def explain(self, zone_id: int) -> dict[str, Any]:
        return await self.get(s.Explain, ep.EXPLAIN.format(zoneId=zone_id))

    async def budget(self, farm_id: int) -> dict[str, Any]:
        return await self.get(s.Budget, ep.BUDGET.format(farmId=farm_id))

    async def whatif(self, farm_id: int, budget_percent: float, horizon_days: int = 3) -> dict[str, Any]:
        return await self.post(s.WhatIfResult, ep.WHATIF, {
            "farmId": farm_id, "scenario": "WATER_BUDGET",
            "budgetPercent": budget_percent, "horizonDays": horizon_days})

    async def swap_request(self, zone_id: int, token: str, not_at: str | None) -> dict[str, Any]:
        return await self.post(s.SwapResponse, ep.SWAP_REQUEST,
                               {"zoneId": zone_id, "confirmationToken": token, "unavailableAt": not_at})

    async def swap_confirm(self, zone_id: int, alternative_id: str, token: str) -> dict[str, Any]:
        return await self.post(s.Ack, ep.SWAP_CONFIRM, {
            "zoneId": zone_id, "alternativeId": alternative_id, "confirmationToken": token})

    async def rain_report(self, farm_id: int, zone_id: int | None, rain_mm: float,
                          source: str) -> dict[str, Any]:
        return await self.post(s.Ack, ep.RAIN_REPORT, {
            "farmId": farm_id, "zoneId": zone_id, "rainMm": rain_mm, "source": source})

    async def alerts(self, farm_id: int) -> dict[str, Any]:
        return await self.get(s.Alerts, ep.ALERTS.format(farmId=farm_id))

    async def history(self, zone_id: int, days: int = 7) -> dict[str, Any]:
        return await self.get(s.History, ep.HISTORY.format(zoneId=zone_id), days=days)

    async def command(self, zone_id: int, action: str, minutes: float | None = None,
                      token: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"zoneId": zone_id, "action": action}
        if minutes is not None:
            body["durationMinutes"] = minutes
        if token:
            body["confirmationToken"] = token
        return await self.post(s.CommandResult, ep.COMMANDS, body)

    async def weekly_stats(self, farm_id: int, week_start: str | None = None) -> dict[str, Any]:
        params = {"weekStart": week_start} if week_start else {}
        return await self.get(s.WeeklyStats, ep.WEEKLY_STATS.format(farmId=farm_id), **params)

    async def readings(self, zone_id: int, hours: int = 24) -> dict[str, Any]:
        return await self.get(s.Readings, ep.READINGS.format(zoneId=zone_id), hours=hours)
