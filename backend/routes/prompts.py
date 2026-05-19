# -*- coding: utf-8 -*-
"""提示词中心路由。"""

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import PromptIdRequest, PromptSaveRequest

router = APIRouter(prefix="/api/prompts")


@router.get("/pages")
def list_pages():
    services.initialize()
    services.prompt_center.ensure_seeded()
    return {"pages": services.prompt_center.list_pages(), "summary": services.prompt_center.count_summary()}


@router.get("/scenes/{scene_id}")
def get_scene(scene_id: str):
    services.initialize()
    try:
        return {
            "definition": services.prompt_center.get_scene_def(scene_id),
            "state": services.prompt_center.get_scene_state(scene_id),
        }
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/save")
def save_prompt(req: PromptSaveRequest):
    services.initialize()
    try:
        state = services.prompt_center.save_prompt(
            req.scene_id,
            req.prompt_id or None,
            name=req.name,
            description=req.description,
            mode=req.mode,
            content=req.content,
        )
        return {"state": state}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/activate")
def activate_prompt(req: PromptIdRequest):
    services.initialize()
    try:
        return {"state": services.prompt_center.activate_prompt(req.scene_id, req.prompt_id)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/duplicate")
def duplicate_prompt(req: PromptIdRequest):
    services.initialize()
    try:
        return {"prompt": services.prompt_center.duplicate_prompt(req.scene_id, req.prompt_id)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{scene_id}/{prompt_id}")
def delete_prompt(scene_id: str, prompt_id: str):
    services.initialize()
    try:
        return {"state": services.prompt_center.delete_prompt(scene_id, prompt_id)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
