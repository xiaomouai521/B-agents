"""极简令牌与 PIN 校验。

生产必须替换：Argon2/bcrypt 存 PIN + HttpOnly Cookie + 设备绑定 + 速率限制。
这里保留 HMAC 签名令牌，是为了让 H5 / 客户端 / 测试无需额外依赖即可联调。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import Header, HTTPException

from .config import settings


def pin_hash(pin: str, salt: str = "starsproud") -> str:
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 120_000).hex()


def verify_pin(pin: str, hashed: str) -> bool:
    return hmac.compare_digest(pin_hash(pin), hashed)


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(raw: str) -> bytes:
    return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))


def issue_token(payload: dict[str, Any]) -> str:
    body = dict(payload, exp=int(time.time()) + settings.token_ttl_seconds)
    raw = json.dumps(body, separators=(",", ":")).encode()
    sig = hmac.new(settings.secret.encode(), raw, hashlib.sha256).digest()
    return f"{_b64(raw)}.{_b64(sig)}"


def decode_token(token: str) -> dict[str, Any]:
    try:
        raw_s, sig_s = token.split(".")
        raw = _unb64(raw_s)
        expect = hmac.new(settings.secret.encode(), raw, hashlib.sha256).digest()
        if not hmac.compare_digest(expect, _unb64(sig_s)):
            raise ValueError("bad signature")
        body = json.loads(raw)
        if body.get("exp", 0) < time.time():
            raise ValueError("expired")
        return body
    except Exception:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新进入")


def current_principal(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="缺少访问令牌")
    return decode_token(authorization.split(" ", 1)[1].strip())


def require_parent(principal: dict[str, Any] = None) -> dict[str, Any]:  # type: ignore[assignment]
    # FastAPI 依赖注入在 routers 中组合，这里仅做逻辑校验
    if not principal or principal.get("role") != "parent":
        raise HTTPException(status_code=403, detail="需要家长权限")
    return principal


def require_child(principal: dict[str, Any]) -> str:
    if principal.get("role") != "child" or not principal.get("child_id"):
        raise HTTPException(status_code=403, detail="请先选择孩子档案")
    return str(principal["child_id"])
