# -*- coding: utf-8 -*-
"""知识库路由。"""

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import (
    KnowledgeDocumentUpdateRequest,
    KnowledgeImportRequest,
    KnowledgeProjectRequest,
    KnowledgeProjectUpdateRequest,
    OkResponse,
)

router = APIRouter(prefix="/api/knowledge")


@router.get("/projects")
def list_projects():
    services.initialize()
    return {
        "projects": services.knowledge_store.list_projects(),
        "active_project": services.knowledge_store.get_active_project(),
    }


@router.post("/projects")
def create_project(req: KnowledgeProjectRequest):
    services.initialize()
    try:
        return {"project": services.knowledge_store.create_project(req.name, req.description)}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/projects/{project_id}")
def update_project(project_id: str, req: KnowledgeProjectUpdateRequest):
    services.initialize()
    try:
        return {"project": services.knowledge_store.update_project(
            project_id,
            name=req.name,
            description=req.description,
            bound_scene_ids=req.bound_scene_ids,
            active=req.active,
        )}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/projects/{project_id}/active", response_model=OkResponse)
def set_active_project(project_id: str):
    services.initialize()
    try:
        services.knowledge_store.set_active_project(project_id)
        return OkResponse(ok=True, message="已设为当前知识库")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/projects/{project_id}", response_model=OkResponse)
def delete_project(project_id: str):
    services.initialize()
    try:
        services.knowledge_store.delete_project(project_id)
        return OkResponse(ok=True, message="知识库项目已删除")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/documents")
def list_documents(project_id: str = ""):
    services.initialize()
    return {"documents": services.knowledge_store.list_documents(project_id or None)}


@router.post("/documents/import")
def import_document(req: KnowledgeImportRequest):
    services.initialize()
    try:
        return {"document": services.knowledge_store.import_document(
            req.project_id,
            req.path,
            title=req.title or None,
            tags=req.tags,
            bound_scene_ids=req.bound_scene_ids,
            enabled=req.enabled,
        )}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/documents/{document_id}")
def get_document(document_id: str):
    services.initialize()
    document = services.knowledge_store.get_document(document_id)
    if not document:
        raise HTTPException(status_code=404, detail="资料不存在")
    return {"document": document, "text": services.knowledge_store.read_document_text(document)}


@router.patch("/documents/{document_id}")
def update_document(document_id: str, req: KnowledgeDocumentUpdateRequest):
    services.initialize()
    try:
        return {"document": services.knowledge_store.update_document(
            document_id,
            title=req.title,
            tags=req.tags,
            enabled=req.enabled,
            bound_scene_ids=req.bound_scene_ids,
        )}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/documents/{document_id}", response_model=OkResponse)
def delete_document(document_id: str):
    services.initialize()
    try:
        services.knowledge_store.delete_document(document_id)
        return OkResponse(ok=True, message="资料已删除")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
