"""FastAPI dependency providers.

Services are instantiated once at startup (see main.py's lifespan) and
stored on app.state. These functions just hand them to route handlers,
keeping controllers decoupled from how services are constructed.
"""

from fastapi import Request

from app.services.contact_service import ContactService
from app.services.metrics_service import MetricsService


def get_contact_service(request: Request) -> ContactService:
    return request.app.state.contact_service


def get_metrics_service(request: Request) -> MetricsService:
    return request.app.state.metrics_service
