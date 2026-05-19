# -*- coding: utf-8 -*-
"""FastAPI + SQLite account authorization service for PaperLab."""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
import uvicorn


DEFAULT_DB_PATH = "/opt/paperlab-auth/data/auth.db"
SESSION_TTL_SECONDS = 30 * 24 * 60 * 60
PBKDF2_ITERATIONS = 220_000
USERNAME_RE = re.compile(r"^[\w\u4e00-\u9fff]{3,32}$", re.UNICODE)
LOGIN_RATE_LIMIT_MAX_FAILURES = 5
LOGIN_RATE_LIMIT_LOCK_SECONDS = 15 * 60
LOGIN_RATE_LIMIT_WINDOW_SECONDS = 15 * 60


def now_ts() -> int:
    return int(time.time())


def utc_text(ts: Optional[int]) -> str:
    if not ts:
        return ""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts)))


def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, iterations_text, salt_text, digest_text = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = base64.b64decode(salt_text.encode())
        expected = base64.b64decode(digest_text.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    password: str = Field(..., min_length=8)


class LoginRequest(BaseModel):
    username: str
    password: str
    device_id: str = Field(..., min_length=8, max_length=128)
    device_name: str = Field("", max_length=128)


class TokenRequest(BaseModel):
    token: str


class VerifyRequest(BaseModel):
    token: str
    device_id: str = Field("", max_length=128)
    device_name: str = Field("", max_length=128)


class ApiConfigBlobRequest(BaseModel):
    scope: str = "api_config"
    ciphertext: str
    nonce: str
    salt: str = ""
    wrapped_sync_key: str = ""


class AuthResponse(BaseModel):
    ok: bool = True
    token: str = ""
    user: dict[str, Any] = Field(default_factory=dict)
    device: dict[str, Any] = Field(default_factory=dict)
    expires_at: int = 0


class UserActionResponse(BaseModel):
    ok: bool = True
    message: str = ""


class AuthDatabase:
    def __init__(self, path: str) -> None:
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at INTEGER NOT NULL,
                    last_login_at INTEGER
                );
                CREATE TABLE IF NOT EXISTS devices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    device_fingerprint TEXT NOT NULL,
                    device_name TEXT NOT NULL DEFAULT '',
                    active INTEGER NOT NULL DEFAULT 1,
                    last_seen_at INTEGER,
                    created_at INTEGER NOT NULL,
                    UNIQUE(user_id, device_fingerprint),
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    device_id INTEGER NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY(device_id) REFERENCES devices(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS admin_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    target_id TEXT NOT NULL DEFAULT '',
                    detail TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS user_config_blobs (
                    user_id INTEGER NOT NULL,
                    scope TEXT NOT NULL,
                    ciphertext TEXT NOT NULL,
                    nonce TEXT NOT NULL,
                    salt TEXT NOT NULL DEFAULT '',
                    wrapped_sync_key TEXT NOT NULL DEFAULT '',
                    version INTEGER NOT NULL DEFAULT 1,
                    updated_at INTEGER NOT NULL,
                    PRIMARY KEY(user_id, scope),
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_token_hash ON sessions(token_hash);
                CREATE INDEX IF NOT EXISTS idx_devices_user_active ON devices(user_id, active);
                """
            )


def public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "status": row["status"],
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def public_device(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "device_id": row["device_fingerprint"],
        "device_name": row["device_name"],
        "active": bool(row["active"]),
        "last_seen_at": row["last_seen_at"],
    }


def make_app(db_path: Optional[str] = None) -> FastAPI:
    db = AuthDatabase(db_path or os.getenv("PAPERLAB_AUTH_DB", DEFAULT_DB_PATH))
    app = FastAPI(title="纸研社 Auth Service", version="0.1.0")
    login_failures: dict[str, list[int]] = {}

    def require_admin(authorization: str = Header("", alias="Authorization")) -> str:
        admin_user = os.getenv("PAPERLAB_ADMIN_USER", "admin")
        admin_password = os.getenv("PAPERLAB_ADMIN_PASSWORD", "")
        if not admin_password:
            raise HTTPException(status_code=503, detail="管理员密码未配置")
        if not authorization.startswith("Basic "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="需要管理员登录",
                headers={"WWW-Authenticate": "Basic"},
            )
        try:
            raw = base64.b64decode(authorization[6:].encode()).decode("utf-8")
            username, password = raw.split(":", 1)
        except Exception:
            raise HTTPException(status_code=401, detail="管理员凭据无效", headers={"WWW-Authenticate": "Basic"})
        if not (hmac.compare_digest(username, admin_user) and hmac.compare_digest(password, admin_password)):
            raise HTTPException(status_code=401, detail="管理员凭据无效", headers={"WWW-Authenticate": "Basic"})
        return username

    def get_session(token: str) -> tuple[sqlite3.Row, sqlite3.Row, sqlite3.Row]:
        token_hash = hash_secret(token)
        with db.connect() as conn:
            row = conn.execute(
                """
                SELECT
                    s.id AS session_id, s.expires_at, s.revoked_at,
                    u.id AS user_id, u.username, u.status, u.created_at AS user_created_at, u.last_login_at,
                    d.id AS device_row_id, d.device_fingerprint, d.device_name, d.active, d.last_seen_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                JOIN devices d ON d.id = s.device_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=401, detail="登录已失效")
            if row["revoked_at"] or row["expires_at"] <= now_ts():
                raise HTTPException(status_code=401, detail="登录已过期")
            if row["status"] != "active":
                raise HTTPException(status_code=403, detail="账号已被禁用")
            if not row["active"]:
                raise HTTPException(status_code=403, detail="设备已解绑")
            conn.execute("UPDATE devices SET last_seen_at = ? WHERE id = ?", (now_ts(), row["device_row_id"]))
            session = conn.execute("SELECT * FROM sessions WHERE id = ?", (row["session_id"],)).fetchone()
            user = conn.execute("SELECT * FROM users WHERE id = ?", (row["user_id"],)).fetchone()
            device = conn.execute("SELECT * FROM devices WHERE id = ?", (row["device_row_id"],)).fetchone()
            return session, user, device

    def login_rate_key(username: str, request: Request) -> str:
        forwarded_for = str(request.headers.get("x-forwarded-for") or "").split(",", 1)[0].strip()
        client_ip = forwarded_for or (request.client.host if request.client else "unknown")
        return f"{username.lower()}|{client_ip}"

    def check_login_rate_limit(username: str, request: Request) -> None:
        key = login_rate_key(username, request)
        cutoff = now_ts() - LOGIN_RATE_LIMIT_WINDOW_SECONDS
        attempts = [item for item in login_failures.get(key, []) if item >= cutoff]
        login_failures[key] = attempts
        if len(attempts) >= LOGIN_RATE_LIMIT_MAX_FAILURES:
            retry_after = max(1, LOGIN_RATE_LIMIT_LOCK_SECONDS - (now_ts() - attempts[-1]))
            raise HTTPException(
                status_code=429,
                detail=f"登录失败次数过多，请 {retry_after // 60 + 1} 分钟后再试",
                headers={"Retry-After": str(retry_after)},
            )

    def record_login_failure(username: str, request: Request) -> None:
        key = login_rate_key(username, request)
        cutoff = now_ts() - LOGIN_RATE_LIMIT_WINDOW_SECONDS
        attempts = [item for item in login_failures.get(key, []) if item >= cutoff]
        attempts.append(now_ts())
        login_failures[key] = attempts[-LOGIN_RATE_LIMIT_MAX_FAILURES:]

    def clear_login_failures(username: str, request: Request) -> None:
        login_failures.pop(login_rate_key(username, request), None)

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "service": "paperlab-auth", "time": now_ts()}

    @app.post("/api/v1/register", response_model=AuthResponse)
    def register(payload: RegisterRequest) -> AuthResponse:
        username = payload.username.strip()
        if not USERNAME_RE.match(username):
            raise HTTPException(status_code=422, detail="用户名需为 3-32 位，支持字母、数字、下划线和中文")
        if len(payload.password) < 8:
            raise HTTPException(status_code=422, detail="密码至少 8 位")
        try:
            with db.connect() as conn:
                created_at = now_ts()
                cur = conn.execute(
                    "INSERT INTO users(username, password_hash, status, created_at) VALUES (?, ?, 'active', ?)",
                    (username, hash_password(payload.password), created_at),
                )
                user_id = cur.lastrowid
                conn.execute(
                    "INSERT INTO admin_logs(action, target_id, detail, created_at) VALUES ('register', ?, ?, ?)",
                    (str(user_id), username, created_at),
                )
                user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                return AuthResponse(user=public_user(user))
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="用户名已存在")

    @app.post("/api/v1/login", response_model=AuthResponse)
    def login(payload: LoginRequest, request: Request) -> AuthResponse:
        username = payload.username.strip()
        device_fingerprint = payload.device_id.strip()
        device_name = (payload.device_name or request.headers.get("user-agent", "") or "Unknown device")[:128]
        if not device_fingerprint:
            raise HTTPException(status_code=422, detail="缺少设备 ID")
        check_login_rate_limit(username, request)

        with db.connect() as conn:
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if not user or not verify_password(payload.password, user["password_hash"]):
                record_login_failure(username, request)
                raise HTTPException(status_code=401, detail="用户名或密码错误")
            if user["status"] != "active":
                record_login_failure(username, request)
                raise HTTPException(status_code=403, detail="账号已被禁用")

            existing_other = conn.execute(
                """
                SELECT * FROM devices
                WHERE user_id = ? AND active = 1 AND device_fingerprint <> ?
                LIMIT 1
                """,
                (user["id"], device_fingerprint),
            ).fetchone()
            if existing_other:
                raise HTTPException(status_code=409, detail="账号已绑定其他设备，请先在后台解绑")

            device = conn.execute(
                "SELECT * FROM devices WHERE user_id = ? AND device_fingerprint = ?",
                (user["id"], device_fingerprint),
            ).fetchone()
            ts = now_ts()
            if device:
                conn.execute(
                    "UPDATE devices SET active = 1, device_name = ?, last_seen_at = ? WHERE id = ?",
                    (device_name, ts, device["id"]),
                )
                device_id = device["id"]
            else:
                cur = conn.execute(
                    """
                    INSERT INTO devices(user_id, device_fingerprint, device_name, active, last_seen_at, created_at)
                    VALUES (?, ?, ?, 1, ?, ?)
                    """,
                    (user["id"], device_fingerprint, device_name, ts, ts),
                )
                device_id = cur.lastrowid

            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (ts, user["id"]))
            token = secrets.token_urlsafe(40)
            expires_at = ts + SESSION_TTL_SECONDS
            conn.execute(
                """
                INSERT INTO sessions(user_id, device_id, token_hash, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user["id"], device_id, hash_secret(token), ts, expires_at),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
            device = conn.execute("SELECT * FROM devices WHERE id = ?", (device_id,)).fetchone()
            clear_login_failures(username, request)
            return AuthResponse(token=token, user=public_user(user), device=public_device(device), expires_at=expires_at)

    @app.post("/api/v1/logout", response_model=UserActionResponse)
    def logout(payload: TokenRequest) -> UserActionResponse:
        token_hash = hash_secret(payload.token)
        with db.connect() as conn:
            session = conn.execute("SELECT * FROM sessions WHERE token_hash = ?", (token_hash,)).fetchone()
            if session:
                ts = now_ts()
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE id = ?", (ts, session["id"]))
                conn.execute("UPDATE devices SET active = 0 WHERE id = ?", (session["device_id"],))
        return UserActionResponse(message="已退出登录")

    @app.post("/api/v1/verify", response_model=AuthResponse)
    def verify(payload: VerifyRequest) -> AuthResponse:
        session, user, device = get_session(payload.token)
        if payload.device_id and payload.device_id != device["device_fingerprint"]:
            raise HTTPException(status_code=403, detail="当前设备与授权设备不一致")
        return AuthResponse(user=public_user(user), device=public_device(device), expires_at=session["expires_at"])

    @app.get("/api/v1/me", response_model=AuthResponse)
    def me(authorization: str = Header("", alias="Authorization")) -> AuthResponse:
        token = authorization.removeprefix("Bearer ").strip()
        if not token:
            raise HTTPException(status_code=401, detail="缺少登录 token")
        session, user, device = get_session(token)
        return AuthResponse(user=public_user(user), device=public_device(device), expires_at=session["expires_at"])

    def token_from_header(authorization: str) -> str:
        token = authorization.removeprefix("Bearer ").strip()
        if not token:
            raise HTTPException(status_code=401, detail="缺少登录 token")
        return token

    @app.get("/api/v1/config/api")
    def get_api_config_blob(authorization: str = Header("", alias="Authorization")) -> dict[str, Any]:
        _session, user, _device = get_session(token_from_header(authorization))
        with db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM user_config_blobs WHERE user_id = ? AND scope = 'api_config'",
                (user["id"],),
            ).fetchone()
        if not row:
            return {"ok": True, "exists": False, "scope": "api_config"}
        return {
            "ok": True,
            "exists": True,
            "scope": row["scope"],
            "ciphertext": row["ciphertext"],
            "nonce": row["nonce"],
            "salt": row["salt"],
            "wrapped_sync_key": row["wrapped_sync_key"],
            "version": row["version"],
            "updated_at": row["updated_at"],
        }

    @app.put("/api/v1/config/api")
    def put_api_config_blob(
        payload: ApiConfigBlobRequest,
        authorization: str = Header("", alias="Authorization"),
    ) -> dict[str, Any]:
        if payload.scope != "api_config":
            raise HTTPException(status_code=422, detail="不支持的配置范围")
        _session, user, _device = get_session(token_from_header(authorization))
        ts = now_ts()
        with db.connect() as conn:
            current = conn.execute(
                "SELECT version FROM user_config_blobs WHERE user_id = ? AND scope = 'api_config'",
                (user["id"],),
            ).fetchone()
            version = int(current["version"] or 0) + 1 if current else 1
            conn.execute(
                """
                INSERT INTO user_config_blobs(user_id, scope, ciphertext, nonce, salt, wrapped_sync_key, version, updated_at)
                VALUES (?, 'api_config', ?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, scope) DO UPDATE SET
                    ciphertext = excluded.ciphertext,
                    nonce = excluded.nonce,
                    salt = excluded.salt,
                    wrapped_sync_key = excluded.wrapped_sync_key,
                    version = excluded.version,
                    updated_at = excluded.updated_at
                """,
                (
                    user["id"],
                    payload.ciphertext,
                    payload.nonce,
                    payload.salt,
                    payload.wrapped_sync_key,
                    version,
                    ts,
                ),
            )
        return {"ok": True, "scope": "api_config", "version": version, "updated_at": ts}

    @app.get("/admin", response_class=HTMLResponse)
    def admin_page(_: str = Depends(require_admin)) -> str:
        return ADMIN_HTML

    @app.get("/api/v1/admin/users")
    def admin_users(_: str = Depends(require_admin)) -> dict[str, Any]:
        with db.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    u.id, u.username, u.status, u.created_at, u.last_login_at,
                    d.id AS device_row_id, d.device_fingerprint, d.device_name, d.active, d.last_seen_at,
                    COUNT(s.id) AS sessions_count,
                    SUM(CASE WHEN s.revoked_at IS NULL AND s.expires_at > ? THEN 1 ELSE 0 END) AS active_sessions
                FROM users u
                LEFT JOIN devices d ON d.user_id = u.id AND d.active = 1
                LEFT JOIN sessions s ON s.user_id = u.id
                GROUP BY u.id, d.id
                ORDER BY u.id DESC
                """,
                (now_ts(),),
            ).fetchall()
        return {
            "users": [
                {
                    "id": row["id"],
                    "username": row["username"],
                    "status": row["status"],
                    "created_at": row["created_at"],
                    "created_at_text": utc_text(row["created_at"]),
                    "last_login_at": row["last_login_at"],
                    "last_login_at_text": utc_text(row["last_login_at"]),
                    "device_id": row["device_fingerprint"] or "",
                    "device_name": row["device_name"] or "",
                    "device_last_seen_at": row["last_seen_at"],
                    "device_last_seen_text": utc_text(row["last_seen_at"]),
                    "active_sessions": int(row["active_sessions"] or 0),
                }
                for row in rows
            ]
        }

    def admin_action(user_id: int, action: str, detail: str) -> UserActionResponse:
        with db.connect() as conn:
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not user:
                raise HTTPException(status_code=404, detail="用户不存在")
            ts = now_ts()
            if action == "disable":
                conn.execute("UPDATE users SET status = 'disabled' WHERE id = ?", (user_id,))
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (ts, user_id))
            elif action == "enable":
                conn.execute("UPDATE users SET status = 'active' WHERE id = ?", (user_id,))
            elif action == "unbind-device":
                conn.execute("UPDATE devices SET active = 0 WHERE user_id = ?", (user_id,))
                conn.execute("UPDATE sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (ts, user_id))
            else:
                raise HTTPException(status_code=400, detail="未知操作")
            conn.execute(
                "INSERT INTO admin_logs(action, target_id, detail, created_at) VALUES (?, ?, ?, ?)",
                (action, str(user_id), detail, ts),
            )
        return UserActionResponse(message="操作完成")

    @app.post("/api/v1/admin/users/{user_id}/disable", response_model=UserActionResponse)
    def disable_user(user_id: int, admin: str = Depends(require_admin)) -> UserActionResponse:
        return admin_action(user_id, "disable", f"admin={admin}")

    @app.post("/api/v1/admin/users/{user_id}/enable", response_model=UserActionResponse)
    def enable_user(user_id: int, admin: str = Depends(require_admin)) -> UserActionResponse:
        return admin_action(user_id, "enable", f"admin={admin}")

    @app.post("/api/v1/admin/users/{user_id}/unbind-device", response_model=UserActionResponse)
    def unbind_device(user_id: int, admin: str = Depends(require_admin)) -> UserActionResponse:
        return admin_action(user_id, "unbind-device", f"admin={admin}")

    return app


ADMIN_HTML = """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>纸研社授权后台</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; color: #111; background: #fff; }
    header { height: 72px; display: flex; align-items: center; justify-content: space-between; padding: 0 32px; border-bottom: 1px solid rgba(0,0,0,.1); }
    h1 { margin: 0; font-size: 28px; letter-spacing: -.03em; }
    main { padding: 28px 32px; }
    button { height: 32px; padding: 0 12px; border: 1px solid #111; background: #111; color: #fff; cursor: pointer; }
    button.secondary { background: #fff; color: #111; }
    table { width: 100%; border-collapse: collapse; border: 1px solid rgba(0,0,0,.1); }
    th, td { padding: 11px 12px; border-bottom: 1px solid rgba(0,0,0,.08); text-align: left; font-size: 13px; vertical-align: top; }
    th { color: #777; font-weight: 600; background: #fafafa; }
    .actions { display: flex; gap: 8px; flex-wrap: wrap; }
    .muted { color: #888; font-size: 12px; }
    .status { font-weight: 700; }
  </style>
</head>
<body>
  <header>
    <h1>纸研社授权后台</h1>
    <button class="secondary" onclick="loadUsers()">刷新</button>
  </header>
  <main>
    <table>
      <thead>
        <tr>
          <th>ID</th><th>用户名</th><th>状态</th><th>设备</th><th>最后登录</th><th>会话</th><th>操作</th>
        </tr>
      </thead>
      <tbody id="rows"><tr><td colspan="7">加载中</td></tr></tbody>
    </table>
  </main>
  <script>
    async function api(path, options = {}) {
      const res = await fetch(path, { credentials: 'same-origin', ...options });
      if (!res.ok) throw new Error((await res.json()).detail || '请求失败');
      return await res.json();
    }
    async function action(id, name) {
      await api(`/api/v1/admin/users/${id}/${name}`, { method: 'POST' });
      await loadUsers();
    }
    async function loadUsers() {
      const tbody = document.getElementById('rows');
      tbody.innerHTML = '<tr><td colspan="7">加载中</td></tr>';
      try {
        const data = await api('/api/v1/admin/users');
        tbody.innerHTML = data.users.map(u => `
          <tr>
            <td>${u.id}</td>
            <td>${u.username}</td>
            <td><span class="status">${u.status}</span></td>
            <td>${u.device_name || '<span class="muted">未绑定</span>'}<div class="muted">${u.device_id || ''}</div><div class="muted">${u.device_last_seen_text || ''}</div></td>
            <td>${u.last_login_at_text || '<span class="muted">从未登录</span>'}</td>
            <td>${u.active_sessions}</td>
            <td><div class="actions">
              ${u.status === 'active' ? `<button onclick="action(${u.id}, 'disable')">禁用</button>` : `<button onclick="action(${u.id}, 'enable')">启用</button>`}
              <button class="secondary" onclick="action(${u.id}, 'unbind-device')">解绑设备</button>
            </div></td>
          </tr>
        `).join('') || '<tr><td colspan="7">暂无用户</td></tr>';
      } catch (err) {
        tbody.innerHTML = `<tr><td colspan="7">${err.message}</td></tr>`;
      }
    }
    loadUsers();
  </script>
</body>
</html>
"""


app = make_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="纸研社远程授权服务")
    parser.add_argument("--host", default=os.getenv("PAPERLAB_AUTH_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PAPERLAB_AUTH_PORT", "8088")))
    parser.add_argument("--db", default=os.getenv("PAPERLAB_AUTH_DB", DEFAULT_DB_PATH))
    args = parser.parse_args()
    uvicorn.run(make_app(args.db), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
