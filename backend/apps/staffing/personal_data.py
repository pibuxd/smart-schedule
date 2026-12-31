"""Who changes a person's name and bank account number (docs/spec.md, "Twoje dane"; docs/plan.md, section 42). Both
belong to the person's account: the person changes them, or whoever runs their main location; a manager's or an owner's
only the owner (the Grafikomat team counts as one). An unanswered invitation does not let its location's manager change
them. Only a person without any account yet (a stand-in, docs/plan.md, section 69) is set up before accepting: that data
is the manager's own typing. Every manager of the person sees the number.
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
