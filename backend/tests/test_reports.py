# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""Hours report from published schedules, and its CSV."""

import pytest

from apps.scheduling.editing import publish
from apps.scheduling.generation import request_generation, run_generation
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def published(shop):
    run = run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)
    return publish(run.versions.get(), shop["manager"], notify=False)


def test_hours_per_person_and_location(api, shop, published):
    api.login(shop["manager"])

    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()

    assert [loc["name"] for loc in body["locations"]] == [shop["location"].name]
    assert body["total"] == 12 * 8
    assert sum(r["shifts"] for r in body["rows"]) == 12
    assert all(r["total"] == r["by_location"][0]["hours"] for r in body["rows"])


def test_drafts_and_other_months_do_not_count(api, shop):
    run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST)  # a draft only
    api.login(shop["manager"])

    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()

    assert body["rows"] == [] and body["total"] == 0


def test_csv_opens_in_a_polish_spreadsheet(api, shop, published):
    api.login(shop["manager"])

    response = api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}")

    assert response.status_code == 200
    assert response["Content-Disposition"] == f'attachment; filename="godziny-{MON:%Y-%m}.csv"'
    text = response.content.decode("utf-8-sig")
    header, *lines = text.strip().splitlines()
    assert header.startswith("Osoba;Lokal domowy;Zmiany;")
    assert header.endswith(
        ";Razem;Nadgodziny (ponad grafik);Krótsze zmiany;Wypłata brutto, zł;W tym dodatki, zł;Godziny bez stawki;"
        "Numer konta;Uwagi"
    )
    assert len(lines) == 3 and all(line.split(";")[-8].endswith(",00") for line in lines)
    assert all(line.split(";")[-7:-5] == ["0,00", "0,00"] for line in lines)  # nobody worked other hours


def test_bad_month_and_other_companies(api, shop, published, make_company):
    api.login(shop["manager"])
    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month=grudzien").status_code == 400

    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month=9999-12").status_code == 400

    other = make_company("Inna")
    api.login(other["manager"])
    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").status_code == 404
    api.login(shop["worker"])
    assert api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}").status_code == 403


def test_a_total_is_marked_when_the_person_also_works_elsewhere(api, shop, published):
    from apps.accounts.models import User
    from apps.scheduling.models import Assignment, Shift
    from apps.tenancy.models import Location, Membership, Role
    from tests.conftest import next_phone

    other = Location.objects.create(company=shop["company"], name="Drugi lokal")
    moved = Assignment.objects.filter(shift__version=published, employee__isnull=False).first()
    Shift.objects.filter(pk=moved.shift_id).update(location=other)  # a borrowed shift in a location she doesn't run
    user = User.objects.create_user(next_phone(), first_name="Teresa")
    membership = Membership.objects.create(company=shop["company"], user=user, role=Role.MANAGER)
    membership.locations.add(shop["location"])
    api.login(user)

    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()
    marked = [r for r in body["rows"] if r["elsewhere"]]
    assert [r["employee_id"] for r in marked] == [str(moved.employee_id)]
    csv_text = api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}").content.decode()
    assert "suma niepełna" in csv_text

    api.login(shop["manager"])  # the owner runs both locations: nothing is missing
    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()
    assert not any(r["elsewhere"] for r in body["rows"])


def test_csv_shows_names_that_look_like_formulas_as_text(api, shop, published):
    worker = shop["worker"]
    worker.first_name, worker.last_name = '=HYPERLINK("http://example.com")', ""
    worker.save()
    api.login(shop["manager"])

    text = api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}").content.decode(
        "utf-8-sig"
    )

    names = [line.split(";")[0] for line in text.strip().splitlines()[1:]]
    assert not any(name.lstrip('"').startswith("=") for name in names)
    assert any(name.lstrip('"').startswith("'=HYPERLINK") for name in names)


def test_an_empty_month_points_to_the_newest_month_with_hours(api, shop, published):
    api.login(shop["manager"])
    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month=2026-10").json()
    assert body["rows"] == [] and body["latest_month"] == f"{MON:%Y-%m}"


def test_csv_has_the_account_number_for_the_transfer(api, shop, published):
    from apps.accounts.models import User

    User.objects.filter(pk=shop["worker"].pk).update(bank_account="61109010140000071219812874")
    api.login(shop["manager"])

    text = api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}").content.decode(
        "utf-8-sig"
    )

    accounts = [line.split(";")[-2] for line in text.strip().splitlines()[1:]]
    # With spaces, as banks print it, so a spreadsheet keeps it as text rather than 6.11E+25.
    assert "61 1090 1014 0000 0712 1981 2874" in accounts and "" in accounts


def test_csv_keeps_a_free_text_bank_account_in_a_text_cell(api, shop, published):
    from apps.accounts.models import User

    User.objects.filter(pk=shop["worker"].pk).update(bank_account="+przelew")
    api.login(shop["manager"])
    url = f"/api/reports/hours.csv?company_id={shop['company'].pk}&month={MON:%Y-%m}"
    assert ";'+przelew;" in api.get(url).content.decode("utf-8-sig")
