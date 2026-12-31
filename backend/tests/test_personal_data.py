"""Which manager changes a person's name and bank account number, who sees the number, and who decides about a
manager's or an owner's invitation (`apps/staffing/personal_data.py`, `invitations.may_decide`)."""

import csv
import io
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.availability.models import AvailabilityDay
from apps.notifications.models import Notification
from apps.reports.api import ACCOUNT_NOTE
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.models import Invitation, InvitationStatus, Location, Membership, Role
from tests.conftest import next_phone

pytestmark = pytest.mark.django_db

ACCOUNT = "PL61 1090 1014 0000 0712 1981 2874"
NEW = "Revolut LT12 3250"


@pytest.fixture
def f(make_company, subscribe):
    """A company with two locations: `home` (run by `home_manager`) and `extra` (run by `extra_manager`)."""
    data = make_company("Firma")
    company, home = data["company"], data["location"]
    subscribe(company)
    extra = Location.objects.create(company=company, name="Rynek")
    position = Position.objects.create(location=extra, name="Barista")

    def person(name, role=Role.EMPLOYEE, runs=(), works_in=()):
        user = User.objects.create_user(next_phone(), first_name=name, bank_account=ACCOUNT)
        membership = Membership.objects.create(company=company, user=user, role=role)
        membership.locations.set(runs)
        if works_in:
            profile = EmployeeProfile.objects.create(membership=membership, home_location=works_in[0])
            profile.extra_locations.set(works_in[1:])
        return user

    data.update(
        home=home,
        extra=extra,
        extra_position=position,
        person=person,
        owner=data["manager"],
        home_manager=person("Hania", Role.MANAGER, [home]),
        extra_manager=person("Ewa", Role.MANAGER, [extra]),
        team=User.objects.create_user(next_phone(), is_support=True),
    )
    return data


def profile_of(user) -> EmployeeProfile:
    return EmployeeProfile.objects.get(membership__user=user)


def edit(api, by, profile, location=None, **fields):
    api.login(by)
    return api.patch(
        f"/api/employees/{profile.pk}", {"location_id": str((location or profile.home_location).pk), **fields}
    )


def listed(api, by, location, profile) -> dict:
    api.login(by)
    rows = api.get(f"/api/locations/{location.pk}/employees").json()
    return next(row for row in rows if row["id"] == str(profile.pk))


def invite(api, by, location, phone, **fields):
    api.login(by)
    return api.post(f"/api/locations/{location.pk}/invitations", {"phone": phone, **fields})


# ------------------------------------------------------------------------------- the name and the account number


@pytest.mark.parametrize("field", [{"bank_account": NEW}, {"first_name": "Inna"}, {"last_name": "Inna"}])
def test_an_extra_locations_manager_does_not_change_them(api, f, field):
    zosia = f["person"]("Zosia", works_in=[f["home"], f["extra"]])
    profile = profile_of(zosia)

    refused = edit(api, f["extra_manager"], profile, f["extra"], **field)

    assert refused.status_code == 403
    assert refused.json()["detail"] == (
        f"Imię i numer konta zmienia ta osoba albo kierownik jej lokalu głównego ({f['home'].name})."
    )
    zosia.refresh_from_db()
    assert (zosia.first_name, zosia.last_name, zosia.bank_account) == ("Zosia", "", ACCOUNT)
    # They still see the number, because she works there, and set her positions.
    row = listed(api, f["extra_manager"], f["extra"], profile)
    assert (row["bank_account"], row["can_change_account"]) == (ACCOUNT, False)
    positions = [str(f["extra_position"].pk)]
    assert (
        edit(api, f["extra_manager"], profile, f["extra"], position_ids=positions).json()["position_ids"] == positions
    )


def test_the_main_locations_manager_and_the_owner_change_them(api, f):
    zosia = f["person"]("Zosia", works_in=[f["home"], f["extra"]])
    profile = profile_of(zosia)

    assert listed(api, f["home_manager"], f["home"], profile)["can_change_account"] is True
    assert edit(api, f["home_manager"], profile, bank_account=NEW).json()["bank_account"] == NEW
    # The owner may from the list of either location.
    assert edit(api, f["owner"], profile, f["extra"], first_name="Zofia").json()["first_name"] == "Zofia"


@pytest.mark.parametrize("role", [Role.MANAGER, Role.OWNER])
def test_a_managers_and_an_owners_only_the_owner_or_they_themselves(api, f, role):
    boss = f["person"]("Szef", role, [f["home"]] if role == Role.MANAGER else [], works_in=[f["home"]])
    profile = profile_of(boss)

    refused = edit(api, f["home_manager"], profile, bank_account=NEW)

    assert refused.status_code == 403 and "właściciel firmy" in refused.json()["detail"]
    assert User.objects.get(pk=boss.pk).bank_account == ACCOUNT
    assert listed(api, f["home_manager"], f["home"], profile)["can_change_account"] is False
    assert edit(api, boss, profile, bank_account="moje").json()["bank_account"] == "moje"
    assert edit(api, f["owner"], profile, bank_account=NEW).json()["bank_account"] == NEW
    assert edit(api, f["team"], profile, bank_account="").json()["bank_account"] == ""


@pytest.mark.parametrize("who", ["employee", "manager", "owner"])
def test_an_unanswered_invitation_opens_neither(api, f, who):
    person = {
        "employee": lambda: f["person"]("Ela", works_in=[f["home"]]),
        "manager": lambda: f["home_manager"],
        "owner": lambda: f["owner"],
    }[who]()
    User.objects.filter(pk=person.pk).update(bank_account=ACCOUNT)
    name = person.first_name

    assert invite(api, f["extra_manager"], f["extra"], person.phone_e164).status_code == 201
    profile = profile_of(person)

    row = listed(api, f["extra_manager"], f["extra"], profile)
    assert (row["bank_account"], row["can_change_account"], row["can_change_phone"]) == (None, False, False)
    changed = edit(api, f["extra_manager"], profile, f["extra"], bank_account=NEW, first_name="Inna")
    assert changed.status_code == 403
    saved = edit(api, f["extra_manager"], profile, f["extra"], position_ids=[str(f["extra_position"].pk)])
    assert saved.status_code == 200 and saved.json()["bank_account"] is None
    person.refresh_from_db()
    assert (person.first_name, person.bank_account) == (name, ACCOUNT)
    assert not Notification.objects.filter(kind="bank_account_set").exists()

    # Accepted: they work there now, so its manager sees where to send the pay.
    api.login(person)
    invitation = Invitation.objects.get(phone_e164=person.phone_e164)
    assert api.post(f"/api/invitations/{invitation.pk}/accept").status_code == 200
    assert listed(api, f["extra_manager"], f["extra"], profile)["bank_account"] == ACCOUNT


def test_a_member_without_shifts_keeps_their_data_until_they_accept(api, f):
    # An employee with an account but no profile gets the inviting location as the main one.
    jan = f["person"]("Jan")
    invite(api, f["extra_manager"], f["extra"], jan.phone_e164)

    refused = edit(api, f["extra_manager"], profile_of(jan), bank_account=NEW)

    assert refused.status_code == 403 and "nie przyjęła jeszcze zaproszenia" in refused.json()["detail"]


def test_what_the_manager_typed_for_somebody_invited_is_seen_only_in_the_main_location(api, f):
    phone = next_phone()
    invite(api, f["home_manager"], f["home"], phone, first_name="Nowa")
    profile = EmployeeProfile.objects.get(membership__user__invited_phone=phone)
    assert edit(api, f["home_manager"], profile, bank_account=ACCOUNT).json()["bank_account"] == ACCOUNT
    invite(api, f["extra_manager"], f["extra"], phone)

    row = listed(api, f["extra_manager"], f["extra"], profile)
    assert (row["bank_account"], row["can_change_account"], row["can_change_phone"]) == (None, False, False)
    row = listed(api, f["home_manager"], f["home"], profile)
    assert (row["bank_account"], row["can_change_account"], row["can_change_phone"]) == (ACCOUNT, True, True)


def test_a_lent_persons_account_is_not_in_the_hours_report(api, f):
    day = timezone.localdate()
    period = SchedulePeriod.objects.create(location=f["extra"], start=day, end=day, status="published")
    version = ScheduleVersion.objects.create(period=period, number=1, status="published", published_at=timezone.now())
    now = timezone.now()
    lent = f["person"]("Ela", works_in=[f["home"]])
    own = f["person"]("Bogna", works_in=[f["extra"]])
    for n, user in enumerate((lent, own)):
        shift = Shift.objects.create(
            version=version,
            location=f["extra"],
            position=f["extra_position"],
            date=day,
            start_at=now,
            end_at=now + timedelta(hours=8),
            slot_key=f"{day}/x/y/{n}",
        )
        Assignment.objects.create(shift=shift, employee=profile_of(user))
    report = f"/api/reports/hours?company_id={f['company'].pk}&month={day:%Y-%m}"

    def accounts(by):
        api.login(by)
        return {row["name"]: row["bank_account"] for row in api.get(report).json()["rows"]}

    assert accounts(f["extra_manager"]) == {"Ela": None, "Bogna": ACCOUNT}
    api.login(f["extra_manager"])
    text = api.get(report.replace("hours?", "hours.csv?")).content.decode("utf-8-sig")
    rows = {row["Osoba"]: row for row in csv.DictReader(io.StringIO(text), delimiter=";") if row["Osoba"]}
    assert (rows["Ela"]["Numer konta"], rows["Ela"]["Uwagi"]) == ("", ACCOUNT_NOTE)
    assert rows["Bogna"]["Numer konta"] == ACCOUNT and ACCOUNT_NOTE not in rows["Bogna"]["Uwagi"]
    assert accounts(f["owner"]) == {"Ela": ACCOUNT, "Bogna": ACCOUNT}


# ----------------------------------------------------------------------- a manager's and an owner's invitation


@pytest.mark.parametrize("role", [Role.MANAGER, Role.OWNER])
def test_a_corrected_number_moves_only_what_the_manager_could_send(api, f, role):
    old, new, sender = next_phone(), next_phone(), f["team"] if role == Role.OWNER else f["owner"]

    def sent_to():
        return dict(Invitation.objects.values_list("role", "phone_e164"))

    assert invite(api, sender, f["home"], old, role=role).status_code == 201
    invite(api, f["extra_manager"], f["extra"], old, first_name="Nowa")
    profile = EmployeeProfile.objects.get(membership__user__invited_phone=old)

    # Whoever may send both takes both along.
    assert edit(api, sender, profile, phone=new).json()["phone"] == new
    assert sent_to() == {role: new, Role.EMPLOYEE: new}

    last = next_phone()
    assert edit(api, f["extra_manager"], profile, phone=last).json()["phone"] == last
    assert sent_to() == {role: new, Role.EMPLOYEE: last}


@pytest.mark.parametrize(
    ("role", "sender", "refused"),
    [("manager", "owner", ["home_manager"]), ("owner", "team", ["home_manager", "owner"])],
)
def test_only_who_sends_such_an_invitation_cancels_it(api, f, role, sender, refused):
    sent = invite(api, f[sender], f["home"], next_phone(), role=role).json()
    url = f"/api/invitations/{sent['id']}/cancel"

    for by in refused:
        api.login(f[by])
        assert api.post(url).status_code == 403
        assert Invitation.objects.get(pk=sent["id"]).status == InvitationStatus.PENDING
    api.login(f[sender])
    assert api.post(url).json()["status"] == "cancelled"


def test_a_manager_still_cancels_an_employees_invitation_sent_by_the_owner(api, f):
    sent = invite(api, f["owner"], f["home"], next_phone()).json()

    api.login(f["home_manager"])
    assert api.post(f"/api/invitations/{sent['id']}/cancel").status_code == 200


def test_the_history_of_somebody_invited_back_stays_with_their_number(api, f):
    ela = f["person"]("Ela", works_in=[f["home"]])
    profile = profile_of(ela)
    day = timezone.localdate() - timedelta(days=3)
    period = SchedulePeriod.objects.create(location=f["home"], start=day, end=day, status="published")
    version = ScheduleVersion.objects.create(period=period, number=1, status="published", published_at=timezone.now())
    start = timezone.now() - timedelta(days=3)
    shift = Shift.objects.create(
        version=version,
        location=f["home"],
        position=f["position"],
        date=day,
        start_at=start,
        end_at=start + timedelta(hours=8),
        slot_key=f"{day}/x/y/1",
    )
    Assignment.objects.create(shift=shift, employee=profile)
    AvailabilityDay.objects.create(employee=profile, date=timezone.localdate() + timedelta(days=9), state="cannot")
    api.login(f["home_manager"])
    assert api.client.delete(f"/api/employees/{profile.pk}").status_code == 204
    assert invite(api, f["extra_manager"], f["extra"], ela.phone_e164).status_code == 201

    profile = EmployeeProfile.objects.get(pk=profile.pk)
    row = listed(api, f["extra_manager"], f["extra"], profile)
    assert row["invited"] is True and row["can_change_phone"] is False
    for by in ("extra_manager", "owner"):
        assert edit(api, f[by], profile, phone=next_phone()).status_code == 409
    assert Invitation.objects.get().phone_e164 == ela.phone_e164

    # She comes back to it herself.
    api.login(ela)
    assert api.post(f"/api/invitations/{Invitation.objects.get().pk}/accept").status_code == 200
    schedule = api.get(f"/api/me/schedule?company_id={f['company'].pk}").json()
    assert [row["date"] for row in schedule["recent"]] == [day.isoformat()]
