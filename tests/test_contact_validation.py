"""Unit tests for the ContactRequest schema — no app/client needed here."""

import pytest
from pydantic import ValidationError

from app.schemas.contact import ContactRequest


def test_valid_payload_is_accepted(valid_payload):
    contact = ContactRequest(**valid_payload)
    assert contact.name == "Jane Doe"
    assert contact.email == "jane.doe@example.com"


def test_name_is_trimmed(valid_payload):
    valid_payload["name"] = "  Jane Doe  "
    contact = ContactRequest(**valid_payload)
    assert contact.name == "Jane Doe"


@pytest.mark.parametrize("missing_field", ["name", "phone", "email", "comment"])
def test_missing_required_field_is_rejected(valid_payload, missing_field):
    del valid_payload[missing_field]
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)


def test_invalid_email_is_rejected(valid_payload):
    valid_payload["email"] = "not-an-email"
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)


@pytest.mark.parametrize(
    "bad_phone",
    [
        "abc",
        "123",
        "555-CALL-NOW-PLEASE-NOW",
        "-------",  # separators only, no digits — previously passed incorrectly
        "+       ",  # plus + spaces, no digits — previously passed incorrectly
    ],
)
def test_invalid_phone_is_rejected(valid_payload, bad_phone):
    valid_payload["phone"] = bad_phone
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)


def test_comment_too_short_is_rejected(valid_payload):
    valid_payload["comment"] = "short"
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)


def test_blank_name_is_rejected(valid_payload):
    valid_payload["name"] = "   "
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)


@pytest.mark.parametrize("injected_name", ["Jane\r\nBcc: attacker@evil.com", "Jane\nX-Injected: true"])
def test_name_with_control_characters_is_rejected(valid_payload, injected_name):
    """Guards against email header injection — name is interpolated into an
    email Subject header, so line breaks must never be allowed through."""
    valid_payload["name"] = injected_name
    with pytest.raises(ValidationError):
        ContactRequest(**valid_payload)
