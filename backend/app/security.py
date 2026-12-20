from collections import defaultdict, deque
import hashlib
import hmac
import secrets
import time
from typing import Deque

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Device


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a device token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_device_token() -> str:
    """Generate a high-entropy revocable per-device bearer token."""
    return f"iot_{secrets.token_urlsafe(24)}"


def verify_admin_key(x_admin_key: str | None = Header(default=None)) -> None:
    """Validate administrative API key using constant-time comparison."""
    if not x_admin_key or not hmac.compare_digest(x_admin_key, settings.admin_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin API key",
        )


def authenticate_device(
    x_device_id: str | None = Header(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Device:
    """Authenticate an IoT device via X-Device-Id and Bearer token."""
    if not x_device_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Device-Id header",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Bearer token",
        )

    raw_token = authorization.removeprefix("Bearer ").strip()
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty device token",
        )

    device = db.query(Device).filter(Device.device_id == x_device_id).first()
    if device is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Device '{x_device_id}' not found",
        )

    if device.is_revoked or not device.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Device token has been revoked or device is inactive",
        )

    if not hmac.compare_digest(hash_token(raw_token), device.token_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device token",
        )

    return device


class SlidingWindowRateLimiter:
    """In-memory per-key sliding window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded; slow down telemetry frequency",
            )
        bucket.append(now)


rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.rate_limit_max_requests,
    window_seconds=settings.rate_limit_window_seconds,
)
