"""Shared pytest fixtures.

Uses temp directories for storage and a fake AI/email service so tests never
hit the network or leave artifacts behind.
"""

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.repositories.contact_repository import ContactRepository
from app.schemas.contact import AIAnalysis, Category, Sentiment
from app.services.contact_service import ContactService
from app.services.metrics_service import MetricsService


class FakeAIService:
    def analyze(self, comment: str) -> AIAnalysis:
        return AIAnalysis(sentiment=Sentiment.POSITIVE, category=Category.QUESTION, summary="Test summary.")


class FakeEmailService:
    def __init__(self) -> None:
        self.sent_owner_notifications: list[str] = []
        self.sent_confirmations: list[str] = []

    def send_owner_notification(self, name: str, email: str, phone: str, comment: str) -> None:
        self.sent_owner_notifications.append(email)

    def send_user_confirmation(self, name: str, email: str) -> None:
        self.sent_confirmations.append(email)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()

    from app.main import create_app

    app = create_app()

    settings = get_settings()
    settings.data_dir = tmp_path
    settings.logs_dir = tmp_path / "logs"

    # Entering the TestClient context triggers the app's lifespan (startup),
    # which builds its own services — so we swap in fakes *after* that runs.
    with TestClient(app) as test_client:
        repository = ContactRepository(storage_path=tmp_path / "contacts.json")
        metrics_service = MetricsService(storage_path=tmp_path / "metrics.json")
        fake_email_service = FakeEmailService()

        app.state.contact_service = ContactService(
            repository=repository,
            ai_service=FakeAIService(),
            email_service=fake_email_service,
            metrics_service=metrics_service,
        )
        app.state.metrics_service = metrics_service
        test_client.fake_email_service = fake_email_service

        yield test_client

    get_settings.cache_clear()


@pytest.fixture
def valid_payload():
    return {
        "name": "Jane Doe",
        "phone": "+1 555 123 4567",
        "email": "jane.doe@example.com",
        "comment": "Hi, I'd love to know if you're available for freelance work in Q3.",
    }
