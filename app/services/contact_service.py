"""Orchestrates the full contact submission workflow.

This is the only place that knows the *order* of operations: persist, then
analyze, then notify. Controllers stay thin by delegating everything here.
"""

import uuid
from datetime import datetime, timezone

from app.core.exceptions import ContactPersistenceError
from app.logger import get_logger
from app.repositories.contact_repository import ContactRepository
from app.schemas.contact import AIAnalysis, ContactRequest, ContactResponse
from app.services.ai_service import FALLBACK_ANALYSIS, AIService
from app.services.email_service import EmailService
from app.services.metrics_service import MetricsService

logger = get_logger(__name__)


class ContactService:
    """Coordinates repository, AI, and email services for a contact submission."""

    def __init__(
        self,
        repository: ContactRepository,
        ai_service: AIService,
        email_service: EmailService,
        metrics_service: MetricsService,
    ) -> None:
        self._repository = repository
        self._ai_service = ai_service
        self._email_service = email_service
        self._metrics_service = metrics_service

    def submit(self, request: ContactRequest) -> ContactResponse:
        submission_id = str(uuid.uuid4())
        received_at = datetime.now(timezone.utc)

        self._metrics_service.increment("ai_calls")
        analysis = self._ai_service.analyze(request.comment)
        if analysis == FALLBACK_ANALYSIS:
            self._metrics_service.increment("ai_failures")

        self._persist(submission_id, received_at, request, analysis)
        self._send_notifications(request)

        self._metrics_service.increment("successful_requests")
        logger.info("Contact submission %s completed successfully.", submission_id)

        return ContactResponse(id=submission_id, received_at=received_at, analysis=analysis)

    def _persist(
        self, submission_id: str, received_at: datetime, request: ContactRequest, analysis: AIAnalysis
    ) -> None:
        try:
            self._repository.save(
                {
                    "id": submission_id,
                    "received_at": received_at.isoformat(),
                    "name": request.name,
                    "email": request.email,
                    "phone": request.phone,
                    "comment": request.comment,
                    "analysis": analysis.model_dump(),
                }
            )
        except OSError as exc:
            logger.error("Failed to persist contact submission %s: %s", submission_id, exc)
            raise ContactPersistenceError() from exc

    def _send_notifications(self, request: ContactRequest) -> None:
        """Send owner + user emails. Failures are logged but never fail the request."""
        try:
            self._email_service.send_owner_notification(
                name=request.name, email=request.email, phone=request.phone, comment=request.comment
            )
            self._email_service.send_user_confirmation(name=request.name, email=request.email)
        except Exception as exc:  # noqa: BLE001 - email delivery must not break the API
            logger.error("Failed to send notification emails for %s: %s", request.email, exc)
