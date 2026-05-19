# -*- coding: utf-8 -*-
"""本地授权代理：前端只连本地 sidecar，由 sidecar 访问远程授权服务。"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import platform
import socket
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.schemas import AuthLoginRequest, AuthRegisterRequest, AuthStatusResponse
from backend.services import services
from backend import api_sync


router = APIRouter(prefix="/api/auth")
_EPHEMERAL_SESSION: dict[str, Any] = {}

DEFAULT_AUTH_SERVER_URL = "https://cuiwen.siphot.com:18443/paperlab-auth"
FALLBACK_AUTH_SERVER_URLS: tuple[str, ...] = ()
AUTH_SERVER_ENV = "PAPERLAB_AUTH_SERVER_URL"
OFFLINE_SECONDS = 3 * 24 * 60 * 60
REQUEST_TIMEOUT = 8
LOCAL_AUTH_SERVER_PREFIXES = (
    "http://127.0.0.1:",
    "http://localhost:",
    "http://[::1]:",
    "https://127.0.0.1:",
    "https://localhost:",
    "https://[::1]:",
)
LEGACY_AUTH_SERVER_PREFIXES = (
    "http://103.236.92.3",
    "https://103.236.92.3",
)


def _now() -> int:
    return int(time.time())


def _cfg():
    services.initialize()
    if not services.config_mgr:
        raise HTTPException(status_code=500, detail="配置服务未初始化")
    return services.config_mgr


def _auth_config() -> dict[str, Any]:
    cfg = _cfg()
    auth = cfg.get("auth", default={})
    if not isinstance(auth, dict):
        auth = {}
    env_server_url = str(os.getenv(AUTH_SERVER_ENV) or "").strip()
    saved_server_url = str(auth.get("server_url") or "").strip()
    if env_server_url:
        server_url = env_server_url
    elif (
        saved_server_url
        and not saved_server_url.lower().startswith(LOCAL_AUTH_SERVER_PREFIXES)
        and not saved_server_url.lower().startswith(LEGACY_AUTH_SERVER_PREFIXES)
    ):
        server_url = saved_server_url
    else:
        server_url = DEFAULT_AUTH_SERVER_URL
    return {
        "server_url": server_url.strip() or DEFAULT_AUTH_SERVER_URL,
        "device_id": str(auth.get("device_id") or "").strip(),
        "device_name": str(auth.get("device_name") or "").strip(),
        "session": auth.get("session") if isinstance(auth.get("session"), dict) else {},
    }


def _save_auth_config(auth: dict[str, Any]) -> None:
    cfg = _cfg()
    cfg.set("auth", value=auth)
    if not cfg.save():
        raise HTTPException(status_code=500, detail="授权信息保存失败")


def _device_name() -> str:
    name = socket.gethostname() or platform.node() or "Windows PC"
    system = platform.system() or "Unknown"
    release = platform.release() or ""
    return f"{name} · {system} {release}".strip()


def _ensure_device() -> tuple[str, str]:
    auth = _auth_config()
    device_id = auth["device_id"]
    if not device_id:
        raw = f"{uuid.getnode()}|{socket.gethostname()}|{platform.platform()}|{os.getenv('USERNAME') or os.getenv('USER') or ''}"
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        device_id = f"paperlab-{digest[:32]}"
        auth["device_id"] = device_id
    if not auth["device_name"]:
        auth["device_name"] = _device_name()
    _save_auth_config(auth)
    return auth["device_id"], auth["device_name"]


def _remote_json(method: str, path: str, payload: dict[str, Any] | None = None, token: str = "") -> dict[str, Any]:
    auth = _auth_config()
    bases = []
    for item in (auth["server_url"], DEFAULT_AUTH_SERVER_URL, *FALLBACK_AUTH_SERVER_URLS):
        normalized = str(item or "").strip().rstrip("/")
        if normalized and normalized not in bases:
            bases.append(normalized)

    last_error = ""
    for base in bases:
        data = None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                body = resp.read().decode("utf-8")
                if base != auth["server_url"]:
                    auth["server_url"] = base
                    _save_auth_config(auth)
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as err:
            try:
                detail = json.loads(err.read().decode("utf-8")).get("detail")
            except Exception:
                detail = err.reason
            if err.code < 500 or base == bases[-1]:
                raise HTTPException(status_code=err.code, detail=detail or "授权服务请求失败")
            last_error = str(detail or err.reason)
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as err:
            last_error = str(err)
            continue
    raise ConnectionError(last_error or "授权服务器连接失败")


def _persistent_session() -> dict[str, Any]:
    return _auth_config().get("session") or {}


def _session() -> dict[str, Any]:
    if _EPHEMERAL_SESSION.get("token"):
        return _EPHEMERAL_SESSION
    return _persistent_session()


def _session_source() -> str:
    return "ephemeral" if _EPHEMERAL_SESSION.get("token") else "persistent"


def _is_offline_allowed(session: dict[str, Any]) -> tuple[bool, int]:
    last_verified_at = int(session.get("last_verified_at") or 0)
    if not last_verified_at:
        return False, 0
    remaining = max(0, OFFLINE_SECONDS - (_now() - last_verified_at))
    return remaining > 0, remaining


def _status_from_session(
    *,
    authorized: bool,
    online: bool,
    message: str = "",
    session: dict[str, Any] | None = None,
    offline_remaining_seconds: int = 0,
) -> AuthStatusResponse:
    sess = session if session is not None else _session()
    user = sess.get("user") if isinstance(sess.get("user"), dict) else {}
    device = sess.get("device") if isinstance(sess.get("device"), dict) else {}
    return AuthStatusResponse(
        ok=True,
        authorized=authorized,
        online=online,
        offline=authorized and not online,
        username=str(user.get("username") or sess.get("username") or ""),
        user=user,
        device=device,
        device_id=str(device.get("device_id") or _auth_config().get("device_id") or ""),
        server_url=_auth_config()["server_url"],
        last_verified_at=int(sess.get("last_verified_at") or 0),
        expires_at=int(sess.get("expires_at") or 0),
        offline_remaining_seconds=offline_remaining_seconds,
        message=message,
    )


def _save_session(remote: dict[str, Any], token: str = "", *, persistent: bool = True) -> dict[str, Any]:
    auth = _auth_config()
    session = {
        "token": token or _session().get("token", ""),
        "user": remote.get("user") or {},
        "device": remote.get("device") or {},
        "expires_at": int(remote.get("expires_at") or 0),
        "last_verified_at": _now(),
        "persistent": bool(persistent),
    }
    if persistent:
        _EPHEMERAL_SESSION.clear()
        auth["session"] = session
        _save_auth_config(auth)
    else:
        _EPHEMERAL_SESSION.clear()
        _EPHEMERAL_SESSION.update(session)
        auth["session"] = {}
        _save_auth_config(auth)
    return session


@router.get("/status", response_model=AuthStatusResponse)
def status() -> AuthStatusResponse:
    _ensure_device()
    sess = _session()
    token = str(sess.get("token") or "")
    if not token:
        return _status_from_session(authorized=False, online=True, message="未登录", session={})
    try:
        remote = _remote_json("POST", "/api/v1/verify", {"token": token, "device_id": _auth_config()["device_id"]})
        updated = _save_session(remote, persistent=_session_source() == "persistent")
        if api_sync.status().get("pending_push"):
            api_sync.schedule_push()
        return _status_from_session(authorized=True, online=True, message="授权有效", session=updated)
    except ConnectionError:
        allowed, remaining = _is_offline_allowed(sess)
        return _status_from_session(
            authorized=allowed,
            online=False,
            message="离线授权有效" if allowed else "离线授权已过期，请联网登录",
            session=sess,
            offline_remaining_seconds=remaining,
        )
    except HTTPException:
        _EPHEMERAL_SESSION.clear()
        auth = _auth_config()
        auth["session"] = {}
        _save_auth_config(auth)
        raise


@router.post("/register", response_model=AuthStatusResponse)
def register(payload: AuthRegisterRequest) -> AuthStatusResponse:
    _ensure_device()
    try:
        _remote_json("POST", "/api/v1/register", {"username": payload.username, "password": payload.password})
    except ConnectionError:
        raise HTTPException(status_code=503, detail="授权服务器连接失败，请检查网络")
    return login(AuthLoginRequest(username=payload.username, password=payload.password, remember=True))


@router.post("/login", response_model=AuthStatusResponse)
def login(payload: AuthLoginRequest) -> AuthStatusResponse:
    device_id, device_name = _ensure_device()
    try:
        remote = _remote_json(
            "POST",
            "/api/v1/login",
            {
                "username": payload.username,
                "password": payload.password,
                "device_id": device_id,
                "device_name": device_name,
            },
        )
    except ConnectionError:
        raise HTTPException(status_code=503, detail="授权服务器连接失败，请检查网络")
    token = str(remote.get("token") or "")
    session = _save_session(remote, token=token, persistent=payload.remember)
    api_sync.sync_after_login(payload.password)
    return _status_from_session(authorized=True, online=True, message="登录成功", session=session)


@router.post("/logout", response_model=AuthStatusResponse)
def logout() -> AuthStatusResponse:
    auth = _auth_config()
    token = str((_session() or {}).get("token") or "")
    if token:
        try:
            _remote_json("POST", "/api/v1/logout", {"token": token})
        except Exception:
            pass
    _EPHEMERAL_SESSION.clear()
    auth["session"] = {}
    _save_auth_config(auth)
    return _status_from_session(authorized=False, online=True, message="已退出登录", session={})


@router.post("/verify", response_model=AuthStatusResponse)
def verify() -> AuthStatusResponse:
    return status()
