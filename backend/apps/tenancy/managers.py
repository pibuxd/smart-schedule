"""Managers of a location: promoting somebody who already works there, and taking the role away (docs/plan.md,
section 84). Only the owner (or the Grafikomat team) does either, like inviting a manager.

The role is given per location (`Membership.locations`). An owner is not on any location's list, runs every location and
cannot be changed here, so a location never ends up with nobody to run it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.staffing.models import EmployeeProfile
from apps.staffing.removal import lock_company, remove_from_location
from apps.tenancy.context import removed_from_company
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role

if TYPE_CHECKING:
    from apps.deletions.models import Deletion

NOT_JOINED = "Ta osoba nie przyjęła jeszcze zaproszenia. Kierownikiem możesz ją zrobić, gdy to zrobi."
IS_OWNER = "To właściciel firmy, więc i tak zarządza wszystkimi lokalami."
ALREADY_MANAGER = "Ta osoba już zarządza tym lokalem."


def managers_of(location: Location) -> list[Membership]:
    """The managers assigned to the location (owners run it too, but are not listed)."""
    return list(
        Membership.objects.for_company(location.company_id)
        .filter(role=Role.MANAGER, locations=location, hidden=False)
        .select_related("user", "employee_profile__home_location")
        .prefetch_related("locations", "employee_profile__extra_locations")
    )


@transaction.atomic
def promote(profile: EmployeeProfile, location: Location, by=None) -> Membership:
    """Somebody who works in the location also runs it from now on, without another invitation. Their shifts,
    positions and hours stay as they are. `by`: who made them one, for "Historia zmian"."""
    from apps.history import deleted as history

    lock_company(location.company_id)
    # Read after the lock: they may have been removed, or have accepted a manager's invitation, a moment ago.
    profile = (
        EmployeeProfile.objects.for_company(location.company_id)
        .select_related("membership__user")
        .filter(pk=profile.pk, removed_at__isnull=True)
        .first()
    )
    if profile is None or not profile.works_in(location):
        raise HttpError(404, "Ta osoba nie pracuje już w tym lokalu.")
    membership = profile.membership
    if membership.user.invited_phone:
        raise HttpError(409, NOT_JOINED)
    if membership.role == Role.OWNER:
        raise HttpError(409, IS_OWNER)
    if membership.role == Role.MANAGER and membership.locations.filter(pk=location.pk).exists():
        raise HttpError(409, ALREADY_MANAGER)
    if membership.role != Role.MANAGER:
        membership.role = Role.MANAGER
        membership.save(update_fields=["role"])
        # A plain employee runs nothing, whatever an earlier role or the admin left here.
        membership.locations.clear()
    membership.locations.add(location)
    _cancel_managers_invitation(membership, location)  # nothing left to answer
    history.promoted(profile, location, by)
    notify(location.company_id, [membership.user_id], "made_manager", {"location_name": location.name})
    return membership


@transaction.atomic
def take_role(membership: Membership, location: Location, by, *, leave: bool = False, via: str = "screen") -> Deletion:
    """The person no longer runs the location. `leave`: they stop working shifts there too ("Usuń z lokalu"). Whoever
    then neither runs nor works in any location of the company loses access to it. For a day it can be restored
    (docs/plan.md, section 96): the result is the entry of the list "Usunięte"."""
    from apps.deletions import people

    company_id = location.company_id
    lock_company(company_id)
    membership = (
        Membership.objects.for_company(company_id).select_related("user").filter(pk=membership.pk, hidden=False).first()
    )
    if membership is None:
        raise HttpError(404, "Nie znaleziono.")
    if membership.role == Role.OWNER:
        raise HttpError(409, "Właścicielowi nie można odebrać lokalu.")
    if membership.role != Role.MANAGER or not membership.locations.filter(pk=location.pk).exists():
        raise HttpError(404, "Ta osoba nie zarządza już tym lokalem.")
    leaving = people.Leaving(membership, location, by, via)
    membership.locations.remove(location)
    _cancel_managers_invitation(membership, location)
    profile = EmployeeProfile.objects.for_company(company_id).filter(membership=membership).first()
    if not membership.locations.exists():
        if profile is None:
            Notification.objects.for_company(company_id).filter(user_id=membership.user_id).delete()
            membership.delete()
            return leaving.done(people.MANAGER)
        # With a removed profile (only old shifts) this also ends the access: `removed_from_company`.
        membership.role = Role.EMPLOYEE
        membership.save(update_fields=["role"])
    if leave and profile is not None and profile.removed_at is None and profile.works_in(location):
        remove_from_location(profile, location, by, leaving=leaving)
        membership = Membership.objects.for_company(company_id).filter(pk=membership.pk).first()
    if membership is not None and not removed_from_company(membership):
        notify(company_id, [membership.user_id], "manager_role_taken", {"location_name": location.name})
    return leaving.done(people.MANAGER)


def _cancel_managers_invitation(membership: Membership, location: Location) -> None:
    """An unanswered invitation to run the same location: accepting it later would give the role back."""
    Invitation.objects.for_company(location.company_id).filter(
        location=location,
        phone_e164=membership.user.phone_e164,
        role=Role.MANAGER,
        status=InvitationStatus.PENDING,
    ).update(status=InvitationStatus.CANCELLED, decided_at=timezone.now())
