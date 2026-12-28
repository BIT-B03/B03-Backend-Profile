import hashlib
import logging
from typing import Tuple

from flask import Request, current_app, has_app_context

from app.utils.error_handler import get_request_id

_LOGGER = logging.getLogger("b03.rate_limit")


def _log_redis_fail_open(action: str, key: str) -> None:
    logger = current_app.logger if has_app_context() else _LOGGER
    logger.warning(
        "Rate limit Redis error (%s, fail-open) key=%s request_id=%s",
        action,
        key,
        get_request_id(),
        exc_info=True,
    )


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def email_key_id(email: str) -> str:
    return _sha256(email.strip().lower())


def ip_key_id(ip: str) -> str:
    return _sha256((ip or '').strip())


def get_client_ip(req: Request) -> str:
    return req.remote_addr or 'unknown'


def acquire_cooldown(redis, key: str, seconds: int) -> Tuple[bool, int]:
    try:
        ok = bool(redis.set(name=key, value='1', nx=True, ex=int(seconds)))
        if ok:
            return True, int(seconds)
        ttl = redis.ttl(key)
        if ttl is None or ttl <= 0:
            return False, int(seconds)
        return False, int(ttl)
    except Exception:
        _log_redis_fail_open('acquire_cooldown', key)
        return True, 0


def allow_window(redis, key: str, limit: int, window_seconds: int) -> Tuple[bool, int]:
    try:
        with redis.pipeline() as pipe:
            pipe.incr(key)
            pipe.ttl(key)
            count, ttl = pipe.execute()
        if ttl == -1:
            redis.expire(key, int(window_seconds))
            ttl = int(window_seconds)
        remaining_ttl = int(ttl) if ttl and ttl > 0 else int(window_seconds)
        allowed = int(count) <= int(limit)
        return allowed, remaining_ttl
    except Exception:
        _log_redis_fail_open('allow_window', key)
        return True, 0
