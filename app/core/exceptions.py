"""Custom application exceptions.

Controllers never raise HTTPException directly for domain errors — they let
these bubble up and rely on the global exception handlers to translate them
into consistent JSON responses.
"""


class AppError(Exception):
    """Base class for all application-specific errors."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class RateLimitExceededError(AppError):
    """Raised when a client exceeds the allowed request rate."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__("Too many requests. Please try again later.")


class ContactPersistenceError(AppError):
    """Raised when a contact submission cannot be saved to storage."""

    def __init__(self) -> None:
        super().__init__("Failed to save contact submission.")
