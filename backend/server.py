# -*- coding: utf-8 -*-
"""
纸研社后端服务入口。

启动方式:
  python -m backend.server                          # 默认 127.0.0.1:7621
  python -m backend.server --port 0                 # 让 OS 分配端口,便于 Electron 自动握手
  python -m backend.server --host 127.0.0.1 --port 8000

会在 stdout 输出一行 JSON, 形如:
  {"event":"backend_ready","host":"127.0.0.1","port":7621}
Electron 主进程通过解析这一行来知道后端到底监听在哪。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import sys
import threading

# 让脚本可以在项目根直接 `python backend/server.py` 运行
_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from backend.services import services
from backend.routes import health as health_routes
from backend.routes import config as config_routes
from backend.routes import polish as polish_routes
from backend.routes import write as write_routes
from backend.routes import transform as transform_routes
from backend.routes import correction as correction_routes
from backend.routes import history as history_routes
from backend.routes import prompts as prompts_routes
from backend.routes import knowledge as knowledge_routes
from backend.routes import skills as skills_routes
from backend.routes import backup as backup_routes
from backend.routes import auth as auth_routes
from backend.routes import jobs as jobs_routes


def create_app() -> FastAPI:
    app = FastAPI(
        title="纸研社 Backend",
        description="纸研社桌面端 (Electron + Python sidecar) 的后端 API",
        version="0.1.0",
    )

    # 开发期允许 Vite dev server 跨域;生产里 Electron 加载本地 dist 与后端同源,无影响
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册路由
    app.include_router(health_routes.router, tags=["health"])
    app.include_router(config_routes.router, tags=["config"])
    app.include_router(polish_routes.router, tags=["polish"])
    app.include_router(write_routes.router, tags=["write"])
    app.include_router(transform_routes.router, tags=["transform"])
    app.include_router(correction_routes.router, tags=["correction"])
    app.include_router(history_routes.router, tags=["history"])
    app.include_router(prompts_routes.router, tags=["prompts"])
    app.include_router(knowledge_routes.router, tags=["knowledge"])
    app.include_router(skills_routes.router, tags=["skills"])
    app.include_router(backup_routes.router, tags=["backup"])
    app.include_router(auth_routes.router, tags=["auth"])
    app.include_router(jobs_routes.router, tags=["jobs"])

    @app.on_event("startup")
    async def _on_startup() -> None:
        services.initialize()

    return app


def _pick_port(host: str, requested: int) -> int:
    """让 OS 分配端口,返回真实端口号。"""
    if requested != 0:
        return requested
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((host, 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main() -> None:
    parser = argparse.ArgumentParser(description="纸研社后端 (FastAPI sidecar)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7621)
    parser.add_argument("--log-level", default="info")
    args = parser.parse_args()

    host = args.host
    port = _pick_port(host, args.port)

    # 在 server 真正启动前,把 ready 信号写到 stdout,Electron 可以提前 parse
    # 注意: uvicorn 启动是阻塞的,但端口已经选好,下一步 listen 就是它
    ready_payload = {
        "event": "backend_ready",
        "host": host,
        "port": port,
        "pid": os.getpid(),
    }

    def _emit_ready_after_start() -> None:
        # 等监听端口真的开了再打印,避免前端先连失败
        deadline = 10.0
        step = 0.05
        elapsed = 0.0
        while elapsed < deadline:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(0.2)
                try:
                    probe.connect((host, port))
                except OSError:
                    elapsed += step
                    import time
                    time.sleep(step)
                    continue
                else:
                    break
        sys.stdout.write(json.dumps(ready_payload, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    threading.Thread(target=_emit_ready_after_start, daemon=True).start()

    uvicorn.run(
        create_app(),
        host=host,
        port=port,
        log_level=args.log_level,
        access_log=False,
    )


if __name__ == "__main__":
    main()
