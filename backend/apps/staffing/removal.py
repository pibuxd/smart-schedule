"""Removing a person from a location ("Usuń z lokalu"), and bringing a removed person back.

A person who works in several locations leaves only the one they are removed from (`leave_location`). Otherwise
the removal is for good: a person nobody ever scheduled is deleted with everything they entered. A person with shifts
in saved schedules cannot be deleted (hours and history would be lost), so the profile stays, hidden: `removed_at`
set, switched off, without positions, offers or manager instructions. A plain employee then loses access to the
company.

Either way their shifts that have not started yet become empty places (`apps/scheduling/freeing.py`, docs/plan.md,
section 84); the ones that have started stay theirs.

People who have not accepted their invitation yet work in the location like anyone else (docs/plan.md, section 69), so
the same removal ends their invitation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja.errors import HttpError

from apps.accounts.models import phone_for_text
from apps.staffing.models import EmployeeProfile, Position, PositionExperience
from apps.tenancy.models import Company, Invitation, InvitationStatus, Location, Membership, Role

if TYPE_CHECKING:
    from apps.deletions.models import Deletion
    from apps.deletions.people import Leaving
    from apps.scheduling.freeing import Freed

ONLY_THE_OWNER = "Kierownika i właściciela może usunąć z lokalu tylko właściciel firmy."
ONLY_THE_OWNER_SWITCHES = "O wyłączeniu kierownika i właściciela z grafiku decyduje tylko właściciel firmy."


def lock_company(company_id) -> None:
    """Taken first by whatever changes who works in a company (inviting, answering, cancelling, removing), so two of
    them never decide about the same number at once. Then the person (`lock_person`)."""
    Company.objects.select_for_update(no_key=True).filter(pk=company_id).first()


def lock_person(profile: EmployeeProfile) -> EmployeeProfile:
    """The profile as it is now, locked, or 404 when another manager has just removed the person entirely. Read alone:
    joined with the main location, a wait for a removal that moves it would end with no row at all."""
    locked = (
        EmployeeProfile.objects.for_company(profile.company_id)
        .select_for_update(no_key=True)
        .filter(pk=profile.pk)
        .first()
    )
    if locked is None:
        raise HttpError(404, "Nie znaleziono.")
    return locked


def may_remove(by: Membership, person: Membership, location: Location, *, waiting: bool) -> bool:
    """Whether `by`, who runs the location, may take the person off its people list, or switch them off the schedule and
    back on when it is their main one. Managers and the owner only by the owner (docs/plan.md, section 84); anybody may
    take themselves off the shifts. `waiting`: the person has not answered the invitation to this location. Whoever
    invited a manager of another location may still think again."""
    if by.role == Role.OWNER or by.pk == person.pk or not person.is_manager:
        return True
    return waiting and person.role == Role.MANAGER and location not in person.locations.all()


@transaction.atomic
def remove_from_location(
    profile: EmployeeProfile,
    location: Location,
    by=None,
    *,
    waiting: bool = False,
    via: str = "screen",
    leaving: Leaving | None = None,
) -> Deletion | None:
    """ "Usuń z lokalu": the person leaves this location, and with their only one the company's schedules. Two managers
    who remove the same person at once wait for each other; the second one decides on what the first one left. An
    invitation to this location that the person has not answered is cancelled.

    `by`: the manager who removes them (403 when they may not, `may_remove`), None when the person declined an
    invitation. `waiting`: that invitation has just been cancelled. The other managers of each location hear about
    shifts that are empty now; about a declined invitation the caller tells the managers of this location.

    A manager's removal can be restored for a day (docs/plan.md, section 96): the result is its entry of "Usunięte",
    None for the person's own answer, and None when it is a part of a bigger removal that writes its own
    (`leaving`: taking a manager off a location)."""
    from apps.deletions import people
    from apps.scheduling.freeing import free_shifts, lock_schedules, rescore, tell_managers

    lock_company(profile.company_id)
    lock_schedules(profile.company_id)
    profile = lock_person(profile)
    if profile.removed_at is not None or not profile.works_in(location):
        raise HttpError(404, "Nie znaleziono.")
    user = profile.membership.user
    unanswered = Invitation.objects.for_company(profile.company_id).filter(
        location=location, phone_e164=user.shown_phone, role=Role.EMPLOYEE, status=InvitationStatus.PENDING
    )
    if by is not None:
        remover = Membership.objects.for_company(profile.company_id).get(user=by)
        if not may_remove(remover, profile.membership, location, waiting=waiting or unanswered.exists()):
            raise HttpError(403, ONLY_THE_OWNER)
    own = None
    if by is not None and leaving is None:
        own = people.Leaving(profile.membership, location, by, via)
    unanswered.update(status=InvitationStatus.CANCELLED, decided_at=timezone.now())
    stays = profile.extra_locations.exists()
    freed = free_shifts(profile, by, location if stays else None)
    if stays:
        leave_location(profile, location)
    else:
        remove_employee(profile, keep=freed.anything)
    rescore(freed)
    name = user.full_name or phone_for_text(user.shown_phone)
    tell_managers(freed, name, by, told=location if by is None else None)
    if by is not None and freed.published and user.pk != by.pk and (stays or profile.membership.is_manager):
        _tell_person(user, location, freed)
    return own.done(people.PERSON) if own is not None else None


def _tell_person(user, location: Location, freed: Freed) -> None:
    """Somebody who still opens the company (another location, or a manager) sees fewer shifts and should know why."""
    from apps.notifications.services import notify

    payload = {
        "location_name": location.name,
        "count": len(freed.published),
        "date": freed.published[0].shift.date.isoformat(),
    }
    notify(location.company_id, [user.pk], "shifts_taken_off", payload)


@transaction.atomic
def remove_employee(profile: EmployeeProfile, *, keep: bool = False) -> bool:
    """True when the person is gone entirely, False when the profile stays hidden for the schedule history. `keep`: they
    had shifts until a moment ago, so the history of those names them."""
    from apps.assistant.models import ManagerInstruction
    from apps.leave.models import LeaveRequest
    from apps.marketplace.models import ShiftClaim, ShiftOffer
    from apps.marketplace.services import ACTIVE, cancel_offer, withdraw_claim
    from apps.notifications.models import Notification
    from apps.scheduling.models import Assignment, AssignmentEvent

    company_id = profile.company_id
    profile = lock_person(profile)
    membership = profile.membership
    held = AssignmentEvent.objects.for_company(company_id).filter(Q(from_employee=profile) | Q(to_employee=profile))
    scheduled = Assignment.objects.for_company(company_id).filter(employee=profile).exists() or held.exists()
    if not keep and not scheduled:
        if membership.role == Role.EMPLOYEE:
            Notification.objects.for_company(company_id).filter(user_id=membership.user_id).delete()
            membership.delete()  # takes the profile and everything the person entered with it
        else:
            profile.delete()  # a manager who worked shifts keeps managing
        return True

    for offer in ShiftOffer.objects.for_company(company_id).filter(offered_by=profile, status__in=ACTIVE):
        cancel_offer(offer, profile)
    for claim in ShiftClaim.objects.for_company(company_id).filter(employee=profile, status=ShiftClaim.Status.PENDING):
        withdraw_claim(claim, profile)
    ManagerInstruction.objects.for_company(company_id).filter(employee=profile).delete()
    LeaveRequest.objects.for_company(company_id).filter(employee=profile).delete()
    PositionExperience.objects.for_company(company_id).filter(employee=profile).delete()
    profile.positions.clear()
    profile.extra_locations.clear()
    profile.is_active = False
    profile.removed_at = timezone.now()
    profile.save(update_fields=["is_active", "removed_at"])
    return False


@transaction.atomic
def leave_location(profile: EmployeeProfile, location: Location) -> None:
    """The person stops working in one of their locations and keeps the others (docs/plan.md, section 27). From an
    extra location only that location goes; from the main one, an extra location becomes the main one. Their
    positions there and the manager's instructions about them there go too. Shifts that have started stay."""
    from apps.assistant.models import ManagerInstruction
    from apps.leave.services import tell_new_managers

    company_id = profile.company_id
    profile = lock_person(profile)
    positions = list(Position.objects.for_company(company_id).filter(location=location))
    PositionExperience.objects.for_company(company_id).filter(employee=profile, position__in=positions).delete()
    profile.positions.remove(*positions)
    ManagerInstruction.objects.for_company(company_id).filter(employee=profile, location=location).delete()
    if profile.home_location_id == location.pk:
        new_home = profile.extra_locations.order_by("name").first()
        profile.extra_locations.remove(new_home)
        profile.home_location = new_home
        profile.save(update_fields=["home_location"])
        tell_new_managers(profile, before=location)
    else:
        profile.extra_locations.remove(location)


def restore_employee(profile: EmployeeProfile, location: Location) -> None:
    """A removed person was invited again: back in the schedule, in the location that invited them. A plain employee
    gets their access back only when they accept (`invitations._add_invited`)."""
    profile.removed_at = None
    profile.is_active = True
    profile.home_location = location
    profile.save(update_fields=["removed_at", "is_active", "home_location"])
    profile.extra_locations.remove(location)
