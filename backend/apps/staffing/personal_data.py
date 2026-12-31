"""Who changes a person's name and bank account number, and which managers see the number (docs/spec.md, "Pracownicy";
docs/plan.md, section 42). Both belong to the person's account, so a manager reaches them only through a location the
person really works in.

- Change: the person themselves and whoever runs their main location; a manager's or an owner's only the owner (the
  Grafikomat team counts as one).
- See the number: also the managers of the person's extra locations.
- An unanswered invitation to a location gives its managers neither. Only a person without any account yet (a stand-in,
  docs/plan.md, section 69) is set up by the main location's manager before accepting: that data is their own typing.
"""

from collections.abc import Iterable

from ninja.errors import HttpError

from apps.staffing.models import EmployeeProfile
from apps.tenancy.context import TenantContext
from apps.tenancy.models import Invitation, InvitationStatus, Role

ONLY_THE_OWNER = "Imię i numer konta kierownika albo właściciela zmienia tylko ta osoba albo właściciel firmy."
NOT_JOINED = "Ta osoba nie przyjęła jeszcze zaproszenia, więc imię i numer konta zmienia tylko ona sama."
ONLY_THE_MAIN_LOCATION = "Imię i numer konta zmienia ta osoba albo kierownik jej lokalu głównego ({location})."


class PersonalData:
    """The rules above for one manager and the given people (read together, so a long list stays a few queries)."""

    def __init__(self, ctx: TenantContext, profiles: Iterable[EmployeeProfile]):
        self.ctx = ctx
        self.managed = set(ctx.managed_locations().values_list("pk", flat=True))
        phones = {profile.membership.user.shown_phone for profile in profiles}
        waiting = ctx.qs(Invitation).filter(phone_e164__in=phones, role=Role.EMPLOYEE, status=InvitationStatus.PENDING)
        self.waiting = set(waiting.values_list("location_id", "phone_e164"))

    def _own(self, profile: EmployeeProfile) -> bool:
        return profile.membership_id == self.ctx.membership.pk

    def _unanswered(self, profile: EmployeeProfile, location_id) -> bool:
        user = profile.membership.user
        return not user.invited_phone and (location_id, user.phone_e164) in self.waiting

    def manages_main_location(self, profile: EmployeeProfile) -> bool:
        return profile.home_location_id in self.managed

    def why_not_change(self, profile: EmployeeProfile) -> str | None:
        """Why this manager may not change the person's name and bank account number, or None when they may."""
        if self._own(profile) or self.ctx.role == Role.OWNER:
            return None
        if profile.membership.is_manager:
            return ONLY_THE_OWNER
        if not self.manages_main_location(profile):
            return ONLY_THE_MAIN_LOCATION.format(location=profile.home_location.name)
        if self._unanswered(profile, profile.home_location_id):
            return NOT_JOINED
        return None

    def require_change(self, profile: EmployeeProfile) -> None:
        if reason := self.why_not_change(profile):
            raise HttpError(403, reason)

    def sees_bank_account(self, profile: EmployeeProfile) -> bool:
        if self._own(profile) or self.ctx.role == Role.OWNER:
            return True
        if profile.membership.user.invited_phone:  # what the main location's manager typed
            return self.manages_main_location(profile)
        works_in = {profile.home_location_id, *(location.pk for location in profile.extra_locations.all())}
        return any(not self._unanswered(profile, location_id) for location_id in works_in & self.managed)

    def bank_account(self, profile: EmployeeProfile) -> str | None:
        """The number for this manager's screens and files; None when they do not see it."""
        return profile.membership.user.bank_account if self.sees_bank_account(profile) else None
