"""Changes of rates and supplements in "Historia zmian": the old and the new amount, and from which day. A deleted rate
or supplement that is restored ("Usunięte", docs/plan.md 87) is such a change too."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal

from django.db.models import F, Q

from apps.history.services import change, record
from apps.pay.models import PaySupplement, PersonalRate, PositionRate
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.context import TenantContext

RATE = "Stawka za godzinę"
DAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")


def money(value: Decimal) -> str:
    return f"{value:.2f} zł".replace(".", ",")


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


@contextmanager
def tracked_rate(
    ctx: TenantContext, position: Position, since: date | None, employee: EmployeeProfile | None = None
) -> Iterator[None]:
    """Record what the block does to the rate that counts on the day `since` (None = from the start): the position's,
    or with `employee` the person's own. Call it inside the transaction."""
    with rate_change(ctx.company.pk, ctx.user, position, since, employee):
        yield


@contextmanager
def rate_change(
    company_id, user, position: Position, since: date | None, employee: EmployeeProfile | None = None
) -> Iterator[None]:
    """`tracked_rate` for code that has no `TenantContext` and has checked the person's rights itself (restoring a
    deleted rate, `deletions/rates.py`)."""

    def counts() -> str:
        own = PersonalRate.objects.for_company(company_id).filter(employee=employee)
        rows = own if employee else PositionRate.objects.for_company(company_id)
        started = Q(valid_from__isnull=True) | (Q(valid_from__lte=since) if since else Q())
        step = rows.filter(started, position=position).order_by(F("valid_from").desc(nulls_last=True)).first()
        if step is not None and step.hourly_rate is not None:
            return money(step.hourly_rate)
        return "taka jak na stanowisku" if employee else "bez stawki"

    # Two people changing one rate go one after the other, so each record has the amount that really counted before.
    Position.objects.for_company(company_id).select_for_update(no_key=True).get(pk=position.pk)
    before = counts()
    yield
    after = counts()
    if before != after:
        record(
            "personal_rate" if employee else "position_rate",
            company_id=company_id,
            user=user,
            location=position.location,
            employee=employee,
            facts={"position": position.name, "since": _iso(since)},
            changes=[change(RATE, before, after)],
        )


def terms(s: PaySupplement) -> str:
    """ "+6,00 zł za godzinę, 22:00–06:00, codziennie, wszystkie stanowiska" """
    amount = (
        f"+{s.value.normalize():f}% stawki".replace(".", ",")
        if s.kind == "percent"
        else f"+{money(s.value)} za godzinę"
    )
    hours = "cały dzień" if s.start_time == s.end_time else f"{s.start_time:%H:%M}–{s.end_time:%H:%M}"
    days = s.weekday_list()
    when = "codziennie" if len(days) == 7 else ", ".join(DAYS[day] for day in days)
    who = "wszystkie stanowiska" if s.all_positions else ", ".join(sorted(p.name for p in s.positions.all()))
    return f"{amount}, {hours}, {when}, {who or 'żadne stanowisko'}"


def supplement(ctx: TenantContext, location, name: str, since: date | None, *changes: tuple[str, str, str]) -> None:
    """Record a new, changed or ended supplement: (what, before, after), only what really differs."""
    real = [change(*entry) for entry in changes if entry[1] != entry[2]]
    if real:
        record(
            "supplement",
            company_id=ctx.company.pk,
            user=ctx.user,
            location=location,
            facts={"name": name, "since": _iso(since)},
            changes=real,
        )


def supplement_back(supplement: PaySupplement, user, was: str, since: date | None) -> None:
    """A deleted supplement, or one that was ended from a day, counts again ("Przywróć"). `was`: "usunięty" or
    "zakończony", as its record said."""
    record(
        "supplement",
        company_id=supplement.company_id,
        user=user,
        location=supplement.location,
        facts={"name": supplement.name, "since": _iso(since)},
        changes=[change("Dodatek", was, terms(supplement))],
    )
