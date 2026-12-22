from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request

from app.agent.orchestrator import Orchestrator
from app.config import Settings
from app.core.client import CoreClient
from app.insights.service import InsightService
from app.ml.service import MLService
from app.reports.weekly import ReportService
from app.voice.service import VoiceService


@dataclass
class Services:
    settings: Settings
    core: CoreClient
    ml: MLService
    agent: Orchestrator
    reports: ReportService
    voice: VoiceService
    insights: InsightService


def services(request: Request) -> Services:
    return request.app.state.services
