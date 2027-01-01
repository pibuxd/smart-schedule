"""Keeping what was deleted for a day, listing it and restoring it (docs/plan.md, section 87).

Every deletion that can be undone is made by one function of the app it belongs to (`scheduling.editing.delete_version`,
`scheduling.periods.delete_period`, `pay.removal`): the screens and the assistant call the same one, and it returns the
`Deletion` it wrote here. `restore` checks the person's rights again and puts the thing back, or refuses with a
sentence when something newer is in the way: nothing ever comes back half.

Locks: the `Deletion` row is taken before anything else (then company → period → …, docs/plan.md, section 61).
Deleting an account does the same (`Forgetting`), so the two wait for each other instead of deadlocking.
"""

from __future__ import annotations

from datetime import datetime

from django.apps import apps
from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from ninja.errors import HttpError

from apps.deletions.models import KEEP, KEEP_ENTRY, Deletion
from apps.deletions.snapshot import links
from apps.staffing.models import EmployeeProfile
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Membership, Role

SCREEN, ASSISTANT = Deletion.Via.SCREEN, Deletion.Via.ASSISTANT

TOO_LATE = "Minęły 24 godziny od usunięcia, więc tego nie da się już przywrócić."
ALREADY_BACK = "To już zostało przywrócone."
FORGOTTEN = "Tego nie da się już przywrócić, bo ta osoba usunęła konto."
IN_THE_WAY = "Nie da się tego przywrócić, bo w tym czasie powstało coś, co się z tym kłóci."
NOT_YOURS = "Przywrócić to może tylko kierownik tego lokalu albo właściciel firmy."


def record(
    *, kind: str, company_id, location, user, via: str, facts: dict, payload: dict, needs=(), employee=None
) -> Deletion:
    """Write down a deletion made in the caller's transaction, after its rows are gone (what a person who is deleting
    their account at the same moment wrote is then gone too, and `without_gone` leaves it out)."""
    from apps.history import deleted as history

    rows, emptied = without_gone(without_deleted_accounts(payload.get("rows", [])))
    payload = {**payload, "rows": rows, "emptied": emptied}
    now = timezone.now()
    row = Deletion.objects.create(
        deleted_at=now,
        expires_at=now + KEEP,
        company_id=company_id,
        kind=kind,
        location=location,
        employee=employee,
        facts=facts,
        payload=payload,
        needs=sorted({str(pk) for pk in needs}),
        via=via,
        deleted_by=user,
    )
    history.deleted(row)
    return row


def may_restore(ctx: TenantContext, deletion: Deletion) -> bool:
    """Whoever could delete the thing today: the owner anything, a manager what belongs to a location they run."""
    if ctx.role == Role.OWNER:
        return True
    if not ctx.is_manager or deletion.location_id is None or deletion.facts.get("owner_only"):
        return False
    return ctx.managed_locations().filter(pk=deletion.location_id).exists()


def visible(ctx: TenantContext) -> QuerySet[Deletion]:
    """The company's deletions this person may restore, with the earlier ones (restored, or past their day)."""
    rows = Deletion.objects.for_company(ctx.company).select_related(
        "location", "deleted_by", "restored_by", "employee__membership__user"
    )
    if ctx.role == Role.OWNER:
        return rows
    if not ctx.is_manager:
        return rows.none()
    # `owner_only`: what only the owner may do, like taking a manager off a location (docs/plan.md, section 84).
    return rows.filter(location__in=ctx.managed_locations()).exclude(facts__has_key="owner_only")


def holds(company_id, pk, now: datetime | None = None) -> bool:
    """Something deleted that can still come back needs this row (a position of deleted shifts)."""
    return (
        Deletion.objects.for_company(company_id)
        .filter(payload__isnull=False, expires_at__gt=now or timezone.now(), needs__contains=[str(pk)])
        .exists()
    )


def restore(ctx: TenantContext, deletion_id) -> tuple[Deletion, list[str]]:
    """Put a deleted thing back. Returns it with what did not come back, in sentences for the person (a place that
    somebody else has taken since). 409 when it cannot come back at all."""
    from apps.deletions.kinds import KINDS
    from apps.history import deleted as history

    with transaction.atomic():
        row = Deletion.objects.for_company(ctx.company).select_for_update().filter(pk=deletion_id).first()
        if row is None:
            raise HttpError(404, "Nie znaleziono.")
        if not may_restore(ctx, row):
            raise HttpError(403, NOT_YOURS)
        if row.restored_at is not None:
            raise HttpError(409, ALREADY_BACK)
        if not row.restorable():
            raise HttpError(409, TOO_LATE if row.expires_at <= timezone.now() else FORGOTTEN)
        row.payload["rows"] = without_deleted_accounts(row.payload.get("rows", []))
        try:
            with transaction.atomic():
                notes = KINDS[row.kind].restore(row, ctx.user)
        except IntegrityError as error:
            raise HttpError(409, IN_THE_WAY) from error
        history.restored(row, ctx.user, (row.payload.get("state") or {}).get("profile"))
        row.restored_at, row.restored_by = timezone.now(), ctx.user
        row.payload, row.needs = None, []
        row.save(update_fields=["restored_at", "restored_by", "payload", "needs"])
    return row, notes


def empty_old(now: datetime | None = None) -> int:
    """Erase what was deleted more than a day ago (the entry stays), and entries older than a year. Returns how many
    were erased. Rows somebody is restoring right now wait for the next run."""
    now = now or timezone.now()
    with transaction.atomic():
        old = Deletion.objects.filter(payload__isnull=False, expires_at__lte=now)  # periodic job over all companies
        ids = list(old.select_for_update(skip_locked=True).values_list("pk", flat=True))
        Deletion.objects.filter(pk__in=ids).update(payload=None, needs=[])
    Deletion.objects.filter(deleted_at__lt=now - KEEP_ENTRY).delete()
    return len(ids)


# ------------------------------------------------------------------------------- a person deletes their account

# What a person wrote or marked themselves: deleting the account deletes it (`accounts.deletion`), so it must not wait
# here either, and must never come back with a restored period.
OWN_WORDS = (
    "availability.textrequest",
    "availability.availabilityday",
    "availability.availabilitypattern",
    "availability.availabilitysubmission",
)
COMMAND, INSTRUCTION = "assistant.assistantcommand", "assistant.managerinstruction"
# Kinds whose copy is a person's whole place in a company (`people.py`).
ABOUT_A_PERSON = ("person", "manager")


def without_people(rows: list[dict], profiles: set[str], users: set[str]) -> list[dict]:
    """The copied rows without what these people wrote (requests, availability, messages to the assistant) and without
    the manager's instructions about them; an instruction they gave as a manager loses its words, as in the live
    tables."""
    kept = []
    for item in rows:
        fields = item["fields"]
        about = str(fields.get("employee")) in profiles
        by = str(fields.get("created_by")) in users
        if (item["model"] in OWN_WORDS and about) or (item["model"] == COMMAND and by):
            continue
        if item["model"] == INSTRUCTION and about:
            continue
        if item["model"] == INSTRUCTION and by:
            item = {**item, "fields": {**fields, "source_text": ""}}
        kept.append(item)
    return kept


def without_gone(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """The copied rows without links to people who are gone for good (a profile nobody ever scheduled, an account):
    an optional link is emptied and a row that cannot exist without the person goes, as the database does it. Also
    which links were emptied ({"model", "pk", "field"}), so restoring can say that a place came back without a
    person."""
    from apps.accounts.models import User

    people = (EmployeeProfile, Membership, User)
    # A removed person's own rows are in the copy: they come back together.
    copied = {(apps.get_model(item["model"]), str(item["pk"])) for item in rows}
    wanted: dict = {}
    for item in rows:
        for fk in links(apps.get_model(item["model"])):
            value = item["fields"].get(fk.name)
            if value is not None and fk.related_model in people:
                wanted.setdefault(fk.related_model, set()).add(str(value))
    gone = set()
    for model, ids in wanted.items():
        there = {str(pk) for pk in model._base_manager.filter(pk__in=ids).values_list("pk", flat=True)}
        gone |= {(model, pk) for pk in ids - there} - copied
    emptied = []
    while gone:
        kept, lost = [], set()
        for item in rows:
            model = apps.get_model(item["model"])
            fields, drop, without = dict(item["fields"]), False, []
            for fk in links(model):
                if (fk.related_model, str(fields.get(fk.name))) in gone:
                    drop = drop or not fk.null
                    fields[fk.name] = None
                    without.append({"model": item["model"], "pk": str(item["pk"]), "field": fk.attname})
            if drop:
                lost.add((model, str(item["pk"])))
            else:
                kept.append({**item, "fields": fields})
                emptied += without
        rows, gone = kept, lost
    return rows, emptied


def _deleted_accounts(rows: list[dict]) -> tuple[set[str], set[str]]:
    """Profiles and accounts these rows mention whose person has deleted the account (kept only as "Osoba usunięta")."""
    from apps.accounts.models import User

    profiles = {str(item["fields"]["employee"]) for item in rows if item["fields"].get("employee")}
    users = {str(item["fields"]["created_by"]) for item in rows if item["fields"].get("created_by")}
    deleted_profiles = EmployeeProfile._base_manager.filter(pk__in=profiles, membership__user__deleted_at__isnull=False)
    deleted_users = User._base_manager.filter(pk__in=users, deleted_at__isnull=False)
    return (
        {str(pk) for pk in deleted_profiles.values_list("pk", flat=True)},
        {str(pk) for pk in deleted_users.values_list("pk", flat=True)},
    )


def without_deleted_accounts(rows: list[dict]) -> list[dict]:
    """The copied rows as they may be kept and restored now: nothing written by a person who has deleted their
    account. `record` and `restore` both ask, so an account deleted at the very moment of a deletion is covered."""
    return without_people(rows, *_deleted_accounts(rows))


class Forgetting:
    """Deleting an account also takes the person out of what waits here. Made as the first step of
    `accounts.deletion.delete_account`, before any other lock (the order `restore` uses), and finished as its last."""

    def __init__(self, user) -> None:
        from apps.accounts.models import User

        people = Q(membership__user=user)
        self.users = {str(user.pk)}
        if user.phone_e164:
            # Companies that invited this number and were not answered (docs/plan.md, section 69).
            people |= Q(membership__user__invited_phone=user.phone_e164)
            self.users |= {
                str(pk) for pk in User.objects.filter(invited_phone=user.phone_e164).values_list("pk", flat=True)
            }
        profiles = EmployeeProfile.objects.filter(people)
        self.profiles = {str(pk) for pk in profiles.values_list("pk", flat=True)}
        self.companies = set(Membership.objects.filter(user=user).values_list("company_id", flat=True))
        self.companies |= set(profiles.values_list("company_id", flat=True))
        # Companies the person was taken off not long ago: their place there waits to be restored (`people.py`).
        self.phone = user.phone_e164
        left = Deletion.objects.filter(kind__in=ABOUT_A_PERSON, payload__isnull=False)
        left = left.filter(Q(payload__state__user__in=sorted(self.users)) | Q(payload__state__phone=self.phone))
        self.companies |= set(left.values_list("company_id", flat=True))
        self.seen: set = set()
        self._forget()

    def _forget(self, gone: bool = False) -> None:
        waiting = Deletion.objects.filter(company_id__in=self.companies, payload__isnull=False)
        if not gone:
            waiting = waiting.exclude(pk__in=self.seen)
        for row in waiting.select_for_update().order_by("pk"):
            self.seen.add(row.pk)
            state = row.payload.get("state") or {}
            theirs = state.get("user") in self.users or state.get("profile") in self.profiles
            if row.kind in ABOUT_A_PERSON and (theirs or (self.phone and state.get("phone") == self.phone)):
                # The person's own removal from a location: nothing of them waits, and nothing can bring them back.
                row.payload, row.needs = None, []
                row.save(update_fields=["payload", "needs"])
                continue
            rows = without_people(row.payload.get("rows", []), self.profiles, self.users)
            emptied = []
            if gone:
                rows, emptied = without_gone(rows)
            if rows != row.payload.get("rows", []):
                row.payload["rows"] = rows
                row.payload["emptied"] = [*row.payload.get("emptied", []), *emptied]
                row.save(update_fields=["payload"])

    def finish(self) -> None:
        """The account is gone: also what was deleted while that went on, and links to rows that no longer exist."""
        self._forget(gone=True)
