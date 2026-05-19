# -*- coding: utf-8 -*-
"""请求/响应数据模型 (pydantic)。"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------------- /api/health ----------------

class HealthResponse(BaseModel):
    ok: bool
    version: str
    data_root: str


# ---------------- /api/config ----------------

class ApiConfigSummary(BaseModel):
    """API 列表项摘要 (不返回 API Key 原文)。"""

    id: str
    name: str
    handler: str
    provider: str
    base_url: str = ""
    model: str = ""
    has_credentials: bool = False
    is_active: bool = False


class ApiListResponse(BaseModel):
    apis: list[ApiConfigSummary]
    active_api: str = ""


class SetActiveApiRequest(BaseModel):
    api_id: str = Field(..., description="目标 API 的 ID")


# ---------------- /api/polish ----------------

class PolishRequest(BaseModel):
    text: str = Field(..., description="待润色文本")
    task_type: str = Field("章节正文", description="文本类型,如 摘要/引言/章节正文/结论 等")
    polish_type: str = Field("full", description="润色类别,如 grammar/vocab/logic/full")
    execution_mode: str = Field("标准模式", description="执行强度")
    topic: str = Field("", description="题目/主题")
    notes: str = Field("", description="补充说明")


class PolishResponse(BaseModel):
    ok: bool
    output: str = ""
    error: Optional[str] = None


# ---------------- /api/connection-test ----------------

class ConnectionTestRequest(BaseModel):
    api_id: str = Field(..., description="要测试的 API ID")


class ConnectionTestResponse(BaseModel):
    ok: bool
    message: str = ""
    detail: Optional[str] = None


# ---------------- shared ----------------

class OkResponse(BaseModel):
    ok: bool = True
    message: str = ""


# ---------------- /api/auth ----------------

class AuthLoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    remember: bool = True


class AuthRegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8)


class AuthStatusResponse(BaseModel):
    ok: bool = True
    authorized: bool = False
    online: bool = True
    offline: bool = False
    username: str = ""
    user: dict[str, Any] = Field(default_factory=dict)
    device: dict[str, Any] = Field(default_factory=dict)
    device_id: str = ""
    server_url: str = ""
    last_verified_at: int = 0
    expires_at: int = 0
    offline_remaining_seconds: int = 0
    message: str = ""


class TextResultResponse(BaseModel):
    ok: bool
    output: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None


class JobStartRequest(BaseModel):
    endpoint: str
    payload: dict[str, Any] = Field(default_factory=dict)


class JobStatusResponse(BaseModel):
    job_id: str
    endpoint: str
    status: str
    progress: int = 0
    phase: str = ""
    message: str = ""
    result: Optional[dict[str, Any]] = None
    error: str = ""
    created_at: int = 0
    updated_at: int = 0
    started_at: int = 0
    finished_at: int = 0


class FilePathRequest(BaseModel):
    path: str


class ExportTextRequest(BaseModel):
    text: str
    path: str
    title: str = ""
    format: str = "docx"


class DiffRequest(BaseModel):
    before: str
    after: str


# ---------------- /api/write ----------------

class WriteOutlineRequest(BaseModel):
    topic: str
    subject: str = ""
    style: str = "学术论文"
    reference_style: str = "GB/T 7714"
    knowledge_context: Optional[dict[str, Any]] = None


class WriteSectionRequest(BaseModel):
    outline: str
    section_title: str
    context: str = ""
    word_count: int = 1000
    reference_style: str = "GB/T 7714"
    knowledge_context: Optional[dict[str, Any]] = None


class WriteAbstractRequest(BaseModel):
    full_text: str
    language: str = "中文"
    knowledge_context: Optional[dict[str, Any]] = None


class WriteReferencesRequest(BaseModel):
    refs_text: str
    style: str = "GB/T 7714"
    knowledge_context: Optional[dict[str, Any]] = None


class ImproveParagraphRequest(BaseModel):
    paragraph: str
    direction: str = "学术化"
    knowledge_context: Optional[dict[str, Any]] = None


class WriteTableRequest(BaseModel):
    outline: str
    section_title: str
    context: str = ""
    word_count: int = 1000
    reference_style: str = "GB/T 7714"
    knowledge_context: Optional[dict[str, Any]] = None


# ---------------- /api/transform ----------------

class TransformRequest(BaseModel):
    text: str
    mode: str = "light"
    source_text: str = ""
    annotations: list[dict[str, Any]] = Field(default_factory=list)
    knowledge_context: Optional[dict[str, Any]] = None


class ReportImportRequest(BaseModel):
    path: str
    page_kind: str
    original_text: str


# ---------------- /api/correction ----------------

class CorrectionAnalyzeRequest(BaseModel):
    text: str
    citation_style: str = "auto"
    source_kind: str = "manual"
    knowledge_context: Optional[dict[str, Any]] = None


class CorrectionApplyRequest(BaseModel):
    text: str
    issues: list[dict[str, Any]]
    ids: list[str] = Field(default_factory=list)


# ---------------- /api/history ----------------

class HistoryAddRequest(BaseModel):
    module: str
    operation: str
    input_text: str = ""
    output_text: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


# ---------------- /api/config extended ----------------

class ApiConfigSaveRequest(BaseModel):
    api_id: str = ""
    name: str
    handler: str = "openai"
    service_provider: str = ""
    provider_type: str = ""
    base_url: str = ""
    api_key: str = ""
    key: str = ""
    model: str = ""
    api_format: str = ""
    auth_field: str = ""
    auth_value_mode: str = ""
    website: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class ApiModelListRequest(BaseModel):
    api_id: str = ""
    name: str = ""
    handler: str = "openai"
    service_provider: str = ""
    provider_type: str = ""
    base_url: str = ""
    api_key: str = ""
    key: str = ""
    model: str = ""
    api_format: str = ""
    auth_field: str = ""
    auth_value_mode: str = ""
    website: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class ApiModelListResponse(BaseModel):
    ok: bool = True
    models: list[str] = Field(default_factory=list)
    message: str = ""


class ApiSyncRequest(BaseModel):
    password: str = ""


class ApiSyncStatusResponse(BaseModel):
    enabled: bool = True
    last_synced_at: int = 0
    pending_push: bool = False
    remote_version: int = 0
    last_error: str = ""
    has_sync_secret: bool = False
    needs_password: bool = False
    logged_in: bool = False


class RoutingConfigRequest(BaseModel):
    mode: str = "global"
    feature_map: dict[str, str] = Field(default_factory=dict)
    scene_map: dict[str, str] = Field(default_factory=dict)
    fallback_api: str = ""


# ---------------- /api/prompts ----------------

class PromptSaveRequest(BaseModel):
    scene_id: str
    prompt_id: str = ""
    name: str
    description: str = ""
    mode: str
    content: str


class PromptIdRequest(BaseModel):
    scene_id: str
    prompt_id: str


# ---------------- /api/knowledge ----------------

class KnowledgeProjectRequest(BaseModel):
    name: str
    description: str = ""


class KnowledgeProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    bound_scene_ids: Optional[list[str]] = None
    active: Optional[bool] = None


class KnowledgeImportRequest(BaseModel):
    project_id: str
    path: str
    title: str = ""
    tags: list[str] = Field(default_factory=list)
    enabled: bool = True
    bound_scene_ids: list[str] = Field(default_factory=list)


class KnowledgeDocumentUpdateRequest(BaseModel):
    title: Optional[str] = None
    tags: Optional[list[str]] = None
    enabled: Optional[bool] = None
    bound_scene_ids: Optional[list[str]] = None


# ---------------- /api/skills ----------------

class SkillInstallRequest(BaseModel):
    path: str
    source_type: str = "directory"


class SkillStateRequest(BaseModel):
    enabled: Optional[bool] = None
    global_enabled: Optional[bool] = None
    bound_scene_ids: Optional[list[str]] = None


class SkillRunActionRequest(BaseModel):
    skill_id: str
    action_id: str
    inputs: dict[str, Any] = Field(default_factory=dict)


# ---------------- /api/workspace ----------------

class WorkspaceStateRequest(BaseModel):
    page_id: str
    state: dict[str, Any] = Field(default_factory=dict)
