"""Authentication helpers: bcrypt password hashing, SHA-256 token/code hashes, rate limiter."""
from __future__ import annotations

import hashlib
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt

SESSION_TTL_HOURS = int(os.getenv("ADMIN_SESSION_TTL_HOURS", "24"))
RESET_CODE_TTL_MINUTES = int(os.getenv("ADMIN_RESET_CODE_TTL_MINUTES", "15"))
BCRYPT_ROUNDS = 12


def is_dev_mode() -> bool:
    """Only return reset codes in responses when ADMIN_AUTH_DEV_MODE=1 is explicitly set."""
    return os.getenv("ADMIN_AUTH_DEV_MODE", "0").strip() == "1"


def hash_password(password: str) -> str:
    pw = str(password or "").encode("utf-8")
    return bcrypt.hashpw(pw, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def generate_reset_code() -> str:
    return secrets.token_hex(4)


def sha256_hex(raw: str) -> str:
    return hashlib.sha256(str(raw or "").encode("utf-8")).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def future_iso(*, hours: int = 0, minutes: int = 0) -> str:
    return (utc_now() + timedelta(hours=hours, minutes=minutes)).isoformat()


def is_expired(iso_ts: str | None) -> bool:
    if not iso_ts:
        return True
    try:
        raw = str(iso_ts).replace("Z", "+00:00")
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt <= utc_now()
    except ValueError:
        return True


class RateLimiter:
    """Simple in-memory sliding-window rate limiter for login & forgot-password."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(self, key: str) -> bool:
        now = time.monotonic()
        dq = self._hits[key]
        cutoff = now - self.window_seconds
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= self.max_attempts:
            return False
        dq.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()
