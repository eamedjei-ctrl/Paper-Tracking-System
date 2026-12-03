"""Sending email. Pick the backend with EMAIL_BACKEND in .env:

- console (development): prints the whole email in the terminal (the worker's terminal when a
  worker runs it). Nothing is really sent, but links (invitations, password resets) are visible.
- resend (production): https://resend.com, set RESEND_API_KEY.
- smtp (production): any mail server (Gmail, Zoho, your host...), set SMTP_HOST/PORT/USERNAME/PASSWORD.
- memory (tests): keeps the emails in a Python list, so tests can check them.

Emails are built from Jinja2 templates in app/templates/email/: an HTML version and a plain-text
version of each (some email apps only show text). Every email shows the organization's name
(and logo, if it has one).
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from pathlib import Path
from typing import Protocol

import httpx

from app.core.config import get_settings

log = logging.getLogger("app.email")
TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "email"

# Subject line of each email (may use the same {placeholders} as the templates).
SUBJECTS = {
    "welcome": "Welcome to Paper Tracker, {user_name}",
    "invitation": "You're invited to join {org_name} on Paper Tracker",
    "password_reset": "Reset your Paper Tracker password",
    "document_sent": "{tracking_number}: {title} was sent to you",
    "transfer_acknowledged": "{tracking_number}: receipt confirmed",
    "transfer_rejected": "{tracking_number}: transfer rejected",
    "transfer_cancelled": "{tracking_number}: transfer cancelled",
    "overdue": "Overdue: {tracking_number} {title}",
    "unacknowledged_reminder": "Please confirm receipt of {tracking_number}",
    "weekly_summary": "{org_name}: your weekly document summary",
}


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    html: str
    text: str


def render(template: str, context: dict) -> Email:
    """Build the email `template` (e.g. "document_sent") for context["to"]."""
    from jinja2 import Environment, FileSystemLoader, select_autoescape  # only needed when sending

    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    ctx = {"app_url": get_settings().frontend_url, "org_logo_url": None, **context}
    return Email(
        to=context["to"],
        subject=SUBJECTS[template].format_map(_Blank(ctx)),
        html=env.get_template(f"{template}.html").render(ctx),
        text=env.get_template(f"{template}.txt").render(ctx),
    )


class _Blank(dict):
    def __missing__(self, key):  # a missing {placeholder} becomes "" instead of crashing
        return ""


class EmailBackend(Protocol):
    def send(self, email: Email) -> None: ...


class ConsoleEmailBackend:
    def send(self, email: Email) -> None:
        line = "=" * 70
        header = f"EMAIL (console, not really sent)\nTo: {email.to}\nSubject: {email.subject}"
        print(f"\n{line}\n{header}\n\n{email.text}\n{line}\n", flush=True)
        log.info("email (console)", extra={"extra_fields": {"to": email.to, "subject": email.subject}})


class MemoryEmailBackend:
    """For tests: remembers every email in `outbox`."""

    outbox: list[Email] = []

    def send(self, email: Email) -> None:
        self.outbox.append(email)


class ResendEmailBackend:
    def __init__(self, api_key: str, sender: str):
        self.api_key, self.sender = api_key, sender

    def send(self, email: Email) -> None:
        r = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "from": self.sender,
                "to": [email.to],
                "subject": email.subject,
                "html": email.html,
                "text": email.text,
            },
            timeout=15,
        )
        r.raise_for_status()  # an error makes the job fail -> the worker retries it


class SmtpEmailBackend:
    def send(self, email: Email) -> None:
        s = get_settings()
        msg = MimeMessage()
        msg["From"], msg["To"], msg["Subject"] = s.email_from, email.to, email.subject
        msg.set_content(email.text)
        msg.add_alternative(email.html, subtype="html")
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_use_tls:
                smtp.starttls()
            if s.smtp_username:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(msg)


def get_email_backend() -> EmailBackend:
    s = get_settings()
    return {
        "resend": lambda: ResendEmailBackend(s.resend_api_key, s.email_from),
        "smtp": SmtpEmailBackend,
        "memory": MemoryEmailBackend,
    }.get(s.email_backend, ConsoleEmailBackend)()


def send_email(template: str, context: dict) -> None:
    """Render and send one email right now. Usually called by the worker (see app/workers/jobs.py)."""
    get_email_backend().send(render(template, context))
