"""Integration tests for the Contact API endpoints, using the fake services
wired up in conftest.py."""


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_submit_contact_success(client, valid_payload):
    response = client.post("/api/contact", json=valid_payload)

    assert response.status_code == 200
    body = response.json()
    assert body["analysis"]["sentiment"] == "positive"
    assert body["analysis"]["category"] == "question"
    assert "id" in body

    assert client.fake_email_service.sent_owner_notifications == [valid_payload["email"]]
    assert client.fake_email_service.sent_confirmations == [valid_payload["email"]]


def test_submit_contact_missing_field_returns_422(client, valid_payload):
    del valid_payload["email"]
    response = client.post("/api/contact", json=valid_payload)

    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "VALIDATION_ERROR"
    assert "email" in body["details"]


def test_submit_contact_invalid_email_returns_422(client, valid_payload):
    valid_payload["email"] = "not-an-email"
    response = client.post("/api/contact", json=valid_payload)
    assert response.status_code == 422


def test_metrics_reflect_successful_submission(client, valid_payload):
    client.post("/api/contact", json=valid_payload)

    response = client.get("/api/metrics")
    assert response.status_code == 200
    body = response.json()
    assert body["total_requests"] >= 1
    assert body["successful_requests"] >= 1


def test_metrics_reflect_validation_error(client, valid_payload):
    del valid_payload["comment"]
    client.post("/api/contact", json=valid_payload)

    response = client.get("/api/metrics")
    assert response.json()["validation_errors"] >= 1


def test_unknown_route_returns_consistent_error_shape(client):
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "HTTP_ERROR"
    assert "message" in body
