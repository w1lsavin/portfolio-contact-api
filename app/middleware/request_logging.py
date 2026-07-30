"""Logs method, path, status code, and duration for every request."""

import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.logger import get_logger

logger = get_logger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.monotonic()
        logger.info("Incoming request: %s %s", request.method, request.url.path)

        response = await call_next(request)

        duration_ms = round((time.monotonic() - start_time) * 1000, 2)
        logger.info(
            "Completed request: %s %s -> %s (%sms)",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response
