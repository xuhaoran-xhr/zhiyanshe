"""账号级 API 配置同步。

远程服务只保存密文；本地 sidecar 负责加密、解密和同步状态管理。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

from fastapi import HTTPException

from backend.services import services

SYNC_SCOPE = "api_config"
DEFAULT_AUTH_SERVER_URL = "https://cuiwen.siphot.com:18443/paperlab-auth"
PBKDF2_ITERATIONS = 220_000
OFFLINE_ERROR = "授权服务器连接失败"


def _now() -> int:
    return int(time.time())


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(str(text or "").encode("ascii"))


def _json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks = []
    counter = 0
    while sum(len(item) for item in blocks) < length:
        blocks.append(hmac.new(key, nonce + counter.to_bytes(8, "big"), hashlib.sha256).digest())
        counter += 1
    return b"".join(blocks)[:length]


def _xor_stream(key: bytes, nonce: bytes, data: bytes) -> bytes:
    stream = _keystream(key, nonce, len(data))
    return bytes(a ^ b for a, b in zip(data, stream))


def _encrypt_bytes(key: bytes, plain: bytes, nonce: bytes | None = None) -> tuple[str, str]:
    nonce = nonce or os.urandom(16)
    cipher = _xor_stream(key, nonce, plain)
    tag = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    return _b64(nonce), _b64(cipher + tag)


def _decrypt_bytes(key: bytes, nonce_text: str, cipher_text: str) -> bytes:
    nonce = _unb64(nonce_text)
    blob = _unb64(cipher_text)
    if len(blob) < 32:
        raise ValueError("同步密文格式无效")
    cipher, tag = blob[:-32], blob[-32:]
    expected = hmac.new(key, nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("同步密钥不匹配，无法解密云端配置")
    return _xor_stream(key, nonce, cipher)


def _derive_password_key(password: str, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS, dklen=32)


def _wrap_secret(password: str, secret: bytes, salt_text: str = "") -> tuple[str, str]:
    salt = _unb64(salt_text) if salt_text else os.urandom(16)
    key = _derive_password_key(password, salt)
    nonce, wrapped = _encrypt_bytes(key, secret)
    return f"v1:{nonce}:{wrapped}", _b64(salt)


def _unwrap_secret(password: str, wrapped: str, salt_text: str) -> bytes:
    parts = str(wrapped or "").split(":", 2)
    if len(parts) != 3 or parts[0] != "v1":
        raise ValueError("同步密钥包装格式无效")
    key = _derive_password_key(password, _unb64(salt_text))
    return _decrypt_bytes(key, parts[1], parts[2])


def _cfg():
    services.initialize()
    if not services.config_mgr:
        raise RuntimeError("配置服务未初始化")
    return services.config_mgr


def _auth() -> dict[str, Any]:
    auth = _cfg().get("auth", default={})
    return auth if isinstance(auth, dict) else {}


def _sync_state() -> dict[str, Any]:
    sync = _auth().get("sync", {})
    return sync if isinstance(sync, dict) else {}


def _save_sync(updates: dict[str, Any]) -> None:
    cfg = _cfg()
    auth = _auth()
    sync = dict(auth.get("sync") if isinstance(auth.get("sync"), dict) else {})
    sync.update(updates)
    auth["sync"] = sync
    cfg.set("auth", value=auth)
    cfg.save()


def _server_url() -> str:
    value = str(_auth().get("server_url") or "").strip()
    if not value or value.lower().startswith(("http://103.236.92.3", "https://103.236.92.3")):
        value = DEFAULT_AUTH_SERVER_URL
    return value.rstrip("/")


def _token() -> str:
    session = _auth().get("session", {})
    if not isinstance(session, dict):
        return ""
    return str(session.get("token") or "").strip()


def _remote_json(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    token = _token()
    if not token:
        raise HTTPException(status_code=401, detail="未登录，无法同步 API 配置")
    data = None
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(f"{_server_url()}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as err:
        try:
            detail = json.loads(err.read().decode("utf-8")).get("detail")
        except Exception:
            detail = err.reason
        raise HTTPException(status_code=err.code, detail=detail or "账号同步请求失败")
    except Exception as exc:
        raise ConnectionError(str(exc) or OFFLINE_ERROR)


def status() -> dict[str, Any]:
    sync = _sync_state()
    needs_password = bool(sync.get("sync_secret")) and (
        not str(sync.get("wrapped_sync_key") or "").strip()
        or not str(sync.get("sync_salt") or "").strip()
    )
    return {
        "enabled": bool(sync.get("enabled", True)),
        "last_synced_at": int(sync.get("last_synced_at") or 0),
        "pending_push": bool(sync.get("pending_push", False)),
        "remote_version": int(sync.get("remote_version") or 0),
        "last_error": str(sync.get("last_error") or ""),
        "has_sync_secret": bool(sync.get("sync_secret")),
        "needs_password": needs_password,
        "logged_in": bool(_token()),
    }


def _ensure_secret(password: str = "", remote_blob: dict[str, Any] | None = None) -> bytes:
    sync = _sync_state()
    local_secret = str(sync.get("sync_secret") or "").strip()
    if local_secret:
        secret = _unb64(local_secret)
        if password and (not sync.get("wrapped_sync_key") or not sync.get("sync_salt")):
            wrapped, salt = _wrap_secret(password, secret)
            _save_sync({"wrapped_sync_key": wrapped, "sync_salt": salt, "last_error": ""})
        return secret
    if password and remote_blob and remote_blob.get("wrapped_sync_key") and remote_blob.get("salt"):
        secret = _unwrap_secret(password, str(remote_blob["wrapped_sync_key"]), str(remote_blob["salt"]))
        _save_sync(
            {
                "sync_secret": _b64(secret),
                "wrapped_sync_key": str(remote_blob["wrapped_sync_key"]),
                "sync_salt": str(remote_blob["salt"]),
                "enabled": True,
                "last_error": "",
            }
        )
        return secret
    secret = os.urandom(32)
    updates = {"sync_secret": _b64(secret), "enabled": True, "last_error": ""}
    if password:
        wrapped, salt = _wrap_secret(password, secret)
        updates.update({"wrapped_sync_key": wrapped, "sync_salt": salt})
    _save_sync(updates)
    return secret


def _encrypted_current_payload(password: str = "") -> dict[str, Any]:
    sync = _sync_state()
    secret = _ensure_secret(password)
    plain = _json_bytes(_cfg().get_api_sync_payload())
    nonce, cipher = _encrypt_bytes(secret, plain)
    wrapped = str(sync.get("wrapped_sync_key") or "")
    salt = str(sync.get("sync_salt") or "")
    if password and (not wrapped or not salt):
        wrapped, salt = _wrap_secret(password, secret)
        _save_sync({"wrapped_sync_key": wrapped, "sync_salt": salt})
    return {
        "scope": SYNC_SCOPE,
        "ciphertext": cipher,
        "nonce": nonce,
        "salt": salt,
        "wrapped_sync_key": wrapped,
    }


def push(password: str = "", *, background: bool = False) -> dict[str, Any]:
    if not status()["enabled"]:
        return status()
    try:
        resp = _remote_json("PUT", "/api/v1/config/api", _encrypted_current_payload(password))
        has_wrapped_key = bool(_sync_state().get("wrapped_sync_key") and _sync_state().get("sync_salt"))
        _save_sync(
            {
                "last_synced_at": _now(),
                "pending_push": False,
                "remote_version": int(resp.get("version") or 0),
                "last_error": ""
                if has_wrapped_key
                else "当前设备已同步；重新登录一次可补齐跨设备恢复密钥",
                "enabled": True,
            }
        )
    except (ConnectionError, HTTPException) as exc:
        detail = getattr(exc, "detail", None) or str(exc) or OFFLINE_ERROR
        _save_sync({"pending_push": True, "last_error": str(detail) or OFFLINE_ERROR})
        if not background:
            raise HTTPException(status_code=getattr(exc, "status_code", 503), detail=detail)
    return status()


def pull(password: str = "", *, initialize_if_empty: bool = True) -> dict[str, Any]:
    if not status()["enabled"]:
        return status()
    try:
        remote = _remote_json("GET", "/api/v1/config/api")
    except ConnectionError as exc:
        _save_sync({"last_error": str(exc) or OFFLINE_ERROR})
        raise HTTPException(status_code=503, detail=str(exc) or OFFLINE_ERROR)

    if not remote.get("exists"):
        if initialize_if_empty:
            return push(password)
        return status()

    secret = _ensure_secret(password, remote_blob=remote)
    plain = _decrypt_bytes(secret, str(remote.get("nonce") or ""), str(remote.get("ciphertext") or ""))
    payload = json.loads(plain.decode("utf-8"))
    cfg = _cfg()
    cfg.apply_api_sync_payload(payload)
    _save_sync(
        {
            "last_synced_at": _now(),
            "pending_push": False,
            "remote_version": int(remote.get("version") or 0),
            "wrapped_sync_key": str(remote.get("wrapped_sync_key") or _sync_state().get("wrapped_sync_key") or ""),
            "sync_salt": str(remote.get("salt") or _sync_state().get("sync_salt") or ""),
            "last_error": "",
            "enabled": True,
        }
    )
    cfg.save()
    if password and (not remote.get("wrapped_sync_key") or not remote.get("salt")):
        push(password, background=True)
    return status()


def sync_after_login(password: str = "") -> dict[str, Any]:
    if not status()["enabled"]:
        return status()
    try:
        if status().get("pending_push"):
            return push(password, background=True)
        return pull(password, initialize_if_empty=True)
    except Exception as exc:
        _save_sync({"pending_push": True, "last_error": str(exc)})
        return status()


def schedule_push() -> None:
    if not status()["enabled"] or not _token():
        return
    try:
        push(background=True)
    except Exception:
        pass


def enable(password: str = "") -> dict[str, Any]:
    _save_sync({"enabled": True, "last_error": ""})
    return sync_after_login(password)


def disable() -> dict[str, Any]:
    _save_sync({"enabled": False, "pending_push": False, "last_error": ""})
    return status()
