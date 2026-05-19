# -*- coding: utf-8 -*-
"""智能纠错路由。"""

import asyncio
import traceback

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import CorrectionAnalyzeRequest, CorrectionApplyRequest, TextResultResponse

router = APIRouter(prefix="/api/correction")


async def _run_blocking(func):
    loop = asyncio.get_event_loop()
    try:
        data = await loop.run_in_executor(None, func)
        return TextResultResponse(ok=True, data=data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        traceback.print_exc()
        return TextResultResponse(ok=False, error=f"{type(exc).__name__}: {exc}")


@router.post("/analyze", response_model=TextResultResponse)
async def analyze(req: CorrectionAnalyzeRequest):
    services.initialize()
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="待纠错文本不能为空")

    def _call():
        run = services.corrector.analyze_text(
            req.text,
            citation_style=req.citation_style,
            source_kind=req.source_kind,
            knowledge_context=req.knowledge_context,
        )
        return {
            "input_text": run.input_text,
            "corrected_text": run.corrected_text,
            "issues": run.issues,
            "counts": run.counts,
            "source_kind": run.source_kind,
            "citation_style_detected": run.citation_style_detected,
            "citation_style_effective": run.citation_style_effective,
            "report_text": run.report_text,
        }

    return await _run_blocking(_call)


@router.post("/apply", response_model=TextResultResponse)
async def apply_fixes(req: CorrectionApplyRequest):
    services.initialize()
    return await _run_blocking(lambda: {
        "corrected_text": services.corrector.apply_fixes(req.text, req.issues, req.ids),
    })
