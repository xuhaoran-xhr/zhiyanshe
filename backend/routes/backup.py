# -*- coding: utf-8 -*-
"""本地备份导入导出路由。"""

import base64
import io
import json
import os
import time
import zipfile
from datetime import datetime

from fastapi import APIRouter, HTTPException

from modules.app_metadata import APP_NAME, APP_VERSION
from modules.usage_stats import safe_datetime_fromtimestamp

from backend.services import services
from backend.schemas import FilePathRequest, OkResponse

router = APIRouter(prefix="/api/backup")


def _collect_zip_bytes(app_dir: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for root, _dirs, files in os.walk(app_dir):
            for file_name in files:
                abs_path = os.path.join(root, file_name)
                rel_path = os.path.relpath(abs_path, app_dir).replace("\\", "/")
                archive.write(abs_path, rel_path)
    return buffer.getvalue()


def _data_timestamp(app_dir: str) -> int:
    latest = 0
    for root, _dirs, files in os.walk(app_dir):
        for file_name in files:
            try:
                latest = max(latest, int(os.path.getmtime(os.path.join(root, file_name))))
            except Exception:
                pass
    return latest or int(time.time())


def _build_payload(app_dir: str) -> dict:
    data_ts = _data_timestamp(app_dir)
    return {
        "format": "paperlab-backup-v1",
        "app_name": APP_NAME,
        "app_version": APP_VERSION,
        "exported_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_timestamp": data_ts,
        "data_datetime": safe_datetime_fromtimestamp(data_ts).strftime("%Y-%m-%d %H:%M:%S"),
        "data_dir": os.path.abspath(app_dir),
        "payload_base64": base64.b64encode(_collect_zip_bytes(app_dir)).decode("ascii"),
    }


@router.post("/export", response_model=OkResponse)
def export_backup(req: FilePathRequest):
    services.initialize()
    path = os.path.abspath(os.path.expanduser(req.path))
    if not path:
        raise HTTPException(status_code=400, detail="导出路径不能为空")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(_build_payload(services.config_mgr.app_dir), handle, ensure_ascii=False, indent=2)
    return OkResponse(ok=True, message=f"备份已导出：{path}")


@router.post("/import", response_model=OkResponse)
def import_backup(req: FilePathRequest):
    services.initialize()
    path = os.path.abspath(os.path.expanduser(req.path))
    if not os.path.isfile(path):
        raise HTTPException(status_code=400, detail="备份文件不存在")
    with open(path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict) or payload.get("format") != "paperlab-backup-v1":
        raise HTTPException(status_code=400, detail="备份文件格式无效")
    encoded = str(payload.get("payload_base64") or "").strip()
    if not encoded:
        raise HTTPException(status_code=400, detail="备份文件缺少数据内容")
    try:
        zip_bytes = base64.b64decode(encoded)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"备份数据损坏：{exc}")

    app_dir = os.path.abspath(services.config_mgr.app_dir)
    os.makedirs(app_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r") as archive:
        for member in archive.namelist():
            normalized = os.path.normpath(member).replace("\\", "/")
            if normalized.startswith("../") or normalized.startswith("/"):
                raise HTTPException(status_code=400, detail=f"备份包含非法路径：{member}")
        archive.extractall(app_dir)
    services.history_mgr.reload_data_directory()
    return OkResponse(ok=True, message="备份已导入，请重启应用以完全生效")
