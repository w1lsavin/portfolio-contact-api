"""HTTP layer for the Contact API. No business logic lives here."""

from fastapi import APIRouter, Depends

from app.dependencies import get_contact_service, get_metrics_service
from app.schemas.contact import ContactRequest, ContactResponse
from app.services.contact_service import ContactService
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/api", tags=["contact"])


@router.post(
    "/contact",
    response_model=ContactResponse,
    status_code=200,
    summary="Submit the contact form",
    description=(
        "Validates and processes a contact form submission: analyzes the comment with AI, "
        "persists the submission, and sends notification/confirmation emails."
    ),
)
def submit_contact(
    request: ContactRequest,
    contact_service: ContactService = Depends(get_contact_service),
    metrics_service: MetricsService = Depends(get_metrics_service),
) -> ContactResponse:
    # NOTE: validation failures never reach this function body — FastAPI raises
    # RequestValidationError before the route is called — so those are counted
    # separately in core/exception_handlers.py::validation_exception_handler.
    # Together the two spots cover every request to this endpoint exactly once.
    metrics_service.increment("total_requests")
    return contact_service.submit(request)
