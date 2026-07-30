"""Sends notification and confirmation emails.

Two implementations share the same EmailService protocol:
- FileEmailService: writes emails to disk, used for local development so the
  project runs with zero external configuration.
- SMTPEmailService: sends real emails via SMTP for production use.

Controllers and ContactService depend only on the EmailService protocol, so
switching backends never touches business logic — see get_email_service().
"""

import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

from app.config import EmailBackend, Settings
from app.logger import get_logger

logger = get_logger(__name__)


class EmailService(Protocol):
    """Contract every email backend must fulfil."""

    def send_owner_notification(self, name: str, email: str, phone: str, comment: str) -> None: ...

    def send_user_confirmation(self, name: str, email: str) -> None: ...


class FileEmailService:
    """Writes emails as plain text files instead of sending them.

    Useful for local development and for this assessment, since it requires
    no SMTP credentials to demonstrate the full contact flow end-to-end.
    """

    def __init__(self, output_dir: Path, owner_email: str) -> None:
        self._output_dir = output_dir
        self._owner_email = owner_email
        self._output_dir.mkdir(parents=True, exist_ok=True)

    def send_owner_notification(self, name: str, email: str, phone: str, comment: str) -> None:
        body = (
            f"To: {self._owner_email}\n"
            f"Subject: New contact form submission from {name}\n\n"
            f"Name: {name}\nEmail: {email}\nPhone: {phone}\n\nComment:\n{comment}\n"
        )
        self._write("owner_notification", body)
        logger.info("Owner notification email written for submission from %s", email)

    def send_user_confirmation(self, name: str, email: str) -> None:
        body = (
            f"To: {email}\n"
            f"Subject: Thanks for reaching out, {name}!\n\n"
            f"Hi {name},\n\nThanks for your message. I'll get back to you soon.\n"
        )
        self._write("user_confirmation", body)
        logger.info("Confirmation email written for %s", email)

    def _write(self, prefix: str, body: str) -> None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        file_path = self._output_dir / f"{timestamp}_{prefix}.txt"
        file_path.write_text(body, encoding="utf-8")


class SMTPEmailService:
    """Sends real emails over SMTP."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str | None,
        password: str | None,
        use_tls: bool,
        owner_email: str,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._owner_email = owner_email

    def send_owner_notification(self, name: str, email: str, phone: str, comment: str) -> None:
        message = EmailMessage()
        message["From"] = self._username or self._owner_email
        message["To"] = self._owner_email
        message["Subject"] = f"New contact form submission from {name}"
        message.set_content(f"Name: {name}\nEmail: {email}\nPhone: {phone}\n\nComment:\n{comment}")
        self._send(message)
        logger.info("Owner notification email sent for submission from %s", email)

    def send_user_confirmation(self, name: str, email: str) -> None:
        message = EmailMessage()
        message["From"] = self._username or self._owner_email
        message["To"] = email
        message["Subject"] = f"Thanks for reaching out, {name}!"
        message.set_content(f"Hi {name},\n\nThanks for your message. I'll get back to you soon.")
        self._send(message)
        logger.info("Confirmation email sent to %s", email)

    def _send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port) as server:
            if self._use_tls:
                server.starttls()
            if self._username and self._password:
                server.login(self._username, self._password)
            server.send_message(message)


def get_email_service(settings: Settings) -> EmailService:
    """Factory that picks the configured EmailService implementation."""
    if settings.email_backend == EmailBackend.SMTP:
        return SMTPEmailService(
            host=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
            owner_email=settings.owner_email,
        )
    return FileEmailService(output_dir=settings.emails_dir, owner_email=settings.owner_email)
