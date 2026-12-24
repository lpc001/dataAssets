from __future__ import annotations

import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_text, encrypt_text
from app.models.open_client import OpenClient

_RATE_LOCK = threading.Lock()
_RATE_WINDOWS: dict[int, deque[float]] = defaultdict(deque)
_VIOLATIONS: dict[int, deque[float]] = defaultdict(deque)
_SEMAPHORES: dict[tuple[int, int], threading.Semaphore] = {}


def generate_api_key() -> str:
    return "wjc_" + secrets.token_urlsafe(24)


def find_client_by_key(db: Session, token: str | None) -> OpenClient | None:
    key = (token or "").strip()
    if not key:
        return None
    clients = db.scalars(
        select(OpenClient).where(OpenClient.api_key_prefix == key[:12])
    ).all()
    for client in clients:
        plain = decrypt_text(client.api_key_cipher)
        if plain and secrets.compare_digest(plain, key):
            return client
    return None


def ensure_builtin_client(db: Session) -> OpenClient | None:
    existing = db.scalar(select(OpenClient).where(OpenClient.is_builtin.is_(True)))
    if existing is not None:
        return existing
    token = (settings.OPEN_API_TOKEN or "").strip()
    if not token:
        return None
    now = datetime.now()
    client = OpenClient(
        client_code="BUILTIN",
        client_name="内置调用方",
        description="兼容旧版 OPEN_API_TOKEN 的内置调用方",
        owner_name="system",
        status="ACTIVE",
        api_key_prefix=token[:12],
        api_key_cipher=encrypt_text(token),
        rate_limit_qpm=600,
        concurrency_limit=20,
        violation_threshold=20,
        degrade_seconds=60,
        is_builtin=True,
        created_at=now,
        updated_at=now,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def is_degraded(client: OpenClient) -> bool:
    return client.degraded_until is not None and client.degraded_until > datetime.now()


def record_violation(client: OpenClient) -> bool:
    """记录一次限流/并发违规，返回是否达到自动降级阈值。"""
    now = time.time()
    with _RATE_LOCK:
        window = _VIOLATIONS[client.id]
        while window and now - window[0] > 60:
            window.popleft()
        window.append(now)
        return len(window) >= max(1, client.violation_threshold or 5)


def check_rate_limit(client: OpenClient) -> bool:
    now = time.time()
    with _RATE_LOCK:
        window = _RATE_WINDOWS[client.id]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= max(1, client.rate_limit_qpm or 60):
            return False
        window.append(now)
        return True


def acquire_concurrency(client: OpenClient) -> bool:
    capacity = max(1, client.concurrency_limit or 1)
    key = (client.id, capacity)
    with _RATE_LOCK:
        semaphore = _SEMAPHORES.get(key)
        if semaphore is None:
            semaphore = threading.Semaphore(capacity)
            _SEMAPHORES[key] = semaphore
    return semaphore.acquire(blocking=False)


def release_concurrency(client: OpenClient) -> None:
    capacity = max(1, client.concurrency_limit or 1)
    key = (client.id, capacity)
    with _RATE_LOCK:
        semaphore = _SEMAPHORES.get(key)
    if semaphore is not None:
        semaphore.release()


def trigger_degrade(db: Session, client: OpenClient, reason: str) -> None:
    client.degraded_until = datetime.now() + timedelta(seconds=max(1, client.degrade_seconds or 60))
    client.degrade_reason = reason
    db.commit()


def clear_degrade(client: OpenClient) -> None:
    client.degraded_until = None
    client.degrade_reason = None
    with _RATE_LOCK:
        _VIOLATIONS.pop(client.id, None)
        _RATE_WINDOWS.pop(client.id, None)
