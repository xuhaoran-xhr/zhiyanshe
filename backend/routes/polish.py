# -*- coding: utf-8 -*-
"""学术润色路由。"""

import asyncio
import traceback

from fastapi import APIRouter, HTTPException

from backend.services import services
from backend.schemas import PolishRequest, PolishResponse

router = APIRouter()


@router.post("/api/polish/run", response_model=PolishResponse)
async def run_polish(req: PolishRequest) -> PolishResponse:
    services.initialize()
    polisher = services.polisher

    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="待润色文本不能为空")

    def _do_call() -> str:
        return polisher.run_task(
            text=req.text,
            task_type=req.task_type,
            polish_type=req.polish_type,
            execution_mode=req.execution_mode,
            topic=req.topic,
            notes=req.notes,
        )

    loop = asyncio.get_event_loop()
    try:
        # AcademicPolisher 是同步阻塞的 (内部走 requests),丢到线程池里跑
        output = await loop.run_in_executor(None, _do_call)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        traceback.print_exc()
        return PolishResponse(ok=False, error=f"{type(exc).__name__}: {exc}")

    return PolishResponse(ok=True, output=output or "")
