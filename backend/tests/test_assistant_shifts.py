# ruff: noqa: F811  (the `draft` fixture and its bakery are imported)
"""The manager's assistant puts people on shifts and swaps them once the manager accepts the plan (docs/plan.md 76)."""

from datetime import time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, services, shifts
from apps.assistant.models import AssistantCommand
from apps.availability.models import AvailabilityDay
from apps.notifications.models import Notification
from apps.rules.models import RuleSetting
from apps.scheduling import editing
from apps.scheduling.models import Assignment, AssignmentEvent, GenerationRun, SchedulePeriod, ScheduleVersion, Shift
from apps.staffing.models import Position, ShiftType
from tests.test_assistant import plan, run
from tests.test_assistant import with_key as with_key
from tests.test_generation import MON, shop  # noqa: F401  (fixture of `draft`)
from tests.test_schedule_editing import draft, free_person, someone_responsible  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
DAY = services._short_day


def put(person, day=MON, **more) -> llm.ShiftChange:
    return llm.ShiftChange(action="assign", person=person, date=str(day), **more)


def swap(person, other, day=MON, other_day=None) -> llm.ShiftChange:
    more = {"other_date": str(other_day)} if other_day else {}
    return llm.ShiftChange(action="swap", person=person, other_person=other, date=str(day), **more)


def off(person, day=MON, **more) -> llm.ShiftChange:
    return llm.ShiftChange(action="take_off", person=person, date=str(day), **more)


def ask(api, shop, monkeypatch, *changes, text="Zmień grafik.", **more):
    api.login(shop["manager"])
    return run(api, shop, monkeypatch, plan(shift_changes=list(changes), **more), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


def named(shop) -> dict[str, object]:
    """The bakery's people under the names the assistant uses: "Pracownik" has none of his own."""
    user = shop["people"][0].membership.user
    user.first_name, user.last_name = "Ola", "Nowak"
    user.save()
    return dict(zip(("Ola Nowak", "Ewa Nowak", "Jan Nowak"), shop["people"], strict=True))


def staff(shop, version, day, *people):
    """Exactly these people on the day's shifts, in the order of places (None = an empty place)."""
    rows = Assignment.objects.filter(shift__version=version, shift__date=day).order_by("shift__slot_key")
    assert len(rows) == len(people)
    for row, person in zip(rows, people, strict=True):
        row.employee, row.pinned = person, False
        row.save()
    return list(rows)


def on(version, day) -> list[str]:
    rows = Assignment.objects.filter(shift__version=version, shift__date=day).order_by(
        "shift__start_at", "shift__slot_key"
    )
    return [
        r.employee.membership.user.first_name if r.employee else ""
        for r in rows.select_related("employee__membership__user")
    ]


@pytest.fixture
def people(shop):
    return named(shop)


@pytest.fixture
def published(shop, draft, people):
    ola, ewa, jan = people.values()
    staff(shop, draft, MON, ola, ewa)
    staff(shop, draft, MON + timedelta(days=1), ewa, jan)
    for days, person in ((2, (ola, jan)), (3, (ola, ewa)), (4, (ewa, jan)), (5, (jan,)), (6, (ola,))):
        staff(shop, draft, MON + timedelta(days=days), *person)
    editing.publish(draft, shop["manager"], notify=False)
    draft.refresh_from_db()
    return draft


class TestInADraft:
    def test_an_empty_place_is_filled_after_the_manager_accepts(self, api, shop, draft, people, with_key, monkeypatch):
        ola, _ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)

        body = ask(api, shop, monkeypatch, put("Ewa", start_time="06:00", end_time="14:00"))

        assert body["lines"] == [f"Wpiszę do grafiku: Ewa Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca."]
        assert body["notes"][0].startswith("Zmienię szkic grafiku na okres") and body["question"] is None
        assert body["can_apply"] and body["shifts_in"] == "draft" and body["outside_agreements"]
        assert on(draft, MON) == ["Ola", ""]  # nothing before the manager accepts

        applied = accept(api, body)

        assert applied.status_code == 200, applied.json()
        assert applied.json()["status"] == "applied" and applied.json()["notes"] == []
        assert on(draft, MON) == ["Ola", "Ewa"]
        assert not Notification.objects.exists()  # employees never see a draft
        assert accept(api, body).status_code == 409

    def test_instead_of_somebody(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"))
        assert body["lines"] == [
            f"Wpiszę do grafiku: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak."
        ]
        assert accept(api, body).status_code == 200
        assert on(draft, MON) == ["Ola", "Jan"]

    def test_two_people_exchange_their_days(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, jan = people.values()
        tuesday = MON + timedelta(days=1)
        staff(shop, draft, MON, ola, ewa)
        staff(shop, draft, tuesday, ewa, jan)
        body = ask(api, shop, monkeypatch, swap("Ola", "Jan", MON, tuesday))
        assert body["lines"] == [
            f"Zamienię: Ola Nowak dostanie zmianę {DAY(tuesday)}, 06:00–14:00, Sprzedawca, a Jan Nowak zmianę "
            f"{DAY(MON)}, 06:00–14:00, Sprzedawca."
        ]
        assert accept(api, body).status_code == 200
        assert (on(draft, MON), on(draft, tuesday)) == (["Jan", "Ewa"], ["Ewa", "Ola"])

    def test_nobody_is_named_and_the_shift_is_full(self, api, shop, draft, people, with_key, monkeypatch):
        """The app asks who gives way instead of guessing; a plan that could be accepted is not made."""
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        change = put("Jan", start_time="06:00", end_time="14:00")
        body = ask(api, shop, monkeypatch, change, reply="Proponuję wpisać Jana na poniedziałek.")
        assert body["question"] == (
            f"Na zmianie 06:00–14:00 (Sprzedawca) w {DAY(MON)} nie ma wolnego miejsca (jest: Ola Nowak, Ewa Nowak). "
            "Wpisać osobę Jan Nowak zamiast kogoś z tej zmiany czy dodatkowo?"
        )
        assert not body["can_apply"] and not body["lines"] and not body["notes"] and not body["reply"]

    def test_an_extra_person_gets_a_shift_outside_the_staffing(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, put("Jan", start_time="06:00", end_time="14:00", extra=True))
        assert body["lines"] == [f"Dodam zmianę poza stałą obsadą: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca."]
        assert accept(api, body).status_code == 200
        added = Shift.objects.get(version=draft, own_hours=True)
        assert added.assignment.employee == jan and added.assignment.pinned
        assert (added.date, added.start_at.astimezone(shifts.ZoneInfo("Europe/Warsaw")).time()) == (MON, time(6))

    def test_hours_no_shift_has(self, api, shop, draft, people, with_key, monkeypatch):
        body = ask(
            api,
            shop,
            monkeypatch,
            put(free_person(shop, draft, MON).membership.user.first_name, start_time="5:00", end_time="13:00"),
        )
        assert body["lines"][0].startswith("Dodam zmianę poza stałą obsadą: ") and "05:00–13:00" in body["lines"][0]
        assert accept(api, body).status_code == 200
        assert Shift.objects.filter(version=draft, own_hours=True, date=MON).count() == 1

    def test_no_hours_at_all(self, api, shop, draft, people, with_key, monkeypatch):
        """One free place that day is the one; without any the app asks for the hours or whom to replace."""
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        assert ask(api, shop, monkeypatch, put("Jan"))["lines"][0].startswith("Wpiszę do grafiku: Jan Nowak")
        staff(shop, draft, MON, ola, ewa)
        assert "zamiast kogoś z tej zmiany czy dodatkowo" in ask(api, shop, monkeypatch, put("Jan"))["question"]
        Shift.objects.filter(version=draft, date=MON).delete()
        assert ask(api, shop, monkeypatch, put("Jan"))["question"] == (
            f"Od której do której godziny Jan Nowak ma pracować w {DAY(MON)}?"
        )
        assert ask(api, shop, monkeypatch, put("Jan", start_time="5:00"))["question"].startswith("Do której godziny")

    def test_what_stands_in_the_way_is_in_the_plan(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        AvailabilityDay.objects.create(employee=ewa, date=MON, state="cannot", source="manual")

        body = ask(api, shop, monkeypatch, put("Ewa"))

        assert len(body["lines"]) == 2 and body["lines"][1].startswith("Zapiszę to mimo przeszkód: ")
        assert [change["title"] for change in body["changes"]] == ["Ewa Nowak"]
        assert body["warnings"][0] == body["lines"][1]  # in the warnings, not one of the changes
        assert "nie mogę" in body["lines"][1]
        assert accept(api, body).status_code == 200
        row = Assignment.objects.get(shift__version=draft, shift__date=MON, employee=ewa)
        assert row.forced and row.pinned

    def test_a_problem_that_came_after_the_proposal_refuses_it(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        body = ask(api, shop, monkeypatch, put("Ewa"))
        AvailabilityDay.objects.create(employee=ewa, date=MON, state="cannot", source="manual")
        refused = accept(api, body)
        assert refused.status_code == 409 and shifts.STALE in refused.json()["detail"]
        assert on(draft, MON) == ["Ola", ""]
        assert AssistantCommand.objects.get().status == "ready"

    def test_somebody_else_took_the_place_meanwhile(self, api, shop, draft, people, with_key, monkeypatch):
        ola, _ewa, jan = people.values()
        staff(shop, draft, MON, ola, None)
        body = ask(api, shop, monkeypatch, put("Ewa"))
        staff(shop, draft, MON, ola, jan)
        assert shifts.STALE in accept(api, body).json()["detail"]
        assert on(draft, MON) == ["Ola", "Jan"]

    def test_a_position_the_person_does_not_have_blocks_the_plan(self, api, shop, draft, people, with_key, monkeypatch):
        Position.objects.create(location=shop["location"], name="Piekarz")
        change = put("Ewa", start_time="5:00", end_time="13:00", position="Piekarz")
        body = ask(api, shop, monkeypatch, change)
        assert not body["can_apply"] and not body["lines"]
        assert any("Tej zmiany nie można zapisać" in note and "Piekarz" in note for note in body["notes"])

    def test_already_there(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, put("Ewa", start_time="06:00", end_time="14:00"))
        assert not body["can_apply"]
        assert body["notes"] == [f"To już jest ustawione: Ewa Nowak ma zmianę {DAY(MON)}, 06:00–14:00, Sprzedawca."]

    def test_a_second_shift_that_day_is_said(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, put("Ewa", start_time="15:00", end_time="20:00"))
        assert any("ma tego dnia też zmianę" in note and "na niej zostaje" in note for note in body["notes"])

    def test_a_shift_at_the_same_time_is_left(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, put("Ewa", start_time="08:00", end_time="16:00"))
        assert any("Zdejmę tę osobę z tamtej zmiany" in line for line in body["lines"])
        assert accept(api, body).status_code == 200
        assert on(draft, MON) == ["Ola", "", "Ewa"]

    def test_hours_of_the_shift_a_person_is_taken_off_are_not_counted(
        self, api, shop, draft, people, with_key, monkeypatch
    ):
        """31.12.2026: the plan took the person off the shift at the same time, and its note still said "pracuje 12 h"
        (both shifts together) against the rule about hours in a day."""
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        RuleSetting.objects.create(
            location=shop["location"], rule_code="max_hours_per_day", position=5, is_hard=False, params={"max_hours": 8}
        )

        body = ask(api, shop, monkeypatch, put("Ewa", start_time="10:00", end_time="14:00"))

        assert any("Zdejmę tę osobę z tamtej zmiany" in line for line in body["lines"])
        assert not [note for note in body["notes"] if "w ciągu dnia" in note], body["notes"]
        # Without the clash the same rule is said, once: two shifts one after another make 12 hours. The manager would
        # be asked about it on the screen too, so it stands with what the plan overrules.
        body = ask(api, shop, monkeypatch, put("Ewa", start_time="14:00", end_time="18:00"))
        assert ["w ciągu dnia" in line for line in body["lines"] if "mimo przeszkód" in line] == [True], body
        assert not [note for note in body["notes"] if "w ciągu dnia" in note], body["notes"]


class TestInThePublishedSchedule:
    def test_it_changes_at_once_and_people_are_told(self, api, shop, published, people, with_key, monkeypatch):
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"))
        assert body["shifts_in"] == "published" and body["notes"] == [shifts.NOTES[shifts.PUBLISHED]]
        assert not Notification.objects.exists() and not AssignmentEvent.objects.filter(reason="manual").exists()
        assert on(published, MON) == ["Ola", "Ewa"]

        assert accept(api, body).status_code == 200

        assert on(published, MON) == ["Ola", "Jan"]
        assert ScheduleVersion.objects.count() == 1
        told = dict(Notification.objects.values_list("user_id", "kind"))
        jan, ewa = people["Jan Nowak"], people["Ewa Nowak"]
        assert told == {jan.membership.user_id: "shift_assigned", ewa.membership.user_id: "shift_unassigned"}

    def test_a_swap(self, api, shop, published, people, with_key, monkeypatch):
        tuesday = MON + timedelta(days=1)
        body = ask(api, shop, monkeypatch, swap("Ola", "Jan", MON, tuesday))
        assert body["shifts_in"] == "published" and body["can_apply"]
        assert accept(api, body).status_code == 200
        assert (on(published, MON), on(published, tuesday)) == (["Jan", "Ewa"], ["Ewa", "Ola"])
        assert set(Notification.objects.values_list("kind", flat=True)) == {"shift_swapped"}

    def test_a_swap_where_only_one_of_them_works(self, api, shop, published, people, with_key, monkeypatch):
        body = ask(api, shop, monkeypatch, swap("Ewa", "Jan"))
        assert body["lines"] == [
            f"Wpiszę do grafiku: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak."
        ]

    def test_a_new_shift_waits_in_a_draft_for_publishing(self, api, shop, published, people, with_key, monkeypatch):
        body = ask(api, shop, monkeypatch, put("Jan", start_time="05:00", end_time="13:00"))
        assert body["shifts_in"] == "draft" and "w nowym szkicu" in body["notes"][0]
        assert ScheduleVersion.objects.count() == 1  # trying it out left nothing behind

        assert accept(api, body).status_code == 200

        newest = editing.latest_version(shop["period"])
        assert newest.status == "draft" and newest.number == 2
        assert on(newest, MON) == ["Jan", "Ola", "Ewa"] and on(published, MON) == ["Ola", "Ewa"]
        assert not Notification.objects.exists()

    def test_a_draft_that_corrects_it_is_the_one_changed(self, api, shop, published, people, with_key, monkeypatch):
        """ "Grafik" shows the newest draft, so that is where the change goes."""
        correction = editing.start_draft(published, shop["manager"])
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"))
        assert body["shifts_in"] == "draft" and accept(api, body).status_code == 200
        assert on(correction, MON) == ["Ola", "Jan"] and on(published, MON) == ["Ola", "Ewa"]

    def test_it_was_published_after_the_proposal(self, api, shop, draft, people, with_key, monkeypatch):
        ola, _ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        body = ask(api, shop, monkeypatch, put("Ewa"))
        ScheduleVersion.objects.filter(pk=draft.pk).update(status="published")
        assert shifts.STALE in accept(api, body).json()["detail"]


class TestTakingSomebodyOff:
    """ "Zdejmij Ewę z poniedziałku", with nobody instead (docs/plan.md 80)."""

    def test_the_place_in_a_draft_stays_empty(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)

        body = ask(api, shop, monkeypatch, off("Ewa"))

        assert body["lines"] == [
            f"Zdejmę ze zmiany bez zastępstwa: Ewa Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. "
            "To miejsce zostanie puste."
        ]
        assert body["can_apply"] and body["shifts_in"] == "draft" and on(draft, MON) == ["Ola", "Ewa"]
        assert accept(api, body).status_code == 200
        assert on(draft, MON) == ["Ola", ""] and not Notification.objects.exists()

    def test_the_published_schedule_gets_a_draft_to_publish(self, api, shop, published, people, with_key, monkeypatch):
        """Employees see the empty place only after the manager publishes: until then the person has to come."""
        body = ask(api, shop, monkeypatch, off("Ewa"))
        assert body["shifts_in"] == "draft" and "w nowym szkicu" in body["notes"][0]
        assert ScheduleVersion.objects.count() == 1

        assert accept(api, body).status_code == 200

        newest = editing.latest_version(shop["period"])
        assert newest.status == "draft" and on(newest, MON) == ["Ola", ""] and on(published, MON) == ["Ola", "Ewa"]
        assert not Notification.objects.exists()

    def test_every_shift_of_the_day_unless_the_hours_are_named(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        editing.add_shift(
            draft, MON, time(15), time(20), shop["position"], str(ewa.pk), shop["manager"], manages=None, force=True
        )
        assert len(ask(api, shop, monkeypatch, off("Ewa"))["lines"]) == 2
        evening = ask(api, shop, monkeypatch, off("Ewa", start_time="15:00", end_time="20:00"))
        assert len(evening["lines"]) == 1 and "15:00–20:00" in evening["lines"][0]
        # Hours nobody has are not a reason to take the person off something else.
        other = ask(api, shop, monkeypatch, off("Ewa", start_time="9:00", end_time="12:00"))
        assert not other["can_apply"] and "06:00–14:00" in other["question"]

    def test_somebody_without_a_shift_that_day(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, off("Jan"))
        assert body["notes"] == [f"Jan Nowak nie ma zmiany w {DAY(MON)} w grafiku tego lokalu."]
        assert not body["can_apply"]

    def test_the_place_changed_hands_meanwhile(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, off("Ewa"))
        staff(shop, draft, MON, ola, jan)
        assert shifts.STALE in accept(api, body).json()["detail"] and on(draft, MON) == ["Ola", "Jan"]

    def test_moving_somebody_to_other_hours(self, api, shop, draft, people, with_key, monkeypatch):
        """ "Przenieś Ewę z rana na 15–20": off one shift, on another, in one plan and with no note about the first."""
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        there = put("Ewa", start_time="15:00", end_time="20:00")
        body = ask(api, shop, monkeypatch, off("Ewa", start_time="06:00"), there)
        assert len(body["lines"]) == 2 and not any("na niej zostaje" in note for note in body["notes"])
        assert accept(api, body).status_code == 200
        assert on(draft, MON) == ["Ola", "", "Ewa"]

    def test_ill_and_nobody_instead(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        ill = llm.AvailabilityChange(person="Ewa", state="cannot", dates=[str(MON)])
        body = ask(api, shop, monkeypatch, off("Ewa"), availability_changes=[ill])
        assert not any("ma już w grafiku zmiany" in note for note in body["notes"])
        assert accept(api, body).status_code == 200 and on(draft, MON) == ["Ola", ""]
        assert AvailabilityDay.objects.get(employee=ewa, date=MON).state == "cannot"

    def test_nobody_responsible_left_at_closing_is_said_and_saved(
        self, api, shop, draft, people, with_key, monkeypatch
    ):
        """The rule binds the generator, not the manager: the plan names it and accepting overrules it."""
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        someone_responsible(shop, ewa)
        body = ask(api, shop, monkeypatch, off("Ewa"))
        assert body["lines"][1].startswith("Zapiszę to mimo przeszkód: ") and "Zmianowy" in body["lines"][1]
        assert accept(api, body).status_code == 200 and on(draft, MON) == ["Ola", ""]

    def test_arranging_again_fills_the_empty_place(self, api, shop, draft, people, with_key, monkeypatch):
        SchedulePeriod.objects.filter(pk=draft.period_id).update(availability_requested_at=timezone.now())
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        body = ask(api, shop, monkeypatch, off("Ewa"), arrange="again")
        assert shifts.FILLED_AGAIN in body["notes"] and "przypnę" not in " ".join(body["notes"])
        assert accept(api, body).status_code == 200
        assert not Assignment.objects.get(shift__version=draft, shift__date=MON, employee=None).pinned


class TestWhatItCannotDo:
    def test_a_day_without_a_schedule(self, api, shop, with_key, people, monkeypatch):
        body = ask(api, shop, monkeypatch, put("Ewa"))
        assert body["notes"] == [shifts.NO_SCHEDULE.format(day=DAY(MON))] and not body["can_apply"]
        later = ask(api, shop, monkeypatch, put("Ewa", MON + timedelta(days=60)))
        assert "nie ma jeszcze ułożonego grafiku" in later["notes"][0]

    def test_people_it_cannot_tell(self, api, shop, draft, people, with_key, monkeypatch):
        assert "Nie znalazłem w tym lokalu osoby „Zenon”." in ask(api, shop, monkeypatch, put("Zenon"))["notes"]
        assert "może oznaczać kilka osób" in ask(api, shop, monkeypatch, put("Nowak"))["notes"][0]
        same = ask(api, shop, monkeypatch, swap("Ewa", "Ewa Nowak"))
        assert same["notes"] == [shifts.SAME_PERSON.format(name="Ewa Nowak")]

    def test_while_the_schedule_is_being_arranged(self, api, shop, draft, people, with_key, monkeypatch):
        busy = GenerationRun.objects.create(company=shop["company"], location=shop["location"], status="running")
        busy.periods.add(shop["period"])
        body = ask(api, shop, monkeypatch, put("Ewa"))
        assert services.ARRANGE_BUSY in body["notes"] and not body["can_apply"]

    def test_the_same_place_twice_and_too_many(self, api, shop, draft, people, with_key, monkeypatch):
        ola, _ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        twice = ask(api, shop, monkeypatch, put("Ewa", other_person="Ola"), put("Jan", other_person="Ola"))
        assert twice["notes"][0].startswith("Ta sama zmiana jest w tym planie dwa razy")
        many = ask(api, shop, monkeypatch, *[put("Ewa")] * (shifts.MAX_CHANGES + 1))
        assert many["notes"] == [shifts.TOO_MANY]

    def test_an_unknown_shift_or_position(self, api, shop, draft, people, with_key, monkeypatch):
        assert "zmiany „Nocna”" in ask(api, shop, monkeypatch, put("Ewa", shift_type="Nocna"))["notes"][0]
        assert "stanowiska „Kucharz”" in ask(api, shop, monkeypatch, put("Ewa", position="Kucharz"))["notes"][0]
        assert "nie rozumiem godzin" in ask(api, shop, monkeypatch, put("Ewa", start_time="25:00"))["notes"][0]

    def test_only_a_manager_of_the_location_accepts(
        self, api, shop, published, people, with_key, monkeypatch, make_company
    ):
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"))
        api.login(shop["worker"])
        assert accept(api, body).status_code == 403
        api.login(make_company("Inna firma")["manager"])
        assert accept(api, body).status_code == 404
        assert on(published, MON) == ["Ola", "Ewa"]


class TestWithOtherChanges:
    def test_ill_today_and_somebody_instead(self, api, shop, published, people, with_key, monkeypatch):
        """ "Ewa jest chora w poniedziałek, wpisz Jana za nią": the calendar and the shift in one plan."""
        ill = llm.AvailabilityChange(person="Ewa", state="cannot", dates=[str(MON)])
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"), availability_changes=[ill])
        assert len(body["lines"]) == 2 and not any("ma już w grafiku zmiany" in note for note in body["notes"])
        assert not any("mimo przeszkód" in line for line in body["lines"])
        assert accept(api, body).status_code == 200
        assert on(published, MON) == ["Ola", "Jan"]
        assert AvailabilityDay.objects.get(employee=people["Ewa Nowak"], date=MON).state == "cannot"

    def test_a_day_opened_by_the_same_plan_is_no_obstacle(self, api, shop, published, people, with_key, monkeypatch):
        AvailabilityDay.objects.create(employee=people["Jan Nowak"], date=MON, state="cannot", source="manual")
        can = llm.AvailabilityChange(person="Jan", state="neutral", dates=[str(MON)])
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa"), availability_changes=[can])
        assert not any("mimo przeszkód" in line for line in body["lines"])
        assert accept(api, body).status_code == 200 and on(published, MON) == ["Ola", "Jan"]

    def test_arranging_again_keeps_the_people(self, api, shop, draft, people, with_key, monkeypatch):
        SchedulePeriod.objects.filter(pk=draft.period_id).update(availability_requested_at=timezone.now())
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, None)
        body = ask(api, shop, monkeypatch, put("Ewa"), arrange="again", text="Wpisz Ewę i ułóż od nowa.")
        assert body["can_apply"] and "przypnę" in " ".join(body["notes"])
        assert accept(api, body).status_code == 200
        assert Assignment.objects.get(shift__version=draft, shift__date=MON, employee=ewa).pinned
        assert GenerationRun.objects.filter(status="queued").count() == 1

    def test_a_question_of_the_app_holds_back_the_whole_plan(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _jan = people.values()
        staff(shop, draft, MON, ola, ewa)
        ill = llm.AvailabilityChange(person="Ewa", state="cannot", dates=[str(MON)])
        body = ask(api, shop, monkeypatch, put("Jan"), availability_changes=[ill])
        assert body["question"] and not body["lines"] and not body["has_availability"]


def test_an_answer_with_fields_left_out_is_still_read():
    change = llm.ShiftChange.model_validate(
        {"action": "assign", "person": "Ewa", "date": "2027-01-04", "start_time": None, "extra": None}
    )
    assert (change.start_time, change.other_person, change.other_date, change.extra) == ("", "", "", False)


def test_a_shift_kind_gives_the_hours(api, shop, draft, people, with_key, monkeypatch):
    ShiftType.objects.create(location=shop["location"], name="Popołudniowa", start_time=time(14), end_time=time(20))
    body = ask(api, shop, monkeypatch, put("Ewa", shift_type="popołudniowa"))
    assert f"{DAY(MON)}, 14:00–20:00, Sprzedawca." in body["lines"][0]


def test_the_beginning_of_a_shift_written_as_its_end(api, shop, draft, people, with_key, monkeypatch):
    """O5, 2.01.2027: "wpisz Kasię" on Marta's „Ranna” came with end_time 06:00, and the app asked about that shift."""
    ola, ewa, _jan = people.values()
    staff(shop, draft, MON, ola, ewa)
    line = f"Wpiszę do grafiku: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak."
    for hours in ({"end_time": "06:00"}, {"start_time": "14:00"}):
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa", shift_type="Ranna", **hours), text="Jan.")
        assert (body["question"], body["lines"]) == (None, [line])
    # Without the kind of shift, or with hours no shift has, the app still asks.
    for other in ({"end_time": "06:00"}, {"end_time": "07:00", "shift_type": "Ranna"}):
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ewa", **other), text="Jan.")
        assert "Wpisać tam: Jan Nowak?" in body["question"] and body["lines"] == []


def test_somebody_taken_off_and_somebody_else_named_is_one_change(api, shop, draft, people, with_key, monkeypatch):
    ola, ewa, _jan = people.values()
    staff(shop, draft, MON, ola, ewa)
    for jan in (put("Jan"), put("Jan", other_person="Ewa")):
        body = ask(api, shop, monkeypatch, jan, off("Ewa"), text="Zdejmij Ewę, a wpisz Jana.")
        assert body["lines"] == [
            f"Wpiszę do grafiku: Jan Nowak, {DAY(MON)}, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak."
        ]
    assert accept(api, body).status_code == 200 and on(draft, MON) == ["Ola", "Jan"]
