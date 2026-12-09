import pytest

import app.controllers.admin_controller as admin_controller
import app.controllers.auth_controller as auth_controller
import app.utils.email_service as email_service_mod
from app.utils.email_service import (
    EmailService,
    compose_application_accepted_email,
    compose_application_rejected_email,
    compose_reset_password_email,
)


class FakeEmailService(EmailService):
    """In-memory email service recording all outbound messages without SMTP."""

    def __init__(self):
        self.outbox: list[dict] = []

    def send_reset_password(self, email: str, reset_link: str) -> None:
        subject, text, html = compose_reset_password_email(reset_link)
        self.outbox.append(
            {
                "kind": "reset_password",
                "to": email,
                "subject": subject,
                "text": text,
                "html": html,
                "reset_link": reset_link,
            }
        )

    def send_application_accepted(self, email: str, name: str) -> None:
        subject, text, html = compose_application_accepted_email(name)
        self.outbox.append(
            {
                "kind": "application_accepted",
                "to": email,
                "name": name,
                "subject": subject,
                "text": text,
                "html": html,
            }
        )

    def send_application_rejected(self, email: str, name: str, reason: str | None = None) -> None:
        subject, text, html = compose_application_rejected_email(name, reason)
        self.outbox.append(
            {
                "kind": "application_rejected",
                "to": email,
                "name": name,
                "reason": reason,
                "subject": subject,
                "text": text,
                "html": html,
            }
        )

    def send_email(self, to, subject, text, html=None, cc=None, bcc=None) -> None:
        self.outbox.append(
            {
                "kind": "generic",
                "to": to,
                "subject": subject,
                "text": text,
                "html": html,
                "cc": cc,
                "bcc": bcc,
            }
        )


@pytest.fixture(scope="function")
def mock_email_service(monkeypatch):
    """Patch get_email_service across utils and controllers with FakeEmailService."""
    service = FakeEmailService()
    monkeypatch.setattr(email_service_mod, "get_email_service", lambda: service)
    monkeypatch.setattr(auth_controller, "get_email_service", lambda: service)
    monkeypatch.setattr(admin_controller, "get_email_service", lambda: service)
    return service
