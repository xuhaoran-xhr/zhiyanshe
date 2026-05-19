# -*- coding: utf-8 -*-
"""降 AI / 降查重 / 文档导入导出等文本工作台路由。"""

import asyncio
import os
import traceback

from fastapi import APIRouter, HTTPException

from modules.report_importer import ParagraphAnnotation

from backend.services import services
from backend.schemas import (
    DiffRequest,
    ExportTextRequest,
    FilePathRequest,
    ReportImportRequest,
    TextResultResponse,
    TransformRequest,
)

router = APIRouter(prefix="/api")


async def _run_blocking(func):
    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(None, func)
        if isinstance(result, dict):
            return TextResultResponse(ok=True, data=result)
        return TextResultResponse(ok=True, output=result or "")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        traceback.print_exc()
        return TextResultResponse(ok=False, error=f"{type(exc).__name__}: {exc}")


def _annotations(payload: list[dict]) -> list[ParagraphAnnotation]:
    result = []
    for item in payload or []:
        annotation = ParagraphAnnotation.from_dict(item)
        if annotation:
            result.append(annotation)
    return result


@router.post("/transform/ai/analyze", response_model=TextResultResponse)
async def analyze_ai(req: TransformRequest):
    services.initialize()
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文不能为空")

    def _call():
        return {
            "ai_features": services.ai_reducer.scan_ai_features(text),
            "logic_flow": services.ai_reducer.check_logic_flow(text),
        }
    return await _run_blocking(_call)


@router.post("/transform/ai/rewrite", response_model=TextResultResponse)
async def rewrite_ai(req: TransformRequest):
    services.initialize()
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文不能为空")

    def _call():
        annotations = _annotations(req.annotations)
        if annotations:
            return services.ai_reducer.rewrite_with_annotations(
                text,
                annotations,
                req.mode,
                knowledge_context=req.knowledge_context,
            )
        if req.mode == "deep":
            return services.ai_reducer.rewrite_deep(text, knowledge_context=req.knowledge_context)
        if req.mode == "academic":
            return services.ai_reducer.rewrite_academic(text, knowledge_context=req.knowledge_context)
        return services.ai_reducer.rewrite_light(text, knowledge_context=req.knowledge_context)

    return await _run_blocking(_call)


@router.post("/transform/plagiarism/analyze", response_model=TextResultResponse)
async def analyze_plagiarism(req: TransformRequest):
    services.initialize()
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文不能为空")

    def _call():
        return {
            "repeat_risk": services.plagiarism.simulate_repeat_risk(text, req.source_text),
            "citation": services.plagiarism.check_citation_format(text),
        }
    return await _run_blocking(_call)


@router.post("/transform/plagiarism/reduce", response_model=TextResultResponse)
async def reduce_plagiarism(req: TransformRequest):
    services.initialize()
    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文不能为空")

    def _call():
        annotations = _annotations(req.annotations)
        if annotations:
            return services.plagiarism.reduce_with_annotations(
                text,
                annotations,
                req.mode,
                source_text=req.source_text,
                knowledge_context=req.knowledge_context,
            )
        if req.mode == "deep":
            return services.plagiarism.reduce_deep(text, req.source_text, knowledge_context=req.knowledge_context)
        if req.mode == "medium":
            return services.plagiarism.reduce_medium(text, req.source_text, knowledge_context=req.knowledge_context)
        return services.plagiarism.reduce_light(text, req.source_text, knowledge_context=req.knowledge_context)

    return await _run_blocking(_call)


@router.post("/report/import", response_model=TextResultResponse)
async def import_report(req: ReportImportRequest):
    services.initialize()
    if not req.path.strip():
        raise HTTPException(status_code=400, detail="报告路径不能为空")
    return await _run_blocking(lambda: services.report_importer.parse_in_subprocess(
        req.path,
        req.page_kind,
        req.original_text,
    ).to_dict())


@router.post("/documents/import", response_model=TextResultResponse)
async def import_document(req: FilePathRequest):
    services.initialize()

    def _call():
        path = os.path.abspath(os.path.expanduser(req.path))
        if not os.path.isfile(path):
            raise ValueError("文件不存在")
        ext = os.path.splitext(path)[1].lower()
        if ext == ".docx":
            payload = services.aux_tools.import_docx_blocks(path)
            text = str(payload.get("text") or "")
            return {
                **payload,
                "text": text,
                "file_name": os.path.basename(path),
                "source_path": path,
                "source_type": "docx",
            }
        if ext in {".txt", ".md", ".markdown", ".tex"}:
            with open(path, "r", encoding="utf-8-sig") as handle:
                text = handle.read()
            return {
                "text": text,
                "blocks": [],
                "file_name": os.path.basename(path),
                "source_path": path,
                "source_type": ext.lstrip("."),
            }
        if ext == ".pdf":
            try:
                import fitz
            except Exception as exc:
                raise ValueError(f"PDF 解析依赖不可用：{exc}") from exc
            parts = []
            with fitz.open(path) as document:
                for page in document:
                    parts.append(page.get_text("text"))
            return {
                "text": "\n".join(parts).strip(),
                "blocks": [],
                "file_name": os.path.basename(path),
                "source_path": path,
                "source_type": "pdf",
            }
        raise ValueError("暂不支持该文件格式，请选择 docx、txt、md、tex 或 pdf")

    return await _run_blocking(_call)


@router.post("/documents/export", response_model=TextResultResponse)
async def export_document(req: ExportTextRequest):
    services.initialize()
    fmt = req.format.lower().strip()

    def _call():
        if fmt == "txt":
            ok = services.aux_tools.export_txt(req.text, req.path)
        elif fmt == "latex":
            ok = services.aux_tools.export_latex(req.text, req.path, req.title)
        elif fmt == "pdf":
            ok = services.aux_tools.export_pdf(req.text, req.path, req.title)
        elif fmt == "doc":
            ok = services.aux_tools.export_doc(req.text, req.path, req.title)
        else:
            ok = services.aux_tools.export_docx(req.text, req.path, req.title)
        return {"path": req.path, "format": fmt, "saved": bool(ok)}

    return await _run_blocking(_call)


@router.post("/documents/diff", response_model=TextResultResponse)
async def diff_document(req: DiffRequest):
    services.initialize()
    return await _run_blocking(lambda: {"diff": services.aux_tools.diff_text(req.before, req.after)})
