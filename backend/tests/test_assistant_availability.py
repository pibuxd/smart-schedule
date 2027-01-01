# ruff: noqa: F811  (the `draft` fixture and its bakery are imported)
"""The manager's assistant changes people's availability once the manager accepts the plan (docs/plan.md 74)."""

from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import User
from apps.assistant import calendars, llm, services
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.availability.models import AvailabilityDay, AvailabilitySubmission
from apps.leave.models import LeaveRequest
from apps.notifications.models import Notification
from apps.notifications.services import notification_text
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing.models import EmployeeProfile
from apps.tenancy.models import Location, Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import add_worker, instruction, plan, run
from tests.test_assistant import shop as cafe  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key
from tests.test_generation import shop  # noqa: F401  (fixture of `draft`)
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db

MONTHS = ["styczniu", "lutym", "marcu", "kwietniu", "maju", "czerwcu"]
MONTHS += ["lipcu", "sierpniu", "wrześniu", "październiku", "listopadzie", "grudniu"]


def change(person="Anna", state="cannot", dates=(), weekdays=(), hours=(), **more) -> llm.AvailabilityChange:
    return llm.AvailabilityChange(
        person=person,
        state=state,
        dates=[str(d) for d in dates],
        weekdays=list(weekdays),
        hours=[llm.DayHours(from_time=a, to_time=b) for a, b in hours],
        **more,
    )


def whole(period) -> str:
    return f"{period.start}..{period.end}"


def on(period, weekday) -> list[date]:
    """The period's days of a weekday, 1 = Monday."""
    days = [period.start + timedelta(days=n) for n in range((period.end - period.start).days + 1)]
    return [day for day in days if day.isoweekday() == weekday]


def calendar(employee) -> dict[date, str]:
    return {d.date: d.state for d in AvailabilityDay.objects.filter(employee=employee)}


def hours_on(employee, day) -> list[time | None]:
    row = AvailabilityDay.objects.get(employee=employee, date=day)
    return [row.from_time, row.to_time, row.from_time_2, row.to_time_2]


def ask(api, cafe, monkeypatch, *changes, text="Zmień dyspozycje Anny.", **more):
    api.login(cafe["manager"])
    return run(api, cafe, monkeypatch, plan(availability_changes=list(changes), **more), text=text)


def accept(api, body):
    return api.post(f"/api/assistant-commands/{body['id']}/apply")


class TestTheProposal:
    def test_a_weekday_of_a_month_waits_for_the_manager_and_is_saved_like_in_the_window(
        self, api, cafe, with_key, monkeypatch
    ):
        period, anna = cafe["period"], cafe["employee"]
        tuesdays = on(period, 2)

        body = ask(api, cafe, monkeypatch, change(dates=[whole(period)], weekdays=[2]), text="Ania nie może we wtorki.")

        listed = ", ".join(f"wt. {d:%d.%m}" for d in tuesdays)
        assert body["lines"] == [f"Zmienię dyspozycje: Anna, {listed}: „nie mogę”."]
        assert body["changes"] == [{"title": "Anna", "text": f"{listed}: „nie mogę”.", "before": ""}]
        assert body["notes"] == [calendars.SAVED_NOTE + calendars.TOLD_NOTE]
        assert body["info"] == body["notes"] and body["warnings"] == [] and body["already"] == []
        assert body["can_apply"] and body["has_availability"] and body["outside_agreements"]
        assert not body["changes_agreements"] and not calendar(anna) and not Notification.objects.exists()

        applied = accept(api, body)

        assert applied.status_code == 200, applied.json()
        assert applied.json()["status"] == "applied" and applied.json()["notes"] == []
        assert applied.json()["info"] == [] and applied.json()["changes"] == body["changes"]
        assert calendar(anna) == dict.fromkeys(tuesdays, "cannot")
        assert set(AvailabilityDay.objects.values_list("source", flat=True)) == {"manager"}
        [told] = Notification.objects.filter(user=cafe["worker"])
        assert told.kind == "availability_set" and told.payload["days"] == [str(d) for d in tuesdays]
        assert "Kierownik zmienił Twoje dyspozycje" in notification_text(told.kind, told.payload)
        # Nothing about it stays among the period's agreements, and accepting twice is refused.
        assert not ManagerInstruction.objects.exists()
        assert accept(api, body).status_code == 409

    def test_a_reply_that_only_says_where_to_look_gives_way_to_the_apps_own(self, api, cafe, with_key, monkeypatch):
        """D21, 1.01.2027: the sentence before the hint was dropped, and the hint was the whole answer over the plan."""
        hint = "Sprawdzisz to w „Dyspozycjach”, w „Kto kiedy może”."
        item = change(dates=[whole(cafe["period"])], weekdays=[2])

        for said in (hint, f"Po zatwierdzeniu Anna będzie miała we wtorki „nie mogę”. {hint}"):
            body = ask(api, cafe, monkeypatch, item, text="Ania nie może we wtorki.", reply=said)
            assert body["reply"] == services.CHANGES_REPLY and body["can_apply"]
        # Words of the model's own stay, with their hint.
        kept = f"Proponuję oznaczyć Annie wtorki jako „nie mogę”. {hint}"
        assert ask(api, cafe, monkeypatch, item, text="Ania nie może we wtorki.", reply=kept)["reply"] == kept

    def test_a_dismissed_plan_changes_nothing(self, api, cafe, with_key, monkeypatch):
        body = ask(api, cafe, monkeypatch, change(dates=[cafe["period"].start]))
        assert api.post(f"/api/assistant-commands/{body['id']}/dismiss").status_code == 200
        assert not calendar(cafe["employee"]) and accept(api, body).status_code == 409

    def test_hours_people_can_and_cannot_work(self, api, cafe, with_key, monkeypatch):
        """ "Nie mogę" is always a whole day (Piotr, 25.11.2026): hours of it are cut out of the day's hours."""
        anna, start = cafe["employee"], cafe["period"].start
        until, without, own, evening, twice = (start + timedelta(days=n) for n in range(5))
        AvailabilityDay.objects.create(
            employee=anna, date=own, state="prefer", from_time=time(8), to_time=time(18), source="manual"
        )

        body = ask(
            api,
            cafe,
            monkeypatch,
            change(state="neutral", dates=[until], hours=[("", "14:00")]),
            change(dates=[without], hours=[("09:00", "11:00")]),
            change(dates=[own], hours=[("09:00", "11:00")]),
            change(dates=[evening], hours=[("00:00", "24:00")]),
            change(state="prefer", dates=[twice], hours=[("6:00", "10:00"), ("16:00", "22:00")], one_shift=True),
        )

        day = services._short_day
        assert body["lines"] == [
            f"Zmienię dyspozycje: Anna, {day(until)}: „mogę” tylko do 14:00.",
            f"Zmienię dyspozycje: Anna, {day(without)}: „mogę” tylko do 9:00 i od 11:00.",
            f"Zmienię dyspozycje: Anna, {day(own)}: „chętnie” tylko 8:00–9:00 i 11:00–18:00. "
            "Było: „chętnie” tylko 8:00–18:00.",
            f"Zmienię dyspozycje: Anna, {day(evening)}: „nie mogę”.",
            f"Zmienię dyspozycje: Anna, {day(twice)}: „chętnie” tylko 6:00–10:00 albo 16:00–22:00.",
        ]
        assert accept(api, body).status_code == 200
        assert calendar(anna) == {
            until: "neutral",
            without: "neutral",
            own: "prefer",
            evening: "cannot",
            twice: "prefer",
        }
        assert hours_on(anna, until) == [time(0), time(14), None, None]
        assert hours_on(anna, without) == [time(0), time(9), time(11), time(0)]
        assert hours_on(anna, own) == [time(8), time(9), time(11), time(18)]
        assert AvailabilityDay.objects.get(employee=anna, date=twice).one_shift is True

    def test_a_day_holds_two_windows_and_the_plan_says_what_it_leaves_out(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        body = ask(
            api, cafe, monkeypatch, change(dates=[start], hours=[("09:00", "11:00"), ("14:00", "16:00")]), text="…"
        )
        assert body["lines"] == [
            f"Zmienię dyspozycje: Anna, {services._short_day(start)}: „mogę” tylko do 9:00 i od 16:00."
        ]
        assert any("Anna nie będzie mieć „mogę” w godzinach 11:00–14:00" in note for note in body["notes"])

    def test_the_exception_wins_whatever_the_order(self, api, cafe, with_key, monkeypatch):
        period = cafe["period"]
        [first, second, *_] = on(period, 5)
        month = change(state="neutral", dates=[whole(period)], hours=[("", "12:00")])
        body = ask(api, cafe, monkeypatch, change(dates=[second]), month, change(state="prefer", dates=[first]))
        assert accept(api, body).status_code == 200
        marked = calendar(cafe["employee"])
        assert marked.pop(first) == "prefer" and marked.pop(second) == "cannot" and set(marked.values()) == {"neutral"}
        assert hours_on(cafe["employee"], first) == [None] * 4

    def test_several_people_in_one_plan(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        body = ask(api, cafe, monkeypatch, change(dates=[start]), change("Kasia", "prefer", dates=[start]))
        assert len(body["lines"]) == 2 and accept(api, body).status_code == 200
        assert calendar(cafe["employee"]) == {start: "cannot"} and calendar(cafe["kasia"]) == {start: "prefer"}
        assert Notification.objects.count() == 2

    def test_what_is_already_so_is_said_and_not_saved_again(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        AvailabilityDay.objects.create(employee=cafe["employee"], date=start, state="cannot", source="manual")
        both = ask(api, cafe, monkeypatch, change(dates=[start, start + timedelta(days=1)]))
        assert len(both["lines"]) == 1 and services._short_day(start + timedelta(days=1)) in both["lines"][0]
        assert (
            f"To już jest ustawione: dyspozycje osoby Anna, {services._short_day(start)}: „nie mogę”." in both["notes"]
        )
        assert len(both["already"]) == 1 and both["already"][0].startswith("To już jest ustawione: dyspozycje")
        assert accept(api, both).status_code == 200
        assert AvailabilityDay.objects.get(date=start).source == "manual"

        nothing = ask(api, cafe, monkeypatch, change(dates=[start]))
        assert not nothing["can_apply"] and nothing["lines"] == []
        assert calendars.SAVED_NOTE not in " ".join(nothing["notes"])

    def test_one_line_says_what_the_days_were(self, api, cafe, with_key, monkeypatch):
        """A holiday over days with different marks stays one line, not one for each earlier mark."""
        monday = on(cafe["period"], 1)[0]
        days = [monday + timedelta(days=n) for n in range(5)]
        for at, state, end in ((0, "prefer", None), (3, "neutral", time(15)), (4, "neutral", None)):
            AvailabilityDay.objects.create(
                employee=cafe["employee"], date=days[at], state=state, from_time=end and time(6), to_time=end
            )
        body = ask(api, cafe, monkeypatch, change(dates=[f"{days[0]}..{days[-1]}"]))
        day = services._short_day
        assert body["lines"] == [
            f"Zmienię dyspozycje: Anna, {day(days[0])}–{day(days[-1])}: „nie mogę”. "
            f"Było: {day(days[0])} „chętnie”; {day(days[3])} „mogę” tylko 6:00–15:00."
        ]

    def test_taking_a_mark_back(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        AvailabilityDay.objects.create(employee=cafe["employee"], date=start, state="cannot", source="manual")
        body = ask(api, cafe, monkeypatch, change(state="neutral", dates=[start]))
        assert body["lines"] == [f"Zmienię dyspozycje: Anna, {services._short_day(start)}: „mogę”. Było: „nie mogę”."]
        assert accept(api, body).status_code == 200 and calendar(cafe["employee"]) == {start: "neutral"}


class TestWhichDays:
    def test_any_day_up_to_a_year_ahead_without_a_period_too(self, api, cafe, with_key, monkeypatch):
        """ "Na stałe nie może w piątki": the calendar reaches a year ahead, so does the plan."""
        today = timezone.localdate()
        year = f"{today}..{today + timedelta(days=366)}"
        body = ask(api, cafe, monkeypatch, change(dates=[year], weekdays=[5]), text="Ania na stałe nie może w piątki.")
        [line] = body["lines"]
        assert "w piątki od " in line and " dni)" in line
        assert accept(api, body).status_code == 200
        assert len(calendar(cafe["employee"])) in (52, 53)

    def test_only_the_ends_of_a_written_range(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        ends = [start + timedelta(days=3), start + timedelta(days=9)]
        body = ask(api, cafe, monkeypatch, change(dates=ends), text="Ania ma urlop od 4 do 10.")
        first, last = map(services._short_day, ends)
        assert body["lines"] == [f"Zmienię dyspozycje: Anna, {first}–{last}: „nie mogę”."]
        listed = ask(api, cafe, monkeypatch, change(dates=ends), text="Ania nie może 4 i 10.")
        assert listed["lines"] == [f"Zmienię dyspozycje: Anna, {first}, {last}: „nie mogę”."]

    def test_a_month_the_message_names(self, api, cafe, with_key, monkeypatch):
        """The model left the days empty: the month comes from the manager's words, never from a person's name."""
        period = cafe["period"]
        after = (period.end + timedelta(days=1)).replace(day=1)
        last = (after + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        text = f"Maja nie może we wtorki w {MONTHS[after.month - 1]}."
        add_worker(cafe, "Maja")
        body = ask(api, cafe, monkeypatch, change("Maja", weekdays=[2]), text=text)
        assert accept(api, body).status_code == 200
        marked = calendar(EmployeeProfile.objects.get(membership__user__first_name="Maja"))
        assert set(marked) == {
            day for n in range(31) if (day := after + timedelta(days=n)) <= last and day.weekday() == 1
        }

    def test_weekdays_alone_mean_the_period_on_the_screen_and_the_plan_says_so(self, api, cafe, with_key, monkeypatch):
        period = cafe["period"]
        other = SchedulePeriod.objects.create(
            location=cafe["location"], start=period.end + timedelta(days=1), end=period.end + timedelta(days=28)
        )
        api.login(cafe["manager"])
        answer = plan(availability_changes=[change(weekdays=[2])])
        monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: answer)
        created = api.post(
            f"/api/locations/{cafe['location'].pk}/assistant-commands",
            {"text": "Ania nie może we wtorki.", "screen_period_id": str(other.pk)},
        ).json()
        assert services.run_command(created["id"]) == "ready"
        body = api.get(f"/api/assistant-commands/{created['id']}").json()
        assert any(
            note.startswith(f"Zmienię tylko dni {other.start:%d.%m}–{other.end:%d.%m.%Y}.") for note in body["notes"]
        )
        assert accept(api, body).status_code == 200
        assert set(calendar(cafe["employee"])) == set(on(other, 2))

    def test_no_days_at_all_are_asked_about(self, api, cafe, with_key, monkeypatch):
        body = ask(api, cafe, monkeypatch, change(), text="Ania nie może.")
        assert not body["can_apply"] and body["notes"] == [calendars.NO_DAYS.format(name="Anna")]

    def test_past_and_too_distant_days_are_left_out(self, api, cafe, with_key, monkeypatch):
        today = timezone.localdate()
        body = ask(
            api, cafe, monkeypatch, change(dates=[today - timedelta(days=1), today, today + timedelta(days=400)])
        )
        assert len(body["lines"]) == 1 and body["can_apply"]
        assert any(note.startswith("Pomijam dni, które już minęły (Anna: ") for note in body["notes"])
        assert any(note.startswith("Pomijam dni ponad rok naprzód (Anna: ") for note in body["notes"])
        assert accept(api, body).status_code == 200 and set(calendar(cafe["employee"])) == {today}
        gone = ask(api, cafe, monkeypatch, change(dates=[today - timedelta(days=1)]))
        assert not gone["can_apply"] and gone["lines"] == []

    @pytest.mark.parametrize(
        "dates", [["kiedyś"], ["2027-02-31"], ["1027-01-01..9027-01-01"], ["9027-01-01..9027-02-01"]]
    )
    def test_days_that_make_no_sense(self, api, cafe, with_key, monkeypatch, dates):
        body = ask(api, cafe, monkeypatch, change(dates=dates))
        if dates[0].startswith("1027"):  # nine thousand years: only the calendar's year is looked at
            assert len(calendar(cafe["employee"])) == 0 and body["can_apply"]
        else:
            assert not body["can_apply"] and body["notes"] == [calendars.BAD_DAYS.format(name="Anna")]

    @pytest.mark.parametrize("hours", [[("rano", "14:00")], [("09:00", "09:00")], [("06:00", "08:00")] * 3])
    def test_hours_that_make_no_sense(self, api, cafe, with_key, monkeypatch, hours):
        body = ask(api, cafe, monkeypatch, change(state="neutral", dates=[cafe["period"].start], hours=hours))
        assert not body["can_apply"] and body["notes"] == [calendars.BAD_HOURS.format(name="Anna")]


class TestWho:
    def test_an_unknown_person_and_namesakes_block_the_plan(self, api, cafe, with_key, monkeypatch):
        cafe["worker"].last_name = "Nowak"
        cafe["worker"].save()
        add_worker(cafe, "Anna", "Kowalska")
        start = cafe["period"].start
        for person, words in (("Zenon", "Nie znalazłem w tym lokalu osoby „Zenon”"), ("Anna", "kilka osób")):
            body = ask(api, cafe, monkeypatch, change(person, dates=[start]), change("Kasia", dates=[start]))
            assert not body["can_apply"] and body["lines"] == [] and words in body["notes"][0]
            assert accept(api, body).status_code == 409
        assert not AvailabilityDay.objects.exists()

    def test_a_person_taken_off_the_schedules_is_left_out(self, api, cafe, with_key, monkeypatch):
        EmployeeProfile.objects.filter(pk=cafe["kasia"].pk).update(is_active=False)
        start = cafe["period"].start
        body = ask(api, cafe, monkeypatch, change("Kasia", dates=[start]), change(dates=[start]))
        assert services.SWITCHED_OFF_NOTE.format(name="Kasia") in body["notes"] and len(body["lines"]) == 1
        assert accept(api, body).status_code == 200 and not calendar(cafe["kasia"])

    def test_someone_who_has_not_accepted_the_invitation_yet(self, api, cafe, with_key, monkeypatch):
        """They have a calendar but no account, so nobody is told and the plan does not say so."""
        api.login(cafe["manager"])
        invited = api.post(
            f"/api/locations/{cafe['location'].pk}/invitations",
            {"phone": "+48 600 700 800", "first_name": "Ewa", "last_name": "Zielona", "role": "employee"},
        )
        assert invited.status_code in (200, 201), invited.json()
        start = cafe["period"].start
        body = ask(api, cafe, monkeypatch, change("Ewa Zielona", dates=[start]))
        assert body["notes"] == [calendars.SAVED_NOTE]
        assert accept(api, body).status_code == 200
        assert calendar(EmployeeProfile.objects.get(membership__user__first_name="Ewa")) == {start: "cannot"}
        assert not Notification.objects.filter(kind="availability_set").exists()

    def test_days_arranged_by_another_manager_stay(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        other = Location.objects.create(company=cafe["company"], name="Rynek")
        cafe["employee"].extra_locations.add(other)
        SchedulePeriod.objects.create(location=other, start=start, end=start + timedelta(days=6), status="published")
        teresa = User.objects.create_user(next_phone(), first_name="Teresa")
        Membership.objects.create(company=cafe["company"], user=teresa, role=Role.MANAGER).locations.set(
            [cafe["location"]]
        )
        api.login(teresa)
        answer = plan(availability_changes=[change(dates=[start, start + timedelta(days=7)])])
        body = run(api, cafe, monkeypatch, answer, text="Zmień dyspozycje Anny.")
        assert any("ułożył już kierownik innego lokalu tej osoby (Anna: " in note for note in body["notes"])
        assert accept(api, body).status_code == 200
        assert set(calendar(cafe["employee"])) == {start + timedelta(days=7)}

    def test_who_may_not_accept_it(self, api, cafe, make_company, with_key, monkeypatch, subscribe):
        body = ask(api, cafe, monkeypatch, change(dates=[cafe["period"].start]))
        for user, status in ((cafe["worker"], 403), (make_company("Inna")["manager"], 404)):
            api.login(user)
            assert accept(api, body).status_code == status
        subscribe(cafe["company"], days=-1)
        api.login(cafe["manager"])
        assert accept(api, body).status_code == 402
        assert not AvailabilityDay.objects.exists()


class TestAccepting:
    def test_days_the_person_changed_meanwhile_are_not_overwritten(self, api, cafe, with_key, monkeypatch):
        start, anna = cafe["period"].start, cafe["employee"]
        days = [start, start + timedelta(days=1)]
        body = ask(api, cafe, monkeypatch, change(dates=days), new_instructions=[instruction()])
        AvailabilityDay.objects.create(
            employee=anna, date=days[1], state="neutral", from_time=time(8), to_time=time(12), source="manual"
        )
        refused = accept(api, body)
        assert refused.status_code == 409
        assert refused.json()["detail"] == (
            "Dyspozycje tej osoby zmieniły się od przygotowania propozycji. "
            f"{services.NOTHING_SAVED} Napisz polecenie jeszcze raz."
        )
        # The whole plan waits, its instruction too.
        assert set(calendar(anna)) == {days[1]} and not ManagerInstruction.objects.exists()
        assert AssistantCommand.objects.get(pk=body["id"]).status == "ready"
        # The person marked exactly what the plan wants: nothing to argue about.
        AvailabilityDay.objects.filter(date=days[1]).update(state="cannot", from_time=None, to_time=None)
        assert accept(api, body).status_code == 200
        assert calendar(anna) == dict.fromkeys(days, "cannot")

    def test_a_person_who_left_meanwhile(self, api, cafe, with_key, monkeypatch):
        body = ask(api, cafe, monkeypatch, change("Kasia", dates=[cafe["period"].start]))
        EmployeeProfile.objects.filter(pk=cafe["kasia"].pk).update(is_active=False)
        refused = accept(api, body)
        assert refused.status_code == 409 and services.NOTHING_SAVED in refused.json()["detail"]
        assert not AvailabilityDay.objects.exists()

    def test_a_published_period_closes_only_plans_about_its_agreements(self, api, cafe, with_key, monkeypatch):
        start = cafe["period"].start
        alone = ask(api, cafe, monkeypatch, change(dates=[start]))
        mixed = ask(api, cafe, monkeypatch, change("Kasia", dates=[start]), new_instructions=[instruction()])
        ScheduleVersion.objects.create(period=cafe["period"], number=1, status="published")
        SchedulePeriod.objects.filter(pk=cafe["period"].pk).update(status="published")
        assert accept(api, mixed).status_code == 409
        assert accept(api, alone).status_code == 200
        assert calendar(cafe["employee"]) == {start: "cannot"} and not calendar(cafe["kasia"])

    def test_with_other_changes_in_one_plan(self, api, cafe, with_key, monkeypatch):
        """ "Ania 4.01 jednak może i daj jej wtedy zmianę": the plan opens the day, so its own wish is no conflict."""
        start = cafe["period"].start
        AvailabilityDay.objects.create(employee=cafe["employee"], date=start, state="cannot", source="manual")
        wish = instruction(type="chce_pracowac", other_person=None, dates=[str(start)])
        conflict = ask(api, cafe, monkeypatch, new_instructions=[wish])
        assert any("nie mogę" in note for note in conflict["notes"])
        body = ask(api, cafe, monkeypatch, change(state="neutral", dates=[start]), new_instructions=[wish])
        assert not any("ma zapisane" in note for note in body["notes"])
        assert len(body["lines"]) == 2 and body["changes_agreements"] and body["has_availability"]
        # The general note about people no longer says that availability stays as it is.
        assert not any("nie zmienia dyspozycji" in note for note in body["notes"])
        assert accept(api, body).status_code == 200
        assert calendar(cafe["employee"]) == {start: "neutral"} and ManagerInstruction.objects.count() == 1

    def test_a_question_keeps_the_plan_from_being_accepted(self, api, cafe, with_key, monkeypatch):
        body = ask(api, cafe, monkeypatch, change(dates=[cafe["period"].start]), question="Cały dzień?")
        assert not body["can_apply"] and body["lines"] == [] and body["question"] == "Cały dzień?"
        assert calendars.SAVED_NOTE not in " ".join(body["notes"])


class TestAnArrangedSchedule:
    def test_the_plan_names_the_shifts_that_stay(self, api, shop, draft, with_key, monkeypatch):
        rows = Assignment.objects.filter(shift__version=draft, employee__isnull=False).select_related("shift")
        row = rows.order_by("shift__date").first()
        name = row.employee.membership.user.first_name
        body = ask(api, shop, monkeypatch, change(name, dates=[row.shift.date]))
        day = services._short_day(row.shift.date)
        assert any(
            f"ma już w grafiku zmiany w te dni: {day}. Grafik sam się nie zmieni: popraw go w zakładce „Grafik”."
            in note
            for note in body["notes"]
        )
        assert accept(api, body).status_code == 200
        row.refresh_from_db()
        assert row.employee_id is not None and calendar(row.employee)[row.shift.date] == "cannot"

    def test_arranging_again_in_the_same_plan_uses_the_new_days(self, api, shop, draft, with_key, monkeypatch):
        SchedulePeriod.objects.filter(pk=draft.period_id).update(availability_requested_at=timezone.now())
        row = Assignment.objects.filter(shift__version=draft, employee__isnull=False).select_related("shift").first()
        name = row.employee.membership.user.first_name
        body = ask(
            api,
            shop,
            monkeypatch,
            change(name, dates=[row.shift.date]),
            text=f"{name} nie może {row.shift.date:%d.%m}. Ułóż grafik od nowa.",
            arrange="again",
        )
        assert not any("Grafik sam się nie zmieni" in note for note in body["notes"])
        assert body["arranges"] and body["has_availability"]
        applied = accept(api, body)
        assert applied.status_code == 200 and applied.json()["run_id"]
        assert calendar(row.employee)[row.shift.date] == "cannot"


class TestComplete:
    def test_nobody_waits_for_the_person_any_more(self, api, cafe, with_key, monkeypatch):
        period = cafe["period"]
        body = ask(api, cafe, monkeypatch, change(dates=[period.start], complete=True))
        label = f"{period.start:%d.%m}–{period.end:%d.%m.%Y}"
        assert body["lines"][1] == (f"Oznaczę komplet dyspozycji: Anna, okres {label}. Nie dostanie już przypomnienia.")
        assert accept(api, body).status_code == 200
        assert AvailabilitySubmission.objects.get(period=period).by_manager
        [told] = Notification.objects.filter(user=cafe["worker"])
        assert "Nie musisz ich już wysyłać" in notification_text(told.kind, told.payload)
        again = ask(api, cafe, monkeypatch, change(state="neutral", complete=True), text="To już komplet Ani.")
        assert not again["can_apply"] and "komplet dyspozycji osoby Anna" in again["notes"][0]

    def test_complete_alone_marks_no_days(self, api, cafe, with_key, monkeypatch):
        body = ask(api, cafe, monkeypatch, change(state="neutral", complete=True), text="Ani wszystko pasuje.")
        assert len(body["lines"]) == 1 and accept(api, body).status_code == 200
        assert not AvailabilityDay.objects.exists() and AvailabilitySubmission.objects.count() == 1

    def test_when_nobody_collects(self, api, cafe, with_key, monkeypatch):
        SchedulePeriod.objects.filter(pk=cafe["period"].pk).update(status="published")
        body = ask(api, cafe, monkeypatch, change(state="neutral", complete=True))
        assert not body["can_apply"] and body["notes"] == [calendars.NOBODY_COLLECTS]


def test_an_answer_with_fields_left_out_is_still_read():
    read = llm.CommandPlan.model_validate(
        {
            "topic": "app",
            "reply": "Gotowe.",
            "question": None,
            "rule_changes": [],
            "new_instructions": [],
            "remove_instructions": [],
            "availability_changes": [
                {"person": "Anna", "state": "cannot", "dates": ["2027-01-05"], "hours": None},
                {
                    "person": "Ewa",
                    "state": "prefer",
                    "weekdays": [6],
                    "hours": [{"from_time": None, "to_time": "14:00"}],
                },
            ],
        }
    )
    first, second = read.availability_changes
    assert first.weekdays == [] and first.hours == [] and not first.complete and not first.one_shift
    assert second.dates == [] and second.hours[0].from_time == ""


def test_the_assistant_reads_one_person_in_any_month(cafe):
    from apps.assistant import tools

    day = cafe["period"].end + timedelta(days=40)
    AvailabilityDay.objects.create(employee=cafe["employee"], date=day, state="cannot", source="manual")
    box = tools.manager_toolbox(cafe["manager"], cafe["company"].pk, cafe["location"].pk)
    ids = {"period_id": str(cafe["period"].pk), "employee_id": str(cafe["employee"].pk)}
    text, error = box.run("person_calendar", {**ids, "start": str(day), "end": str(day)})
    assert not error and str(day) in text and "cannot" in text
    text, error = box.run("person_calendar", {**ids, "start": None, "end": None})
    assert not error and str(day) not in text


@pytest.mark.parametrize(
    "text, months",
    [
        ("Ania nie może we wtorki w styczniu", {1}),
        ("w styczniu i lutym", {1, 2}),
        ("od 4 do 10 lutego, do końca marca", {2, 3}),
        ("cały maj", {5}),
        ("Maja nie może we wtorki", set()),
        ("Ania i Maja nie mogą we wtorki", set()),
        ("Jan Kwiecień nie może we wtorki", set()),
        ("", set()),
    ],
)
def test_months_are_told_from_names(text, months):
    assert calendars.months_named(text) == months


@pytest.mark.parametrize("only_leave", [False, True])
def test_days_of_a_leave_somebody_else_decides_about_are_left_out(api, cafe, with_key, monkeypatch, only_leave):
    """Anna's main location is another one: its manager agreed to her leave."""
    anna, period = cafe["employee"], cafe["period"]
    home = Location.objects.create(company=cafe["company"], name="Rynek")
    anna.extra_locations.add(anna.home_location)
    anna.home_location = home
    anna.save()
    Membership.objects.filter(user=cafe["manager"]).update(role=Role.MANAGER)
    Membership.objects.get(user=cafe["manager"]).locations.add(period.location)
    first = period.start + timedelta(days=2)
    AvailabilityDay.objects.create(employee=anna, date=first, state="cannot")
    leave = LeaveRequest(company=cafe["company"], employee=anna, status="approved")
    leave.set_dates([first])
    leave.save()
    days = [first] if only_leave else [first, first + timedelta(days=1)]
    body = ask(api, cafe, monkeypatch, change(state="prefer", dates=days))
    assert "urlopu, o którym nie decydujesz" in str(body)
    if only_leave:
        assert body["status"] != "proposed"
        return
    assert accept(api, body).status_code == 200
    assert calendar(anna) == {first: "cannot", days[1]: "prefer"}
    leave.refresh_from_db()
    assert leave.status == "approved" and leave.dates == [first]
