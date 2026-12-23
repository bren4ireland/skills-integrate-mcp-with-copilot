"""Teacher authentication for activity registration."""

import hashlib
import hmac
import json
import logging
import secrets
import time
from pathlib import Path

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel

logger = logging.getLogger(__name__)
credentials_path = Path(__file__).with_name("teachers.json")
sessions: dict[str, float] = {}
SESSION_SECONDS = 8 * 60 * 60
ITERATIONS = 600_000


class Login(BaseModel):
    username: str
    password: str


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, expected = stored.split(":", 1)
        salt_bytes = bytes.fromhex(salt)
        expected_bytes = bytes.fromhex(expected)
        if len(salt_bytes) != 16 or len(expected_bytes) != 32:
            raise ValueError("Invalid salt or digest length")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), salt_bytes, ITERATIONS
        )
        return hmac.compare_digest(digest, expected_bytes)
    except ValueError as exc:
        logger.error("Invalid teacher password hash: %s", exc)
        raise HTTPException(status_code=503, detail="Teacher credentials are misconfigured") from exc


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.headers.get('host')}"
    if origin and origin != expected:
        raise HTTPException(status_code=403, detail="Invalid request origin")


def authenticated(request: Request) -> bool:
    token = request.cookies.get("teacher_session")
    if not token:
        return False
    expires = sessions.get(token, 0)
    if expires <= time.monotonic():
        sessions.pop(token, None)
        return False
    return True


def require_teacher(request: Request) -> None:
    check_origin(request)
    if not authenticated(request):
        raise HTTPException(status_code=401, detail="Teacher login required")


def login(request: Request, response: Response, credentials: Login) -> dict[str, bool]:
    check_origin(request)
    try:
        with credentials_path.open(encoding="utf-8") as file:
            teachers = json.load(file)
        if not isinstance(teachers, dict) or not all(
            isinstance(name, str) and isinstance(value, str)
            for name, value in teachers.items()
        ):
            raise ValueError("Expected a mapping of usernames to password hashes")
    except (OSError, ValueError) as exc:
        logger.error("Unable to load teacher credentials: %s", exc)
        raise HTTPException(status_code=503, detail="Teacher credentials are unavailable") from exc

    password_hash = teachers.get(credentials.username)
    if password_hash is None or not verify_password(credentials.password, password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    old_token = request.cookies.get("teacher_session")
    if old_token:
        sessions.pop(old_token, None)
    now = time.monotonic()
    for existing, expires in list(sessions.items()):
        if expires <= now:
            sessions.pop(existing, None)
    token = secrets.token_urlsafe(32)
    sessions[token] = now + SESSION_SECONDS
    response.set_cookie(
        "teacher_session", token, max_age=SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="strict",
    )
    return {"authenticated": True}


def logout(request: Request, response: Response) -> dict[str, bool]:
    check_origin(request)
    token = request.cookies.get("teacher_session")
    if token:
        sessions.pop(token, None)
    response.delete_cookie("teacher_session")
    return {"authenticated": False}
