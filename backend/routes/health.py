# -*- coding: utf-8 -*-
"""健康检查路由。"""

from fastapi import APIRouter

from backend.services import services
from backend.schemas import HealthResponse

router = APIRouter()


@router.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    services.initialize()
    try:
        from modules.app_metadata import APP_VERSION
    except Exception:
        APP_VERSION = "0.0.0"

    return HealthResponse(
        ok=True,
        version=APP_VERSION,
        data_root=services.runtime_paths.data_root,
    )
