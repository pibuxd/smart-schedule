"""The manager's chat closes the location on given days and sets how many people a date needs (docs/plan.md 89)."""

from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, location_days, services
from apps.core.holidays import polish_holidays
from apps.deletions.models import Deletion
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import (
    DaySetChoice,
    LocationClosure,
    Position,
    ShiftType,
    SpareStaffingRule,
    StaffingException,
    StaffingRule,
)
from apps.tenancy.models import Location
from tests.test_assistant import plan, rule_change
from tests.test_assistant import with_key as with_key
from tests.test_assistant_company_rules import accept, change, manager_of
from tests.test_assistant_company_rules import foreign as foreign
from tests.test_assistant_company_rules import shop as shop

pytestmark = pytest.mark.django_db


@pytest.fixture
def day() -> date:
    """A Tuesday a few weeks ahead."""
    first = timezone.localdate() + timedelta(days=21)
    return first + timedelta(days=(1 - first.weekday()) % 7)


@pytest.fixture
def staffed(shop):
    """Bibice: mornings 1 seller, afternoons 2 sellers and 1 cashier, every day."""
    here, seller, morning = shop["bibice"], shop["position"], shop["shift_type"]
    late = ShiftType.objects.create(location=here, name="Popołudniowa", start_time=time(14), end_time=time(22))
    cashier = Position.objects.create(location=here, name="Kasjer")
    for weekday in range(7):
        for kind, position, count in ((morning, seller, 1), (late, seller, 2), (late, cashier, 1)):
            StaffingRule.objects.create(
                location=here, weekday=weekday, shift_type=kind, position=position, count=count, experienced=0
            )
    return {**shop, "late": late, "cashier": cashier}


@pytest.fixture
def ask(api, shop, with_key, monkeypatch):
    def send(*, closed=(), staffing=(), rules=(), user=None, everyday=None, question=None, text="Ustaw."):
        api.login(user or shop["manager"])
        asked = []
        monkeypatch.setattr(
            llm, "plan_command", lambda *a, **k: plan(**{"reply": "", "settings_request": text, **(everyday or {})})
        )

        def settings(text, request, context, toolbox):
            asked.append((context, toolbox))
            return llm.SettingsPlan(
                reply="Proponuję zmianę.",
                question=question,
                company_rules=list(rules),
                closed_days=[llm.ClosedDays(**item) for item in closed],
                day_staffing=[llm.DayStaffing(**item) for item in staffing],
            )

        monkeypatch.setattr(llm, "plan_settings", settings)
        made = api.post(f"/api/locations/{shop['bibice'].pk}/assistant-commands", {"text": text})
        assert made.status_code == 201, made.json()
        assert services.run_command(made.json()["id"]) == "ready"
        send.asked = asked
        return api.get(f"/api/assistant-commands/{made.json()['id']}").json()

    return send


def words(day: date) -> str:
    return services._short_day(day)


def schedule(place, position, kind, day, person=None, status="draft"):
    period = SchedulePeriod.objects.create(
        location=place, start=day, end=day + timedelta(days=6), status="published" if status == "published" else "draft"
    )
    version = ScheduleVersion.objects.create(period=period, number=1, status=status)
    start = timezone.now().replace(year=day.year, month=day.month, day=day.day, hour=6)
    shift = Shift.objects.create(
        version=version, location=place, date=day, shift_type=kind, position=position,
        start_at=start, end_at=start + timedelta(hours=8), slot_key="s1",
    )  # fmt: skip
    Assignment.objects.create(shift=shift, employee=person)
    return period


class TestClosing:
    def test_a_closed_day_is_saved_only_after_the_manager_accepts(self, api, staffed, ask, day):
        body = ask(closed=[{"dates": [str(day)], "reason": "inwentaryzacja"}])

        assert body["lines"] == [f"Zamknę lokal Bibice: {words(day)} (inwentaryzacja)."]
        assert body["notes"] == [f"{location_days.SAVED_NOTE}, w części „Dni zamknięcia”."]
        assert body["can_apply"] and body["changes_days"]
        assert body["outside_agreements"] and not body["changes_company_rules"]
        assert not LocationClosure.objects.exists()

        done = accept(api, body)

        assert done.status_code == 200 and done.json()["notes"] == []
        [row] = LocationClosure.objects.all()
        assert (row.location, row.date, row.note) == (staffed["bibice"], day, "inwentaryzacja")

    @pytest.mark.parametrize(
        ("text", "reason", "said"),
        [
            ("W Wielkanoc 28 marca zamknięte", "", " (Wielkanoc)"),
            ("w wielkanoc zamykamy", "remont", " (remont)"),
            ("28 marca zamknięte", "", ""),  # the manager did not say why
        ],
    )
    def test_a_holiday_the_manager_names_is_the_reason(self, staffed, ask, text, reason, said):
        easter = next(day for year in (date.today().year, date.today().year + 1)
                      for day, name in polish_holidays(year) if name == "Wielkanoc" and day > date.today())  # fmt: skip
        body = ask(closed=[{"dates": [str(easter)], "reason": reason}], text=text)
        assert body["lines"] == [f"Zamknę lokal Bibice: {words(easter)}{said}."]

    def test_a_range_opening_again_and_what_is_so_already(self, api, staffed, ask, day):
        for n in range(2):
            LocationClosure.objects.create(location=staffed["bibice"], date=day + timedelta(days=n))
        span = f"{day}..{day + timedelta(days=3)}"

        body = ask(closed=[{"dates": [span]}])
        assert "To już jest ustawione: lokal Bibice jest zamknięty:" in body["notes"][0]
        assert accept(api, body).status_code == 200 and LocationClosure.objects.count() == 4

        body = ask(closed=[{"dates": [str(day)], "reopen": True}])
        assert body["lines"] == [f"Otworzę z powrotem lokal Bibice: {words(day)}."]
        assert accept(api, body).status_code == 200
        assert not LocationClosure.objects.filter(date=day).exists() and LocationClosure.objects.count() == 3
        # Like "Usuń" on the screen: the closed day waits a day in "Usunięte".
        [gone] = Deletion.objects.all()
        assert (gone.kind, gone.via, gone.facts["date"]) == ("closure", "assistant", str(day))
        assert api.post(f"/api/deletions/{gone.pk}/restore").status_code == 200
        assert LocationClosure.objects.filter(date=day).exists()
        assert accept(api, ask(closed=[{"dates": [str(day)], "reopen": True}])).status_code == 200

        same = ask(closed=[{"dates": [str(day)], "reopen": True}])
        assert not same["can_apply"] and same["reply"] == "Nic się nie zmieniło."

    def test_people_who_are_on_the_schedule_that_day_are_named(self, staffed, ask, day):
        schedule(staffed["bibice"], staffed["position"], staffed["shift_type"], day, staffed["employee"], "published")

        note = ask(closed=[{"dates": [str(day)]}])["notes"][-1]

        name = staffed["employee"].membership.user.full_name
        assert f"na {words(day)} są już zmiany w grafiku ({name})" in note and "ich nie zdejmie" in note

    def test_a_day_closed_meanwhile_saves_nothing(self, api, staffed, ask, day):
        body = ask(closed=[{"dates": [str(day)]}])
        assert api.post(f"/api/locations/{staffed['bibice'].pk}/closures", {"date": str(day)}).status_code == 201

        refused = accept(api, body)

        assert refused.status_code == 409 and "zmieniły się po przygotowaniu" in refused.json()["detail"]
        assert LocationClosure.objects.count() == 1

    @pytest.mark.parametrize(
        ("dates", "why"),
        [(["2020-01-01"], "Ten dzień już minął"), (["2099-01-01"], "ponad rok naprzód"), (["2 stycznia"], "które dni")],
    )
    def test_days_that_cannot_be_closed(self, staffed, ask, dates, why):
        body = ask(closed=[{"dates": dates}])
        assert not body["can_apply"] and why in body["notes"][0]

    def test_no_day_is_asked_about(self, staffed, ask):
        body = ask(closed=[{"dates": []}])
        assert body["question"] == "W które dni lokal jest zamknięty?" and not body["can_apply"]


class TestStaffingOfADate:
    def test_a_number_and_one_more(self, api, staffed, ask, day):
        item = {"dates": [str(day)], "shift_type": "Popołudniowa", "position": "Sprzedawca"}

        body = ask(staffing=[{**item, "more": 1}])

        assert body["lines"] == [f"Obsada: Bibice, {words(day)}, „Popołudniowa”, Sprzedawca: 3 osoby (teraz 2)."]
        assert body["changes_days"] and accept(api, body).status_code == 200
        [row] = StaffingException.objects.all()
        assert (row.date, row.count, row.start_time) == (day, 3, None)

        same = ask(staffing=[{**item, "people": 3}])
        assert not same["can_apply"] and "To już jest ustawione: Bibice" in same["notes"][0]
        back = ask(staffing=[{**item, "usual": True}])
        assert "2 osoby (teraz 3)" in back["lines"][0]
        assert accept(api, back).status_code == 200 and not StaffingException.objects.exists()

    def test_a_date_with_numbers_of_its_own_uses_the_main_set_of_shifts(self, api, staffed, ask, day):
        """The weekday has a spare set too (docs/plan.md 83): the plan says that it will not come in on that date."""
        here, seller, late = staffed["bibice"], staffed["position"], staffed["late"]
        SpareStaffingRule.objects.create(
            location=here, weekday=day.weekday(), staffing_set=2, shift_type=late, position=seller, count=4
        )
        item = {"dates": [str(day)], "shift_type": "Popołudniowa", "position": "Sprzedawca"}

        body = ask(staffing=[{**item, "people": 3}])

        assert body["lines"] == [f"Obsada: Bibice, {words(day)}, „Popołudniowa”, Sprzedawca: 3 osoby (teraz 2)."]
        assert location_days.MAIN_ONLY in body["notes"]
        assert accept(api, body).status_code == 200
        # The date is settled now, so the note is not repeated.
        assert location_days.MAIN_ONLY not in ask(staffing=[{**item, "people": 1}])["notes"]

    def test_a_date_with_a_chosen_spare_set_keeps_it_whole(self, staffed, ask, day):
        here, seller, late = staffed["bibice"], staffed["position"], staffed["late"]
        SpareStaffingRule.objects.create(
            location=here, weekday=day.weekday(), staffing_set=2, shift_type=late, position=seller, count=4
        )
        DaySetChoice.objects.create(location=here, date=day, staffing_set=2)

        body = ask(
            staffing=[{"dates": [str(day)], "shift_type": "Popołudniowa", "position": "Sprzedawca", "people": 3}]
        )

        assert not body["can_apply"] and body["lines"] == []
        assert body["notes"] == [
            f"Bibice: {words(day)} jest wybrany zapasowy zestaw zmian, a taki wchodzi cały, bez własnych liczb dnia. "
            "Wybierz tam najpierw „Zestaw główny” w części „Obsada w wybrane dni”."
        ]
        assert not StaffingException.objects.exists()

    def test_what_the_manager_left_out_is_asked_with_the_present_numbers(self, staffed, ask, day):
        """ "5 stycznia chcę więcej osób na zmianie popołudniowej": how many, and which position."""
        both = ask(staffing=[{"dates": [str(day)], "shift_type": "Popołudniowa"}])
        assert both["question"] == (
            f"Ile osób i na jakim stanowisku ma być na zmianie „Popołudniowa” ({words(day)})? "
            "Teraz: Kasjer 1, Sprzedawca 2."
        )
        assert not both["can_apply"] and both["lines"] == both["notes"] == []
        position = ask(staffing=[{"dates": [str(day)], "shift_type": "Popołudniowa", "people": 3}])
        assert position["question"].startswith("Na jakim stanowisku zmienić obsadę na zmianie „Popołudniowa”")
        # Only sellers work in the morning: just the number is missing.
        number = ask(staffing=[{"dates": [str(day)], "shift_type": "Ranna"}])
        assert number["question"] == f"Ile osób ma być na zmianie „Ranna” ({words(day)})? Teraz: Sprzedawca 1."
        shift = ask(staffing=[{"dates": [str(day)], "people": 3}])
        assert shift["question"] == f"Na której zmianie zmienić obsadę ({words(day)})? Zmiany: Ranna, Popołudniowa."
        # The only cashiers are on the afternoon shift.
        found = ask(staffing=[{"dates": [str(day)], "position": "Kasjer", "people": 2}])
        assert "„Popołudniowa”, Kasjer: 2 osoby (teraz 1)" in found["lines"][0]

    def test_other_hours_and_the_mondays_of_a_range(self, api, staffed, ask, day):
        monday = day + timedelta(days=6)
        item = {"dates": [f"{day}..{day + timedelta(days=13)}"], "weekdays": [1], "shift_type": "Ranna"}

        body = ask(staffing=[{**item, "end_time": "12:00"}])

        assert body["lines"] == [
            f"Obsada: Bibice, {words(monday)}, {words(monday + timedelta(days=7))}, „Ranna”, Sprzedawca: "
            "godziny 06:00–12:00 (teraz 06:00–14:00)."
        ]
        assert accept(api, body).status_code == 200
        rows = StaffingException.objects.order_by("date")
        assert [(r.date, r.count, r.start_time, r.end_time) for r in rows] == [
            (monday + timedelta(days=7 * n), 1, time(6), time(12)) for n in range(2)
        ]

    def test_an_arranged_schedule_does_not_change_and_the_plan_says_so(self, staffed, ask, day):
        schedule(staffed["bibice"], staffed["position"], staffed["shift_type"], day)
        item = {"dates": [str(day)], "shift_type": "Ranna", "people": 2}

        body = ask(staffing=[item])

        said = location_days.ARRANGED_STAFFING.format(place="Bibice", days=words(day))
        assert body["notes"][-1] == said + location_days.ONE_MORE
        # Fewer people: the schedule's button that takes a place away, not the one that adds it.
        assert ask(staffing=[{**item, "people": 0}])["notes"][-1] == said + location_days.ONE_LESS
        # A published schedule without a draft over it has no such buttons until "Popraw grafik".
        period = SchedulePeriod.objects.get()
        version = period.versions.get()
        ScheduleVersion.objects.filter(pk=version.pk).update(status="published")
        SchedulePeriod.objects.update(status="published")
        less = said + location_days.ONE_LESS
        assert ask(staffing=[{**item, "people": 0}])["notes"][-1] == less + location_days.CORRECT_FIRST
        ScheduleVersion.objects.create(period=period, number=2, status="draft")
        assert ask(staffing=[{**item, "people": 0}])["notes"][-1] == less
        # Only other hours: no place to add or take away.
        assert ask(staffing=[{**item, "people": -1, "end_time": "12:00"}])["notes"][-1] == said

    def test_a_closed_day_and_names_the_location_does_not_have(self, staffed, ask, day):
        LocationClosure.objects.create(location=staffed["bibice"], date=day)
        item = {"dates": [str(day)], "shift_type": "Ranna", "people": 2}
        assert "lokal jest zamknięty" in ask(staffing=[item])["notes"][0]
        # Opened again in the same plan.
        assert len(ask(closed=[{"dates": [str(day)], "reopen": True}], staffing=[item])["lines"]) == 2
        tomorrow = str(day + timedelta(days=1))
        assert (
            "nie ma zmiany „Nocna”" in ask(staffing=[{**item, "dates": [tomorrow], "shift_type": "Nocna"}])["notes"][0]
        )
        assert (
            "nie ma stanowiska „Kucharz”"
            in (ask(staffing=[{**item, "dates": [tomorrow], "position": "Kucharz"}])["notes"][0])
        )
        assert "od 0 do 50 osób" in ask(staffing=[{**item, "dates": [tomorrow], "people": 60}])["notes"][0]

    def test_a_shift_without_hours_needs_them(self, api, staffed, ask, day):
        ShiftType.objects.create(location=staffed["bibice"], name="Dostawy", kind=ShiftType.Kind.FLEXIBLE)
        item = {"dates": [str(day)], "shift_type": "Dostawy", "position": "Sprzedawca", "people": 1}
        assert ask(staffing=[item])["question"].startswith("W jakich godzinach ma być zmiana „Dostawy”")
        body = ask(staffing=[{**item, "start_time": "4:00", "end_time": "08:00"}])
        assert "1 osoba (teraz 0), godziny 04:00–08:00" in body["lines"][0]
        assert accept(api, body).status_code == 200

    def test_a_date_changed_meanwhile_saves_nothing(self, api, staffed, ask, day):
        body = ask(
            closed=[{"dates": [str(day + timedelta(days=1))]}],
            staffing=[{"dates": [str(day)], "shift_type": "Ranna", "people": 2}],
        )
        StaffingRule.objects.filter(shift_type=staffed["shift_type"]).update(count=4)

        assert accept(api, body).status_code == 409
        assert not LocationClosure.objects.exists() and not StaffingException.objects.exists()


class TestWho:
    def test_a_manager_changes_days_of_their_locations_only(self, api, staffed, ask, day):
        user = manager_of(staffed, staffed["bibice"], staffed["centrum"])

        body = ask(closed=[{"dates": [str(day)], "locations": ["Centrum"]}], user=user)

        [(context, toolbox)] = ask.asked
        assert "Zmiany w lokalu Bibice: Ranna, Popołudniowa." in context and "Bibice, Centrum." in context
        assert "Katalog zasad" in context and "Zabierzów" not in context  # the rules of their locations too (95)
        assert toolbox.tools and all("location" in tool.params for tool in toolbox.tools)
        assert toolbox.run("location_setup", {"location": "Zabierzów"})[1]
        assert body["lines"] == [f"Zamknę lokal Centrum: {words(day)}."] and accept(api, body).status_code == 200

        other = ask(closed=[{"dates": [str(day)], "locations": ["Zabierzów"]}], user=user)
        assert "Nie prowadzisz lokalu „Zabierzów”" in other["notes"][0] and not other["can_apply"]
        everywhere = ask(closed=[{"dates": [str(day)], "locations": ["*"]}], user=user)
        assert everywhere["lines"] == [f"Zamknę lokal Bibice: {words(day)}."]  # Centrum already is

    def test_a_manager_changes_days_and_rules_of_their_location_with_one_plan(self, api, staffed, ask, day):
        user = manager_of(staffed, staffed["bibice"])
        rules = [change("Bibice", rules=[rule_change("max_consecutive_days", number=4)])]

        body = ask(closed=[{"dates": [str(day)]}], rules=rules, user=user)

        assert body["can_apply"] and body["changes_days"] and body["changes_company_rules"]
        assert accept(api, body).status_code == 200 and LocationClosure.objects.count() == 1
        other = ask(closed=[{"dates": [str(day)]}], rules=[change("Centrum", rules=rules[0].rule_changes)], user=user)
        assert not other["can_apply"] and "Nie prowadzisz lokalu „Centrum”" in " ".join(other["notes"])

    def test_a_manager_who_lost_the_location_saves_nothing(self, api, staffed, ask, day):
        user = manager_of(staffed, staffed["bibice"], staffed["centrum"])
        body = ask(closed=[{"dates": [str(day)], "locations": ["Centrum"]}], user=user)
        user.memberships.get().locations.remove(staffed["centrum"])

        assert accept(api, body).status_code == 409 and not LocationClosure.objects.exists()

    def test_another_company_cannot_be_named(self, staffed, foreign, ask, day):
        body = ask(closed=[{"dates": [str(day)], "locations": [foreign["location"].name]}])
        assert not body["can_apply"] and "Nie prowadzisz lokalu" in body["notes"][0]

    def test_the_whole_company_in_one_plan(self, api, staffed, ask, day):
        body = ask(closed=[{"dates": [str(day)], "locations": ["*"]}])
        assert len(body["lines"]) == 3 and accept(api, body).status_code == 200
        assert LocationClosure.objects.count() == Location.objects.count() == 3
