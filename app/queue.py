from __future__ import annotations

from importlib import import_module
from typing import Any, Callable

from app.config import settings


class InlineQueue:
    """Simple in-process queue for local setups without Redis."""

    def enqueue(self, job_path: str, *args: Any, **kwargs: Any):
        module_name, function_name = job_path.rsplit(".", 1)
        module = import_module(module_name)
        func: Callable[..., Any] = getattr(module, function_name)
        return func(*args, **kwargs)


def _build_queue() -> tuple[Any, Any | None]:
    mode = settings.queue_mode.lower().strip()
    if mode == "inline" or not settings.redis_url:
        return InlineQueue(), None

    from redis import Redis
    from rq import Queue

    redis_conn = Redis.from_url(settings.redis_url)
    return Queue("accrual", connection=redis_conn), redis_conn


queue, redis_conn = _build_queue()
