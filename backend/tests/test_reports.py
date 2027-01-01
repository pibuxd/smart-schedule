# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
"""Hours report from published schedules, and its CSV."""

from calendar import monthrange
from datetime import date, timedelta

import pytest
from django.db.models import F

from apps.core.months import month_range
from apps.reports.counting import weeks_between
from apps.scheduling.editing import publish
from apps.scheduling.generation import request_generation, run_generation
from tests.test_generation import FAST, MON, _ctx, shop  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def csv_tables(text):
    """The lines of the month's summary and of the table with each day under it."""
    summary, daily = text.strip().replace("\r\n", "\n").split("\n\n")
    return summary.split("\n"), daily.split("\n")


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
    (header, *lines), _ = csv_tables(text)
    assert header.startswith("Osoba;Lokal domowy;Zmiany;")
    assert header.endswith(
        ";Razem;Nadgodziny (ponad grafik);Krótsze zmiany;Wypłata brutto, zł;W tym dodatki, zł;Godziny bez stawki;"
        "Numer konta;Uwagi"
    )
    assert len(lines) == 3 and all(line.split(";")[-8].endswith(",00") for line in lines)
    assert all(line.split(";")[-7:-5] == ["0,00", "0,00"] for line in lines)  # nobody worked other hours


def test_csv_has_the_hours_of_each_person_on_each_day(api, shop, published):
    from apps.scheduling.models import Assignment

    api.login(shop["manager"])
    query = f"company_id={shop['company'].id}&month={MON:%Y-%m}"

    text = api.get(f"/api/reports/hours.csv?{query}").content.decode("utf-8-sig")

    (_, *summary), (title, header, *lines) = csv_tables(text)
    assert title == "Godziny każdego dnia"
    columns = header.split(";")
    assert columns[:2] == ["Osoba", "Lokal domowy"] and columns[-2:] == ["Razem", "Uwagi"]
    assert len(columns) == monthrange(MON.year, MON.month)[1] + 4
    monday = columns.index(f"pon {MON.day}.{MON:%m}")

    *people, total = [line.split(";") for line in lines]
    assert [p[0] for p in people] == [line.split(";")[0] for line in summary]
    staffed = Assignment.objects.filter(shift__version=published, employee__isnull=False)
    on_monday = staffed.filter(shift__date=MON).count()
    assert sorted(p[monday] for p in people if p[monday]) == ["8,00"] * on_monday  # a free day stays empty
    for person in people:
        days = [float(cell.replace(",", ".")) for cell in person[2:-2] if cell]
        assert sum(days) == float(person[-2].replace(",", "."))
    assert total[0] == "Razem" and total[monday] == f"{8 * on_monday},00" and total[-2] == "96,00"


def test_hours_of_each_week_add_up_to_the_month(api, shop, published):
    from apps.scheduling.models import Assignment, Shift

    # 7 h 20 min each: rounded week by week on their own they would not give the person's total.
    for shift in Shift.objects.filter(version=published):
        Shift.objects.filter(pk=shift.pk).update(end_at=shift.start_at + timedelta(minutes=440))
    # One shift in the week after the schedule's, so that two weeks have hours.
    moved = Assignment.objects.filter(shift__version=published, employee__isnull=False).select_related("shift").first()
    week = timedelta(days=7)
    Shift.objects.filter(pk=moved.shift_id).update(
        date=moved.shift.date + week, start_at=F("start_at") + week, end_at=F("end_at") + week
    )
    api.login(shop["manager"])

    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()

    weeks = body["weeks"]
    starts = [date.fromisoformat(w["start"]) for w in weeks]
    ends = [date.fromisoformat(w["end"]) for w in weeks]
    assert starts[0] == MON.replace(day=1) and ends[-1] == MON.replace(day=monthrange(MON.year, MON.month)[1])
    assert all(start.weekday() == 0 for start in starts[1:]) and all(end.weekday() == 6 for end in ends[:-1])
    assert all(after - before == timedelta(days=1) for before, after in zip(ends, starts[1:], strict=False))
    for row in body["rows"]:
        assert len(row["by_week"]) == len(weeks) and round(sum(row["by_week"]), 2) == row["total"]
    assert [w["hours"] for w in weeks] == [
        round(sum(row["by_week"][n] for row in body["rows"]), 2) for n in range(len(weeks))
    ]
    assert round(sum(w["hours"] for w in weeks), 2) == body["total"]
    at = starts.index(MON + week)
    assert weeks[at]["hours"] == pytest.approx(22 / 3, abs=0.01)
    assert weeks[at - 1]["hours"] == pytest.approx(11 * 22 / 3, abs=0.03)
    mover = next(row for row in body["rows"] if row["employee_id"] == str(moved.employee_id))
    assert mover["by_week"][at] == pytest.approx(22 / 3, abs=0.01)


@pytest.mark.parametrize(
    "month, weeks",
    [
        ("2027-01", [(1, 3), (4, 10), (11, 17), (18, 24), (25, 31)]),
        ("2027-02", [(1, 7), (8, 14), (15, 21), (22, 28)]),
        ("2027-05", [(1, 2), (3, 9), (10, 16), (17, 23), (24, 30), (31, 31)]),
    ],
)
def test_weeks_of_a_month(month, weeks):
    assert [(start.day, end.day) for start, end in weeks_between(*month_range(month))] == weeks


def test_csv_of_an_empty_month_has_no_daily_table(api, shop, published):
    api.login(shop["manager"])
    text = api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month=2026-10").content.decode("utf-8-sig")
    assert len(text.strip().splitlines()) == 1


def test_bad_month_and_other_companies(api, shop, published, make_company):
    api.login(shop["manager"])
    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month=grudzien").status_code == 400

    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month=9999-12").status_code == 400

    other = make_company("Inna")
    api.login(other["manager"])
    assert api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").status_code == 404
    api.login(shop["worker"])
    assert api.get(f"/api/reports/hours.csv?company_id={shop['company'].id}&month={MON:%Y-%m}").status_code == 403


def test_people_are_listed_by_surname(api, shop, published):
    from apps.accounts.models import User

    people = User.objects.filter(memberships__employee_profile__assignments__shift__version=published).distinct()
    named = dict(zip(people.order_by("pk"), [("Adam", "Żak"), ("Zofia", "Ćwik"), ("Iga", "Dąb")], strict=False))
    for user, (first, last) in named.items():
        User.objects.filter(pk=user.pk).update(first_name=first, last_name=last)
    assert len(named) > 1
    api.login(shop["manager"])
    body = api.get(f"/api/reports/hours?company_id={shop['company'].id}&month={MON:%Y-%m}").json()
    listed = [row["name"] for row in body["rows"] if row["name"] in ("Adam Żak", "Zofia Ćwik", "Iga Dąb")]
    assert listed == [name for name in ("Zofia Ćwik", "Iga Dąb", "Adam Żak") if name in listed]
    assert len(listed) == len(named)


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

    names = [line.split(";")[0] for line in csv_tables(text)[0][1:] + csv_tables(text)[1][2:]]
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

    accounts = [line.split(";")[-2] for line in csv_tables(text)[0][1:]]
    # With spaces, as banks print it, so a spreadsheet keeps it as text rather than 6.11E+25.
    assert "61 1090 1014 0000 0712 1981 2874" in accounts and "" in accounts


def test_csv_keeps_a_free_text_bank_account_in_a_text_cell(api, shop, published):
    from apps.accounts.models import User

    User.objects.filter(pk=shop["worker"].pk).update(bank_account="+przelew")
    api.login(shop["manager"])
    url = f"/api/reports/hours.csv?company_id={shop['company'].pk}&month={MON:%Y-%m}"
    assert ";'+przelew;" in api.get(url).content.decode("utf-8-sig")
