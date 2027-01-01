# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""What the assistant may read: only the company of the conversation, and only while the person has access to it
(docs/plan.md 90)."""

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.assistant import llm, services, tools
from apps.assistant.models import AssistantUsage
from apps.availability.api import NOT_READ_ANY_MORE
from apps.availability.models import TextRequest
from apps.notifications.models import Notification
from apps.scheduling.editing import publish
from apps.scheduling.generation import request_generation, run_generation
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import reading, send_request
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
# The working days of a month without public holidays: no company's data.
PUBLIC = {"job_hours"}


@pytest.fixture
def other(make_company, subscribe):
    """The company of the conversation."""
    company = make_company("Kawiarnia")
    subscribe(company["company"])
    return company


@pytest.fixture
def both(shop, other):
    """An owner who also works on shifts, in two companies that know nothing of each other."""
    user = User.objects.create_user(next_phone(), first_name="Olga", last_name="Dwufirmowa")
    for data in (shop, other):
        membership = Membership.objects.create(company=data["company"], user=user, role=Role.OWNER)
        EmployeeProfile.objects.create(membership=membership, home_location=data["location"])
    return user


@pytest.fixture
def arguments(shop):
    """What each parameter of a tool may name in the bakery, with its schedule published."""
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    version = publish(run.versions.get(), shop["manager"], notify=False)
    return {
        "version_id": str(version.pk),
        "shift_id": str(version.shifts.order_by("start_at").first().pk),
        "period_id": str(shop["period"].pk),
        "employee_id": str(shop["people"][0].pk),
        "start": f"{MON}",
        "end": f"{MON}",
        "date_from": f"{MON}",
        "date_to": f"{MON}",
        "month": f"{MON:%Y-%m}",
    }


def read_everything(user, company, location, arguments):
    """Tool name -> (is it an error, what the model gets), for every tool of both assistants."""
    ids = {"company_id": str(company.pk), "location_id": str(location.pk)}
    answers = {}
    for tool in (*tools.MANAGER_TOOLS, *tools.EMPLOYEE_TOOLS):
        asked = {name: arguments.get(name) for name in tool.schema()["input_schema"]["properties"]}
        if tool.name == "my_requests":
            asked["month"] = None  # a period or a month
        text, is_error = tools.Toolbox(user=user, tools=(tool,), ids=ids).run(tool.name, asked)
        answers[tool.name] = (is_error, text)
    return answers


def test_every_tool_reads_the_company_of_the_conversation(both, shop, arguments):
    answers = read_everything(both, shop["company"], shop["location"], arguments)

    assert {name: text for name, (is_error, text) in answers.items() if is_error} == {}


def test_no_tool_reaches_the_persons_other_company(both, shop, other, arguments):
    """The same ids, asked about in the conversation of the other company: nothing of the bakery comes back."""
    answers = read_everything(both, other["company"], shop["location"], arguments)

    by_company = {t.name for t in (*tools.MANAGER_TOOLS, *tools.EMPLOYEE_TOOLS) if "company_id" in t.fixed}
    refused = {name for name, (_, text) in answers.items() if text.startswith("Błąd 404")}
    assert set(answers) - by_company - PUBLIC <= refused
    for name, (_, text) in answers.items():
        assert "Piekarnia" not in text and "Ewa" not in text, name


def test_a_read_never_opens_a_company_for_the_teams_account(shop, other, arguments):
    team = User.objects.create_user(next_phone(), first_name="Piotr", last_name="Zespołowy", is_support=True)
    Membership.objects.create(company=other["company"], user=team, role=Role.OWNER, hidden=True)

    read_everything(team, other["company"], shop["location"], arguments)  # of the bakery, in the café's chat
    closed = read_everything(team, shop["company"], shop["location"], arguments)  # and of one it has not opened

    assert all(is_error for name, (is_error, _) in closed.items() if name not in PUBLIC)
    assert [m.company_id for m in Membership.objects.filter(user=team)] == [other["company"].pk]


def test_the_screens_of_both_companies_stay_open(api, both, shop, other):
    api.login(both)

    for data in (shop, other):
        assert api.get(f"/api/manager/overview?company_id={data['company'].pk}").status_code == 200
        assert api.get(f"/api/locations/{data['location'].pk}/setup").status_code == 200


# ----------------------------------------------------------------- a message that waited in the queue


def switched_off(shop, profile):
    profile.is_active = False
    profile.save(update_fields=["is_active"])


def removed_for_good(shop, profile):
    switched_off(shop, profile)
    EmployeeProfile.objects.filter(pk=profile.pk).update(removed_at=timezone.now())


def blocked_account(shop, profile):
    User.objects.filter(pk=profile.membership.user_id).update(is_active=False)


def moved_to_another_location(shop, profile):
    profile.home_location = Location.objects.create(company=shop["company"], name="Wieliczka")
    profile.save(update_fields=["home_location"])


@pytest.fixture
def model(settings, monkeypatch):
    """The messages the model got; it answers each one."""
    settings.OPENROUTER_API_KEY = "test-key"
    seen = []

    def read_request(text, context, toolbox=None):
        seen.append(text)
        return reading(answer="Masz wtedy wolne.", type=None)

    monkeypatch.setattr(llm, "read_request", read_request)
    return seen


@pytest.mark.parametrize("change", [switched_off, removed_for_good, blocked_account, moved_to_another_location])
def test_a_waiting_message_of_someone_without_access_never_reaches_the_model(api, shop, model, change):
    api.login(shop["worker"])
    request_id = send_request(api, shop).json()["id"]
    change(shop, shop["employee"])

    assert services.interpret_request(request_id) == "needs_manager"

    row = TextRequest.objects.get(pk=request_id)
    assert model == [] and row.reply == ""
    assert (row.unread_reason, row.interpretation, row.assistant_answer) == ("failed", None, {"error": "no access"})
    assert not AssistantUsage.objects.exists() and not Notification.objects.filter(user=shop["manager"]).exists()


def test_a_person_of_two_locations_is_read_in_both(api, shop, model):
    moved_to_another_location(shop, shop["employee"])
    shop["employee"].extra_locations.set([shop["location"]])
    api.login(shop["worker"])
    request_id = send_request(api, shop).json()["id"]

    services.interpret_request(request_id)

    assert len(model) == 1


def test_a_manager_cannot_hand_such_a_message_to_the_assistant(api, shop, model):
    api.login(shop["worker"])
    request_id = send_request(api, shop).json()["id"]
    TextRequest.objects.filter(pk=request_id).update(status="needs_manager", unread_reason="failed")
    switched_off(shop, shop["employee"])
    api.login(shop["manager"])

    refused = api.post(f"/api/requests/{request_id}/reread")

    assert refused.status_code == 409 and refused.json()["detail"] == NOT_READ_ANY_MORE
    assert TextRequest.objects.get(pk=request_id).status == "needs_manager"
