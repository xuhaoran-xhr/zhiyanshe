# -*- coding: utf-8 -*-
"""论文写作路由。"""

import asyncio
import traceback

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import (
    TextResultResponse,
    WriteAbstractRequest,
    WriteOutlineRequest,
    WriteReferencesRequest,
    WriteSectionRequest,
    WriteTableRequest,
    ImproveParagraphRequest,
)

router = APIRouter(prefix="/api/write")


async def _run_blocking(func):
    loop = asyncio.get_event_loop()
    try:
        output = await loop.run_in_executor(None, func)
        return TextResultResponse(ok=True, output=output or "")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        traceback.print_exc()
        return TextResultResponse(ok=False, error=f"{type(exc).__name__}: {exc}")


@router.post("/outline", response_model=TextResultResponse)
async def generate_outline(req: WriteOutlineRequest):
    services.initialize()
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="论文题目不能为空")
    return await _run_blocking(lambda: services.paper_writer.generate_outline(
        req.topic,
        style=req.style,
        reference_style=req.reference_style,
        subject=req.subject,
        knowledge_context=req.knowledge_context,
    ))


@router.post("/section", response_model=TextResultResponse)
async def write_section(req: WriteSectionRequest):
    services.initialize()
    if not req.section_title.strip():
        raise HTTPException(status_code=400, detail="章节标题不能为空")
    return await _run_blocking(lambda: services.paper_writer.write_section(
        req.outline,
        req.section_title,
        context=req.context,
        word_count=req.word_count,
        reference_style=req.reference_style,
        knowledge_context=req.knowledge_context,
    ))


@router.post("/table", response_model=TextResultResponse)
async def generate_table(req: WriteTableRequest):
    services.initialize()
    return await _run_blocking(lambda: services.paper_writer.generate_table(
        req.outline,
        req.section_title,
        context=req.context,
        word_count=req.word_count,
        reference_style=req.reference_style,
        knowledge_context=req.knowledge_context,
    ))


@router.post("/abstract", response_model=TextResultResponse)
async def write_abstract(req: WriteAbstractRequest):
    services.initialize()
    if not req.full_text.strip():
        raise HTTPException(status_code=400, detail="正文不能为空")
    return await _run_blocking(lambda: services.paper_writer.write_abstract(
        req.full_text,
        language=req.language,
        knowledge_context=req.knowledge_context,
    ))


@router.post("/references", response_model=TextResultResponse)
async def format_references(req: WriteReferencesRequest):
    services.initialize()
    if not req.refs_text.strip():
        raise HTTPException(status_code=400, detail="参考文献不能为空")
    return await _run_blocking(lambda: services.paper_writer.format_references(
        req.refs_text,
        style=req.style,
        knowledge_context=req.knowledge_context,
    ))


@router.post("/improve", response_model=TextResultResponse)
async def improve_paragraph(req: ImproveParagraphRequest):
    services.initialize()
    if not req.paragraph.strip():
        raise HTTPException(status_code=400, detail="段落不能为空")
    return await _run_blocking(lambda: services.paper_writer.improve_paragraph(
        req.paragraph,
        direction=req.direction,
        knowledge_context=req.knowledge_context,
    ))
