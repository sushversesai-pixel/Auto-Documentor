"""Signed cookie sessions for per-visitor project isolation."""
from __future__ import annotations

import hashlib
import hmac
import uuid
from typing import Optional

from fastapi import Request, Response

from ..core.config import secret_key

COOKIE_NAME = "autodoc_session"


def _sign(value: str) -> str:
    return hmac.new(secret_key().encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def new_session_token() -> str:
    raw = uuid.uuid4().hex
    return f"{raw}.{_sign(raw)}"


def verify_token(token: Optional[str]) -> Optional[str]:
    if not token or "." not in token:
        return None
    raw, sig = token.rsplit(".", 1)
    if len(raw) != 32:
        return None
    expected = _sign(raw)
    if not hmac.compare_digest(expected, sig):
        return None
    return raw


def ensure_session(request: Request, response: Response) -> str:
    token = request.cookies.get(COOKIE_NAME)
    raw = verify_token(token)
    if raw is None:
        token = new_session_token()
        raw = token.split(".", 1)[0]
        response.set_cookie(
            COOKIE_NAME, token,
            httponly=True, samesite="lax",
            secure=request.url.scheme == "https",
            max_age=60 * 60 * 24 * 7,
            path="/",
        )
    request.state.session_id = raw
    request.state.session_token = token
    return raw
