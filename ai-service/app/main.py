"""App factory."""
from __future__ import annotations

import logging
import secrets
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.agent.orchestrator import Orchestrator
from app.agent.sessions import MemoryStore, SQLiteStore
from app.api import actions, chat, demo, diagnostics, explain, health, insights, ml, plots, reports, voice
from app.api.deps import Services
from app.api.errors import ServiceError
from app.config import Settings
from app.core.client import CoreClient, CoreError, incoming_auth
from app.insights.service import InsightService
from app.llm.base import LLMProvider
from app.llm.factory import make_llm
from app.logging_setup import setup_logging
from app.ml.registry import Registry
from app.ml.service import MLService
from app.reports.weekly import ReportService
from app.voice.factory import make_stt, make_tts
from app.voice.service import VoiceService

log = logging.getLogger("paali")


def build_services(s: Settings, core_transport: httpx.AsyncBaseTransport | None = None,
                   llm: LLMProvider | None = None) -> Services:
    s.check()
    core = CoreClient(s, core_transport)
    ml_service = MLService(Registry(s.model_dir), core)
    llm = llm or make_llm(s)
    report_service = ReportService(core, llm)
    store = (SQLiteStore(s.session_db, s.session_ttl_min) if s.session_store == "sqlite"
             else MemoryStore(s.session_ttl_min))
    agent = Orchestrator(s, core, ml_service, report_service, store, llm)
    return Services(s, core, ml_service, agent, report_service, VoiceService(s, make_stt(s), make_tts(s)),
                    InsightService(core, ml_service, report_service))


def create_app(settings: Settings | None = None, core_transport: httpx.AsyncBaseTransport | None = None,
               llm: LLMProvider | None = None) -> FastAPI:
    s = settings or Settings()
    setup_logging(s.log_level)
    container = build_services(s, core_transport, llm)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await container.core.aclose()

    app = FastAPI(title="Paali AI service", version="0.1.0", lifespan=lifespan)
    app.state.services = container

    def error(request: Request, status: int, code: str, message: str, details: Any = None) -> JSONResponse:
        rid = getattr(request.state, "request_id", "")
        return JSONResponse({"code": code, "message": message, "requestId": rid, "details": details},
                            status, headers={"X-Request-ID": rid})

    @app.exception_handler(ServiceError)
    async def service_error(request: Request, e: ServiceError) -> JSONResponse:
        return error(request, e.status, e.code, e.message, e.details)

    @app.exception_handler(CoreError)
    async def core_error(request: Request, e: CoreError) -> JSONResponse:
        return error(request, e.status, e.code, e.message, {"reasonCodes": e.reason_codes})

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, e: RequestValidationError) -> JSONResponse:
        details = [{"field": ".".join(map(str, x["loc"])), "problem": x["msg"]} for x in e.errors()]
        return error(request, 422, "VALIDATION_ERROR", "The request is not valid.", details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, e: HTTPException) -> JSONResponse:
        return error(request, e.status_code, "NOT_FOUND" if e.status_code == 404 else "HTTP_ERROR", str(e.detail))

    @app.middleware("http")
    async def context(request: Request, call_next: Any) -> Any:
        rid = request.headers.get("X-Request-ID", "")
        rid = rid if rid.replace("-", "").isalnum() and len(rid) <= 64 else uuid.uuid4().hex
        request.state.request_id = rid
        incoming_auth.set(request.headers.get("Authorization"))
        key = s.ai_service_api_key.get_secret_value()
        if (key and request.url.path.startswith("/v1") and request.method != "OPTIONS"
                and not secrets.compare_digest(request.headers.get("X-API-Key", ""), key)):
            return error(request, 401, "UNAUTHORIZED", "Missing or wrong X-API-Key.")
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error request=%s", rid)
            return error(request, 500, "INTERNAL_ERROR", "Something went wrong.")
        response.headers["X-Request-ID"] = rid
        response.headers["X-Response-Time-ms"] = f"{(time.perf_counter() - started) * 1000:.0f}"
        log.info("%s %s %s", request.method, request.url.path, response.status_code)
        return response

    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",") if o.strip()],
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])
    for module in (health, chat, actions, voice, ml, explain, reports, demo, insights, plots, diagnostics):
        app.include_router(module.router)
    return app


def __getattr__(name: str) -> Any:  # lets `uvicorn app.main:app` work without building at import time
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
