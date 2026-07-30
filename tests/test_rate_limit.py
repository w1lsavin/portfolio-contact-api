"""Tests that the rate limiter kicks in after the configured request count."""

from app.config import get_settings


def test_requests_within_limit_succeed(client, valid_payload):
    settings = get_settings()
    for _ in range(settings.rate_limit_requests):
        response = client.post("/api/contact", json=valid_payload)
        assert response.status_code == 200


def test_exceeding_limit_returns_429(client, valid_payload):
    settings = get_settings()
    for _ in range(settings.rate_limit_requests):
        client.post("/api/contact", json=valid_payload)

    response = client.post("/api/contact", json=valid_payload)

    assert response.status_code == 429
    body = response.json()
    assert body["error"] == "RATE_LIMIT_EXCEEDED"
    assert "Retry-After" in response.headers


def test_health_endpoint_is_not_rate_limited(client):
    settings = get_settings()
    for _ in range(settings.rate_limit_requests + 5):
        response = client.get("/api/health")
        assert response.status_code == 200
