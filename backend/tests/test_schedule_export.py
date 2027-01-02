# ruff: noqa: F811  (the `shop` fixture is imported from test_generation)
""" "Pobierz do Excela": the schedule on the manager's screen as an .xlsx file, a draft too."""

import csv
import io
import re
import zipfile
from datetime import datetime, time, timedelta
from urllib.parse import unquote
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import pytest

from apps.core.xlsx import Cell, Sheet, Style, column_letters, workbook
from apps.scheduling.editing import publish
from apps.scheduling.generation import request_generation, run_generation
from apps.scheduling.models import Assignment, Shift
from apps.staffing.models import ShiftType
from tests.test_generation import FAST, MON, _ctx, add_employee, shop  # noqa: F401  (fixture)

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
WARSAW = ZoneInfo("Europe/Warsaw")


def read(content: bytes) -> dict[str, dict[str, str | float]]:
    """sheet name -> {"A1": value}"""
    with zipfile.ZipFile(io.BytesIO(content)) as book:
        assert book.testzip() is None
        parts = {name: ElementTree.fromstring(book.read(name)) for name in book.namelist()}  # noqa: S314 (our own file)
    strings = [item.findtext("m:t", namespaces=NS) for item in parts["xl/sharedStrings.xml"].findall("m:si", NS)]
    sheets = {}
    for number, sheet in enumerate(parts["xl/workbook.xml"].findall("m:sheets/m:sheet", NS), 1):
        cells = {}
        for cell in parts[f"xl/worksheets/sheet{number}.xml"].iter(f"{{{NS['m']}}}c"):
            assert cell.find("m:f", NS) is None  # never a formula
            value = cell.findtext("m:v", namespaces=NS)
            if value is not None:
                cells[cell.get("r")] = strings[int(value)] if cell.get("t") == "s" else float(value)
        sheets[sheet.get("name")] = cells
    return sheets


def row_of(cells: dict, start: str) -> str:
    """The number of the row whose first cell begins with these words."""
    return next(ref[1:] for ref, value in cells.items() if re.fullmatch(r"A\d+", ref) and str(value).startswith(start))


def column_of(cells: dict, heading: str) -> str:
    return next(ref[:-1] for ref, value in cells.items() if re.fullmatch(r"[A-Z]+4", ref) and value == heading)


@pytest.fixture
def draft(shop):
    return run_generation(request_generation(_ctx(shop), [shop["period"]])[0].pk, **FAST).versions.get()


def url(version) -> str:
    return f"/api/versions/{version.pk}/schedule.xlsx"


def test_a_file_opens_with_text_numbers_and_headings():
    content = workbook(
        [
            Sheet(
                name="Ala & 'Ola'",
                rows=[[Cell("=1+1"), None, Cell(7.5)], [Cell("Zażółć <b>\x0b", Style(bold=True)), Cell("=1+1")]],
                merged=[(0, 0, 0, 1)],
                frozen=(1, 1),
                repeated_rows=(0, 0),
            ),
            Sheet(name="Druga"),
        ]
    )

    assert read(content) == {
        "Ala & 'Ola'": {"A1": "=1+1", "C1": 7.5, "A2": "Zażółć <b>", "B2": "=1+1"},
        "Druga": {},
    }
    with zipfile.ZipFile(io.BytesIO(content)) as book:
        assert "&apos;Ala &amp; &apos;&apos;Ola&apos;&apos;&apos;!$1:$1" in book.read(
            "xl/workbook.xml"
        ).decode().replace("'", "&apos;")
    assert [column_letters(n) for n in (0, 25, 26, 701, 702)] == ["A", "Z", "AA", "ZZ", "AAA"]


@pytest.mark.django_db
def test_a_draft_can_be_downloaded_and_says_it_is_one(api, shop, draft):
    api.login(shop["manager"])

    response = api.get(url(draft))

    assert response.status_code == 200
    assert response["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    location, last = shop["location"].name, MON + timedelta(days=6)
    assert unquote(response["Content-Disposition"]).endswith(f"Grafik {location} {MON} do {last} szkic.xlsx") or (
        f'filename="Grafik {location} {MON} do {last} szkic.xlsx"' in response["Content-Disposition"]
    )
    sheets = read(response.content)
    assert list(sheets) == ["Grafik", "Osoby"]
    for cells in sheets.values():
        assert cells["A1"].startswith(f"{location}: grafik {MON.day}.")
        assert cells["A2"].startswith("Szkic, wersja 1. Pracownicy jeszcze go nie widzą. Zmiany bez obsady: 0 z 12.")


def footers(content: bytes) -> list[str]:
    """What Excel prints at the foot of every page of each sheet; it must stand right after the page's settings."""
    found = []
    with zipfile.ZipFile(io.BytesIO(content)) as book:
        for name in sorted(n for n in book.namelist() if n.startswith("xl/worksheets/sheet")):
            sheet = ElementTree.fromstring(book.read(name))  # noqa: S314 (our own file)
            tags = [child.tag.rsplit("}", 1)[1] for child in sheet]
            assert tags[tags.index("pageSetup") :] in (["pageSetup"], ["pageSetup", "headerFooter"])
            found.append(sheet.findtext("m:headerFooter/m:oddFooter", default="", namespaces=NS))
    return found


@pytest.mark.django_db
def test_a_printed_page_says_whose_schedule_it_is_and_where_the_current_one_is(api, shop, draft, settings):
    settings.CSRF_TRUSTED_ORIGINS = ["https://grafik.example", "https://www.grafik.example"]
    shop["company"].name = "Jan & Syn 24h"
    shop["company"].save()
    api.login(shop["manager"])

    left = f"&LJan && Syn 24h, {shop['location'].name}"
    where = "&CGrafikomat: aktualny grafik i Twoje zmiany na grafik.example"
    assert footers(api.get(url(draft)).content) == [f"{left}{where}&Rstrona &P z &N"] * 2


def test_a_footer_fits_in_what_excel_takes():
    [cut, none] = footers(workbook([Sheet(name="A", footer=("&" * 200, "ł" * 200)), Sheet(name="B")]))
    assert len(cut) <= 255 and cut.endswith("&Rstrona &P z &N") and none == ""
    left = cut.removeprefix("&L").split("&C")[0]
    assert set(left) == {"&"} and len(left) % 2 == 0  # never half of "&&", which would be a code


@pytest.mark.django_db
def test_the_file_has_the_same_people_shifts_and_hours_as_the_screen(api, shop, draft):
    api.login(shop["manager"])
    screen = api.get(f"/api/versions/{draft.pk}").json()

    sheets = read(api.get(url(draft)).content)

    days, people = sheets["Grafik"], sheets["Osoby"]
    assert days["B4"] == f"{screen['shifts'][0]['shift_type_name']} · {shop['position'].name}\n6:00–14:00"
    names = sorted(value for ref, value in days.items() if ref.startswith("B") and int(ref[1:]) > 4)
    assert names == sorted(shift["employee_name"] for shift in screen["shifts"])
    # Two people on Monday stand one under the other, next to one date.
    monday = int(row_of(days, "pon."))
    assert f"A{monday + 1}" not in days and f"B{monday + 1}" in days
    shifts, hours = column_of(people, "Zmiany"), column_of(people, "Godziny w tym grafiku")
    for person in screen["employees"]:
        row = row_of(people, person["name"])
        assert (people[f"{shifts}{row}"], people[f"{hours}{row}"]) == (person["shifts"], person["hours"])
        assert sum(1 for ref, value in people.items() if ref.endswith(row) and value == "6–14") == person["shifts"]


@pytest.mark.django_db
def test_holes_and_other_hours_are_seen(api, shop, draft):
    first, second = Shift.objects.filter(version=draft, date=MON).order_by("slot_key")
    Assignment.objects.filter(shift=first).update(employee=None)
    Shift.objects.filter(pk=second.pk).update(
        start_at=datetime(MON.year, MON.month, MON.day, 14, 30, tzinfo=WARSAW),
        end_at=datetime(MON.year, MON.month, MON.day, tzinfo=WARSAW) + timedelta(days=1),
    )
    name = second.assignment.employee.membership.user.full_name
    api.login(shop["manager"])

    sheets = read(api.get(url(draft)).content)

    assert "Zmiany bez obsady: 1 z 12." in sheets["Grafik"]["A2"]
    monday = int(row_of(sheets["Grafik"], "pon."))
    assert {sheets["Grafik"][f"B{monday}"], sheets["Grafik"][f"B{monday + 1}"]} == {
        "Bez obsady",
        f"{name}, 14:30–0:00",
    }
    assert sheets["Osoby"][f"C{row_of(sheets['Osoby'], name)}"] == "14:30–24"


@pytest.mark.django_db
def test_two_shifts_on_one_day_stand_in_one_cell(api, shop, draft):
    first, second = Shift.objects.filter(version=draft, date=MON).order_by("slot_key")
    person = first.assignment.employee
    Shift.objects.filter(pk=second.pk).update(
        start_at=first.end_at, end_at=first.end_at + timedelta(hours=4), shift_type=None
    )
    Assignment.objects.filter(shift=second).update(employee=person)
    api.login(shop["manager"])

    sheets = read(api.get(url(draft)).content)

    row = row_of(sheets["Osoby"], person.membership.user.full_name)
    assert sheets["Osoby"][f"C{row}"] == "6–14\n14–18"
    # A shift whose type is gone (or that never had one) keeps a column of its own.
    assert sheets["Grafik"]["C4"] == f"Zmiana · {shop['position'].name}\n14:00–18:00"


@pytest.mark.django_db
def test_kinds_of_shift_that_start_together_stand_as_on_the_screen(api, shop, draft):
    """By the start, the end, then the name: `buildGrid` in the website's `schedule-grid.ts`."""
    first, second = Shift.objects.filter(version=draft, date=MON).order_by("slot_key")
    for name, shift, hours in (("Krótka", first, 6), ("Ostatnia", second, 9)):
        kind = ShiftType.objects.create(
            location=shop["location"], name=name, start_time=time(6), end_time=time(6 + hours)
        )
        start = first.start_at
        Shift.objects.filter(pk=shift.pk).update(shift_type=kind, start_at=start, end_at=start + timedelta(hours=hours))
    api.login(shop["manager"])

    cells = read(api.get(url(draft)).content)["Grafik"]

    headings = [value.split(" · ")[0] for ref, value in cells.items() if re.fullmatch(r"[B-Z]4", ref)]
    assert headings == ["Krótka", *[h for h in headings if h not in ("Krótka", "Ostatnia")], "Ostatnia"]


@pytest.mark.django_db
def test_a_published_and_an_older_version_say_what_they_are(api, shop, draft):
    publish(draft, shop["manager"], notify=False)
    api.login(shop["manager"])

    published = api.get(url(draft))

    assert "szkic" not in unquote(published["Content-Disposition"])
    assert read(published.content)["Grafik"]["A2"].startswith("Opublikowany grafik, wersja 1.")

    newer = api.post(f"/api/versions/{draft.pk}/draft").json()
    api.post(f"/api/versions/{newer['id']}/publish")
    older = api.get(url(draft))
    assert "starsza wersja 1" in unquote(older["Content-Disposition"])
    assert read(older.content)["Osoby"]["A2"].startswith("Starsza wersja 1, nie jest już aktualna.")


@pytest.mark.django_db
def test_a_switched_off_person_is_listed_only_with_a_shift(api, shop, draft):
    away = add_employee(shop["company"], shop["location"], [shop["position"]], "Zenobia")
    away.is_active = False
    away.save()
    api.login(shop["manager"])

    names = {value for ref, value in read(api.get(url(draft)).content)["Osoby"].items() if ref.startswith("A")}

    assert not any(str(name).startswith("Zenobia") for name in names)


@pytest.mark.django_db
def test_only_managers_of_the_location_may_download(api, shop, draft, make_company, subscribe):
    from apps.accounts.models import User
    from apps.tenancy.models import Location, Membership, Role
    from tests.conftest import next_phone

    api.login(shop["worker"])
    assert api.get(url(draft)).status_code == 403

    api.login(make_company("Inna")["manager"])
    assert api.get(url(draft)).status_code == 404

    elsewhere = User.objects.create_user(next_phone(), first_name="Teresa")
    membership = Membership.objects.create(company=shop["company"], user=elsewhere, role=Role.MANAGER)
    membership.locations.add(Location.objects.create(company=shop["company"], name="Drugi lokal"))
    api.login(elsewhere)
    assert api.get(url(draft)).status_code == 403


@pytest.mark.django_db
def test_the_schedule_can_be_taken_out_also_when_the_access_has_ended(api, shop, draft, subscribe):
    subscribe(shop["company"], days=-1)
    api.login(shop["manager"])
    assert api.get(f"/api/versions/{draft.pk}").json()["editable"] is False
    assert api.get(url(draft)).status_code == 200


@pytest.mark.django_db
def test_shifts_written_by_hand_stand_in_their_own_last_column(api, shop, draft):
    api.login(shop["manager"])
    day = MON + timedelta(days=1)
    body = {"date": str(day), "start_time": "15:00", "end_time": "19:30", "position_id": str(shop["position"].id)}
    added = api.post(f"/api/versions/{draft.pk}/shifts", {**body, "employee_id": None})
    assert added.status_code == 201, added.json()

    cells = read(api.get(url(draft)).content)["Grafik"]

    headings = [value for ref, value in cells.items() if re.fullmatch(r"[A-Z]+4", ref)]
    assert headings[-1] == "Inne godziny"
    row = row_of(cells, f"wt. {day.day}.")
    assert cells[column_of(cells, "Inne godziny") + row] == f"Bez obsady, 15:00–19:30, {shop['position'].name}"


# ----------------------------------------------------------------------------------------------- the plain list


def rows(response) -> list[list[str]]:
    text = response.content.decode("utf-8-sig")
    assert text.startswith("Data;Dzień;Od;Do;Godziny;Zmiana;Stanowisko;Osoba")
    return list(csv.reader(io.StringIO(text), delimiter=";"))[1:]


@pytest.mark.django_db
def test_csv_has_one_shift_in_a_row_with_holes_and_hours_of_its_own(api, shop, draft):
    first, second = Shift.objects.filter(version=draft, date=MON).order_by("slot_key")
    Assignment.objects.filter(shift=first).update(employee=None)
    api.login(shop["manager"])
    body = {"date": str(MON), "start_time": "15:00", "end_time": "19:30", "position_id": str(shop["position"].id)}
    assert api.post(f"/api/versions/{draft.pk}/shifts", {**body, "employee_id": None}).status_code == 201

    response = api.get(f"/api/versions/{draft.pk}/schedule.csv")

    assert response["Content-Type"].startswith("text/csv")
    name = unquote(response["Content-Disposition"])
    assert name.endswith(".csv") and "szkic" in name
    listed = rows(response)
    assert len(listed) == Shift.objects.filter(version=draft).count()
    kind, position = shop["shift_type"].name, shop["position"].name
    person = second.assignment.employee.membership.user.full_name
    assert sorted(listed[:2], key=lambda row: row[-1] != "Bez obsady") == [
        [str(MON), "pon.", "06:00", "14:00", "8,00", kind, position, "Bez obsady"],
        [str(MON), "pon.", "06:00", "14:00", "8,00", kind, position, person],
    ]
    assert listed[2] == [str(MON), "pon.", "15:00", "19:30", "4,50", "Inne godziny", position, "Bez obsady"]
    assert [row[0] for row in listed] == sorted(row[0] for row in listed)


@pytest.mark.django_db
def test_csv_is_for_managers_of_the_location(api, shop, draft, make_company):
    address = f"/api/versions/{draft.pk}/schedule.csv"
    assert api.get(address).status_code == 401
    api.login(shop["worker"])
    assert api.get(address).status_code == 403
    api.login(make_company("Inna")["manager"])
    assert api.get(address).status_code == 404
