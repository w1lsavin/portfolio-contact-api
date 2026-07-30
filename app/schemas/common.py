"""Generic response schemas reused across endpoints."""

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Standard shape for every error returned by the API."""

    error: str = Field(..., description="Machine-readable error code.", examples=["VALIDATION_ERROR"])
    message: str = Field(..., description="Human-readable explanation of the error.")
    details: dict | None = Field(
        default=None,
        description="Optional extra context, e.g. field-level validation errors.",
    )


class HealthResponse(BaseModel):
    """Response for GET /api/health."""

    status: str = Field(default="ok", examples=["ok"])


class MetricsResponse(BaseModel):
    """Response for GET /api/metrics."""

    total_requests: int = Field(..., description="Total contact submissions received.")
    successful_requests: int = Field(..., description="Submissions processed successfully.")
    validation_errors: int = Field(..., description="Submissions rejected due to invalid input.")
    ai_calls: int = Field(..., description="Number of AI analysis calls attempted.")
    ai_failures: int = Field(..., description="Number of AI analysis calls that fell back.")
