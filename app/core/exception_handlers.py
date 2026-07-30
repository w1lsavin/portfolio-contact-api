"""Global exception handlers registered on the FastAPI app.

Every error path in the API ends up here, so this is the single place that
guarantees a consistent JSON error shape (see schemas.common.ErrorResponse).
"""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import ContactPersistenceError, RateLimitExceededError
from app.logger import get_logger
from app.schemas.common import ErrorResponse

logger = get_logger(__name__)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    field_errors = {
        ".".join(str(part) for part in error["loc"][1:]): error["msg"] for error in exc.errors()
    }
    logger.warning("Validation failed for %s: %s", request.url.path, field_errors)

    if request.url.path == "/api/contact":
        request.app.state.metrics_service.increment("validation_errors")
        request.app.state.metrics_service.increment("total_requests")

    body = ErrorResponse(
        error="VALIDATION_ERROR",
        message="One or more fields failed validation.",
        details=field_errors,
    )
    return JSONResponse(status_code=422, content=body.model_dump())


async def rate_limit_exception_handler(request: Request, exc: RateLimitExceededError) -> JSONResponse:
    body = ErrorResponse(error="RATE_LIMIT_EXCEEDED", message=exc.message)
    return JSONResponse(
        status_code=429,
        content=body.model_dump(),
        headers={"Retry-After": str(exc.retry_after_seconds)},
    )


async def contact_persistence_exception_handler(request: Request, exc: ContactPersistenceError) -> JSONResponse:
    logger.error("Contact persistence failed for %s: %s", request.url.path, exc.message)
    body = ErrorResponse(error="INTERNAL_ERROR", message=exc.message)
    return JSONResponse(status_code=500, content=body.model_dump())


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception on %s: %s", request.url.path, exc, exc_info=True)
    body = ErrorResponse(
        error="INTERNAL_ERROR",
        message="An unexpected error occurred. Please try again later.",
    )
    return JSONResponse(status_code=500, content=body.model_dump())


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Wraps FastAPI/Starlette's built-in HTTPException (404, 405, ...) in the
    same ErrorResponse shape as every other error, so API consumers only ever
    deal with one error format."""
    logger.warning("HTTP exception on %s: %s %s", request.url.path, exc.status_code, exc.detail)
    body = ErrorResponse(error="HTTP_ERROR", message=str(exc.detail))
    return JSONResponse(status_code=exc.status_code, content=body.model_dump(), headers=exc.headers)
