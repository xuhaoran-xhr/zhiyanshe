# -*- coding: utf-8 -*-
"""Skills 管理路由。"""

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import OkResponse, SkillInstallRequest, SkillRunActionRequest, SkillStateRequest

router = APIRouter(prefix="/api/skills")


@router.get("/installed")
def list_installed():
    services.initialize()
    return {"skills": services.skill_manager.list_installed_skills()}


@router.post("/install")
def install_skill(req: SkillInstallRequest):
    services.initialize()
    try:
        if req.source_type == "zip" or req.path.lower().endswith(".zip"):
            record = services.skill_manager.install_skill_from_zip(req.path)
        else:
            record = services.skill_manager.install_skill_from_directory(req.path, source_type=req.source_type)
        return {"skill": services.skill_manager.build_skill_view(record)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/{skill_id}")
def update_skill(skill_id: str, req: SkillStateRequest):
    services.initialize()
    try:
        record = services.skill_manager.update_skill_state(
            skill_id,
            enabled=req.enabled,
            global_enabled=req.global_enabled,
            bound_scene_ids=req.bound_scene_ids,
        )
        return {"skill": services.skill_manager.build_skill_view(record)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{skill_id}", response_model=OkResponse)
def delete_skill(skill_id: str):
    services.initialize()
    try:
        services.skill_manager.delete_skill(skill_id)
        return OkResponse(ok=True, message="技能已删除")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/action")
def run_action(req: SkillRunActionRequest):
    services.initialize()
    try:
        return {"result": services.skill_manager.run_action(req.skill_id, req.action_id, req.inputs)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
