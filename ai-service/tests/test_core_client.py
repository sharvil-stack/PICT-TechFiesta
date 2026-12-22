from __future__ import annotations

import httpx
import pytest

from app.config import Settings
from app.core.client import CoreClient, CoreError, incoming_auth


def client_for(handler, **cfg) -> CoreClient:
    return CoreClient(Settings(_env_file=None, **cfg), httpx.MockTransport(handler))


async def test_success_and_extra_fields_tolerated():
    c = client_for(lambda r: httpx.Response(200, json={"farmId": 1, "name": "F", "newField": {"x": 1}}))
    farm = await c.farm(1)
    assert farm["name"] == "F" and farm["newField"] == {"x": 1}


async def test_payload_mismatch_is_reported():
    c = client_for(lambda r: httpx.Response(200, json={"name": "no id"}))
    with pytest.raises(CoreError) as e:
        await c.farm(1)
    assert e.value.code == "CORE_BAD_RESPONSE" and "farmId" in e.value.message


async def test_timeout_retries_get_three_times():
    calls = []

    def handler(r):
        calls.append(r)
        raise httpx.ReadTimeout("slow")
    with pytest.raises(CoreError) as e:
        await client_for(handler).farm(1)
    assert e.value.code == "CORE_UNAVAILABLE" and len(calls) == 3


async def test_5xx_retries_get_but_post_is_never_retried():
    calls = []

    def handler(r):
        calls.append(r.method)
        return httpx.Response(503)
    c = client_for(handler)
    with pytest.raises(CoreError):
        await c.farm(1)
    assert calls == ["GET"] * 3
    calls.clear()
    with pytest.raises(CoreError):
        await c.command(1, "START", 30, "tok")
    assert calls == ["POST"]


@pytest.mark.parametrize("status,code", [(401, "CORE_AUTH"), (403, "CORE_AUTH"), (404, "CORE_NOT_FOUND"),
                                         (409, "CORE_REJECTED"), (422, "CORE_REJECTED"), (400, "CORE_BAD_REQUEST")])
async def test_4xx_mapped_and_not_retried(status, code):
    calls = []

    def handler(r):
        calls.append(1)
        return httpx.Response(status, json={"message": "no", "reasonCodes": ["OUTSIDE_POWER_WINDOW"]})
    with pytest.raises(CoreError) as e:
        await client_for(handler).farm(1)
    assert e.value.code == code and len(calls) == 1
    assert e.value.reason_codes == ["OUTSIDE_POWER_WINDOW"]


async def test_non_json_error_body_and_bad_json():
    with pytest.raises(CoreError) as e:
        await client_for(lambda r: httpx.Response(409, text="<html>")).farm(1)
    assert e.value.code == "CORE_REJECTED"
    with pytest.raises(CoreError) as e:
        await client_for(lambda r: httpx.Response(200, text="not json")).farm(1)
    assert e.value.code == "CORE_BAD_RESPONSE"


async def test_passthrough_forwards_caller_token():
    seen = []
    c = client_for(lambda r: seen.append(r.headers.get("authorization")) or httpx.Response(
        200, json={"farmId": 1}))
    token = incoming_auth.set("Bearer abc")
    try:
        await c.farm(1)
    finally:
        incoming_auth.reset(token)
    await c.farm(1)
    assert seen == ["Bearer abc", None]


async def test_service_token_mode_ignores_caller_token():
    seen = []
    c = client_for(lambda r: seen.append(r.headers.get("authorization")) or httpx.Response(200, json={"farmId": 1}),
                   core_auth_mode="service_token", core_service_token="svc-secret")
    token = incoming_auth.set("Bearer caller")
    try:
        await c.farm(1)
    finally:
        incoming_auth.reset(token)
    assert seen == ["Bearer svc-secret"]


async def test_cache_is_per_identity():
    c = client_for(lambda r: httpx.Response(200, json={"farmId": 1, "generatedAt": "x", "zones": []}))
    t = incoming_auth.set("Bearer alice")
    await c.recommendations(1)
    incoming_auth.reset(t)
    assert c.cached_recommendations(1) is None  # anonymous caller must not see Alice's cache
    t = incoming_auth.set("Bearer alice")
    assert c.cached_recommendations(1) is not None
    incoming_auth.reset(t)


async def test_connection_refused():
    def handler(r):
        raise httpx.ConnectError("refused")
    with pytest.raises(CoreError) as e:
        await client_for(handler).budget(1)
    assert e.value.code == "CORE_UNAVAILABLE"
