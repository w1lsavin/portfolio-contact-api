"""Request and response schemas for the Contact API."""

import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, EmailStr, Field, field_validator

PHONE_PATTERN = re.compile(r"^(?=.*\d)\+?[0-9\s\-()]{7,20}$")


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    UNKNOWN = "unknown"


class Category(str, Enum):
    QUESTION = "question"
    JOB_OFFER = "job_offer"
    COLLABORATION = "collaboration"
    FEEDBACK = "feedback"
    SPAM = "spam"
    OTHER = "other"


class ContactRequest(BaseModel):
    """Payload submitted through the portfolio's contact form."""

    name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Full name of the person reaching out.",
        examples=["Jane Doe"],
    )
    phone: str = Field(
        ...,
        description="Contact phone number, digits with optional +, spaces, dashes or parentheses.",
        examples=["+1 555 123 4567"],
    )
    email: EmailStr = Field(
        ...,
        description="A valid, reachable email address.",
        examples=["jane.doe@example.com"],
    )
    comment: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="The message body. Analyzed by the AI service for sentiment and category.",
        examples=["Hi, I'd love to know if you're available for freelance work in Q3."],
    )

    @field_validator("name", "comment", mode="before")
    @classmethod
    def strip_whitespace(cls, value: str) -> str:
        if isinstance(value, str):
            value = value.strip()
        return value

    @field_validator("name")
    @classmethod
    def name_must_not_contain_control_characters(cls, value: str) -> str:
        # `name` is interpolated into an email Subject header (see EmailService).
        # Rejecting CR/LF/NUL here prevents header injection regardless of how
        # the underlying email library handles them.
        if any(char in value for char in ("\r", "\n", "\0")):
            raise ValueError("Name cannot contain line breaks or control characters.")
        return value

    @field_validator("phone")
    @classmethod
    def phone_must_be_valid(cls, value: str) -> str:
        cleaned = value.strip()
        if not PHONE_PATTERN.match(cleaned):
            raise ValueError(
                "Phone number must be 7-20 characters and may only contain digits, "
                "spaces, dashes, parentheses, and an optional leading '+'."
            )
        return cleaned


class AIAnalysis(BaseModel):
    """Result of analyzing the comment with the AI service."""

    sentiment: Sentiment = Field(..., description="Overall tone of the message.")
    category: Category = Field(..., description="Best-fit category for the message.")
    summary: str = Field(..., max_length=300, description="One-sentence summary of the message.")


class ContactResponse(BaseModel):
    """Response returned after a contact submission is successfully processed."""

    id: str = Field(..., description="Unique identifier assigned to this submission.")
    received_at: datetime = Field(..., description="UTC timestamp of when the submission was received.")
    analysis: AIAnalysis = Field(..., description="AI-generated analysis of the comment.")
    message: str = Field(
        default="Thank you for reaching out. A confirmation email has been sent.",
        description="Human-readable confirmation message.",
    )
