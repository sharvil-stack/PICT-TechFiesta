from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import Services, services
from app.core.client import CoreError
from app.plots import parser
from app.voice.langdetect import detect

router = APIRouter(prefix="/v1/plots")
DEFAULT_CROPS = [{"name": n, "maxRootDepthM": r} for n, r in (("Tomato", 1.0), ("Onion", 0.4), ("Wheat", 1.2), ("Maize", 1.2))]


class ParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=600)
    language: Literal["auto", "mr", "hi", "en"] = "auto"
    draft: dict[str, Any] | None = None
    asking: str | None = Field(None, max_length=20)
    existingNames: list[str] = Field(default_factory=list, max_length=200)


@router.post("/parse")
async def parse(req: ParseRequest, s: Services = Depends(services)) -> dict[str, Any]:
    """One turn of 'tell me about your plot'. Works the same for typed and spoken text."""
    lang = req.language if req.language != "auto" else (
        detect(req.text) or (req.draft or {}).get("_lang") or ("en" if req.text.isascii() else s.settings.default_language))
    try:
        catalogue = await s.core.crops()
    except CoreError:
        catalogue = DEFAULT_CROPS
    out = parser.parse(req.text, lang, req.draft, req.asking, catalogue or DEFAULT_CROPS, req.existingNames)
    out["draft"]["_lang"] = lang
    out["heard"] = req.text
    out["crops"] = [c["name"] for c in catalogue]
    return out


@router.get("/catalogue")
async def catalogue(s: Services = Depends(services)) -> dict[str, Any]:
    crops = await s.core.crops()
    soils = await s.core.soils()
    return {"crops": crops, "soils": soils}
