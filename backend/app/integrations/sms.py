"""Sending SMS. Pick the backend with SMS_BACKEND in .env:

- console (development): prints the SMS in the terminal, nothing is sent.
- arkesel (production default): https://arkesel.com, set ARKESEL_API_KEY and SMS_SENDER_ID.
- hubtel: https://hubtel.com, set HUBTEL_CLIENT_ID / HUBTEL_CLIENT_SECRET. Swap by changing SMS_BACKEND.
- memory (tests): keeps messages in a list.

Ghana phone numbers are stored and sent in international form without "+": 233XXXXXXXXX.
"""

import logging
import re
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import get_settings

log = logging.getLogger("app.sms")
SMS_MAX = 160  # one SMS "segment"; longer messages cost more


def normalize_ghana_phone(raw: str | None) -> str | None:
    """'024 123 4567' / '0241234567' / '+233 24 123 4567' / '233241234567' -> '233241234567'.
    Returns None if it isn't a valid Ghana mobile number (10 digits starting 02x/05x locally)."""
    if not raw:
        return None
    digits = re.sub(r"[\s\-().]", "", raw.strip())
    if digits.startswith("+"):
        digits = digits[1:]
    if not digits.isdigit():
        return None
    if digits.startswith("00233"):
        digits = digits[2:]
    if len(digits) == 10 and digits.startswith("0"):
        digits = "233" + digits[1:]
    elif len(digits) == 9:
        digits = "233" + digits
    if len(digits) == 12 and digits.startswith("233") and digits[3] in "25":
        return digits
    return None


def fit_sms(text: str) -> str:
    return text if len(text) <= SMS_MAX else text[: SMS_MAX - 1] + "…"


@dataclass(frozen=True)
class Sms:
    to: str  # 233XXXXXXXXX
    text: str


class SmsBackend(Protocol):
    def send(self, sms: Sms) -> None: ...


class ConsoleSmsBackend:
    def send(self, sms: Sms) -> None:
        print(f"\n---- SMS (console, not really sent) to {sms.to} ----\n{sms.text}\n----\n", flush=True)
        log.info("sms (console)", extra={"extra_fields": {"to": sms.to}})


class MemorySmsBackend:
    outbox: list[Sms] = []

    def send(self, sms: Sms) -> None:
        self.outbox.append(sms)


class ArkeselSmsBackend:
    def send(self, sms: Sms) -> None:
        s = get_settings()
        r = httpx.post(
            "https://sms.arkesel.com/api/v2/sms/send",
            headers={"api-key": s.arkesel_api_key},
            json={"sender": s.sms_sender_id, "message": sms.text, "recipients": [sms.to]},
            timeout=15,
        )
        r.raise_for_status()


class HubtelSmsBackend:
    def send(self, sms: Sms) -> None:
        s = get_settings()
        r = httpx.get(
            "https://smsc.hubtel.com/v1/messages/send",
            params={
                "clientid": s.hubtel_client_id,
                "clientsecret": s.hubtel_client_secret,
                "from": s.sms_sender_id,
                "to": sms.to,
                "content": sms.text,
            },
            timeout=15,
        )
        r.raise_for_status()


def get_sms_backend() -> SmsBackend:
    return {
        "arkesel": ArkeselSmsBackend,
        "hubtel": HubtelSmsBackend,
        "memory": MemorySmsBackend,
    }.get(get_settings().sms_backend, ConsoleSmsBackend)()
