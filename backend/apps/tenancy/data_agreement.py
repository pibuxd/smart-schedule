"""The data processing agreement (GDPR art. 28) between a company and Grafikomat (docs/plan.md, section 64).

The text is a public page of the website, `frontend/src/features/legal/DataAgreement.tsx`. The owner accepts it for the
company when registering it or later in the manager's panel, and one row per company and version says who, when and
for which NIP. The Grafikomat team never accepts for a company.
"""

import re

from ninja.errors import HttpError

from apps.tenancy.models import Company, DataAgreementAcceptance

# The day of the current text, the same as `DATA_AGREEMENT_VERSION` on the website. A new version asks every owner
# again.
CURRENT_VERSION = "2026-12-25"

NIP_WEIGHTS = (6, 5, 7, 2, 3, 4, 5, 6, 7)
WRONG_NIP = "Sprawdź NIP firmy: ma 10 cyfr i co najmniej jedna się nie zgadza."


def normalize_nip(text: str) -> str:
    """The ten digits of a Polish tax number written in any usual way; ValueError with a sentence for the user."""
    digits = re.sub(r"[\s-]", "", text).upper().removeprefix("PL")
    if not digits:
        raise ValueError("Podaj NIP firmy: mówi, kto zawiera umowę powierzenia danych.")
    if not re.fullmatch(r"[0-9]{10}", digits) or digits == "0" * 10:
        raise ValueError(WRONG_NIP)
    check = sum(weight * int(digit) for weight, digit in zip(NIP_WEIGHTS, digits, strict=False)) % 11
    if check != int(digits[9]):
        raise ValueError(WRONG_NIP)
    return digits


def checked_nip(version: str, nip: str) -> str:
    """The NIP when the person accepted the text in force, otherwise an HttpError."""
    if not version:
        raise HttpError(
            400,
            "Zaakceptuj umowę powierzenia danych, żeby założyć firmę. Jeśli jej nie widzisz, odśwież stronę.",
        )
    if version != CURRENT_VERSION:
        raise HttpError(409, "Umowa powierzenia danych ma nową wersję. Odśwież stronę i przeczytaj ją jeszcze raz.")
    try:
        return normalize_nip(nip)
    except ValueError as exc:
        raise HttpError(400, str(exc)) from exc


def accept(company: Company, user, nip: str) -> DataAgreementAcceptance:
    """Save that `user` accepted the current text for the company. A repeated click keeps the first record."""
    acceptance, _ = DataAgreementAcceptance.objects.get_or_create(
        company=company,
        version=CURRENT_VERSION,
        defaults={
            "accepted_by": user,
            "accepted_by_name": user.full_name,
            "company_name": company.name,
            "nip": nip,
        },
    )
    return acceptance


def accepted_companies(company_ids) -> set:
    """Which of these companies have accepted the current text."""
    return set(
        DataAgreementAcceptance.objects.filter(company_id__in=company_ids, version=CURRENT_VERSION).values_list(
            "company_id", flat=True
        )
    )
