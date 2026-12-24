"""Redact identifiers in free text at the provider boundary. Structured bank/phone fields are dropped earlier."""

import re

from apps.tenancy.people_list import is_calendar, replace_numbers

# Routing identifiers can otherwise look like phone number fragments.
_PUBLIC_ID = r"\b[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}\b"
# A bare number of a tool result ("pay":126947.2): phones and accounts are always strings there.
_JSON_NUMBER = r"(?<=[:,\[])-?\d+(?:\.\d+)?(?=[,}\]])"
_BANK = (
    r"(?<!\w)(?:(?i:PL)\d{2}(?:[ -]?\d){24}|[A-Za-z]{2}\d{2}(?:[A-Za-z0-9]{10,30}"
    r"|(?:[ -][A-Za-z0-9]{4}){2,7}(?:[ -][A-Za-z0-9]{1,3})?)"
    r"|\d(?:[ -]?\d){19,33})(?!\w)"
)
_IDENTIFIERS = re.compile(f"(?P<public>{_PUBLIC_ID})|(?P<bank>{_BANK})")
_IDENTIFIERS_IN_JSON = re.compile(f"(?P<public>{_PUBLIC_ID}|{_JSON_NUMBER})|(?P<bank>{_BANK})")


# A phone right after a PESEL ("85010112345 600100200") is no account: accounts come in twos and fours.
_PHONE_GROUP = re.compile(r"(?<!\d)(?:\d{9}|\d{3}[ -]\d{3}[ -]\d{3})(?!\d)")


def _is_account(match: re.Match) -> bool:
    raw = match.group()
    # A row of days ("8 9 10 … 20 lutego") has as many digits as an account.
    return match.lastgroup == "bank" and not is_calendar(raw) and not _PHONE_GROUP.search(raw)


def _redact(text: str, identifiers: re.Pattern, between) -> str:
    out, at = [], 0
    for match in identifiers.finditer(text):
        if match.lastgroup == "bank" and not _is_account(match):
            continue  # read with the text around it
        out += [between(text[at : match.start()]), "[rachunek]" if match.lastgroup == "bank" else match.group()]
        at = match.end()
    return "".join([*out, between(text[at:])])


def redact_accounts(text: str) -> str:
    return _redact(text, _IDENTIFIERS, lambda part: part)


def redact_text(text: str, *, json: bool = False) -> str:
    """`json`: a tool result, whose bare numbers are amounts and counts."""
    return _redact(
        text,
        _IDENTIFIERS_IN_JSON if json else _IDENTIFIERS,
        lambda part: replace_numbers(part, lambda span: "[numer]"),
    )
