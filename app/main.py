"""Application entrypoint. Run with: uvicorn app.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings
from app.controllers import contact_controller, system_controller
from app.core.exception_handlers import (
    contact_persistence_exception_handler,
    http_exception_handler,
    rate_limit_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.exceptions import ContactPersistenceError, RateLimitExceededError
from app.logger import get_logger, setup_logging
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.repositories.contact_repository import ContactRepository
from app.services.ai_service import AIService
from app.services.contact_service import ContactService
from app.services.email_service import get_email_service
from app.services.metrics_service import MetricsService

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("Starting %s in '%s' mode.", settings.app_name, settings.environment)

    repository = ContactRepository(storage_path=settings.contacts_file)
    ai_service = AIService(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        timeout_seconds=settings.openai_timeout_seconds,
    )
    email_service = get_email_service(settings)
    metrics_service = MetricsService(storage_path=settings.metrics_file)

    app.state.contact_service = ContactService(
        repository=repository,
        ai_service=ai_service,
        email_service=email_service,
        metrics_service=metrics_service,
    )
    app.state.metrics_service = metrics_service

    yield

    logger.info("Shutting down %s.", settings.app_name)


def create_app() -> FastAPI:
    setup_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="Backend for a developer portfolio contact form with AI-powered comment analysis.",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Registration order matters: Starlette makes the *last*-added middleware
    # the outermost one. CORS must be outermost so every response — including
    # a 429 returned early by RateLimitMiddleware — gets CORS headers applied.
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(RateLimitExceededError, rate_limit_exception_handler)
    app.add_exception_handler(ContactPersistenceError, contact_persistence_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    app.include_router(contact_controller.router)
    app.include_router(system_controller.router)

    return app


app = create_app()
