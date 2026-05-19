# -*- coding: utf-8 -*-
"""API 配置相关路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend import api_sync
from backend.services import services
from modules.provider_registry import list_protocol_definitions, list_preset_definitions
from backend.schemas import (
    ApiConfigSaveRequest,
    ApiModelListRequest,
    ApiModelListResponse,
    ApiSyncRequest,
    ApiSyncStatusResponse,
    ApiConfigSummary,
    ApiListResponse,
    OkResponse,
    RoutingConfigRequest,
    SetActiveApiRequest,
    ConnectionTestRequest,
    ConnectionTestResponse,
)

router = APIRouter()


def _summarize(api_id: str, cfg: dict, active_id: str) -> ApiConfigSummary:
    return ApiConfigSummary(
        id=api_id,
        name=str(cfg.get("name") or api_id),
        handler=str(cfg.get("handler") or ""),
        provider=str(cfg.get("provider_type") or cfg.get("service_provider") or cfg.get("handler") or ""),
        base_url=str(cfg.get("base_url") or ""),
        model=str(cfg.get("model") or ""),
        has_credentials=bool(cfg.get("key") or cfg.get("api_key")),
        is_active=(api_id == active_id),
    )


def _api_payload(req: ApiConfigSaveRequest | ApiModelListRequest, old: dict | None = None) -> dict:
    provider_type = (
        req.provider_type
        or req.service_provider
        or str((req.extra or {}).get("provider_type") or "")
        or req.handler
    )
    api_key = (req.api_key or req.key or "").strip()
    if not api_key and old:
        api_key = str(old.get("key") or old.get("api_key") or "")
    payload = {
        **dict(req.extra or {}),
        "name": req.name,
        "handler": req.handler,
        "service_provider": req.service_provider or provider_type or req.handler,
        "provider_type": provider_type,
        "base_url": req.base_url,
        "model": req.model,
    }
    for field in ("api_format", "auth_field", "auth_value_mode", "website"):
        value = getattr(req, field, "")
        if value:
            payload[field] = value
    if api_key:
        payload["key"] = api_key
    return payload


@router.get("/api/config/apis", response_model=ApiListResponse)
def list_apis() -> ApiListResponse:
    services.initialize()
    cfg_mgr = services.config_mgr
    active_id = cfg_mgr.active_api or ""
    apis = []
    for api_id, cfg in cfg_mgr.iter_saved_apis():
        apis.append(_summarize(api_id, cfg, active_id))
    return ApiListResponse(apis=apis, active_api=active_id)


@router.get("/api/config/presets")
def list_config_presets():
    presets = []
    for item in list_preset_definitions():
        preset_id = str(item.get("id") or "")
        if preset_id in {"newapi_gemini", "sub2api_gemini"}:
            continue
        presets.append(
            {
                "id": preset_id,
                "label": str(item.get("label") or preset_id),
                "website": str(item.get("website") or ""),
                "docs_url": str(item.get("docs_url") or ""),
                "base_url": str(item.get("base_url") or ""),
                "model": str(item.get("model") or ""),
                "api_format": str(item.get("api_format") or ""),
                "auth_field": str(item.get("auth_field") or ""),
                "auth_value_mode": str(item.get("auth_value_mode") or ""),
                "handler_name": str(item.get("handler_name") or ""),
                "model_list_strategy": str(item.get("model_list_strategy") or ""),
                "static_models": list(item.get("static_models") or []),
                "credential_hint": str(item.get("credential_hint") or ""),
            }
        )
    return {
        "presets": presets,
        "protocols": [
            {
                "id": str(item.get("id") or ""),
                "label": str(item.get("label") or item.get("id") or ""),
                "handler_name": str(item.get("handler_name") or ""),
                "model_list_strategy": str(item.get("model_list_strategy") or ""),
                "auth_options": list(item.get("auth_options") or []),
                "credential_hint": str(item.get("credential_hint") or ""),
            }
            for item in list_protocol_definitions()
        ],
    }


@router.post("/api/config/active", response_model=ApiListResponse)
def set_active_api(req: SetActiveApiRequest) -> ApiListResponse:
    services.initialize()
    cfg_mgr = services.config_mgr
    saved = dict(cfg_mgr.list_saved_apis())
    if req.api_id not in saved:
        raise HTTPException(status_code=404, detail=f"未找到 API:{req.api_id}")
    cfg_mgr.active_api = req.api_id
    cfg_mgr.save()
    api_sync.schedule_push()
    return list_apis()


@router.post("/api/config/apis", response_model=ApiListResponse)
def save_api(req: ApiConfigSaveRequest) -> ApiListResponse:
    services.initialize()
    cfg_mgr = services.config_mgr
    api_id = (req.api_id or "").strip() or cfg_mgr.generate_api_id()
    old = cfg_mgr.get_api_config(req.api_id) if req.api_id else {}
    payload = _api_payload(req, old=old)
    cfg_mgr.set_api_config(api_id, payload)
    if not cfg_mgr.active_api:
        cfg_mgr.active_api = api_id
    cfg_mgr.save()
    api_sync.schedule_push()
    return list_apis()


@router.post("/api/config/models", response_model=ApiModelListResponse)
def list_models(req: ApiModelListRequest) -> ApiModelListResponse:
    services.initialize()
    cfg_mgr = services.config_mgr
    api_id = (req.api_id or "").strip()
    old = cfg_mgr.get_api_config(api_id) if api_id else {}
    payload = _api_payload(req, old=old)
    api_hint = api_id or str(payload.get("provider_type") or payload.get("service_provider") or payload.get("handler") or "custom")
    try:
        models = services.api_client.fetch_models(api_hint, cfg=payload)
    except Exception as exc:
        return ApiModelListResponse(ok=False, models=[], message=str(exc))
    return ApiModelListResponse(ok=True, models=[str(item) for item in models if str(item or "").strip()])


@router.delete("/api/config/apis/{api_id}", response_model=ApiListResponse)
def delete_api(api_id: str) -> ApiListResponse:
    services.initialize()
    services.config_mgr.delete_api_config(api_id)
    services.config_mgr.save()
    api_sync.schedule_push()
    return list_apis()


@router.post("/api/config/test", response_model=ConnectionTestResponse)
def test_connection(req: ConnectionTestRequest) -> ConnectionTestResponse:
    services.initialize()
    cfg_mgr = services.config_mgr
    api_client = services.api_client

    cfg = cfg_mgr.get_api_config(req.api_id) if req.api_id else None
    if not cfg:
        raise HTTPException(status_code=404, detail=f"未找到 API:{req.api_id}")

    try:
        result = api_client.test_connection(req.api_id, cfg=cfg)
    except Exception as exc:
        return ConnectionTestResponse(
            ok=False,
            message="连接失败",
            detail=str(exc),
        )

    if isinstance(result, dict):
        return ConnectionTestResponse(
            ok=bool(result.get("ok")),
            message=str(result.get("message") or ""),
            detail=str(result.get("detail") or "") or None,
        )
    return ConnectionTestResponse(
        ok=bool(result),
        message="连接成功" if result else "连接失败",
    )


@router.get("/api/routing/config")
def get_routing_config():
    services.initialize()
    return services.config_mgr.get_model_routing_config()


@router.post("/api/routing/config")
def set_routing_config(req: RoutingConfigRequest):
    services.initialize()
    services.config_mgr.set_model_routing_config(
        req.mode,
        feature_map=req.feature_map,
        scene_map=req.scene_map,
        fallback_api=req.fallback_api,
    )
    services.config_mgr.save()
    api_sync.schedule_push()
    return services.config_mgr.get_model_routing_config()


@router.get("/api/config/sync/status", response_model=ApiSyncStatusResponse)
def get_sync_status() -> ApiSyncStatusResponse:
    services.initialize()
    return ApiSyncStatusResponse(**api_sync.status())


@router.post("/api/config/sync/pull", response_model=ApiSyncStatusResponse)
def pull_sync(req: ApiSyncRequest | None = None) -> ApiSyncStatusResponse:
    services.initialize()
    return ApiSyncStatusResponse(**api_sync.pull((req.password if req else "") or ""))


@router.post("/api/config/sync/push", response_model=ApiSyncStatusResponse)
def push_sync(req: ApiSyncRequest | None = None) -> ApiSyncStatusResponse:
    services.initialize()
    return ApiSyncStatusResponse(**api_sync.push((req.password if req else "") or ""))


@router.post("/api/config/sync/enable", response_model=ApiSyncStatusResponse)
def enable_sync(req: ApiSyncRequest | None = None) -> ApiSyncStatusResponse:
    services.initialize()
    return ApiSyncStatusResponse(**api_sync.enable((req.password if req else "") or ""))


@router.post("/api/config/sync/disable", response_model=ApiSyncStatusResponse)
def disable_sync() -> ApiSyncStatusResponse:
    services.initialize()
    return ApiSyncStatusResponse(**api_sync.disable())


@router.get("/api/settings")
def get_settings():
    services.initialize()
    return {"settings": services.config_mgr.get("settings", default={})}


@router.post("/api/settings", response_model=OkResponse)
def save_settings(settings: dict):
    services.initialize()
    current = services.config_mgr.get("settings", default={})
    if not isinstance(current, dict):
        current = {}
    current.update(settings or {})
    services.config_mgr.set("settings", value=current)
    services.config_mgr.save()
    return OkResponse(ok=True, message="设置已保存")
