# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""What the assistant may read: only the company of the conversation, and only while the person has access to it
(docs/plan.md 90)."""

import pytest

from apps.accounts.models import User
from apps.assistant import tools
from apps.scheduling.editing import publish
from apps.scheduling.generation import request_generation, run_generation
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Membership, Role
from tests.conftest import next_phone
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
