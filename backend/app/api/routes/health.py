from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.api.deps import get_settings_dep
from app.core.config import Settings
from app.schemas.health import HealthOut, ReadinessOut

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthOut)
def liveness() -> HealthOut:
    return HealthOut(status="ok")


@router.get("/ready", response_model=ReadinessOut, responses={503: {"model": ReadinessOut}})
def readiness(settings: Settings = Depends(get_settings_dep)) -> JSONResponse:
    checks = {
        "s3_bucket_configured": bool(settings.s3_bucket),
        "knowledge_base_configured": bool(
            settings.bedrock_kb_id and settings.bedrock_data_source_id
        ),
        "model_configured": bool(settings.bedrock_model_arn),
    }
    # Phase 1 only needs S3; Bedrock checks become mandatory from Phase 2/3.
    ready = checks["s3_bucket_configured"]
    body = ReadinessOut(status="ready" if ready else "not_ready", checks=checks)
    return JSONResponse(status_code=200 if ready else 503, content=body.model_dump())
