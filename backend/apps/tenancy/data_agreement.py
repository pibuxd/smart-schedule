"""The data processing agreement (GDPR art. 28) between a company and Grafikomat (docs/plan.md, section 66).

The text is a public page of the website, `frontend/src/features/legal/DataAgreement.tsx`. The owner accepts it for the
company when registering it or later in the manager's panel, and one row per company and version says who and when.
The Grafikomat team never accepts for a company.
"""

from ninja.errors import HttpError

from apps.tenancy.models import Company, DataAgreementAcceptance

# The day of the current text, the same as `DATA_AGREEMENT_VERSION` on the website. A new version asks every owner
# again.
CURRENT_VERSION = "2026-12-26"


def check_version(version: str) -> None:
    """An HttpError unless the person accepted the text in force."""
    if not version:
        raise HttpError(
            400,
            "Zaakceptuj umowę powierzenia danych, żeby założyć firmę. Jeśli jej nie widzisz, odśwież stronę.",
        )
    if version != CURRENT_VERSION:
        raise HttpError(409, "Umowa powierzenia danych ma nową wersję. Odśwież stronę i przeczytaj ją jeszcze raz.")


def accept(company: Company, user) -> DataAgreementAcceptance:
    """Save that `user` accepted the current text for the company. A repeated click keeps the first record."""
    acceptance, _ = DataAgreementAcceptance.objects.get_or_create(
        company=company,
        version=CURRENT_VERSION,
        defaults={
            "accepted_by": user,
            "accepted_by_name": user.full_name,
            "company_name": company.name,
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
