"""Redact identifiers in free text at the provider boundary. Structured bank/phone fields are dropped earlier."""

import re

from apps.tenancy.people_list import DATE_LIKE, PHONE_LIKE

# Preserve routing identifiers and calendar dates, which can otherwise look like phone number fragments.
_PUBLIC_ID = r"\b[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}\b"
_BANK = (
    r"(?<!\w)(?:(?i:PL)\d{2}(?:[ -]?\d){24}|[A-Za-z]{2}\d{2}(?:[A-Za-z0-9]{10,30}"
    r"|(?:[ -][A-Za-z0-9]{4}){2,7}(?:[ -][A-Za-z0-9]{1,3})?)"
    r"|\d(?:[ -]?\d){19,33})(?!\w)"
)
_IDENTIFIERS = re.compile(
    f"(?P<public>{_PUBLIC_ID}|{DATE_LIKE.pattern})|(?P<bank>{_BANK})|(?P<phone>{PHONE_LIKE.pattern})"
)


def redact_accounts(text: str) -> str:
    return _IDENTIFIERS.sub(lambda m: "[rachunek]" if m.lastgroup == "bank" else m.group(), text)


def redact_text(text: str) -> str:
    def replacement(match: re.Match) -> str:
        if match.lastgroup == "public":
            return match.group()
        return "[rachunek]" if match.lastgroup == "bank" else "[numer]"

    return _IDENTIFIERS.sub(replacement, text)
