# -*- coding: utf-8 -*-
"""长模型任务进度路由。"""

from __future__ import annotations

import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import Any, Callable

from fastapi import APIRouter, HTTPException

from backend.schemas import (
    CorrectionAnalyzeRequest,
    ImproveParagraphRequest,
    PolishRequest,
    TextResultResponse,
    TransformRequest,
    WriteAbstractRequest,
    WriteOutlineRequest,
    WriteReferencesRequest,
    WriteSectionRequest,
    WriteTableRequest,
)
from backend.services import services
from modules.report_importer import ParagraphAnnotation

router = APIRouter(prefix="/api/jobs")

_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="paperlab-job")
_jobs: dict[str, dict[str, Any]] = {}
_lock = Lock()
_JOB_TTL_SECONDS = 2 * 60 * 60


def _now() -> int:
    return int(time.time())


def _public(job: dict[str, Any]) -> dict[str, Any]:
    return {
        "job_id": job["job_id"],
        "endpoint": job["endpoint"],
        "status": job["status"],
        "progress": job["progress"],
        "phase": job["phase"],
        "message": job["message"],
        "result": job.get("result"),
        "error": job.get("error", ""),
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
        "started_at": job.get("started_at", 0),
        "finished_at": job.get("finished_at", 0),
    }


def _update(job_id: str, *, status: str | None = None, progress: int | None = None, phase: str | None = None, message: str | None = None) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return
        if status is not None:
            job["status"] = status
        if progress is not None:
            job["progress"] = max(0, min(100, int(progress)))
        if phase is not None:
            job["phase"] = phase
        if message is not None:
            job["message"] = message
        job["updated_at"] = _now()


def _finish(job_id: str, result: TextResultResponse) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return
        job["status"] = "succeeded" if result.ok else "failed"
        job["progress"] = 100
        job["phase"] = "完成" if result.ok else "失败"
        job["message"] = "任务完成" if result.ok else (result.error or "任务失败")
        job["result"] = result.model_dump()
        job["error"] = result.error or ""
        job["finished_at"] = _now()
        job["updated_at"] = job["finished_at"]


def _fail(job_id: str, exc: Exception) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return
        job["status"] = "failed"
        job["progress"] = 100
        job["phase"] = "失败"
        job["message"] = str(exc)
        job["error"] = f"{type(exc).__name__}: {exc}"
        job["result"] = TextResultResponse(ok=False, error=job["error"]).model_dump()
        job["finished_at"] = _now()
        job["updated_at"] = job["finished_at"]


def _cleanup_old_jobs() -> None:
    cutoff = _now() - _JOB_TTL_SECONDS
    with _lock:
        for job_id, job in list(_jobs.items()):
            if int(job.get("updated_at") or 0) < cutoff:
                _jobs.pop(job_id, None)


def _annotations(payload: list[dict]) -> list[ParagraphAnnotation]:
    result = []
    for item in payload or []:
        annotation = ParagraphAnnotation.from_dict(item)
        if annotation:
            result.append(annotation)
    return result


def _text_response(output: Any = "", *, data: dict[str, Any] | None = None) -> TextResultResponse:
    if data is not None:
        return TextResultResponse(ok=True, data=data)
    return TextResultResponse(ok=True, output=str(output or ""))


def _run_polish(payload: dict[str, Any], progress: Callable[[int, str, str], None]) -> TextResultResponse:
    req = PolishRequest.model_validate(payload)
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="待润色文本不能为空")
    progress(28, "构建提示词", "正在整理润色要求")
    progress(48, "请求模型", "模型正在润色文稿")
    output = services.polisher.run_task(
        text=req.text,
        task_type=req.task_type,
        polish_type=req.polish_type,
        execution_mode=req.execution_mode,
        topic=req.topic,
        notes=req.notes,
    )
    progress(88, "整理结果", "正在整理润色结果")
    return _text_response(output)


def _run_write(endpoint: str, payload: dict[str, Any], progress: Callable[[int, str, str], None]) -> TextResultResponse:
    progress(24, "构建写作上下文", "正在整理论文参数")
    progress(46, "请求模型", "模型正在生成论文内容")
    if endpoint == "/api/write/outline":
        req = WriteOutlineRequest.model_validate(payload)
        if not req.topic.strip():
            raise HTTPException(status_code=400, detail="论文题目不能为空")
        output = services.paper_writer.generate_outline(req.topic, style=req.style, reference_style=req.reference_style, subject=req.subject, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/write/section":
        req = WriteSectionRequest.model_validate(payload)
        if not req.section_title.strip():
            raise HTTPException(status_code=400, detail="章节标题不能为空")
        output = services.paper_writer.write_section(req.outline, req.section_title, context=req.context, word_count=req.word_count, reference_style=req.reference_style, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/write/table":
        req = WriteTableRequest.model_validate(payload)
        output = services.paper_writer.generate_table(req.outline, req.section_title, context=req.context, word_count=req.word_count, reference_style=req.reference_style, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/write/abstract":
        req = WriteAbstractRequest.model_validate(payload)
        if not req.full_text.strip():
            raise HTTPException(status_code=400, detail="正文不能为空")
        output = services.paper_writer.write_abstract(req.full_text, language=req.language, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/write/references":
        req = WriteReferencesRequest.model_validate(payload)
        if not req.refs_text.strip():
            raise HTTPException(status_code=400, detail="参考文献不能为空")
        output = services.paper_writer.format_references(req.refs_text, style=req.style, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/write/improve":
        req = ImproveParagraphRequest.model_validate(payload)
        if not req.paragraph.strip():
            raise HTTPException(status_code=400, detail="段落不能为空")
        output = services.paper_writer.improve_paragraph(req.paragraph, direction=req.direction, knowledge_context=req.knowledge_context)
    else:
        raise ValueError("不支持的写作任务")
    progress(88, "整理结果", "正在整理写作结果")
    return _text_response(output)


def _run_transform(endpoint: str, payload: dict[str, Any], progress: Callable[[int, str, str], None]) -> TextResultResponse:
    req = TransformRequest.model_validate(payload)
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文不能为空")
    annotations = _annotations(req.annotations)
    progress(26, "分析文本", "正在整理改写依据")
    progress(48, "请求模型", "模型正在处理文本")
    if endpoint == "/api/transform/ai/rewrite":
        if annotations:
            output = services.ai_reducer.rewrite_with_annotations(text, annotations, req.mode, knowledge_context=req.knowledge_context)
        elif req.mode == "deep":
            output = services.ai_reducer.rewrite_deep(text, knowledge_context=req.knowledge_context)
        elif req.mode == "academic":
            output = services.ai_reducer.rewrite_academic(text, knowledge_context=req.knowledge_context)
        else:
            output = services.ai_reducer.rewrite_light(text, knowledge_context=req.knowledge_context)
    elif endpoint == "/api/transform/plagiarism/reduce":
        if annotations:
            output = services.plagiarism.reduce_with_annotations(text, annotations, req.mode, source_text=req.source_text, knowledge_context=req.knowledge_context)
        elif req.mode == "deep":
            output = services.plagiarism.reduce_deep(text, req.source_text, knowledge_context=req.knowledge_context)
        elif req.mode == "medium":
            output = services.plagiarism.reduce_medium(text, req.source_text, knowledge_context=req.knowledge_context)
        else:
            output = services.plagiarism.reduce_light(text, req.source_text, knowledge_context=req.knowledge_context)
    else:
        raise ValueError("不支持的文本转换任务")
    progress(88, "整理结果", "正在整理改写结果")
    return _text_response(output)


def _run_correction(endpoint: str, payload: dict[str, Any], progress: Callable[[int, str, str], None]) -> TextResultResponse:
    if endpoint != "/api/correction/analyze":
        raise ValueError("不支持的纠错任务")
    req = CorrectionAnalyzeRequest.model_validate(payload)
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="待纠错文本不能为空")
    progress(26, "扫描文稿", "正在识别格式和引用问题")
    progress(48, "请求模型", "模型正在辅助审查文稿")
    run = services.corrector.analyze_text(req.text, citation_style=req.citation_style, source_kind=req.source_kind, knowledge_context=req.knowledge_context)
    progress(88, "整理报告", "正在整理纠错结果")
    return _text_response(data={
        "input_text": run.input_text,
        "corrected_text": run.corrected_text,
        "issues": run.issues,
        "counts": run.counts,
        "source_kind": run.source_kind,
        "citation_style_detected": run.citation_style_detected,
        "citation_style_effective": run.citation_style_effective,
        "report_text": run.report_text,
    })


def _dispatch(endpoint: str, payload: dict[str, Any], progress: Callable[[int, str, str], None]) -> TextResultResponse:
    services.initialize()
    if endpoint == "/api/polish/run":
        return _run_polish(payload, progress)
    if endpoint.startswith("/api/write/"):
        return _run_write(endpoint, payload, progress)
    if endpoint in {"/api/transform/ai/rewrite", "/api/transform/plagiarism/reduce"}:
        return _run_transform(endpoint, payload, progress)
    if endpoint == "/api/correction/analyze":
        return _run_correction(endpoint, payload, progress)
    raise ValueError(f"该接口暂不支持 job 进度：{endpoint}")


def _run_job(job_id: str) -> None:
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            return
        endpoint = job["endpoint"]
        payload = dict(job.get("payload") or {})
        job["status"] = "running"
        job["progress"] = 8
        job["phase"] = "启动任务"
        job["message"] = "后端已接收任务"
        job["started_at"] = _now()
        job["updated_at"] = job["started_at"]

    def progress(value: int, phase: str, message: str) -> None:
        _update(job_id, progress=value, phase=phase, message=message)

    try:
        progress(16, "初始化", "正在加载本地配置和模型路由")
        result = _dispatch(endpoint, payload, progress)
        _finish(job_id, result)
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        _fail(job_id, ValueError(detail))
    except Exception as exc:
        traceback.print_exc()
        _fail(job_id, exc)


@router.post("/start")
async def start_job(req: dict[str, Any]):
    _cleanup_old_jobs()
    endpoint = str(req.get("endpoint") or "").strip()
    payload = req.get("payload") if isinstance(req.get("payload"), dict) else {}
    if not endpoint:
        raise HTTPException(status_code=400, detail="endpoint 不能为空")
    job_id = uuid.uuid4().hex
    now = _now()
    job = {
        "job_id": job_id,
        "endpoint": endpoint,
        "payload": payload,
        "status": "queued",
        "progress": 3,
        "phase": "排队中",
        "message": "任务已创建",
        "result": None,
        "error": "",
        "created_at": now,
        "updated_at": now,
        "started_at": 0,
        "finished_at": 0,
    }
    with _lock:
        _jobs[job_id] = job
    _executor.submit(_run_job, job_id)
    return _public(job)


@router.get("/{job_id}")
async def get_job(job_id: str):
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="任务不存在或已过期")
        return _public(job)
