"""Simple in-memory, per-IP rate limiting middleware.

An in-memory sliding window was chosen over a JSON-file-backed approach:
it avoids disk I/O on every request and sidesteps race conditions that a
multi-worker file-based counter would introduce. The trade-off is that
limits reset if the process restarts and aren't shared across multiple
worker processes — acceptable for this project's scope, called out in the
README as a known limitation.
"""

import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.exception_handlers import rate_limit_exception_handler
from app.core.exceptions import RateLimitExceededError
from app.logger import get_logger

logger = get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limits each client IP to `max_requests` per `window_seconds`."""

    def __init__(
        self,
        app: ASGIApp,
        max_requests: int,
        window_seconds: int,
        protected_paths: tuple[str, ...] = ("/api/contact",),
    ) -> None:
        super().__init__(app)
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._protected_paths = protected_paths
        self._requests_by_ip: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path not in self._protected_paths:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        try:
            self._check_limit(client_ip)
        except RateLimitExceededError as exc:
            logger.warning("Rate limit exceeded for IP %s on %s", client_ip, request.url.path)
            # NOTE: raising here would NOT be caught by the RateLimitExceededError
            # handler registered via app.add_exception_handler — Starlette's
            # ExceptionMiddleware (which dispatches those handlers) sits *inside*
            # user middleware like this one, so the exception would instead fall
            # through to the catch-all Exception handler as a 500. Returning the
            # response directly avoids that and keeps this the single source of
            # truth for the 429 body/headers.
            return await rate_limit_exception_handler(request, exc)

        return await call_next(request)

    def _check_limit(self, client_ip: str) -> None:
        now = time.monotonic()
        window_start = now - self._window_seconds

        with self._lock:
            recent_requests = [ts for ts in self._requests_by_ip[client_ip] if ts > window_start]

            if len(recent_requests) >= self._max_requests:
                retry_after = int(self._window_seconds - (now - recent_requests[0]))
                self._requests_by_ip[client_ip] = recent_requests
                raise RateLimitExceededError(retry_after_seconds=max(retry_after, 1))

            recent_requests.append(now)
            self._requests_by_ip[client_ip] = recent_requests
