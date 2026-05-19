# -*- coding: utf-8 -*-
"""历史记录与工作区状态路由。"""

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import HistoryAddRequest, OkResponse, TextResultResponse, WorkspaceStateRequest

router = APIRouter(prefix="/api")


@router.get("/history/list")
def list_history(module: str = "", limit: int = 200):
    services.initialize()
    records = services.history_mgr.get_by_module(module) if module else services.history_mgr.get_all()
    return {"records": records[:max(1, min(limit, 500))]}


@router.get("/history/stats/dashboard")
def dashboard_stats(period: str = "24h"):
    services.initialize()
    return services.history_mgr.get_dashboard_stats(period)


@router.get("/history/{record_id}")
def get_history(record_id: int):
    services.initialize()
    record = services.history_mgr.get_by_id(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="历史记录不存在")
    return {"record": record}


@router.post("/history/add")
def add_history(req: HistoryAddRequest):
    services.initialize()
    record_id = services.history_mgr.add(
        req.operation,
        req.input_text,
        req.output_text,
        module=req.module,
        extra=req.extra,
        page_state_id=req.extra.get("page_state_id", ""),
        workspace_state=req.extra.get("workspace_state"),
    )
    return {"ok": True, "id": record_id, "record": services.history_mgr.get_by_id(record_id)}


@router.delete("/history/{record_id}")
def delete_history(record_id: int, force: bool = False):
    services.initialize()
    return services.history_mgr.delete(record_id, force=force)


@router.post("/history/clear", response_model=OkResponse)
def clear_history():
    services.initialize()
    services.history_mgr.clear()
    return OkResponse(ok=True, message="历史记录已清空")


@router.post("/workspace/state", response_model=OkResponse)
def save_workspace_state(req: WorkspaceStateRequest):
    services.initialize()
    if not req.page_id.strip():
        raise HTTPException(status_code=400, detail="page_id 不能为空")
    services.config_mgr.set_workspace_state(req.page_id, req.state)
    services.config_mgr.save()
    return OkResponse(ok=True, message="工作区已保存")


@router.get("/workspace/state/{page_id}")
def get_workspace_state(page_id: str):
    services.initialize()
    return {"page_id": page_id, "state": services.config_mgr.get_workspace_state(page_id, {})}


@router.get("/usage/summary")
def usage_summary(range_key: str = "24h"):
    services.initialize()
    return services.usage_store.summarize(range_key)


@router.get("/usage/events")
def usage_events(range_key: str = "24h", limit: int = 100):
    services.initialize()
    events = services.usage_store.query_events(range_key=range_key)
    return {"events": events[:max(1, min(limit, 500))]}
