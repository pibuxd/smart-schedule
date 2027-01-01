"""The employee's "Kiedy mogę" screen: availability for a period, weekly repeats, copying, requests in words.

Every endpoint works on the logged-in person's own employee profile in one company (`company_id`).
The calendar (`/me/calendar`) is always open: days can be marked ahead of time, also before the manager asks.
Only past days and days of a period whose schedule is already arranged are closed.
"""

from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja import Field, Router, Schema
from ninja.errors import HttpError
from ninja.responses import Status

from apps.assistant import giveaway, leave_asking, llm, marking, takeover
from apps.assistant.context import MAX_CONVERSATION
from apps.assistant.services import may_be_read, queue_request
from apps.availability.models import (
    AvailabilityDay,
    AvailabilityPattern,
    AvailabilityState,
    AvailabilitySubmission,
    TextRequest,
)
from apps.core import native
from apps.core.names import by_surname
from apps.core.schemas import ErrorOut
from apps.leave import services as leave
from apps.leave.schemas import MyLeaveOut, my_leave_out
from apps.notifications.services import notify, tell_managers_of_request
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing.me import employee_context
from apps.staffing.models import EmployeeProfile, works_in_q
from apps.staffing.removal import lock_person
from apps.tenancy.context import TenantContext, context_for
from apps.tenancy.models import Location

router = Router(tags=["availability"])

StateName = Literal["cannot", "neutral", "prefer"]
PeriodStatusName = Literal["collecting", "draft", "published"]
RequestStatusName = Literal["new", "interpreted", "needs_manager", "rejected", "answered", "superseded"]

# "Repeat every week until ..." reaches at most this far ahead.
MAX_REPEAT_DAYS = 366
CLOSED = "Termin zaznaczania dla tego okresu minął. Jeśli coś się zmieniło, powiedz kierownikowi."
# The always-open calendar: how far ahead days can be marked and how many days one request may cover.
MAX_AHEAD_DAYS = 366
MAX_CALENDAR_DAYS = 62
ARRANGED = "Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi."


class AvailabilityPeriodOut(Schema):
    id: UUID
    location_name: str
    start: date
    end: date
    status: PeriodStatusName
    # Last day to mark availability (the location's setting: days before the period starts).
    deadline: date
    editable: bool
    # True when text requests are also read by the assistant (an outside AI service); the screen says so.
    assistant_reads: bool


class AvailabilityDayOut(Schema):
    date: date
    state: StateName
    # Optional hours: with "cannot" they say when; with "neutral"/"prefer" they mean "only then".
    # An end at or before the start means the next morning.
    from_time: time | None = None
    to_time: time | None = None
    # A second window ("lub"); `one_shift` ("albo"): at most one shift that day, in one of the windows.
    from_time_2: time | None = None
    to_time_2: time | None = None
    one_shift: bool = False


class MyAvailabilityOut(Schema):
    # None when the manager has not opened a period yet.
    period: AvailabilityPeriodOut | None
    days: list[AvailabilityDayOut]
    submitted_at: datetime | None
    # The manager entered them for me: nothing to send ("Kierownik wpisał Twoje dyspozycje").
    submitted_by_manager: bool = False
    # The assistant (an outside AI service) also reads requests: the request form must say so.
    assistant_reads: bool = False
    # Without a period open now: the month a chat opened from any screen is about (its first day), the first one
    # whose schedule is not out yet.
    request_month: date


class MyCalendarOut(Schema):
    start: date
    end: date
    days: list[AvailabilityDayOut]
    # Days of this range that cannot be changed: past days and days whose schedule is already arranged.
    locked: list[date]
    # Of `locked`: days the manager has arranged but not published yet (a draft): "Mój grafik" does not show them.
    unpublished: list[date] = Field(default_factory=list)
    # The nearest period the manager is collecting availability for (None: no request is open now).
    period: AvailabilityPeriodOut | None
    submitted_at: datetime | None
    # The manager entered them for me: nothing to send ("Kierownik wpisał Twoje dyspozycje").
    submitted_by_manager: bool = False
    # My locations, the main one first: with more than one the screen says that availability is shared by all.
    location_names: list[str]
    # Days of this range on which marking "nie mogę" brings the question "czy to urlop?" (nobody has asked me for
    # availability for them yet).
    leave_askable: list[date] = Field(default_factory=list)
    # My leaves that are not over, also outside this range. Days of a waiting or approved one do not change until I
    # withdraw it.
    leaves: list[MyLeaveOut] = Field(default_factory=list)
    # False when my leave is approved at once: I manage my main location, or it approves leaves automatically (and
    # nobody has refused me one on the days of `leave_askable`).
    leave_needs_approval: bool = True


class CalendarIn(Schema):
    company_id: UUID
    days: list["DayIn"] = Field(min_length=1, max_length=62)


class DayIn(Schema):
    date: date
    state: StateName
    from_time: time | None = None
    to_time: time | None = None
    from_time_2: time | None = None
    to_time_2: time | None = None
    one_shift: bool = False


class AvailabilityIn(Schema):
    company_id: UUID
    period_id: UUID
    days: list[DayIn] = Field(min_length=1, max_length=62)


class PeriodRefIn(Schema):
    company_id: UUID
    period_id: UUID


class PatternIn(Schema):
    company_id: UUID
    period_id: UUID
    weekdays: list[int] = Field(min_length=1, max_length=7)  # 0 = Monday
    state: StateName
    repeat_until: date


class RequestIn(Schema):
    client_message_id: UUID | None = None
    company_id: UUID
    # The period the manager asked for, or (with no period) any day of the month the request is about.
    period_id: UUID | None = None
    month: date | None = None
    text: str = Field(min_length=1, max_length=1000)


class RequestChangeIn(Schema):
    # New wording (read again by the assistant), or `understood: false` = "that is not what I meant".
    text: str | None = Field(default=None, min_length=1, max_length=1000)
    understood: bool | None = None
    # "Na stałe" (true) or "Tylko ten okres" (false): only while the request's own period (month) is open.
    lasting: bool | None = None


class RequestEndIn(Schema):
    """End my lasting request from a later period (or month with no period yet) on, or bring it back there."""

    company_id: UUID
    period_id: UUID | None = None
    month: date | None = None
    # false = "Przywróć": take back my own ending from exactly this period (month).
    ended: bool = True


EndedByName = Literal["", "employee", "manager"]


class HoursProposalOut(Schema):
    """A report of other hours of my published shift, prepared by the assistant (nothing is sent by itself)."""

    # My published shift now (None: the schedule changed and I no longer have it: nothing to send).
    assignment_id: UUID | None
    date: date
    start_time: str
    end_time: str
    planned_start_time: str
    planned_end_time: str
    # Minutes more (+) or less (−) than the schedule.
    difference_minutes: int
    location_name: str
    position_name: str
    reason: str
    # The report sent from this message: its status; None = not sent yet.
    sent_status: Literal["pending", "approved", "rejected", "cancelled", "replaced", "expired"] | None


class ShiftToGiveOut(Schema):
    """My published shift I asked the assistant to give away (only "Oddaj zmianę" does it)."""

    # My shift now, for `POST /me/shifts/{id}/offer` (None: I no longer have it).
    assignment_id: UUID | None
    date: date
    start_time: str
    end_time: str
    location_name: str
    position_name: str
    # The location's rule "bez zatwierdzania": whoever takes it has it at once.
    at_once: bool
    # None = it can be given away; open = nobody yet, claimed = someone wants it, given = someone took it over,
    # started = too late, gone = the schedule changed and it is not mine.
    status: Literal["open", "claimed", "given", "started", "gone"] | None


class ShiftToTakeOut(Schema):
    """A given-away shift I asked the assistant for (only "Weź zmianę" takes it: `POST /offers/{id}/claim`)."""

    offer_id: UUID
    date: date
    start_time: str
    end_time: str
    location_name: str
    position_name: str
    offered_by_name: str
    # The location's rule "bez zatwierdzania": it is mine at once.
    at_once: bool
    # None = I can take it; waiting = the manager decides, mine = I have it, rejected = the manager said no,
    # started = too late, gone = somebody else has it or it is no longer given away.
    status: Literal["waiting", "mine", "rejected", "started", "gone"] | None


class CalendarMarksOut(Schema):
    """Days I asked the assistant to mark (only "Zapisz w kalendarzu" does it: `PUT /me/calendar` with `days`)."""

    days: list["DayIn"]  # what is still to save; empty when nothing can be saved any more
    lines: list[str]  # the same in words: "pt. 08.01, pt. 15.01: „mogę” tylko 6:00–14:00"
    # None = they can be saved; done = the calendar shows it, closed = the schedule for these days is arranged or
    # they have passed, expired = the message is older than a day.
    status: Literal["done", "closed", "expired"] | None


class LeaveAskOut(Schema):
    """A leave I asked the assistant for. Only "Poproś o urlop" asks: `PUT /me/calendar` with `mark` (when there
    is anything in it), then `POST /me/leaves` with `days`, as "Kiedy mogę" does."""

    # While `status` is None: the days the button asks for. Later: the days the message was about.
    days: list[date]
    # Of `days`, the ones my calendar does not show as "nie mogę" yet.
    mark: list["DayIn"]
    # False when the leave is approved at once ("Zapisz urlop"): I manage my main location, or it approves leaves
    # automatically.
    needs_approval: bool
    # None = it can be asked for; done = a leave for these days was asked for since the message; closed = the days
    # have passed, their schedule is arranged or the manager has asked for availability meanwhile; expired = the
    # message is older than a day.
    status: Literal["done", "closed", "expired"] | None


class WindowOut(Schema):
    start: str  # "HH:MM"
    end: str  # "HH:MM"; "00:00" = midnight


class CannotMarkOut(Schema):
    """Days a request says the person cannot work that the calendar does not show so (and that can still change):
    the screen offers to mark them through `PUT /me/calendar`. Without hours: "nie mogę". With hours ("we wtorki nie
    mogę od 9 do 11"): "nie mogę" is always a whole day, so the days get "mogę" (or keep "chętnie", `prefer_days`)
    only in `windows`, what is left of the day ("do 9:00 i od 11:00"). Every request about a day counts together
    (9–11 and 14–16 the same day are one offer)."""

    days: list[date]
    # The first hours the person cannot work ("09:00"; either may be None); both None = the whole day. `hours`: all
    # of them on those days, in order.
    from_time: str | None = None
    to_time: str | None = None
    hours: list[WindowOut] = Field(default_factory=list)
    # Empty: mark "nie mogę". Otherwise "mogę" ("chętnie" on `prefer_days`) only in these windows.
    windows: list[WindowOut] = Field(default_factory=list)
    prefer_days: list[date] = Field(default_factory=list)
    # Days with "albo" (only one of the two windows) that keep it.
    one_shift_days: list[date] = Field(default_factory=list)
    # Windows left to work that the calendar cannot keep (it has two a day): the shortest ones, given up so that no
    # work falls in the hours the person cannot. The screen says so before the button is pressed.
    dropped: list[WindowOut] = Field(default_factory=list)
    # The calendar has "nie mogę" for the whole day there, the request only some hours: the screen offers to open
    # what is left of the day (after "nie mogę od 9 do 11" was first read as whole days).
    whole_day: bool = False
    # The days have the person's own hours ("mogę 8:00–18:00") that run into the hours of the request: the offer
    # keeps only their part outside them. They stay as they are until the person presses the button.
    own: list[WindowOut] = Field(default_factory=list)


class RequestPartOut(Schema):
    """One wish of an understood request, as the screen tells them apart."""

    summary: str
    # Only marked in the calendar ("nie mogę od 9 do 11": the button), never read by the generator.
    calendar_only: bool = False
    # Can count in later months ("Na stałe"); concrete days and calendar-only hours count only here.
    can_last: bool = False


class MyRequestOut(Schema):
    id: UUID
    text: str
    status: RequestStatusName
    # How the assistant understood the request (only when it was sure enough); the person can say it is wrong.
    summary: str | None
    # What the assistant said to the person: an answer to a question, or a word about the request.
    reply: str | None
    # Days the request says the person cannot work that the calendar does not show so yet, by hours.
    cannot_marks: list[CannotMarkOut] = Field(default_factory=list)
    # Until 2027: what a screen loaded before 26.11.2026 still reads (it marks these days "nie mogę"): only the
    # whole-day offers of `cannot_marks`, the ones it can save correctly.
    unmarked_days: list[date] = Field(default_factory=list)
    # The wishes of an understood request, one by one (the generator reads only the ones not `calendar_only`).
    parts: list[RequestPartOut] = Field(default_factory=list)
    # Things to know: the calendar says the opposite of the request, or the request is about a shift the person's
    # position never has.
    notes: list[str]
    created_at: datetime
    # Reports of other hours the assistant prepared from this message, to send with "Wyślij kierownikowi".
    hours_reports: list[HoursProposalOut] = Field(default_factory=list)
    # Shifts to give away with "Oddaj zmianę", named in this message.
    give_away: list[ShiftToGiveOut] = Field(default_factory=list)
    # Shifts others give away that this message asks for, to take with "Weź zmianę".
    take_shifts: list[ShiftToTakeOut] = Field(default_factory=list)
    # Days this message asks to mark in my calendar.
    calendar_marks: CalendarMarksOut | None = None
    # The leave this message asks for, to send with "Poproś o urlop".
    leave_ask: LeaveAskOut | None = None
    # The assistant was not sure what the person meant and asks them this (nothing is saved until they answer).
    question: str | None = None
    # The question has no answer yet: "Twoje prośby" lists the message as not saved, so it is not lost quietly.
    waiting: bool = False
    # The assistant still remembers the question (it is among the last messages it reads), so the next message
    # in the chat can answer it; an older one is written again instead.
    can_answer: bool = False
    # This message answers the assistant's question(s): the earlier messages of the same request and the questions
    # on them, oldest first (the assistant asks up to three times in a row).
    exchange: list["AskedOut"] = Field(default_factory=list)
    # "Na stałe": it counts in later periods too, until someone ends it. `can_last`: the screen offers the choice
    # "Tylko ten okres" / "Na stałe" (not for a request only about concrete days).
    lasting: bool = False
    can_last: bool = False
    # A lasting request written for an earlier period or month (its first day): it is not part of this chat and
    # can only be ended here ("Zakończ"). None for a request written here.
    carried_from: date | None = None
    # The first day it no longer counts (ended from that period or month), and who ended it.
    ends_from: date | None = None
    ended_by: EndedByName = ""
    # Ended from exactly the period (month) on screen: listed there as ended, with "Przywróć" for the person's own.
    ended: bool = False
    # Written for a period whose schedule is already arranged (or a month that passed): only to read, a change is
    # refused. The month's screen still shows it, so the person sees what they asked for.
    closed: bool = False


def _period_out(period: SchedulePeriod) -> AvailabilityPeriodOut:
    return AvailabilityPeriodOut(
        id=period.id,
        location_name=period.location.name,
        start=period.start,
        end=period.end,
        status=period.status,
        deadline=period.deadline,
        editable=period.status == SchedulePeriod.Status.COLLECTING,
        assistant_reads=llm.is_enabled(),
    )


def _my_period(ctx: TenantContext, profile: EmployeeProfile, period_id: UUID) -> SchedulePeriod:
    """A period of one of my locations (main or extra); 404 for any other."""
    period = ctx.qs(SchedulePeriod).filter(pk=period_id, location__in=profile.location_ids()).select_related("location")
    period = period.first()
    if period is None:
        raise HttpError(404, "Nie znaleziono tego okresu grafiku.")
    return period


def _editable_period(ctx: TenantContext, profile: EmployeeProfile, period_id: UUID) -> SchedulePeriod:
    ctx.require_writable()
    period = _my_period(ctx, profile, period_id)
    if period.status != SchedulePeriod.Status.COLLECTING:
        raise HttpError(409, CLOSED)
    return period


def _availability_out(ctx: TenantContext, profile: EmployeeProfile, period: SchedulePeriod | None) -> MyAvailabilityOut:
    from apps.assistant.services import chat_month

    month = chat_month(profile, timezone.localdate())
    if period is None:
        return MyAvailabilityOut(
            period=None, days=[], submitted_at=None, assistant_reads=llm.is_enabled(), request_month=month
        )
    days = ctx.qs(AvailabilityDay).filter(employee=profile, date__gte=period.start, date__lte=period.end)
    submission = ctx.qs(AvailabilitySubmission).filter(employee=profile, period=period).first()
    return MyAvailabilityOut(
        period=_period_out(period),
        days=[_day_out(d) for d in days.order_by("date")],
        submitted_at=submission.submitted_at if submission else None,
        submitted_by_manager=submission is not None and submission.by_manager,
        assistant_reads=llm.is_enabled(),
        request_month=month,
    )


# from, to, second from, second to, one shift ("albo")
Hours = tuple[time | None, time | None, time | None, time | None, bool]
NO_HOURS: Hours = (None, None, None, None, False)
HOUR_FIELDS = ("from_time", "to_time", "from_time_2", "to_time_2", "one_shift")


def _day_out(day: AvailabilityDay) -> AvailabilityDayOut:
    return AvailabilityDayOut(date=day.date, state=day.state, **{f: getattr(day, f) for f in HOUR_FIELDS})


CANNOT_HOURS = (
    "„Nie mogę” zaznaczysz tylko na cały dzień. Jeśli możesz w części dnia, wybierz „Mogę” i godziny, w których możesz."
)


def hours_in(day: DayIn) -> Hours:
    """The hours of one marked day, checked; a day without hours has no second window and no "albo". "Nie mogę" is
    always the whole day (Piotr, 25.11.2026)."""
    if day.state == AvailabilityState.CANNOT and any(
        value is not None for value in (day.from_time, day.to_time, day.from_time_2, day.to_time_2)
    ):
        raise HttpError(400, CANNOT_HOURS)
    if day.from_time is not None and day.from_time == day.to_time:
        raise HttpError(400, "Godzina początku i końca nie mogą być takie same.")
    first = day.from_time is not None or day.to_time is not None
    if (day.from_time_2 is None) != (day.to_time_2 is None):
        raise HttpError(400, "Drugi przedział godzin potrzebuje początku i końca.")
    if day.from_time_2 is not None:
        if not first:
            raise HttpError(400, "Najpierw wpisz pierwszy przedział godzin.")
        if day.from_time_2 == day.to_time_2:
            raise HttpError(400, "Godzina początku i końca nie mogą być takie same.")
    two = day.from_time_2 is not None
    return (day.from_time, day.to_time, day.from_time_2, day.to_time_2, two and day.one_shift)


def _save_days(
    ctx: TenantContext, profile: EmployeeProfile, states: dict[date, tuple[str, Hours]], source: str
) -> None:
    if states:
        ctx.qs(EmployeeProfile).select_for_update().get(pk=profile.pk)
        if _published_dates(ctx, profile, min(states), max(states)).intersection(states):
            raise HttpError(409, ARRANGED)
        if source in (AvailabilityDay.Source.PATTERN, AvailabilityDay.Source.COPY):
            # A whole month filled in at once goes around the leave.
            states = {day: value for day, value in states.items() if day not in leave.leave_days(profile)}
        else:
            leave.guard(profile, (day for day, (state, _) in states.items() if state != AvailabilityState.CANNOT))
    _write_days(ctx, profile, states, source)


def _write_days(
    ctx: TenantContext, profile: EmployeeProfile, states: dict[date, tuple[str, Hours]], source: str
) -> None:
    rows = [
        AvailabilityDay(
            company_id=ctx.company.pk,
            employee=profile,
            date=day,
            state=state,
            **dict(zip(HOUR_FIELDS, hours, strict=True)),
            source=source,
        )
        for day, (state, hours) in states.items()
    ]
    AvailabilityDay.objects.for_company(ctx.company).bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["employee", "date"],
        update_fields=["state", "source", *HOUR_FIELDS, "updated_at"],
    )


@router.get("/me/availability", response={200: MyAvailabilityOut, 404: ErrorOut})
def my_availability(request, company_id: UUID, period_id: UUID | None = None):
    """My availability for a period; without `period_id`, the nearest period that is collecting availability."""
    ctx, profile = employee_context(request, company_id)
    if period_id is not None:
        period = _my_period(ctx, profile, period_id)
    else:
        today = timezone.localdate()
        period = _first_open_period(
            ctx,
            profile,
            ctx.qs(SchedulePeriod).filter(
                location__in=profile.location_ids(), status=SchedulePeriod.Status.COLLECTING, end__gte=today
            ),
        )
    return _availability_out(ctx, profile, period)


def _first_open_period(ctx: TenantContext, profile: EmployeeProfile, periods) -> SchedulePeriod | None:
    """The earliest period that still waits for my "Gotowe" (someone working in several locations can be asked
    by each of them; of those starting the same day, first the one whose deadline is still ahead); the earliest one
    when all are done."""
    today = timezone.localdate()
    periods = sorted(
        periods.select_related("location"), key=lambda p: (p.start, p.deadline < today, p.deadline, p.location.name)
    )
    done = set(
        ctx.qs(AvailabilitySubmission).filter(employee=profile, period__in=periods).values_list("period_id", flat=True)
    )
    return next((p for p in periods if p.pk not in done), periods[0] if periods else None)


@router.put(
    "/me/availability", response={200: MyAvailabilityOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def save_my_availability(request, payload: AvailabilityIn):
    """Save the marked days (saved at once after every tap or drag; "Cofnij" sends the previous states)."""
    ctx, profile = employee_context(request, payload.company_id)
    period = _editable_period(ctx, profile, payload.period_id)
    states = {}
    for day in payload.days:
        if not period.start <= day.date <= period.end:
            raise HttpError(400, "Można zaznaczać tylko dni z tego okresu.")
        states[day.date] = (day.state, hours_in(day))
    with transaction.atomic():
        _save_days(ctx, profile, states, AvailabilityDay.Source.MANUAL)
    return _availability_out(ctx, profile, period)


def _published_dates(ctx: TenantContext, profile: EmployeeProfile, start: date, end: date) -> set[date]:
    return set(
        ctx.qs(Assignment)
        .filter(
            employee=profile, shift__date__range=(start, end), shift__version__status=ScheduleVersion.Status.PUBLISHED
        )
        .values_list("shift__date", flat=True)
    )


def _unpublished_days(ctx: TenantContext, profile: EmployeeProfile, start: date, end: date) -> set[date]:
    """Days between `start` and `end` in a schedule of my locations that is arranged but not published yet."""
    days = set()
    drafts = ctx.qs(SchedulePeriod).filter(
        location__in=profile.location_ids(), status=SchedulePeriod.Status.DRAFT, start__lte=end, end__gte=start
    )
    for period_start, period_end in drafts.values_list("start", "end"):
        day = max(period_start, start)
        while day <= min(period_end, end):
            days.add(day)
            day += timedelta(days=1)
    return days - _published_dates(ctx, profile, start, end)


def _locked_days(ctx: TenantContext, profile: EmployeeProfile, start: date, end: date) -> set[date]:
    """Days between `start` and `end` that the employee cannot change any more."""
    today = timezone.localdate()
    locked = {start + timedelta(days=i) for i in range(max(0, min((today - start).days, (end - start).days + 1)))}
    # Availability is shared by all my locations, so a day arranged in any of them is closed for all of them: a change
    # would silently differ from what that schedule used, even while another location still collects these days.
    arranged = (
        ctx.qs(SchedulePeriod)
        .filter(location__in=profile.location_ids(), start__lte=end, end__gte=start)
        .exclude(status=SchedulePeriod.Status.COLLECTING)
    )
    for period_start, period_end in arranged.values_list("start", "end"):
        day = max(period_start, start)
        while day <= min(period_end, end):
            locked.add(day)
            day += timedelta(days=1)
    return locked | _published_dates(ctx, profile, start, end)


@router.get("/me/calendar", response={200: MyCalendarOut, 400: ErrorOut, 404: ErrorOut})
def my_calendar(request, company_id: UUID, start: date, end: date):
    """My availability between two dates (a month on the screen). Open all the time: no period is needed."""
    ctx, profile = employee_context(request, company_id)
    if end < start or (end - start).days >= MAX_CALENDAR_DAYS:
        raise HttpError(400, f"Kalendarz pokazuje najwyżej {MAX_CALENDAR_DAYS} dni naraz.")
    period = _first_open_period(
        ctx,
        profile,
        ctx.qs(SchedulePeriod).filter(
            location__in=profile.location_ids(),
            status=SchedulePeriod.Status.COLLECTING,
            end__gte=max(start, timezone.localdate()),
            start__lte=end,
        ),
    )
    submission = ctx.qs(AvailabilitySubmission).filter(employee=profile, period=period).first() if period else None
    days = ctx.qs(AvailabilityDay).filter(employee=profile, date__gte=start, date__lte=end).order_by("date")
    locked = _locked_days(ctx, profile, start, end)
    askable = leave.askable_days(profile, start, end, locked)
    return MyCalendarOut(
        start=start,
        end=end,
        days=[_day_out(d) for d in days],
        locked=sorted(locked),
        unpublished=sorted(_unpublished_days(ctx, profile, max(start, timezone.localdate()), end)),
        period=_period_out(period) if period else None,
        submitted_at=submission.submitted_at if submission else None,
        submitted_by_manager=submission is not None and submission.by_manager,
        location_names=[
            profile.home_location.name,
            *profile.extra_locations.order_by("name").values_list("name", flat=True),
        ],
        leave_askable=askable,
        leaves=[my_leave_out(row) for row in leave.shown_to_employee(profile)],
        leave_needs_approval=leave.needs_approval(profile, askable),
    )


@router.put("/me/calendar", response={204: None, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut})
def save_my_calendar(request, payload: CalendarIn):
    """Save marked days, with or without a request from the manager (saved at once after every tap or drag)."""
    ctx, profile = employee_context(request, payload.company_id)
    ctx.require_writable()
    today = timezone.localdate()
    dates = [day.date for day in payload.days]
    if min(dates) < today:
        raise HttpError(409, "Dni, które już minęły, nie da się zmienić.")
    if max(dates) > today + timedelta(days=MAX_AHEAD_DAYS):
        raise HttpError(400, "Można zaznaczać najwyżej rok naprzód.")
    if _locked_days(ctx, profile, min(dates), max(dates)) & set(dates):
        raise HttpError(409, ARRANGED)
    states = {}
    for day in payload.days:
        states[day.date] = (day.state, hours_in(day))
    with transaction.atomic():
        _save_days(ctx, profile, states, AvailabilityDay.Source.MANUAL)
    return Status(204, None)


@router.post(
    "/me/availability/pattern",
    response={200: MyAvailabilityOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def repeat_my_availability(request, payload: PatternIn):
    """ "Powtarzaj co tydzień do [data]": the chosen weekdays get this state from the period start until that date."""
    ctx, profile = employee_context(request, payload.company_id)
    period = _editable_period(ctx, profile, payload.period_id)
    weekdays = sorted(set(payload.weekdays))
    if any(not 0 <= w <= 6 for w in weekdays):
        raise HttpError(400, "Wybierz dni tygodnia.")
    if payload.repeat_until < period.start:
        raise HttpError(400, "Data końca powtarzania musi być w tym okresie albo później.")
    if payload.repeat_until > period.start + timedelta(days=MAX_REPEAT_DAYS):
        raise HttpError(400, "Powtarzanie może trwać najwyżej rok.")
    states = {}
    day = period.start
    while day <= payload.repeat_until:
        if day.weekday() in weekdays:
            states[day] = (payload.state, NO_HOURS)
        day += timedelta(days=1)
    with transaction.atomic():
        for weekday in weekdays:
            AvailabilityPattern.objects.for_company(ctx.company).create(
                company=ctx.company,
                employee=profile,
                weekday=weekday,
                state=payload.state,
                repeat_until=payload.repeat_until,
            )
        if states:
            _save_days(ctx, profile, states, AvailabilityDay.Source.PATTERN)
    return _availability_out(ctx, profile, period)


def previous_month_day(day: date, period_start: date) -> date:
    """The same weekday four (or five) weeks earlier, always before the period starts."""
    source = day - timedelta(days=28)
    return source if source < period_start else day - timedelta(days=35)


@router.post(
    "/me/availability/copy-previous",
    response={200: MyAvailabilityOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def copy_previous_availability(request, payload: PeriodRefIn):
    """ "Skopiuj z poprzedniego miesiąca": each day takes the state of the same weekday 4-5 weeks earlier."""
    ctx, profile = employee_context(request, payload.company_id)
    period = _editable_period(ctx, profile, payload.period_id)
    sources = {}
    day = period.start
    while day <= period.end:
        sources[day] = previous_month_day(day, period.start)
        day += timedelta(days=1)
    rows = ctx.qs(AvailabilityDay).filter(employee=profile, date__in=list(sources.values()))
    earlier = {d: (state, tuple(hours)) for d, state, *hours in rows.values_list("date", "state", *HOUR_FIELDS)}
    states = {day: earlier[source] for day, source in sources.items() if source in earlier}
    if not states:
        raise HttpError(400, "W poprzednim miesiącu nie masz nic zaznaczone, więc nie ma czego skopiować.")
    with transaction.atomic():
        _save_days(ctx, profile, states, AvailabilityDay.Source.COPY)
    return _availability_out(ctx, profile, period)


@router.post("/me/availability/submit", response={200: MyAvailabilityOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut})
def submit_my_availability(request, payload: PeriodRefIn):
    """ "Gotowe": tells the manager I have finished. Days left unmarked mean "mogę"."""
    ctx, profile = employee_context(request, payload.company_id)
    period = _editable_period(ctx, profile, payload.period_id)
    # Availability is shared by all my locations, so "Gotowe" also answers their periods within the same days.
    covered = ctx.qs(SchedulePeriod).filter(
        location__in=profile.location_ids(),
        status=SchedulePeriod.Status.COLLECTING,
        start__gte=period.start,
        end__lte=period.end,
    )
    for each in {period, *covered}:
        AvailabilitySubmission.objects.for_company(ctx.company).get_or_create(
            company=ctx.company, employee=profile, period=each
        )
    return _availability_out(ctx, profile, period)


class _Calendar:
    """My marked days and the days I cannot change any more, read once for a list of requests."""

    def __init__(self, ctx: TenantContext, profile: EmployeeProfile, start: date, end: date) -> None:
        rows = ctx.qs(AvailabilityDay).filter(employee=profile, date__gte=start, date__lte=end)
        self.states: dict[date, str] = {}
        # The windows ("HH:MM", "00:00" at the end = midnight) of a day marked "mogę"/"chętnie" only in these hours
        # ("nie mogę" has no hours), and the days with "albo" (only one of two windows).
        self.windows: dict[date, list[tuple[str, str]]] = {}
        self.one_shift: set[date] = set()
        for day, state, start_at, end_at, start_2, end_2, one_shift in rows.values_list(
            "date", "state", "from_time", "to_time", "from_time_2", "to_time_2", "one_shift"
        ):
            self.states[day] = state
            if start_at is not None or end_at is not None:
                self.windows[day] = [(_clock(start_at) or "00:00", _clock(end_at) or "00:00")]
                if start_2 is not None or end_2 is not None:
                    self.windows[day].append((_clock(start_2) or "00:00", _clock(end_2) or "00:00"))
            if one_shift:
                self.one_shift.add(day)
        # A leave is withdrawn first, so nothing is offered for its days.
        self.locked = _locked_days(ctx, profile, start, end) | leave.leave_days(profile)

    def offer(self, day: date, hours: list[tuple[str | None, str | None]] | None) -> tuple | None:
        """What to offer for a day the request says the person cannot work (`hours`; None = the whole day), as
        (windows, dropped, whole_day, own); None when the calendar already says so or the day cannot change."""
        from apps.assistant.readings import windows_left

        state = self.states.get(day)
        if day in self.locked or (state == AvailabilityState.CANNOT and hours is None):
            return None
        if hours is None:
            return (), (), False, ()
        own = self.windows.get(day) if state != AvailabilityState.CANNOT else None
        windows, dropped = windows_left(hours, own)
        if own is not None and windows == own:
            return None  # the person's own hours already keep clear of them
        if state == AvailabilityState.CANNOT and not windows:
            return None
        return tuple(windows), tuple(dropped), state == AvailabilityState.CANNOT, tuple(own or ())


def _clock(value: time | None) -> str | None:
    return value.strftime("%H:%M") if value is not None else None


def _request_out(
    text_request: TextRequest,
    calendar: _Calendar | None = None,
    later: int = 0,
    carried_to: date | None = None,
    screen: tuple[date, date] | None = None,
    shows_leave: bool = True,
) -> MyRequestOut:
    """`later`: how many messages of the same chat came after this one (the assistant reads the last few).
    `carried_to`: the first day of the period (month) on screen when the request is a lasting one written earlier;
    `screen`: the days of that period (month), where its lasting "nie mogę" can be marked in the calendar.
    `shows_leave`: the screen that asks has the card with "Poproś o urlop" (`_shows_leave`)."""
    carried = carried_to is not None
    ended = carried and text_request.ends_from is not None and text_request.ends_from <= carried_to
    if calendar is None or (carried and (screen is None or ended)):
        unmarked, notes = [], []
    elif carried:
        unmarked, notes = _calendar_facts(text_request, calendar, span=screen, lasting_only=True)
    else:
        unmarked, notes = _calendar_facts(text_request, calendar)
    interpreted = text_request.status == TextRequest.Status.INTERPRETED
    question = (text_request.question or None) if text_request.status == TextRequest.Status.ANSWERED else None
    waiting = bool(question) and not text_request.answers.all()
    leave_ask = leave_asking.card_now(text_request)
    return MyRequestOut(
        id=text_request.id,
        text=text_request.text,
        status=text_request.status,
        summary=_with_pause(_summary(text_request), text_request),
        reply=" ".join(filter(None, [text_request.reply, leave_asking.ready_now(leave_ask, shows_leave)])) or None,
        cannot_marks=unmarked,
        unmarked_days=sorted(d for mark in unmarked if not mark.windows for d in mark.days),
        parts=_parts(text_request),
        notes=[*((text_request.interpretation or {}).get("notes") or [] if interpreted else []), *notes],
        created_at=text_request.created_at,
        hours_reports=_hours_proposals(text_request),
        give_away=[ShiftToGiveOut(**item) for item in giveaway.proposals_now(text_request)],
        take_shifts=[ShiftToTakeOut(**card) for card in takeover.cards_now(text_request)],
        calendar_marks=CalendarMarksOut(**card) if (card := marking.card_now(text_request)) else None,
        leave_ask=LeaveAskOut(**leave_ask) if leave_ask else None,
        question=question,
        waiting=waiting,
        can_answer=waiting and later < MAX_CONVERSATION,
        exchange=_exchange(text_request),
        lasting=text_request.lasting,
        can_last=text_request.can_last,
        carried_from=text_request.starts_on if carried else None,
        ends_from=text_request.ends_from,
        ended_by=text_request.ended_by_whom,
        ended=ended,
        closed=bool(_closed(text_request)),
    )


def _shows_leave(request) -> bool:
    """Whether the screen that asks has the card with "Poproś o urlop" (the website has; a phone app says so in
    `X-Grafikomat-Shows`): the words under the answer name the button only for a screen that shows it."""
    return native.app_shows(request, "leave")


def _exchange(row: TextRequest) -> list["AskedOut"]:
    from apps.assistant.services import exchange

    return [AskedOut(text=r.text, question=r.question) for r in exchange(row.answer_to if row.answer_to_id else None)]


# Enough to read a whole exchange of questions (`services.MAX_QUESTIONS` = 3) without a query per message.
EXCHANGE = "answer_to__answer_to__answer_to"


def _hours_proposals(row: TextRequest) -> list[HoursProposalOut]:
    """The assistant's reports of other hours in this message, with what became of the one sent from it."""
    if not row.hours_reports:
        return []
    from apps.scheduling.models import Assignment, ScheduleVersion

    sent = {
        (str(change.period_id), change.slot_key): change.status
        for change in row.hours_changes.order_by("created_at")  # the newest wins
    }
    result = []
    for item in row.hours_reports:
        key = (item.get("period_id"), item.get("slot_key"))
        current = (
            Assignment.objects.for_company(row.company_id)
            .filter(
                employee_id=row.employee_id,
                shift__slot_key=item.get("slot_key"),
                shift__version__period_id=item.get("period_id"),
                shift__version__status=ScheduleVersion.Status.PUBLISHED,
            )
            .values_list("pk", flat=True)
            .first()
        )
        result.append(
            HoursProposalOut(
                assignment_id=current,
                date=item["date"],
                start_time=item["start_time"],
                end_time=item["end_time"],
                planned_start_time=item["planned_start_time"],
                planned_end_time=item["planned_end_time"],
                difference_minutes=item.get("difference", 0),
                location_name=item.get("location_name", ""),
                position_name=item.get("position_name", ""),
                reason=item.get("reason", ""),
                sent_status=sent.get(key),
            )
        )
    return result


def _calendar_facts(
    row: TextRequest, calendar: _Calendar, span: tuple[date, date] | None = None, lasting_only: bool = False
) -> tuple[list[CannotMarkOut], list[str]]:
    """Days the request says the person cannot work that the calendar does not show so yet, and notes where the
    calendar says the opposite. `span`: the days to look at (the request's own period by default); `lasting_only`:
    a lasting request carried into a later month, where only its lasting "nie mogę" counts (no notes)."""
    from apps.assistant.readings import calendar_only, dates_in
    from apps.assistant.services import request_span

    if row.status != TextRequest.Status.INTERPRETED or not row.interpretation:
        return [], []
    start, end = span or request_span(row)
    # Every part about a day counts together: a whole day (None), or all the hours the person cannot work then.
    cannot: dict[date, list[tuple[str | None, str | None]] | None] = {}
    notes = []
    for part in [row.interpretation, *(row.interpretation.get("more") or [])]:
        if lasting_only and not (part.get("lasting") and part.get("cannot")):
            continue
        days = sorted(dates_in(part, start, end))
        if part.get("type") == "wolne_dni":
            if part.get("cannot"):
                hours = (part.get("from_time") or None, part.get("to_time") or None)
                for day in days:
                    if hours == (None, None) or (day in cannot and cannot[day] is None):
                        cannot[day] = None
                    else:
                        cannot.setdefault(day, []).append(hours)
            if calendar_only(part) or lasting_only:
                continue  # "chętnie" stays, only in the hours the person can
            eager = [d for d in days if calendar.states.get(d) == AvailabilityState.PREFER]
            if eager:
                notes.append(
                    f"W kalendarzu masz „Chętnie” w dni, w które prośba mówi o wolnym: {_dates_words(eager)}. "
                    "Popraw kalendarz, jeśli prośba jest aktualna."
                )
        elif part.get("type") == "chce_pracowac":
            blocked = [d for d in days if calendar.states.get(d) == AvailabilityState.CANNOT]
            if blocked:
                notes.append(
                    f"W kalendarzu masz „Nie mogę” w dni, w które prośba mówi o pracy: {_dates_words(blocked)}. "
                    "Tych dni generator Ci nie da."
                )
    marks: dict[tuple, list[date]] = {}
    for day in sorted(cannot):
        hours = cannot[day]
        offer = calendar.offer(day, sorted(set(hours), key=lambda h: h[0] or "") if hours is not None else None)
        if offer is not None:
            key = (tuple(sorted(set(hours or ()), key=lambda h: h[0] or "")), *offer)
            marks.setdefault(key, []).append(day)

    def out(windows) -> list[WindowOut]:
        return [WindowOut(start=a or "00:00", end=b or "00:00") for a, b in windows]

    unmarked = []
    for (hours, windows, dropped, whole_day, own), days in marks.items():
        first = hours[0] if hours else (None, None)
        unmarked.append(
            CannotMarkOut(
                days=days,
                from_time=first[0],
                to_time=first[1],
                hours=out(hours),
                windows=out(windows),
                prefer_days=[d for d in days if windows and calendar.states.get(d) == AvailabilityState.PREFER],
                one_shift_days=[d for d in days if len(windows) == 2 and d in calendar.one_shift],
                dropped=out(dropped),
                whole_day=whole_day,
                own=out(own),
            )
        )
    return sorted(unmarked, key=lambda mark: mark.days[0]), notes


def lasting_cannot_left(ctx: TenantContext, period, profile_ids) -> set:
    """The people (profile ids) with a lasting "nie mogę" written for an earlier month whose days in `period` the
    calendar does not show yet. "Poproś o dyspozycje" reminds them to mark it with the button in "Twoje prośby":
    the generator reads only the calendar, never the request."""
    rows = ctx.qs(TextRequest).filter(
        TextRequest.lasting_from(period.start),
        employee_id__in=list(profile_ids),
        status=TextRequest.Status.INTERPRETED,
    )
    carried: dict = {}
    for row in rows.select_related("employee"):
        if not row.is_own([period]):
            carried.setdefault(row.employee_id, (row.employee, []))[1].append(row)
    span = (period.start, period.end)
    left = set()
    for employee_id, (employee, requests) in carried.items():
        calendar = _Calendar(ctx, employee, *span)
        if any(_calendar_facts(row, calendar, span=span, lasting_only=True)[0] for row in requests):
            left.add(employee_id)
    return left


def _parts(row: TextRequest) -> list[RequestPartOut]:
    from apps.assistant.readings import calendar_only

    if row.status != TextRequest.Status.INTERPRETED or not row.interpretation:
        return []
    return [
        RequestPartOut(
            summary=part.get("part_summary") or part.get("summary") or "",
            calendar_only=calendar_only(part),
            can_last=TextRequest.part_can_last(part),
        )
        for part in [row.interpretation, *(row.interpretation.get("more") or [])]
    ]


def _cannot_last(row: TextRequest) -> str:
    return "Ta prośba dotyczy tylko konkretnych dni, więc nie może być na stałe."


def _dates_words(days: list[date]) -> str:
    return ", ".join(f"{d.day}.{d.month:02d}" for d in days[:8]) + (" i inne" if len(days) > 8 else "")


def _summary(row: TextRequest) -> str | None:
    from apps.assistant.readings import legacy_hours_notice

    summary = (
        (row.interpretation or {}).get("summary")
        if row.status in (TextRequest.Status.INTERPRETED, TextRequest.Status.ANSWERED, TextRequest.Status.REJECTED)
        else None
    )
    return str(summary) + legacy_hours_notice(row.interpretation, row.text) if summary else None


def _with_pause(summary: str | None, row: TextRequest) -> str | None:
    """A lasting request that an exception switches off for the period (month) on screen says so (`my_requests`)."""
    if not summary or not (row.lasting and getattr(row, "paused", False)):
        return summary
    return f"{summary} W tym {'okresie' if row.period_id else 'miesiącu'} ma przerwę."


def _month_end(first: date) -> date:
    return (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def _request_month(day: date) -> date:
    """A month for a request without a period: from this month up to a year ahead (its first day)."""
    month = day.replace(day=1)
    today = timezone.localdate()
    if month < today.replace(day=1):
        raise HttpError(400, "Ten miesiąc już minął. Napisz prośbę na ten albo kolejny miesiąc.")
    if month > today + timedelta(days=MAX_AHEAD_DAYS):
        raise HttpError(400, "Prośbę można napisać najwyżej rok naprzód.")
    return month


@router.get("/me/requests", response={200: list[MyRequestOut], 400: ErrorOut, 404: ErrorOut})
def my_requests(request, company_id: UUID, period_id: UUID | None = None, month: date | None = None):
    """My requests for a period, or (without `period_id`) for a month: written before the manager asked, or in a
    period of the month whose schedule is arranged by now (`closed`)."""
    ctx, profile = employee_context(request, company_id)
    if period_id is not None:
        # Also the ones I wrote for its months before the manager asked, and lasting ones: they count here too.
        period = _my_period(ctx, profile, period_id)
        first_day, own = period.start, lambda r: r.is_own([period])
        scope = TextRequest.for_periods([period], paused=True)
    elif month is not None:
        first_day = month.replace(day=1)
        if abs((first_day - timezone.localdate()).days) > 5 * 366:
            raise HttpError(400, "Wybierz miesiąc bliższy dzisiejszej dacie.")
        own = lambda r: r.is_own(month=first_day)  # noqa: E731
        scope = TextRequest.for_month(first_day) | TextRequest.lasting_from(first_day)
    else:
        raise HttpError(400, "Wybierz miesiąc.")
    # A lasting request ended from exactly this period (month) stays on the list as ended, to bring it back.
    scope |= TextRequest.lasting_from(first_day, ended=True)
    requests = list(
        ctx.qs(TextRequest)
        .filter(scope, employee=profile)
        .annotate(paused=TextRequest.paused_in(first_day))
        .select_related("period", "employee__membership", EXCHANGE)
        .prefetch_related("answers")
        .order_by("created_at")
    )
    carried = {r.pk for r in requests if not own(r)}
    # The days on screen: a lasting "nie mogę" written earlier can be marked in the calendar here too.
    screen = (period.start, period.end) if period_id is not None else (first_day, _month_end(first_day))
    calendar = None
    if requests:
        from apps.assistant.services import request_span

        spans = [request_span(r) for r in requests if r.pk not in carried] + ([screen] if carried else [])
        calendar = _Calendar(ctx, profile, min(s for s, _ in spans), max(e for _, e in spans))
    # Messages after each one in its own chat (a period, or a month without one): see `context.MAX_CONVERSATION`.
    later, seen = [], {}
    for r in reversed(requests):
        chat = (r.period_id, r.month) if r.pk in carried else None  # the rest is one chat, `context.chat_q`
        later.append(seen.get(chat, 0))
        seen[chat] = seen.get(chat, 0) + 1
    shows = _shows_leave(request)
    return [
        _request_out(
            r, calendar, n, carried_to=first_day if r.pk in carried else None, screen=screen, shows_leave=shows
        )
        for r, n in zip(requests, reversed(later), strict=True)
    ]


LIMIT_FULL = "Masz już tyle próśb, ile można wysłać na jeden okres. Usuń albo popraw którąś."


def _limit_full(ctx: TenantContext, profile: EmployeeProfile, scope: dict, exclude=None) -> bool:
    """Whether the requests that take a place in the limit per period (questions and refused messages do not) fill
    it. `TEXT_REQUESTS_PER_PERIOD = 0` (the default) means no limit."""
    limit = settings.TEXT_REQUESTS_PER_PERIOD
    if not limit:
        return False
    rows = ctx.qs(TextRequest).filter(employee=profile, status__in=TextRequest.COUNTED, **scope)
    return (rows.exclude(pk=exclude) if exclude else rows).count() >= limit


def _closed(text_request: TextRequest) -> str:
    """Why a request cannot change any more ("" when it can): it can while its period collects availability, or until
    its month (no period) has passed."""
    if text_request.period_id:
        return CLOSED if text_request.period.status != SchedulePeriod.Status.COLLECTING else ""
    passed = text_request.month < timezone.localdate().replace(day=1)
    return "Ten miesiąc już minął. Jeśli coś się zmieniło, powiedz kierownikowi." if passed else ""


def _require_request_open(text_request: TextRequest) -> None:
    if why := _closed(text_request):
        raise HttpError(409, why)


def send_request(
    ctx: TenantContext,
    profile: EmployeeProfile,
    text: str,
    period_id: UUID | None = None,
    month: date | None = None,
    client_message_id: UUID | None = None,
) -> TextRequest:
    """The person's request in words, for a period that collects availability or for a month, with the limits of
    the employee's chat; the assistant reads it in the worker. Also how a manager who works on shifts sends their own
    request from the manager's chat (docs/plan.md 100)."""
    with transaction.atomic():
        ctx.qs(EmployeeProfile).select_for_update().get(pk=profile.pk)
        if client_message_id is not None:
            existing = ctx.qs(TextRequest).filter(employee=profile, client_message_id=client_message_id).first()
            if existing is not None:
                return existing
        if period_id is not None:
            period, month = _editable_period(ctx, profile, period_id), None
            scope = {"period": period}
        else:
            ctx.require_writable()
            if month is None:
                raise HttpError(400, "Wybierz miesiąc.")
            period, month = None, _request_month(month)
            scope = {"period": None, "month": month}
        text = text.strip()
        if not text:
            raise HttpError(400, "Napisz, o co chodzi.")
        if llm.is_enabled():
            # Questions are free: the worker checks the limit of requests once it knows the message is a request.
            # This only bounds the cost of messages (0 = no limit).
            per_day = settings.ASSISTANT_MESSAGES_PER_DAY
            since = timezone.now() - timedelta(days=1)
            if per_day and ctx.qs(TextRequest).filter(employee=profile, created_at__gte=since).count() >= per_day:
                raise HttpError(
                    429, "To już dużo wiadomości jak na jeden dzień. Napisz jutro albo powiedz kierownikowi."
                )
        elif _limit_full(ctx, profile, scope):
            raise HttpError(400, LIMIT_FULL)
        text_request = TextRequest.objects.for_company(ctx.company).create(
            company=ctx.company,
            employee=profile,
            period=period,
            month=month,
            text=text,
            client_message_id=client_message_id,
        )
        queue_request(text_request)  # the assistant reads it in the worker; without a key the manager does
    return text_request


@router.post("/me/requests", response={201: MyRequestOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut})
def create_my_request(request, payload: RequestIn):
    """ "Coś jeszcze?": a request in words for things the calendar cannot say. Only managers read it."""
    ctx, profile = employee_context(request, payload.company_id)
    sent = send_request(ctx, profile, payload.text, payload.period_id, payload.month, payload.client_message_id)
    return Status(201, _request_out(sent, shows_leave=_shows_leave(request)))


@router.patch(
    "/me/requests/{request_id}",
    response={200: MyRequestOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_my_request(request, request_id: UUID, payload: RequestChangeIn):
    """Correct how my request was understood: write it again, or say "that is not what I meant" (then the
    manager reads it as written). The same hands a request the assistant refused over to the manager."""
    ctx, text_request = context_for(request, TextRequest, request_id)
    if text_request.employee.membership_id != ctx.membership.pk:
        raise HttpError(404, "Nie znaleziono.")
    ctx.require_writable()
    _require_request_open(text_request)
    text = (payload.text or "").strip()
    if payload.text is not None and not text:
        raise HttpError(400, "Napisz, o co chodzi.")
    with transaction.atomic():
        text_request = ctx.qs(TextRequest).select_for_update().get(pk=text_request.pk)
        _require_request_open(text_request)
        if text_request.status == TextRequest.Status.SUPERSEDED:
            raise HttpError(409, "Ta prośba została zastąpiona. Edytuj jej nowszą wersję.")
        if text and text != text_request.text:
            text_request.text = text
            text_request.text_edited_at = timezone.now()
            text_request.status = TextRequest.Status.NEW
            text_request.interpretation = None
            text_request.question = ""
            text_request.reply = ""  # answers to the old words
            text_request.hours_reports, text_request.cards = None, None
            text_request.employee_corrected = True
            text_request.save(
                update_fields=[
                    "text",
                    "text_edited_at",
                    "status",
                    "interpretation",
                    "question",
                    "reply",
                    "hours_reports",
                    "cards",
                    "employee_corrected",
                    "updated_at",
                ]
            )
            queue_request(text_request)
        elif payload.understood is False and text_request.status in (
            TextRequest.Status.INTERPRETED,
            TextRequest.Status.ANSWERED,
            TextRequest.Status.REJECTED,
        ):
            if text_request.status != TextRequest.Status.INTERPRETED:
                # An answer or a refusal becomes a request the manager reads: it takes a place in the limit.
                scope = (
                    {"period_id": text_request.period_id}
                    if text_request.period_id
                    else {"period__isnull": True, "month": text_request.month}
                )
                if _limit_full(ctx, text_request.employee, scope, exclude=text_request.pk):
                    raise HttpError(409, LIMIT_FULL)
            if text_request.status == TextRequest.Status.REJECTED:
                # The person thinks the refusal was wrong: the manager reads the text as written and decides by
                # hand. Without an interpretation the request is never scored by the generator.
                text_request.interpretation = None
                text_request.unread_reason = TextRequest.UnreadReason.REJECTED
            text_request.status = TextRequest.Status.NEEDS_MANAGER
            text_request.employee_corrected = True
            text_request.save(
                update_fields=["status", "interpretation", "unread_reason", "employee_corrected", "updated_at"]
            )
            tell_managers_of_request(text_request)
        elif payload.lasting is not None and payload.lasting != text_request.lasting:
            if text_request.status not in TextRequest.SAVED or not text_request.can_last:
                raise HttpError(409, _cannot_last(text_request))
            text_request.set_lasting(payload.lasting)
            text_request.save(update_fields=["lasting", "ends_from", "ended_by", "interpretation", "updated_at"])
    return _request_out(text_request, shows_leave=_shows_leave(request))


@router.post(
    "/me/requests/{request_id}/end",
    response={200: MyRequestOut, 400: ErrorOut, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def end_my_request(request, request_id: UUID, payload: RequestEndIn):
    """ "Zakończ": my lasting request written earlier stops counting from this period (or month) on; the earlier
    ones keep it. `ended: false` brings it back ("Przywróć") when I ended it from exactly here."""
    ctx, profile = employee_context(request, payload.company_id)
    text_request = ctx.qs(TextRequest).filter(pk=request_id, employee=profile).select_related("period").first()
    if text_request is None:
        raise HttpError(404, "Nie znaleziono.")
    if payload.period_id is not None:
        period = _editable_period(ctx, profile, payload.period_id)
        first_day, own = period.start, text_request.is_own([period])
    elif payload.month is not None:
        ctx.require_writable()
        first_day = _request_month(payload.month)
        own = text_request.is_own(month=first_day)
    else:
        raise HttpError(400, "Wybierz miesiąc.")
    with transaction.atomic():
        text_request = (
            ctx.qs(TextRequest)
            .select_for_update(of=("self",))
            .select_related("period", "employee__membership")
            .get(pk=request_id)
        )
        if own or not text_request.lasting or text_request.status not in TextRequest.SAVED:
            raise HttpError(409, "Tę prośbę poprawisz albo usuniesz w miesiącu, na który ją napisano.")
        if text_request.starts_on > first_day:
            raise HttpError(409, "Ta prośba zaczyna obowiązywać później. Odśwież stronę.")
        if payload.ended:
            if text_request.ends_from is not None and text_request.ends_from <= first_day:
                raise HttpError(409, "Ta prośba jest już zakończona. Odśwież stronę.")
            text_request.ends_from, text_request.ended_by = first_day, ctx.user
        else:
            if text_request.ends_from != first_day:
                raise HttpError(409, "Tej prośby nie zakończono od tego miesiąca. Odśwież stronę.")
            if text_request.ended_by_whom != "employee":
                raise HttpError(409, "Tę prośbę zakończył kierownik. Napisz nową, jeśli nadal jest aktualna.")
            text_request.ends_from, text_request.ended_by = None, None
        text_request.save(update_fields=["ends_from", "ended_by", "updated_at"])
    return _request_out(text_request, carried_to=first_day, shows_leave=_shows_leave(request))


@router.delete("/me/requests/{request_id}", response={204: None, 402: ErrorOut, 404: ErrorOut, 409: ErrorOut})
def delete_my_request(request, request_id: UUID):
    """Take back my own request while the period is still collecting availability."""
    ctx, text_request = context_for(request, TextRequest, request_id)
    if text_request.employee.membership_id != ctx.membership.pk:
        raise HttpError(404, "Nie znaleziono.")
    ctx.require_writable()
    _require_request_open(text_request)
    text_request.delete()
    return Status(204, None)


# --- The manager's side: who marked what, who has not finished, requests in words ---------------------------

PriorityName = Literal["lower", "normal", "higher"]


class GridPeriodOut(Schema):
    id: UUID
    location_id: UUID
    location_name: str
    start: date
    end: date
    status: PeriodStatusName
    deadline: date
    requested_at: datetime | None


class GridDayOut(AvailabilityDayOut):
    # Marked or changed by the person after the deadline day (the manager decides whether to take it into account).
    late: bool
    # The last change is a manager's, not the person's own.
    by_manager: bool = False


class GridEmployeeOut(Schema):
    id: UUID
    name: str
    positions: list[str]
    submitted_at: datetime | None
    # A manager entered the person's availability for the period and said it is complete.
    submitted_by_manager: bool = False
    days: list[GridDayOut]
    late_days: int
    # Has not accepted the invitation yet: nowhere to read the request or send anything.
    invited: bool = False


class AvailabilityGridOut(Schema):
    period: GridPeriodOut
    employees: list[GridEmployeeOut]


class PersonAvailabilityOut(GridEmployeeOut):
    """One person of the grid, for the manager to change ("Zmień"): `days` are the ones asked about (by default the
    period's), `submitted_at` and `late_days` are about the period."""

    # Days the manager cannot change: past ones, and ones arranged by the manager of another location.
    locked: list[date]
    # Of `locked`: days of a leave this manager does not decide about (docs/plan.md 86).
    leave: list[date] = Field(default_factory=list)
    # Days with a schedule already arranged in this manager's locations: changing them does not change that schedule.
    arranged: list[date]


class PersonAvailabilityIn(Schema):
    # Only the days to change, also outside the period; the others stay as the person marked them.
    days: list[DayIn] = Field(default_factory=list, max_length=MAX_AHEAD_DAYS + 1)
    # "To już komplet": the person is no longer waited for (false takes back a manager's own tick). None = as it is.
    complete: bool | None = None


class AskedOut(Schema):
    """The person's earlier message and the assistant's question on it, which this request answers (or an earlier
    question in a row about the same request)."""

    text: str
    question: str


class ManagerRequestOut(Schema):
    id: UUID
    employee_id: UUID
    employee_name: str
    text: str
    status: RequestStatusName
    # How the assistant understood it; None when it was not sure, is switched off, or has not read it yet.
    summary: str | None
    # The person said the assistant got it wrong, or rewrote the request.
    employee_corrected: bool
    # Why there is no summary: "off" = the assistant was switched off when the request came, "unsure" = it read
    # the request but could not turn it into a setting, "failed" = the call failed, "rejected" = the assistant
    # refused it as off-topic and the person handed it over for a manual decision; "" otherwise.
    unread_reason: Literal["", "off", "unsure", "failed", "rejected"]
    # The assistant is on now and has not really read this request yet: the manager can hand it over again.
    can_reread: bool
    manager_priority: PriorityName
    manager_rejected: bool
    created_at: datetime
    # This message answers the assistant's question on an earlier one: the earlier text and the question.
    asked: AskedOut | None = None
    # All earlier messages of this request with the assistant's questions, oldest first (`asked` is the last one).
    exchange: list[AskedOut] = Field(default_factory=list)
    # "Na stałe": it counts in later periods too, until someone ends it.
    lasting: bool = False
    # A lasting request written for an earlier period or month (its first day); None for one written for this
    # period. Only such a request can be ended from this period ("Zakończ od tego okresu").
    carried_from: date | None = None
    # Ended from exactly this period (no longer counts here), and who ended it.
    ended: bool = False
    ended_by: EndedByName = ""


class RequestDecisionIn(Schema):
    manager_priority: PriorityName | None = None
    manager_rejected: bool | None = None


class RequestEndDecisionIn(Schema):
    # false = "Przywróć": take back a manager's ending from exactly this period.
    ended: bool = True


def _managed_period(request, period_id: UUID) -> tuple[TenantContext, SchedulePeriod]:
    ctx, period = context_for(request, SchedulePeriod, period_id)
    ctx.require_manager_of(period.location)
    return ctx, period


def late_after(period: SchedulePeriod) -> datetime:
    """Changes from this moment on are "after the deadline": the day after the deadline, midnight local time, but
    never before the deadline was set (a day in the past does not make everything entered so far late)."""
    tz = ZoneInfo(period.location.timezone)
    after = datetime.combine(period.deadline + timedelta(days=1), time(0), tzinfo=tz)
    return max(after, period.deadline_set_at) if period.deadline_set_at else after


@router.get("/periods/{period_id}/availability", response={200: AvailabilityGridOut, 403: ErrorOut, 404: ErrorOut})
def availability_grid(request, period_id: UUID):
    """Employees × days of the period: what each person marked, who finished, what changed after the deadline."""
    ctx, period = _managed_period(request, period_id)
    profiles = list(
        ctx.qs(EmployeeProfile)
        .filter(works_in_q(period.location), is_active=True)
        .select_related("membership__user")
        .prefetch_related("positions")
        .order_by("pk")
    )
    profiles.sort(key=lambda p: by_surname(p.membership.user))
    return AvailabilityGridOut(
        period=GridPeriodOut(
            id=period.pk,
            location_id=period.location_id,
            location_name=period.location.name,
            start=period.start,
            end=period.end,
            status=period.status,
            deadline=period.deadline,
            requested_at=period.availability_requested_at,
        ),
        employees=_grid_rows(ctx, period, profiles),
    )


def _grid_rows(
    ctx: TenantContext,
    period: SchedulePeriod,
    profiles: list[EmployeeProfile],
    start: date | None = None,
    end: date | None = None,
) -> list[GridEmployeeOut]:
    """The people's rows of the period's grid; `start` and `end` for other days than the period's."""
    days: dict = {p.pk: [] for p in profiles}
    cutoff = late_after(period)
    rows = ctx.qs(AvailabilityDay).filter(
        employee__in=profiles, date__gte=start or period.start, date__lte=end or period.end
    )
    for row in rows.order_by("date"):
        by_manager = row.source == AvailabilityDay.Source.MANAGER
        late = row.updated_at >= cutoff and not by_manager and period.start <= row.date <= period.end
        days[row.employee_id].append(GridDayOut(**_day_out(row).dict(), late=late, by_manager=by_manager))
    submissions = {s.employee_id: s for s in ctx.qs(AvailabilitySubmission).filter(period=period)}
    result = []
    for p in profiles:
        submission = submissions.get(p.pk)
        result.append(
            GridEmployeeOut(
                id=p.pk,
                name=p.membership.user.full_name or "Bez imienia",
                positions=sorted(pos.name for pos in p.positions.all() if pos.location_id == period.location_id),
                submitted_at=submission.submitted_at if submission else None,
                submitted_by_manager=submission is not None and submission.by_manager,
                days=days[p.pk],
                late_days=sum(1 for d in days[p.pk] if d.late),
                invited=p.membership.user.invited_phone != "",
            )
        )
    return result


NOT_HERE = "Tej osoby nie ma już wśród pracowników tego lokalu."
PAST = "Dni, które już minęły, nie da się zmienić."
ARRANGED_ELSEWHERE = (
    "Grafik na część tych dni ułożył już kierownik innego lokalu tej osoby. Uzgodnij z nim zmianę jej dyspozycji."
)
CHANGED_SINCE = "Dyspozycje tej osoby zmieniły się od przygotowania propozycji."


def _person_in(ctx: TenantContext, location: Location, employee_id: UUID) -> EmployeeProfile:
    """An active person of the location, as the grid lists them."""
    profile = (
        ctx.qs(EmployeeProfile)
        .filter(works_in_q(location), pk=employee_id, is_active=True)
        .select_related("membership__user")
        .first()
    )
    if profile is None:
        raise HttpError(404, NOT_HERE)
    return profile


def closed_and_arranged(
    ctx: TenantContext, profile: EmployeeProfile, start: date, end: date
) -> tuple[set[date], set[date]]:
    """Days this manager cannot change: past ones, and ones arranged in a location of the person that somebody else
    manages (availability is shared, so the change would silently differ from what that schedule used). And the days
    arranged in the manager's own locations, which stay open: they see the schedule and correct it themselves."""
    today = timezone.localdate()
    asked = days_between(start, end)
    closed = {day for day in asked if day < today}
    arranged: set[date] = set()
    managed = set(ctx.managed_locations().values_list("pk", flat=True))
    periods = ctx.qs(SchedulePeriod).filter(location__in=profile.location_ids(), start__lte=end, end__gte=start)
    for period in periods.exclude(status=SchedulePeriod.Status.COLLECTING):
        days = arranged if period.location_id in managed else closed
        days.update(days_between(period.start, period.end) & asked)
    return closed, arranged


def days_between(start: date, end: date) -> set[date]:
    return {start + timedelta(days=i) for i in range((end - start).days + 1)}


def _person_out(
    ctx: TenantContext,
    period: SchedulePeriod,
    profile: EmployeeProfile,
    start: date | None = None,
    end: date | None = None,
) -> PersonAvailabilityOut:
    start, end = start or period.start, end or period.end
    [row] = _grid_rows(ctx, period, [profile], start, end)
    closed, arranged = closed_and_arranged(ctx, profile, start, end)
    on_leave = {day for day in leave.days_not_mine(ctx, profile) if start <= day <= end} - closed
    return PersonAvailabilityOut(
        **row.dict(), locked=sorted(closed | on_leave), leave=sorted(on_leave), arranged=sorted(arranged)
    )


@router.get(
    "/periods/{period_id}/availability/{employee_id}",
    response={200: PersonAvailabilityOut, 400: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def person_availability(
    request, period_id: UUID, employee_id: UUID, start: date | None = None, end: date | None = None
):
    """One person's availability as it is now, for the manager to change: the period's days, or the ones from `start`
    to `end` (also months nobody has made a period for yet)."""
    ctx, period = _managed_period(request, period_id)
    first, last = start or period.start, end or period.end
    if last < first or (last - first).days > MAX_AHEAD_DAYS:
        raise HttpError(400, "Kalendarz pokazuje najwyżej rok naraz.")
    return _person_out(ctx, period, _person_in(ctx, period.location, employee_id), first, last)


@router.put(
    "/periods/{period_id}/availability/{employee_id}",
    response={200: PersonAvailabilityOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def save_person_availability(request, period_id: UUID, employee_id: UUID, payload: PersonAvailabilityIn):
    """The manager changes a person's availability (Piotr, 27.12.2026) on any days from today on, also outside the
    period and whatever its status: an arranged schedule stays as it is and shows the new problems. The person gets one
    notification for the whole save."""
    ctx, period = _managed_period(request, period_id)
    ctx.require_writable()
    states = {day.date: (day.state, hours_in(day)) for day in payload.days}
    profile = change_person_days(ctx, period.location, employee_id, states, period=period, complete=payload.complete)
    return _person_out(ctx, period, profile)


DayValue = tuple[str, Hours]


def change_person_days(
    ctx: TenantContext,
    location: Location,
    employee_id: UUID,
    states: dict[date, DayValue],
    period: SchedulePeriod | None = None,
    complete: bool | None = None,
    seen: dict[date, DayValue] | None = None,
) -> EmployeeProfile:
    """A manager of the location changes a person's days: the window "Zmień" and an accepted plan of the assistant
    (`apps/assistant/calendars.py`). `period`: the one `complete` is about. `seen`: what the days were when the plan was
    made; a day changed since then (to something else than wanted) refuses everything."""
    today = timezone.localdate()
    if states and max(states) > today + timedelta(days=MAX_AHEAD_DAYS):
        raise HttpError(400, "Można zaznaczać najwyżej rok naprzód.")
    with transaction.atomic():
        lock_person(_person_in(ctx, location, employee_id))
        profile = _person_in(ctx, location, employee_id)  # as the last change left it
        changed = changed_days(ctx, profile, states)
        if seen is not None and set(changed) & set(changed_days(ctx, profile, seen)):
            raise HttpError(409, CHANGED_SINCE)
        if changed:
            closed = closed_and_arranged(ctx, profile, min(changed), max(changed))[0] & set(changed)
            if closed:
                raise HttpError(409, PAST if min(closed) < today else ARRANGED_ELSEWHERE)
            if leave.days_not_mine(ctx, profile) & set(changed):  # always "nie mogę", so a change opens them
                raise HttpError(409, leave.NOT_YOURS)
            _write_days(ctx, profile, changed, AvailabilityDay.Source.MANAGER)
            leave.release(
                profile, {day for day, (state, _) in changed.items() if state != AvailabilityState.CANNOT}, ctx.user
            )
        completed = period is not None and _set_complete(ctx, period, profile, complete)
        if (changed or completed) and profile.membership.user_id != ctx.user.pk:
            about = {"start": period.start.isoformat(), "end": period.end.isoformat()} if period is not None else {}
            notify(
                ctx.company.pk,
                [profile.membership.user_id],
                "availability_set",
                {
                    "days": [day.isoformat() for day in sorted(changed)],
                    "complete": completed,
                    **about,
                    "location_name": location.name,
                },
            )
    return profile


# A day without a row: "mogę", the whole day.
UNMARKED: DayValue = (AvailabilityState.NEUTRAL.value, NO_HOURS)


def marked_days(ctx: TenantContext, profile: EmployeeProfile, days: Iterable[date]) -> dict[date, DayValue]:
    """What the person's calendar has on these days; days without a row are left out (`UNMARKED`)."""
    rows = ctx.qs(AvailabilityDay).filter(employee=profile, date__in=list(days))
    return {day: (state, tuple(hours)) for day, state, *hours in rows.values_list("date", "state", *HOUR_FIELDS)}


def changed_days(ctx: TenantContext, profile: EmployeeProfile, states: dict[date, DayValue]) -> dict[date, DayValue]:
    """The days that really differ from the calendar: a day sent as it is keeps who marked it and when."""
    now = marked_days(ctx, profile, states)
    return {day: value for day, value in states.items() if value != now.get(day, UNMARKED)}


def _set_complete(ctx: TenantContext, period: SchedulePeriod, profile: EmployeeProfile, complete: bool | None) -> bool:
    """ "To już komplet" for the person, also in the periods within the same days of the manager's other locations
    (availability is shared). True when it answered something that still waited for the person."""
    if complete is None:
        return False
    within = ctx.qs(SchedulePeriod).filter(
        location__in=profile.location_ids() & set(ctx.managed_locations().values_list("pk", flat=True)),
        status=SchedulePeriod.Status.COLLECTING,
        start__gte=period.start,
        end__lte=period.end,
    )
    submissions = AvailabilitySubmission.objects.for_company(ctx.company)
    if not complete:
        submissions.filter(employee=profile, period__in={period, *within}, by_manager=True).delete()
        return False
    made = [
        submissions.get_or_create(company=ctx.company, employee=profile, period=each, defaults={"by_manager": True})[1]
        for each in {period, *within}
    ]
    return any(made)


def _manager_request_out(row: TextRequest, period: SchedulePeriod | None = None) -> ManagerRequestOut:
    """`period`: the period on screen (whether the request was written for it, or carried over and maybe ended)."""
    carried = period is not None and not row.is_own([period])
    summary = _summary(row)
    if summary and row.status == TextRequest.Status.INTERPRETED and (row.interpretation or {}).get("partial"):
        summary += " Resztę wiadomości asystent zostawił Tobie do przeczytania."
    return ManagerRequestOut(
        id=row.pk,
        employee_id=row.employee_id,
        employee_name=row.employee.membership.user.full_name or "Bez imienia",
        text=row.text,
        status=row.status,
        summary=summary,
        employee_corrected=row.employee_corrected,
        unread_reason=row.unread_reason,
        can_reread=_can_reread(row),
        manager_priority=row.manager_priority,
        manager_rejected=row.manager_rejected,
        created_at=row.created_at,
        asked=AskedOut(text=row.answer_to.text, question=row.answer_to.question) if row.answer_to else None,
        exchange=_exchange(row),
        lasting=row.lasting,
        carried_from=row.starts_on if carried else None,
        ended=carried and row.ends_from is not None and row.ends_from <= period.start,
        ended_by=row.ended_by_whom,
    )


NOT_READ_ANY_MORE = (
    "Ta osoba jest wyłączona z grafiku albo nie pracuje już w tym lokalu, więc asystent nie czyta jej wiadomości. "
    "Przeczytaj tę prośbę samodzielnie."
)


def _can_reread(row: TextRequest) -> bool:
    return (
        llm.is_enabled()
        and row.status == TextRequest.Status.NEEDS_MANAGER
        and row.unread_reason in (TextRequest.UnreadReason.OFF, TextRequest.UnreadReason.FAILED)
        and not row.manager_rejected
    )


@router.get("/periods/{period_id}/requests", response={200: list[ManagerRequestOut], 403: ErrorOut, 404: ErrorOut})
def period_requests(request, period_id: UUID):
    """Requests in words for this period, oldest first. Only managers see them."""
    ctx, period = _managed_period(request, period_id)
    # A lasting request ended from exactly this period stays on its list as ended (who ended it, "Przywróć").
    person = works_in_q(period.location_id, prefix="employee__")
    ended_here = Q(person, TextRequest.lasting_from(period.start, ended=True))
    rows = (
        ctx.qs(TextRequest)
        .filter(TextRequest.for_periods([period]) | ended_here)
        .exclude(status__in=[TextRequest.Status.SUPERSEDED, TextRequest.Status.ANSWERED])
        .exclude(interpretation__type="out_of_scope", interpretation__type__isnull=False)
        .select_related("employee__membership__user", "period", EXCHANGE)
    )
    return [_manager_request_out(r, period) for r in rows.order_by("created_at")]


@router.post(
    "/periods/{period_id}/requests/{request_id}/end",
    response={200: ManagerRequestOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def end_request(request, period_id: UUID, request_id: UUID, payload: RequestEndDecisionIn):
    """ "Zakończ od tego okresu": a lasting request written earlier stops counting from this period on (the person
    gets a notification). `ended: false` brings back a manager's ending from exactly this period."""
    ctx, period = _managed_period(request, period_id)
    ctx.require_writable()
    with transaction.atomic():
        row = (
            ctx.qs(TextRequest)
            .select_for_update(of=("self",))
            .filter(pk=request_id)
            .filter(works_in_q(period.location_id, prefix="employee__"))
            .select_related("period", "employee__membership__user")
            .first()
        )
        if row is None:
            raise HttpError(404, "Nie znaleziono tej prośby.")
        if row.is_own([period]) or not row.lasting or row.status not in TextRequest.SAVED:
            raise HttpError(409, "Od tego okresu można zakończyć tylko prośbę na stałe z wcześniejszego okresu.")
        if row.starts_on > period.start:
            raise HttpError(409, "Ta prośba zaczyna obowiązywać później. Odśwież stronę.")
        if payload.ended:
            if row.ends_from is not None and row.ends_from <= period.start:
                raise HttpError(409, "Ta prośba jest już zakończona. Odśwież stronę.")
            row.ends_from, row.ended_by = period.start, ctx.user
        else:
            if row.ends_from != period.start or row.ended_by_whom != "manager":
                raise HttpError(409, "Tej prośby nie da się tu przywrócić. Odśwież stronę.")
            row.ends_from, row.ended_by = None, None
        row.save(update_fields=["ends_from", "ended_by", "updated_at"])
        if payload.ended:
            notify(
                ctx.company.pk,
                [row.employee.membership.user_id],
                "request_ended",
                {"text": row.text[:80], "from": period.start.isoformat(), "location_name": period.location.name},
            )
    return _manager_request_out(row, period)


@router.patch(
    "/requests/{request_id}",
    response={200: ManagerRequestOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def update_request(request, request_id: UUID, payload: RequestDecisionIn):
    """The manager rejects a request, or marks it as more or less important than usual."""
    ctx, row = context_for(request, TextRequest, request_id)
    ctx.require_manager_of(row.location)
    ctx.require_writable()
    with transaction.atomic():
        row = ctx.qs(TextRequest).select_for_update().get(pk=row.pk)
        if row.status in (TextRequest.Status.SUPERSEDED, TextRequest.Status.ANSWERED):
            raise HttpError(409, "Ta wiadomość nie jest już aktywną prośbą. Odśwież listę.")
        if payload.manager_priority is not None:
            row.manager_priority = payload.manager_priority
        if payload.manager_rejected is not None:
            row.manager_rejected = payload.manager_rejected
        row.save(update_fields=["manager_priority", "manager_rejected", "updated_at"])
    return _manager_request_out(row)


@router.post(
    "/requests/{request_id}/reread",
    response={200: ManagerRequestOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def reread_request(request, request_id: UUID):
    """Hand a request to the assistant again: one that came while it was switched off, or when the call failed."""
    ctx, row = context_for(request, TextRequest, request_id)
    ctx.require_manager_of(row.location)
    ctx.require_writable()
    with transaction.atomic():
        row = ctx.qs(TextRequest).select_for_update().get(pk=row.pk)
        if not _can_reread(row):
            raise HttpError(409, "Tej prośby nie da się teraz dać asystentowi. Odśwież stronę.")
        if not may_be_read(row):
            raise HttpError(409, NOT_READ_ANY_MORE)
        was_off = row.unread_reason == TextRequest.UnreadReason.OFF
        row.status = TextRequest.Status.NEW
        row.interpretation = None
        row.unread_reason = TextRequest.UnreadReason.NONE
        row.save(update_fields=["status", "interpretation", "unread_reason", "updated_at"])
        queue_request(row)
        if was_off:
            # The person wrote it when the screen said only the manager reads it: tell them it went further.
            notify(ctx.company.pk, [row.employee.membership.user_id], "request_to_assistant", {"text": row.text[:80]})
    return _manager_request_out(row)
