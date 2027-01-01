""" "Co nowego" on the admin's start page: the latest events of every company in one list, newest first.

One query for each kind of event. A line says no more than the lists of the admin do: what happened, its state, the name
of the person where the list names them, the company and the location. Never a message, a phone number or a code: the
long texts are not even read."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import groupby
from operator import attrgetter, methodcaller

from django.apps import apps
from django.db.models import JSONField, Q, TextField
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from apps.deletions.admin import KIND_NAMES
from apps.scheduling.models import GenerationRun

LINES = 40
# More rows than lines, because events of one kind in one place are one line: more than the people one list may invite
# (`invitations.MAX_PEOPLE`), or such a list would be all there is to see.
ROWS_PER_KIND = 400
NAMES = 3
NAMELESS = "bez imienia"
EVERY_ROW = Q()

status = methodcaller("get_status_display")


@dataclass(frozen=True)
class Kind:
    model: str
    at: str
    what: str
    related: tuple[str, ...] = ()
    where: Q = EVERY_ROW
    # Read from the row: a person's name, a location, the state in Polish, the company.
    who: Callable = lambda row: ""
    location: Callable = lambda row: None
    state: Callable = lambda row: ""
    company: Callable | None = attrgetter("company")
    failed: Callable = lambda row: False


def _name(user) -> str:
    return (user.full_name or NAMELESS) if user else ""


def _employee(row) -> str:
    return _name(row.employee.membership.user)


KINDS = (
    Kind(
        "tenancy.Company",
        "created_at",
        "Nowa firma",
        related=("created_by",),
        who=lambda row: _name(row.created_by),
        company=lambda row: row,
    ),
    # Without the people a company has only invited (`User.invited_phone`): their invitation is an event of its own.
    Kind("accounts.User", "date_joined", "Nowe konto", where=Q(invited_phone=""), who=_name, company=None),
    Kind(
        "tenancy.Invitation",
        "created_at",
        "Zaproszenie",
        related=("location",),
        location=attrgetter("location"),
        state=status,
    ),
    Kind(
        "tenancy.DataAgreementAcceptance",
        "accepted_at",
        "Umowa powierzenia przyjęta",
        who=attrgetter("accepted_by_name"),
    ),
    Kind(
        "billing.CodeRedemption",
        "redeemed_at",
        "Kod dostępu użyty",
        related=("user",),
        who=lambda row: _name(row.user),
    ),
    Kind(
        "billing.AccessGrant",
        "created_at",
        "Dostęp ustawiony przez zespół",
        related=("granted_by",),
        who=lambda row: _name(row.granted_by),
    ),
    Kind(
        "scheduling.ScheduleVersion",
        "created_at",
        "Nowa wersja grafiku",
        related=("period__location",),
        location=attrgetter("period.location"),
        state=status,
    ),
    Kind(
        "scheduling.ScheduleVersion",
        "published_at",
        "Grafik opublikowany",
        related=("period__location",),
        where=Q(published_at__isnull=False),
        location=attrgetter("period.location"),
    ),
    Kind(
        "scheduling.GenerationRun",
        "created_at",
        "Układanie grafiku nie udało się",
        related=("location", "group"),
        where=Q(status=GenerationRun.Status.FAILED),
        location=lambda row: row.location or row.group,
        failed=lambda row: True,
    ),
    Kind(
        "availability.AvailabilitySubmission",
        "submitted_at",
        "Dyspozycje wysłane",
        related=("employee__membership__user", "period__location"),
        who=_employee,
        location=attrgetter("period.location"),
        state=lambda row: "wpisane przez kierownika" if row.by_manager else "",
    ),
    Kind(
        "availability.TextRequest",
        "created_at",
        "Wiadomość pracownika do asystenta",
        related=("employee__membership__user", "employee__home_location", "period__location"),
        who=_employee,
        location=attrgetter("location"),
        state=status,
    ),
    Kind(
        "assistant.AssistantCommand",
        "created_at",
        "Polecenie kierownika dla asystenta",
        related=("location",),
        location=attrgetter("location"),
        state=status,
        failed=lambda row: row.status == row.Status.FAILED,
    ),
    Kind(
        "worktime.HoursChange",
        "created_at",
        "Inne godziny zmiany",
        related=("employee__membership__user", "location"),
        who=_employee,
        location=attrgetter("location"),
        state=status,
    ),
    # A leave belongs to the person; the manager of their main location decides about it.
    Kind(
        "leave.LeaveRequest",
        "created_at",
        "Urlop",
        related=("employee__membership__user", "employee__home_location"),
        who=_employee,
        location=attrgetter("employee.home_location"),
        state=status,
    ),
    Kind(
        "deletions.Deletion",
        "deleted_at",
        "Usunięto",
        related=("deleted_by", "location"),
        who=lambda row: _name(row.deleted_by),
        location=attrgetter("location"),
        state=lambda row: KIND_NAMES.get(row.kind, row.kind) + (", przywrócone" if row.restored_at else ""),
    ),
    Kind(
        "marketplace.ShiftOffer",
        "created_at",
        "Oddana zmiana",
        related=("offered_by__membership__user", "assignment__shift__location"),
        who=lambda row: _name(row.offered_by.membership.user),
        location=attrgetter("assignment.shift.location"),
        state=status,
    ),
)


@dataclass(frozen=True)
class Event:
    at: datetime
    what: str
    state: str
    failed: bool
    who: str
    company: str
    location: str
    url: str
    # The list this event is on, and how many events this line stands for.
    list_url: str
    count: int = 1

    @property
    def day(self) -> str:
        day, today = timezone.localdate(self.at), timezone.localdate()
        words = {0: "Dzisiaj", 1: "Wczoraj"}.get((today - day).days)
        return words or date_format(day, "l, j E" if day.year == today.year else "l, j E Y").capitalize()

    @property
    def place(self) -> tuple[str, ...]:
        return (self.day, self.what, self.company, self.location)


def latest(site, request) -> list[Event]:
    """The newest events the logged-in account may see: a kind is left out when its list is closed to them."""
    events: list[Event] = []
    # A kind with more rows than were read says nothing about the time before its oldest one, so the list ends there.
    complete_from = None
    for kind in KINDS:
        model = apps.get_model(kind.model)
        if not site.is_registered(model) or not site.get_model_admin(model).has_view_permission(request):
            continue
        rows = _rows(model, kind)
        if len(rows) == ROWS_PER_KIND:
            oldest = getattr(rows[-1], kind.at)
            complete_from = max(oldest, complete_from or oldest)
        events += [_event(site, kind, row) for row in rows]
    events = [event for event in events if complete_from is None or event.at >= complete_from]
    events.sort(key=attrgetter("at"), reverse=True)
    return [_line(list(run)) for _, run in groupby(events, key=attrgetter("place"))][:LINES]


def _rows(model, kind: Kind) -> list:
    related = kind.related if kind.company is None or kind.model == "tenancy.Company" else ("company", *kind.related)
    long_texts = [field.name for field in model._meta.fields if isinstance(field, JSONField | TextField)]
    rows = model._default_manager.filter(kind.where).defer(*long_texts)
    if related:
        rows = rows.select_related(*related)
    return list(rows.order_by(f"-{kind.at}", "-pk")[:ROWS_PER_KIND])


def _event(site, kind: Kind, row) -> Event:
    name = f"admin:{row._meta.app_label}_{row._meta.model_name}"
    location = kind.location(row)
    return Event(
        at=getattr(row, kind.at),
        what=kind.what,
        state=kind.state(row),
        failed=kind.failed(row),
        who=kind.who(row),
        company=str(kind.company(row)) if kind.company else "",
        location=str(location) if location else "",
        url=reverse(f"{name}_change", args=[row.pk], current_app=site.name),
        list_url=reverse(f"{name}_changelist", current_app=site.name),
    )


def _line(run: list[Event]) -> Event:
    """Events of one kind that came one after another in one place, as one line with the time of the newest."""
    newest = run[0]
    if len(run) == 1:
        return newest
    names = list(dict.fromkeys(event.who for event in run if event.who))
    return replace(
        newest,
        count=len(run),
        who=", ".join(names[:NAMES]) + (" i inni" if len(names) > NAMES else ""),
        state=newest.state if len({event.state for event in run}) == 1 else "",
        failed=any(event.failed for event in run),
    )
