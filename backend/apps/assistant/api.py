"""The manager talks to the assistant: a command in words becomes a plan, and nothing changes until the manager
accepts it. Accepted instructions about people form an ordered list (higher = more important)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from django.db import transaction
from django.utils import timezone
from ninja import Field, File, Form, Router, Schema, UploadedFile
from ninja.errors import HttpError
from ninja.responses import Status

from apps.assistant import (
    actions,
    agreements,
    calendars,
    claims,
    collecting,
    companywide,
    leaves,
    llm,
    location_days,
    proposal,
    reminders,
    services,
    shifts,
)
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.core import native
from apps.core.months import period_name
from apps.core.schemas import ErrorOut
from apps.staffing.models import EmployeeProfile, ShiftType, works_in_q
from apps.tenancy import people_list
from apps.tenancy.context import TenantContext, context_for
from apps.tenancy.models import Location

router = Router(tags=["assistant"])

CommandStatusName = Literal["queued", "ready", "unavailable", "failed", "applied", "dismissed"]


class CommandIn(Schema):
    client_message_id: UUID | None = None
    text: str = Field(min_length=1, max_length=1000)
    period_id: UUID | None = None
    # The period on the manager's screen ("ten grafik"), also a published one, which takes no agreements.
    screen_period_id: UUID | None = None


class ToConfirmOut(Schema):
    """One sensitive change of a plan (who manages a location…): it has a button of its own."""

    number: int
    line: str
    # The old and the new value, "" when the sentence says everything.
    before: str
    after: str
    button: str
    # "closed": nobody confirmed it while the plan could be accepted.
    state: Literal["waiting", "done", "closed"]
    # What to say once it is confirmed.
    saved: str


class PlanChangeOut(Schema):
    """One line of a plan as the chat draws it: "Tomasz Wójcik" in bold, then what changes, then what there is now."""

    # The person or the thing the change is about; "" when the sentence has no such start.
    title: str
    text: str
    # "Teraz: „chętnie”", once the plan is accepted "Było: „chętnie”"; "" when there is nothing to compare.
    before: str


class OtherLocationOut(Schema):
    id: UUID
    name: str


class AssistantCommandOut(Schema):
    id: UUID
    text: str
    # The name of the file sent with the message (a list of people to invite), else None.
    file_name: str | None
    status: CommandStatusName
    # The assistant's short answer and, when it could not act, its question.
    reply: str | None
    question: str | None
    # What accepting the plan will do, and what it would mean on the last schedule.
    changes: list[PlanChangeOut]
    effects: list[str]
    # What was asked for and is so already: a part of the answer.
    already: list[str]
    # What was left out, will not work or has a cost.
    warnings: list[str]
    # How the plan is saved and who hears about it, only while it waits.
    info: list[str]
    # `changes` as whole sentences, and `already`, `warnings` and `info` in one list: phones with an older app read
    # these two.
    lines: list[str]
    notes: list[str]
    # Something "Zatwierdź zmiany" saves; the changes of `to_confirm` are not part of it.
    can_apply: bool
    to_confirm: list[ToConfirmOut]
    # An answer to a question (data or how-to) with nothing to approve: the screen adds a note to check the data.
    informational: bool
    created_at: datetime
    expires_at: datetime
    rule_set_id: UUID | None
    period_label: str
    consumed_at: datetime | None
    # What to say under a plan that was accepted or dismissed: the app's sentences, worded for the screen that asks
    # (docs/plan.md 99). Empty while the plan waits. A new action adds its sentence here, never a field of its own.
    outcome: list[str]
    # The fields below, up to `changes_agreements`, say the same one action at a time. Phones with an older app read
    # them, so they stay; the website and the current app read `outcome`.
    # The plan changes hours of published shifts (saved at once on acceptance).
    has_hours: bool
    # Only hours: the plan does not depend on the period's agreements, so a published period does not close it.
    hours_only: bool
    # The plan invites people (saved at once on acceptance).
    has_invites: bool
    # The plan changes people's availability (saved at once on acceptance).
    has_availability: bool
    # The plan puts people on shifts or swaps them: in the published schedule at once, or in a draft the manager still
    # has to publish.
    shifts_in: Literal["published", "draft"] | None
    # The plan approves or turns down volunteers for given-away shifts (at once, in the published schedule).
    decides_claims: bool
    # The plan reminds people about their availability (sent at once on acceptance).
    has_reminder: bool
    # Accepting asks people for their availability for the first time.
    asks_availability: bool
    # Accepting changes "Zasady" of locations of the company for good (only the owner's plans).
    changes_company_rules: bool
    # Accepting closes a location on some days or changes the staffing of single dates ("Ustawienia lokalu").
    changes_days: bool
    # Nothing about the period's agreements: a published period does not close the plan.
    outside_agreements: bool
    # The plan changes the period's agreements (rules, instructions about people).
    changes_agreements: bool
    # Accepting the plan arranges the period's schedule again; `run_id` is that arranging once accepted.
    arranges: bool
    run_id: UUID | None
    # The message is about this other location of the person: the screen offers "Przejdź do rozmowy: …" with the same
    # text in that chat's field. Nothing of it was proposed here.
    other_location: OtherLocationOut | None = None


class InstructionOut(Schema):
    id: UUID
    text: str
    # False when the instruction names only days that have passed (kept on the list until removed).
    active: bool


class AgreedRuleOut(Schema):
    code: str
    label: str
    enabled: bool
    is_hard: bool
    details: str
    changed: bool


class InstructionsOut(Schema):
    # False when no API key is set: commands are not read, rules are set by hand.
    assistant_enabled: bool
    items: list[InstructionOut]
    rule_set_id: UUID | None
    period_id: UUID | None
    period_label: str
    period_requested: bool
    consumed_at: datetime | None
    closed: bool
    rules: list[AgreedRuleOut]


class PreviousAgreementsOut(Schema):
    # The newest earlier period with agreements; None when there is nothing to copy from.
    period_label: str | None
    rules: list[AgreedRuleOut]
    items: list[InstructionOut]


class CopyAgreementsIn(Schema):
    # Only what the manager ticked is copied; an empty choice copies nothing.
    period_id: UUID | None = None
    rule_codes: list[str] = Field(default_factory=list, max_length=100)
    instruction_ids: list[UUID] = Field(default_factory=list, max_length=200)


class InstructionOrderIn(Schema):
    # Every instruction of the location, most important first.
    ids: list[UUID] = Field(max_length=200)
    period_id: UUID | None = None


def _notes(command: AssistantCommand, plan: dict) -> list[str]:
    """The plan's notes. The ones about what accepting it will do are dropped once the manager has decided."""
    notes = plan.get("notes") or []
    if command.status == AssistantCommand.Status.READY:
        return notes
    promises = (
        services.HOURS_NOTE,
        services.INVITES_NOTE,
        services.CONFIRM_NOTE.split("{")[0],
        calendars.SAVED_NOTE,
        reminders.SENT_NOTE,
        collecting.SENT_NOTE,
        claims.SAVED_NOTE,
        companywide.SAVED_NOTE,
        location_days.SAVED_NOTE,
        claims.OTHERS_NOTE.split("{")[0],
    )
    about_shifts = {entry["note"] for entry in plan.get("shifts") or []}
    return [note for note in notes if not note.startswith(promises) and note not in about_shifts]


# An app from before the buttons of important changes (plan.md 90) shows neither them nor the entries they belong to.
NO_BUTTONS = (
    "{lines} Ważne zmiany potwierdzasz osobnym przyciskiem, a ta wersja aplikacji go nie ma. Zaktualizuj aplikację "
    "albo otwórz tę rozmowę na stronie Grafikomatu: propozycja tam czeka."
)


def _without_buttons(
    reply: str | None, notes: list[str], waiting: list[str], rest: bool
) -> tuple[str | None, list[str]]:
    """The answer for a screen without those buttons: what waits and where to confirm it, in place of the note that
    names a button it does not have. With nothing else to show, such a plan would look like no proposal at all."""
    notes = [note for note in notes if not note.startswith(services.CONFIRM_NOTE.split("{")[0])]
    if not waiting:
        return reply, notes
    words = NO_BUTTONS.format(lines=" ".join(waiting))
    if rest:
        words = f"{words} {services.NOT_WITH_THE_REST}"
    return (reply, [words, *notes]) if reply else (words, notes)


def _command_out(command: AssistantCommand, request) -> AssistantCommandOut:
    plan = command.plan or {}
    expires_at = command.created_at + services.COMMAND_MAX_AGE
    consumed_at = command.rule_set.consumed_at if command.rule_set_id else None
    does = {action.name for action in actions.in_plan(plan)}
    fresh = timezone.now() < expires_at
    waits = fresh and command.status in (AssistantCommand.Status.READY, AssistantCommand.Status.APPLIED)
    outside = actions.outside_agreements(plan)
    can_apply = (
        command.status == AssistantCommand.Status.READY
        and bool(actions.ordinary(plan))
        and fresh
        and (outside or (command.rule_set_id is not None and consumed_at is None))
    )
    to_confirm = [
        ToConfirmOut(
            number=entry["number"],
            line=entry["line"],
            before=entry["before"],
            after=entry["after"],
            button=actions.button_of(action, entry),
            state="done" if entry["confirmed_at"] else "waiting" if waits else "closed",
            saved=action.saved,
        )
        for action, entry in actions.to_confirm(plan)
    ]
    # With the app's sentences about leave, which are kept apart so that the model never gets them (`leaves.shown`).
    seen = leaves.shown(plan, waiting=command.status == AssistantCommand.Status.READY)
    reply, notes = seen["reply"], [*seen["notes"], *_notes(command, plan)]
    if to_confirm and not native.app_shows(request, "confirm"):
        waiting = [change.line for change in to_confirm if change.state == "waiting"]
        reply, notes = _without_buttons(reply, notes, waiting, can_apply)
    changes, problems = proposal.changes(seen["lines"], saved=command.status == AssistantCommand.Status.APPLIED)
    sorted_notes = proposal.sorted_notes(notes)
    return AssistantCommandOut(
        id=command.pk,
        text=command.text,
        file_name=(command.attachment or {}).get("name") or None,
        status=command.status,
        reply=reply,
        question=seen["question"],
        changes=[PlanChangeOut(**change._asdict()) for change in changes],
        effects=plan.get("effects") or [],
        already=sorted_notes.already,
        warnings=[*problems, *sorted_notes.warnings],
        info=sorted_notes.info if command.status == AssistantCommand.Status.READY else [],
        lines=seen["lines"],
        notes=notes,
        can_apply=can_apply,
        to_confirm=to_confirm,
        informational=command.status == AssistantCommand.Status.READY and plan.get("informational") is True,
        created_at=command.created_at,
        expires_at=expires_at,
        rule_set_id=command.rule_set_id,
        period_label=agreements.label(command.rule_set),
        consumed_at=consumed_at,
        outcome=actions.outcome(
            plan,
            command.status,
            on_phone=native.app_platform(request) is not None,
            app_shows=native.named_by_app(request),
        ),
        has_hours="hours" in does,
        hours_only="hours" in does and not does & {"agreements", "arrange"},
        has_invites="invites" in does,
        has_availability="availability" in does,
        shifts_in=shifts.where_saved(plan),
        decides_claims="claims" in does,
        has_reminder="reminder" in does,
        asks_availability="ask" in does,
        changes_company_rules="company_rules" in does,
        changes_days="days" in does,
        outside_agreements=outside,
        changes_agreements="agreements" in does,
        arranges="arrange" in does,
        run_id=command.generation_run_id,
        other_location=plan.get("other_location") or None,
    )


def _managed_location(request, location_id: UUID) -> tuple[TenantContext, Location]:
    ctx, location = context_for(request, Location, location_id)
    ctx.require_manager_of(location)
    return ctx, location


def _managed_command(request, command_id: UUID) -> tuple[TenantContext, AssistantCommand]:
    ctx, command = context_for(request, AssistantCommand, command_id)
    ctx.require_manager_of(command.location)
    if command.created_by_id != ctx.user.pk:
        raise HttpError(404, "Nie znaleziono.")
    return ctx, command


def _agreed_rules(ctx: TenantContext, location: Location, rule_set) -> list[AgreedRuleOut]:
    from apps.rules.api import _rules_out
    from apps.rules.services import NUMBER_PARAMS

    rule_data = _rules_out(agreements.scope(ctx, location, rule_set))
    positions = {str(p.id): p.name for p in rule_data.positions}
    shifts = {str(s.id): s.name for s in rule_data.shift_types}
    changed = set(rule_set.changed_codes) if rule_set else set()

    def details(item):
        return "; ".join(
            f"{NUMBER_PARAMS[key][2]}: {value}"
            if key in NUMBER_PARAMS
            else positions.get(str(value), shifts.get(str(value), str(value)))
            for key, value in item.params.items()
            if value is not None
        )

    return [
        AgreedRuleOut(
            code=i.code,
            label=i.label,
            enabled=i.enabled,
            is_hard=i.is_hard,
            details=details(i),
            changed=i.code in changed,
        )
        for i in rule_data.items
    ]


def _names(ctx: TenantContext, location: Location) -> tuple[dict[str, str], dict[str, str]]:
    people = ctx.qs(EmployeeProfile).filter(works_in_q(location)).select_related("membership__user")
    names = {str(p.pk): p.membership.user.full_name or "Bez imienia" for p in people}
    return names, {str(s.pk): s.name for s in ctx.qs(ShiftType).filter(location=location)}


def _previous_out(ctx: TenantContext, location: Location, period_id=None) -> PreviousAgreementsOut:
    source = agreements.previous(location, period_id)
    period = agreements.agreement_period(location, period_id)
    rules, rows = agreements.copyable(location, source, agreements.current(location, period_id), period)
    codes = {i["code"] for i in rules}
    names, shift_names = _names(ctx, location)
    return PreviousAgreementsOut(
        period_label=agreements.label(source) if source and (rules or rows) else None,
        rules=[i for i in _agreed_rules(ctx, location, source) if i.code in codes] if codes else [],
        items=[
            InstructionOut(id=row.pk, text=services.instruction_text(row, names, shift_names), active=True)
            for row in rows
        ],
    )


def _instructions_out(ctx: TenantContext, location: Location, period_id=None) -> InstructionsOut:
    from apps.scheduling.models import SchedulePeriod

    rule_set = agreements.current(location, period_id)
    period = agreements.target_period(location, period_id)
    rules = [i for i in _agreed_rules(ctx, location, rule_set) if i.enabled or i.changed]
    names, shift_names = _names(ctx, location)
    today = timezone.localdate()
    rows = ctx.qs(ManagerInstruction).filter(location=location, rule_set=rule_set).order_by("position", "created_at")
    return InstructionsOut(
        assistant_enabled=llm.is_enabled(),
        rule_set_id=rule_set.pk if rule_set else None,
        period_id=period.pk if period else None,
        period_label=(
            period_name(period.start, period.end)
            if period and agreements.takes_agreements(period)
            else agreements.label(rule_set)
        ),
        consumed_at=rule_set.consumed_at if rule_set else None,
        period_requested=bool(period and agreements.takes_agreements(period)),
        closed=bool(
            (rule_set and rule_set.consumed_at) or (period and period.status == SchedulePeriod.Status.PUBLISHED)
        ),
        rules=rules,
        items=[
            InstructionOut(
                id=row.pk,
                text=services.instruction_text(row, names, shift_names),
                active=not services.readings.is_over(row.data or {}, today),
            )
            for row in rows
        ],
    )


@router.get(
    "/locations/{location_id}/assistant-commands",
    response={200: list[AssistantCommandOut], 403: ErrorOut, 404: ErrorOut},
)
def assistant_history(request, location_id: UUID):
    """The current manager's latest 50 messages in this location, oldest first."""
    ctx, location = _managed_location(request, location_id)
    rows = list(
        ctx.qs(AssistantCommand)
        .select_related("rule_set__period")
        .filter(location=location, created_by=ctx.user)
        .order_by("-created_at", "-pk")[:50]
    )
    return [_command_out(row, request) for row in reversed(rows)]


@router.post(
    "/locations/{location_id}/assistant-commands",
    response={
        201: AssistantCommandOut,
        400: ErrorOut,
        402: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        429: ErrorOut,
    },
)
def send_assistant_command(request, location_id: UUID, payload: CommandIn):
    """Tell the assistant in words what to change in how this location's schedule is arranged."""
    ctx, location = _managed_location(request, location_id)
    ctx.require_writable()
    return Status(
        201,
        _command_out(
            services.submit_command(
                ctx,
                location,
                payload.text,
                payload.period_id,
                client_message_id=payload.client_message_id,
                screen_period_id=payload.screen_period_id,
            ),
            request,
        ),
    )


FILE_MESSAGE = "Zaproś osoby z tego pliku."


@router.post(
    "/locations/{location_id}/assistant-commands/file",
    response={
        201: AssistantCommandOut,
        400: ErrorOut,
        402: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
        429: ErrorOut,
    },
)
def send_assistant_file(
    request,
    location_id: UUID,
    file: File[UploadedFile],
    text: Form[str] = "",
    period_id: Form[UUID | None] = None,
):
    """A message with a file (CSV, XLSX, PDF, text): usually a list of people to invite. The file is read here,
    in the request; the assistant gets its text with phone numbers hidden, and only the file's name is kept."""
    ctx, location = _managed_location(request, location_id)
    ctx.require_writable()
    if len(text) > 1000:
        raise HttpError(400, "Wiadomość jest za długa. Najwyżej 1000 znaków.")
    if file.size and file.size > people_list.MAX_FILE_BYTES:
        raise HttpError(400, people_list.TOO_BIG)
    name = (file.name or "plik").rsplit("/", 1)[-1][:120]
    rows = people_list.file_lines(name, file.read(people_list.MAX_FILE_BYTES + 1))
    content = people_list.as_text(rows)
    if not content.strip():
        raise HttpError(400, "Ten plik jest pusty.")
    attachment = {"name": name, "text": content}
    if name.lower().endswith(".csv"):
        people, _ = people_list.find_people(rows, positions={})
        if people:
            attachment["csv_people_count"] = len(people)
    command = services.submit_command(ctx, location, text.strip() or FILE_MESSAGE, period_id, attachment=attachment)
    return Status(201, _command_out(command, request))


@router.get("/assistant-commands/{command_id}", response={200: AssistantCommandOut, 403: ErrorOut, 404: ErrorOut})
def assistant_command(request, command_id: UUID):
    """Poll this until the status is no longer "queued"."""
    _, command = _managed_command(request, command_id)
    return _command_out(command, request)


@router.post(
    "/assistant-commands/{command_id}/apply",
    response={
        200: AssistantCommandOut,
        400: ErrorOut,
        402: ErrorOut,
        403: ErrorOut,
        404: ErrorOut,
        409: ErrorOut,
    },
)
def apply_assistant_command(request, command_id: UUID):
    """Accept the plan: the rule list, the instructions, the hours and people's availability change as the plan's
    lines say, and the arranging it asks for starts (when it cannot start, nothing is saved)."""
    ctx, command = _managed_command(request, command_id)
    ctx.require_writable()
    services.apply_command(ctx, command)
    return _command_out(command, request)


@router.post(
    "/assistant-commands/{command_id}/confirm/{number}",
    response={200: AssistantCommandOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def confirm_assistant_change(request, command_id: UUID, number: int):
    """Accept one sensitive change of the plan (`to_confirm`), with its own button. The rest of the plan waits."""
    ctx, command = _managed_command(request, command_id)
    ctx.require_writable()
    services.confirm_command(ctx, command, number)
    return _command_out(command, request)


@router.post(
    "/assistant-commands/{command_id}/dismiss",
    response={200: AssistantCommandOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut},
)
def dismiss_assistant_command(request, command_id: UUID):
    """Throw the plan away; nothing changes."""
    ctx, command = _managed_command(request, command_id)
    ctx.require_writable()
    if command.status in (AssistantCommand.Status.READY, AssistantCommand.Status.QUEUED):
        ctx.qs(AssistantCommand).filter(
            pk=command.pk, status__in=[AssistantCommand.Status.READY, AssistantCommand.Status.QUEUED]
        ).update(
            status=AssistantCommand.Status.DISMISSED,
            decided_at=timezone.now(),
            attachment=services.drop_file_text(command.attachment),
        )
        command.refresh_from_db()
    return _command_out(command, request)


@router.get("/locations/{location_id}/instructions", response={200: InstructionsOut, 403: ErrorOut, 404: ErrorOut})
def location_instructions(request, location_id: UUID, period_id: UUID | None = None):
    """The manager's instructions about people, most important first."""
    ctx, location = _managed_location(request, location_id)
    return _instructions_out(ctx, location, period_id)


@router.delete(
    "/locations/{location_id}/agreed-rules/{code}",
    response={200: InstructionsOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def revert_agreed_rule(request, location_id: UUID, code: str, period_id: UUID | None = None):
    """Undo one rule agreed in the chat: the period uses the location's own setting for it again."""
    ctx, location = _managed_location(request, location_id)
    ctx.require_writable()
    with transaction.atomic():
        agreements.lock_location(location)
        rule_set = agreements.current(location, period_id)
        if rule_set is None or code not in rule_set.changed_codes:
            raise HttpError(404, "Tej zasady nie ma wśród ustaleń tego okresu.")
        agreements.require_open(rule_set)
        agreements.revert_rule(rule_set, code)
    return _instructions_out(ctx, location, period_id)


@router.get(
    "/locations/{location_id}/agreements/previous",
    response={200: PreviousAgreementsOut, 403: ErrorOut, 404: ErrorOut},
)
def previous_agreements(request, location_id: UUID, period_id: UUID | None = None):
    """What the manager may copy from the previous period into this one. Nothing is copied by itself."""
    ctx, location = _managed_location(request, location_id)
    return _previous_out(ctx, location, period_id)


@router.post(
    "/locations/{location_id}/agreements/copy",
    response={200: InstructionsOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def copy_previous_agreements(request, location_id: UUID, payload: CopyAgreementsIn):
    """Copy the ticked agreements of the previous period into this one (or into the waiting list)."""
    ctx, location = _managed_location(request, location_id)
    ctx.require_writable()
    if payload.rule_codes or payload.instruction_ids:
        with transaction.atomic():
            agreements.lock_location(location)
            agreements.copy_from_previous(
                location, payload.period_id, payload.rule_codes, payload.instruction_ids, ctx.user
            )
    return _instructions_out(ctx, location, payload.period_id)


@router.put(
    "/locations/{location_id}/instructions/order",
    response={200: InstructionsOut, 400: ErrorOut, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut},
)
def order_location_instructions(request, location_id: UUID, payload: InstructionOrderIn):
    """Change the order (importance) of the instructions; the list must name each of them once."""
    ctx, location = _managed_location(request, location_id)
    ctx.require_writable()
    with transaction.atomic():
        agreements.lock_location(location)
        rule_set = agreements.current(location, payload.period_id)
        if rule_set:
            agreements.require_open(rule_set)
        rows = {
            row.pk: row
            for row in ctx.qs(ManagerInstruction).filter(location=location, rule_set=rule_set).select_for_update()
        }
        if len(payload.ids) != len(rows) or set(payload.ids) != set(rows):
            raise HttpError(400, "Lista poleceń zmieniła się w międzyczasie. Odśwież stronę i spróbuj jeszcze raz.")
        services.renumber([rows[pk] for pk in payload.ids])
    return _instructions_out(ctx, location, payload.period_id)


@router.delete(
    "/instructions/{instruction_id}", response={204: None, 402: ErrorOut, 403: ErrorOut, 404: ErrorOut, 409: ErrorOut}
)
def delete_instruction(request, instruction_id: UUID):
    ctx, row = context_for(request, ManagerInstruction, instruction_id)
    ctx.require_manager_of(row.location)
    ctx.require_writable()
    location = row.location
    with transaction.atomic():
        agreements.lock_location(location)
        row = ctx.get(ManagerInstruction, pk=row.pk)
        if row.rule_set_id:
            agreements.require_open(row.rule_set)
        rule_set = row.rule_set
        row.delete()
        services.renumber(
            list(ctx.qs(ManagerInstruction).filter(location=location, rule_set=rule_set).order_by("position"))
        )
    return Status(204, None)
