from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import Services, services
from app.api.errors import ServiceError
from app.core.client import CoreError
from app.ml import schemas as m

router = APIRouter(prefix="/v1/ml")


async def _safe(call: Any) -> dict[str, Any]:
    try:
        return await call
    except ServiceError as e:
        return {"error": {"code": e.code, "message": e.message, "details": e.details}}
    except CoreError as e:
        return {"error": {"code": e.code, "message": e.message, "details": None}}


@router.post("/soil-moisture/predict")
async def soil(req: m.PredictRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.ml.predict("soil_moisture", req)


@router.post("/soil-moisture/predict/batch")
async def soil_batch(req: m.BatchPredictRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return {"results": [await _safe(s.ml.predict("soil_moisture", x)) for x in req.items]}


@router.post("/water-demand/predict")
async def water(req: m.PredictRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.ml.predict("water_demand", req)


@router.post("/water-demand/predict/batch")
async def water_batch(req: m.BatchPredictRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return {"results": [await _safe(s.ml.predict("water_demand", x)) for x in req.items]}


@router.post("/sensor-anomaly/score")
async def score(req: m.AnomalyRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return await s.ml.anomaly(req)


@router.post("/sensor-anomaly/batch")
async def score_batch(req: m.AnomalyBatchRequest, s: Services = Depends(services)) -> dict[str, Any]:
    return {"results": [await _safe(s.ml.anomaly(x)) for x in req.items]}


@router.get("/models")
async def models(s: Services = Depends(services)) -> dict[str, Any]:
    return {"models": [{k: v for k, v in a.metadata.items() if k not in ("ranges", "feature_names")}
                       | {"featureCount": len(a.features)} for a in s.ml.registry.models.values()],
            "errors": s.ml.registry.errors}
