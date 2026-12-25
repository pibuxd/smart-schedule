"""The data processing agreement (GDPR art. 28, docs/plan.md section 66): the owner accepts it for the company, once
per version, when the company is registered or later in the manager's panel."""

import re
from pathlib import Path

import pytest

from apps.accounts.deletion import delete_account
from apps.accounts.models import User
from apps.billing.codes import generate_code, hash_code
from apps.billing.models import AccessCode, CodeRedemption
from apps.tenancy.data_agreement import CURRENT_VERSION, normalize_nip
from apps.tenancy.models import Company, DataAgreementAcceptance, Membership, Role
from tests.agreement import AGREEMENT, NIP, OTHER_NIP, REGISTRATION
from tests.conftest import next_phone

pytestmark = pytest.mark.django_db

OPERATOR_TS = Path(__file__).resolve().parents[2] / "frontend/src/features/legal/operator.ts"


@pytest.fixture
def a(make_company, subscribe):
    company = make_company("A")
    subscribe(company["company"])
    User.objects.filter(pk=company["manager"].pk).update(first_name="Marta", last_name="Zając")
    company["manager"].refresh_from_db()
    return company


@pytest.fixture
def team():
    return User.objects.create_user(next_phone(), first_name="Piotr", last_name="Zespołowy", is_support=True)


def url(company) -> str:
    return f"/api/companies/{company['company'].pk}/data-agreement"


def needed(api) -> list[bool]:
    return [c["agreement_needed"] for c in api.get("/api/me").json()["companies"]]


def test_the_website_shows_the_version_the_server_records():
    shown = re.search(r"DATA_AGREEMENT_VERSION = '([^']+)'", OPERATOR_TS.read_text()).group(1)
    assert shown == CURRENT_VERSION


# --- NIP ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "written", ["1234563218", "123-456-32-18", " 123 456 32 18 ", "PL1234563218", "pl 123-456-32-18"]
)
def test_a_nip_is_read_however_it_is_written(written):
    assert normalize_nip(written) == "1234563218"


@pytest.mark.parametrize(
    "wrong", ["", "1234563219", "123456321", "12345632184", "0000000000", "123456321a", "DE1234563218"]
)
def test_a_wrong_nip_is_refused(wrong):
    with pytest.raises(ValueError, match="NIP"):
        normalize_nip(wrong)


# --- "Załóż firmę" --------------------------------------------------------------------------------------


def test_registering_a_company_records_who_accepted_which_version_for_whom(api):
    user = User.objects.create_user("+48603500600")
    api.login(user)

    created = api.post(
        "/api/companies",
        {
            "name": "Piekarnia Pod Lipą",
            "first_name": "Marta",
            "last_name": "Zając",
            "agreement_version": CURRENT_VERSION,
            "nip": "123-456-32-18",
        },
    )

    assert created.status_code == 201
    acceptance = DataAgreementAcceptance.objects.get(company_id=created.json()["id"])
    assert acceptance.version == CURRENT_VERSION
    assert acceptance.accepted_by == user
    assert acceptance.accepted_by_name == "Marta Zając"
    assert acceptance.company_name == "Piekarnia Pod Lipą"
    assert acceptance.nip == "1234563218"
    assert needed(api) == [False]


@pytest.mark.parametrize(
    ("change", "status", "words"),
    [
        ({"agreement_version": ""}, 400, "Zaakceptuj umowę powierzenia danych"),
        ({"agreement_version": "2020-01-01"}, 409, "Odśwież stronę"),
        ({"nip": ""}, 400, "NIP"),
        ({"nip": "1234563219"}, 400, "NIP"),
        ({"last_name": " "}, 400, "imię i nazwisko"),
    ],
)
def test_without_the_agreement_nothing_is_created(api, change, status, words):
    user = User.objects.create_user("+48603500600")
    api.login(user)
    code = generate_code()
    access = AccessCode.objects.create(code_hash=hash_code(code), prefix=code[:4], days=30)

    refused = api.post("/api/companies", {"name": "Kawiarnia", "code": code, **REGISTRATION, **change})

    assert refused.status_code == status
    assert words in refused.json()["detail"]
    assert not Company.objects.exists()
    assert not CodeRedemption.objects.filter(code=access).exists()
    user.refresh_from_db()
    assert user.first_name == ""


def test_the_team_registers_a_company_without_accepting_for_it(api, team):
    api.login(team)

    created = api.post("/api/companies", {"name": "Kawiarnia", **AGREEMENT})

    assert created.status_code == 201
    assert not DataAgreementAcceptance.objects.exists()
    # The team itself is never asked; the owner it invites is.
    assert needed(api) == [False]
    owner = User.objects.create_user(next_phone(), first_name="Ewa", last_name="Lis")
    Membership.objects.create(company_id=created.json()["id"], user=owner, role=Role.OWNER)
    assert needed(api.login(owner)) == [True]


# --- a company that already has an account ----------------------------------------------------------------


def test_the_owner_of_an_existing_company_is_asked_and_accepts_once(api, a):
    api.login(a["manager"])
    assert needed(api) == [True]
    before = api.get(url(a))
    assert before.status_code == 200
    assert before.json() == {"current_version": CURRENT_VERSION, "needed": True, "acceptance": None}

    accepted = api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP})

    assert accepted.status_code == 200
    body = accepted.json()
    assert body["needed"] is False
    assert body["acceptance"]["accepted_by_name"] == "Marta Zając"
    assert body["acceptance"]["company_name"] == "A"
    assert body["acceptance"]["nip"] == NIP
    assert needed(api) == [False]

    # A second click (or another tab) keeps the first record.
    again = api.post(url(a), {"version": CURRENT_VERSION, "nip": OTHER_NIP})
    assert again.status_code == 200
    assert again.json() == body
    assert DataAgreementAcceptance.objects.count() == 1


def test_a_new_version_asks_again_and_keeps_the_old_acceptance(api, a):
    old = DataAgreementAcceptance.objects.create(
        company=a["company"],
        version="2020-01-01",
        accepted_by=a["manager"],
        accepted_by_name="M",
        company_name="A",
        nip=NIP,
    )
    api.login(a["manager"])

    state = api.get(url(a)).json()
    assert state["needed"] is True
    assert state["acceptance"]["version"] == "2020-01-01"
    assert needed(api) == [True]

    assert api.post(url(a), {"version": "2020-01-01", "nip": NIP}).status_code == 409
    accepted = api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP}).json()
    assert accepted["acceptance"]["version"] == CURRENT_VERSION
    assert DataAgreementAcceptance.objects.filter(pk=old.pk).exists()


def test_accepting_needs_a_right_nip_and_the_persons_full_name(api, a):
    api.login(a["manager"])
    wrong = api.post(url(a), {"version": CURRENT_VERSION, "nip": "123"})
    assert wrong.status_code == 400
    assert "NIP" in wrong.json()["detail"]

    User.objects.filter(pk=a["manager"].pk).update(last_name="")
    unnamed = api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP})
    assert unnamed.status_code == 400
    assert "Twoje dane" in unnamed.json()["detail"]
    assert not DataAgreementAcceptance.objects.exists()


def test_the_owner_accepts_also_after_the_access_has_expired(api, a, subscribe):
    subscribe(a["company"], days=-3)
    api.login(a["manager"])

    assert api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP}).status_code == 200


def test_only_the_owner_sees_and_accepts_the_agreement(api, a, team):
    manager = User.objects.create_user(next_phone(), first_name="Jan", last_name="Kot")
    Membership.objects.create(company=a["company"], user=manager, role=Role.MANAGER)
    for person in (manager, a["worker"]):
        api.login(person)
        assert needed(api) == [False]
        assert api.get(url(a)).status_code == 403
        assert api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP}).status_code == 403

    # The Grafikomat team reads the state, but never signs for a company.
    api.login(team)
    assert api.get(url(a)).status_code == 200
    assert api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP}).status_code == 403
    assert not DataAgreementAcceptance.objects.exists()


def test_another_companys_agreement_does_not_exist_for_an_owner(api, a, make_company):
    b = make_company("B")
    api.login(b["manager"])

    assert api.get(url(a)).status_code == 404
    assert api.post(url(a), {"version": CURRENT_VERSION, "nip": NIP}).status_code == 404
    assert not DataAgreementAcceptance.objects.exists()


# --- keeping the record ---------------------------------------------------------------------------------


def test_deleting_the_account_keeps_the_acceptance_as_proof(a):
    acceptance = DataAgreementAcceptance.objects.create(
        company=a["company"],
        version=CURRENT_VERSION,
        accepted_by=a["manager"],
        accepted_by_name="Marta Zając",
        company_name="A",
        nip=NIP,
    )
    Membership.objects.filter(user=a["worker"]).update(role=Role.OWNER)

    delete_account(a["manager"], {})

    acceptance.refresh_from_db()
    assert acceptance.accepted_by is None
    assert acceptance.accepted_by_name == "Marta Zając"


def test_the_admin_shows_an_acceptance_but_does_not_change_it(client, a):
    acceptance = DataAgreementAcceptance.objects.create(
        company=a["company"], version=CURRENT_VERSION, accepted_by_name="Marta Zając", company_name="A", nip=NIP
    )
    client.force_login(User.objects.create_superuser("+48500999999", "haslo-testowe-123"))
    change = f"/api/admin/tenancy/dataagreementacceptance/{acceptance.pk}/change/"

    assert "Marta Zając" in client.get("/api/admin/tenancy/dataagreementacceptance/").content.decode()
    assert client.get(change).status_code == 200
    assert client.post(change, {"accepted_by_name": "Ktoś inny"}).status_code == 403
    assert client.get("/api/admin/tenancy/dataagreementacceptance/add/").status_code == 403
