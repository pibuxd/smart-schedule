"""What becomes of a manager's plan when the plain case does not fit: rules that are off, corrections, names the
location does not have, periods arranged without asking (the review of 24.12.2026, docs/plan.md section 59)."""

from datetime import time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import agreements, context, llm, services
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.availability.models import AvailabilityDay
from apps.scheduling.models import Assignment, SchedulePeriod, ScheduleVersion
from apps.staffing.models import LocationClosure, StaffingRule
from tests.test_assistant import add_worker, instruction, plan, rule_change, run
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key
from tests.test_assistant_answers import add_shift


@pytest.fixture
def boss(api, shop, with_key):
    api.login(shop["manager"])
    return shop


def accept(api, shop, monkeypatch, answer, text="Polecenie") -> dict:
    body = run(api, shop, monkeypatch, answer, text)
    assert body["can_apply"], body
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
    return body


def days_off(weekday: int, person="Anna", **changes) -> llm.NewInstruction:
    return instruction(type="wolne_dni", person=person, weekdays=[weekday], **{"place": None, **changes})


def saved(shop) -> list[int]:
    """The weekdays of the saved instructions, in their order."""
    rows = ManagerInstruction.objects.filter(location=shop["location"]).order_by("position")
    return [row.data["weekdays"][0] + 1 for row in rows]


class TestInstructions:
    def test_a_corrected_instruction_stays_in_its_place(self, api, boss, monkeypatch):
        accept(api, boss, monkeypatch, plan(new_instructions=[days_off(1), days_off(2), days_off(3)]))
        body = accept(api, boss, monkeypatch, plan(remove_instructions=[2], new_instructions=[days_off(5)]))
        assert body["lines"][1] == "Nowe polecenie: Anna: wolne w piątki (miejsce 2 na liście poleceń)."
        assert saved(boss) == [1, 5, 3]
        moved = plan(remove_instructions=[1], new_instructions=[days_off(6)])
        accept(api, boss, monkeypatch, moved, "Zmień poniedziałki na soboty i daj na koniec.")
        assert saved(boss) == [5, 3, 6]

    def test_the_same_instruction_is_not_added_twice(self, api, boss, monkeypatch):
        accept(api, boss, monkeypatch, plan(new_instructions=[instruction(place=None), days_off(2)]))
        same = instruction(person="Kasia", other_person="Anna", place=None)  # "A bez B" is "B bez A"
        body = run(api, boss, monkeypatch, plan(reply="", new_instructions=[same]))
        assert not body["can_apply"] and body["reply"] == "Nic się nie zmieniło."
        assert "To już jest ustawione: polecenie: Kasia i Anna: osobno" in body["notes"][0]
        body = accept(api, boss, monkeypatch, plan(new_instructions=[days_off(2, place=1)]))
        assert body["lines"] == ["Przeniosę polecenie: Anna: wolne we wtorki (miejsce 1 na liście poleceń)."]
        rows = ManagerInstruction.objects.order_by("position")
        assert [row.data["type"] for row in rows] == ["wolne_dni", "unikaj_osoby"]

    def test_what_the_location_does_not_have_is_named(self, api, boss, monkeypatch):
        body = run(api, boss, monkeypatch, plan(new_instructions=[instruction(other_person="Zenek")]))
        assert body["notes"] == ["Nie znalazłem w tym lokalu osoby „Zenek”."]
        shift = instruction(type="typ_zmiany", other_person=None, shift_type="Nocna")
        body = run(api, boss, monkeypatch, plan(new_instructions=[shift]))
        assert body["notes"] == ["Nie ma w tym lokalu zmiany „Nocna”. Zmiany w lokalu: Ranna."]
        # The next message is read with the reason: "to na rannej" answers it.
        last = AssistantCommand.objects.order_by("created_at").last()
        later = AssistantCommand(
            company_id=last.company_id,
            location_id=last.location_id,
            rule_set_id=last.rule_set_id,
            created_by_id=last.created_by_id,
            created_at=timezone.now(),
        )
        assert "Nie ma w tym lokalu zmiany „Nocna”" in context.command_history(later)

    def test_many_people_fit_in_one_command(self, api, boss, monkeypatch):
        new = [days_off(day, person) for day in range(1, 8) for person in ("Anna", "Kasia")]
        accept(api, boss, monkeypatch, plan(new_instructions=new))
        assert ManagerInstruction.objects.count() == 14

    def test_no_place_for_the_person_on_those_days_is_said(self, api, boss, monkeypatch):
        start = boss["period"].start
        staffing = {"location": boss["location"], "position": boss["position"], "shift_type": boss["shift_type"]}
        StaffingRule.objects.filter(location=boss["location"]).delete()
        StaffingRule.objects.create(weekday=start.weekday(), count=1, **staffing)
        works = {"type": "chce_pracowac", "other_person": None}
        body = run(api, boss, monkeypatch, plan(new_instructions=[instruction(dates=[str(start)], **works)]))
        assert not any("W te dni nie ma zmian" in note for note in body["notes"])
        LocationClosure.objects.create(location=boss["location"], date=start)
        body = run(api, boss, monkeypatch, plan(new_instructions=[instruction(dates=[str(start)], **works)]))
        assert any("W te dni nie ma zmian, na które można wpisać osobę „Anna”" in note for note in body["notes"])

    def test_cannot_days_are_named_for_the_period_only(self, api, boss, monkeypatch):
        start = boss["period"].start
        for day in (start, start + timedelta(days=70)):
            AvailabilityDay.objects.create(employee=boss["employee"], date=day, state="cannot")
        everyday = instruction(type="chce_pracowac", other_person=None, weekdays=[1, 2, 3, 4, 5, 6, 7])
        body = run(api, boss, monkeypatch, plan(new_instructions=[everyday]))
        [note] = [n for n in body["notes"] if "nie mogę" in n]
        assert note == f"Anna ma zapisane „nie mogę”: 1.{start:%m}. Polecenie nie usuwa tej blokady."

    def test_a_limit_ends_with_one_full_stop(self, api, boss, monkeypatch):
        limit = instruction(type="limit_godzin", other_person=None, max_hours=30, hours_period="week")
        body = run(api, boss, monkeypatch, plan(new_instructions=[limit]))
        assert body["lines"] == ["Nowe polecenie: Anna: najwyżej 30 godz. w każdym tygodniu."]


class TestRules:
    def test_a_new_number_turns_the_rule_on(self, api, boss, monkeypatch):
        body = accept(api, boss, monkeypatch, plan(rule_changes=[rule_change("max_shifts_per_week", number=4)]))
        assert "włączę" in body["lines"][0]
        body = run(api, boss, monkeypatch, plan(rule_changes=[rule_change("max_shifts_per_week", number=5)]))
        assert "5 (teraz 4)" in body["lines"][0]

    def test_every_moved_rule_ends_where_the_plan_says(self, api, boss, monkeypatch):
        codes = ["max_shifts_per_week", "max_consecutive_days", "fair_weekends", "fair_closings"]
        changes = [rule_change(code, enabled=True, place=n) for n, code in enumerate(codes, start=1)]
        accept(api, boss, monkeypatch, plan(rule_changes=changes))
        turned = [rule_change(codes[0], place=4), rule_change(codes[3], place=1), rule_change(codes[1], place=3)]
        accept(api, boss, monkeypatch, plan(rule_changes=turned))
        rules = agreements.current(boss["location"]).rules
        assert [r["code"] for r in rules[:4]] == [codes[3], codes[2], codes[1], codes[0]]


def test_a_person_switched_off_is_skipped_and_named(api, boss, monkeypatch):
    """ "Daj wszystkim sprzedawcom wolne w walentynki" was refused whole because of one person off the schedule."""
    boss["kasia"].is_active = False
    boss["kasia"].save()
    note = services.SWITCHED_OFF_NOTE.format(name="Kasia")
    body = accept(api, boss, monkeypatch, plan(new_instructions=[days_off(1), days_off(1, "Kasia")]))
    assert body["lines"] == ["Nowe polecenie: Anna: wolne w poniedziałki."] and note in body["notes"]
    alone = run(api, boss, monkeypatch, plan(new_instructions=[days_off(1, "Kasia")]), "Kasia wolne w poniedziałki.")
    assert not alone["can_apply"] and note in alone["notes"]


def test_a_namesake_is_asked_about_although_another_one_is_switched_off(api, boss, monkeypatch):
    for last_name in ("Nowak", "Kowalska"):
        add_worker(boss, "Ola", last_name)
    off = add_worker(boss, "Ola", "Zając")
    off.is_active = False
    off.save()
    both = plan(new_instructions=[days_off(1), days_off(5, "Ola")])
    body = run(api, boss, monkeypatch, both, "Anna wolne poniedziałki, Ola piątki.")
    assert not body["can_apply"]
    assert any("Ola Nowak" in note and "Ola Kowalska" in note for note in body["notes"])


def test_correcting_an_instruction_about_a_person_switched_off_does_not_delete_it(api, boss, monkeypatch):
    accept(api, boss, monkeypatch, plan(new_instructions=[days_off(1, "Kasia")]))
    boss["kasia"].is_active = False
    boss["kasia"].save()
    change = plan(remove_instructions=[1], new_instructions=[days_off(3, "Kasia")])
    assert not run(api, boss, monkeypatch, change, "Kasia jednak środy.")["can_apply"]
    assert saved(boss) == [1]


def test_the_second_person_of_an_instruction_may_be_switched_off_too(api, boss, monkeypatch):
    boss["kasia"].is_active = False
    boss["kasia"].save()
    apart = instruction(type="unikaj_osoby", person="Anna", other_person="Kasia", place=None)
    body = run(api, boss, monkeypatch, plan(new_instructions=[days_off(1), apart]), "Polecenie")
    assert body["can_apply"] and services.SWITCHED_OFF_NOTE.format(name="Kasia") in body["notes"]


def test_an_empty_reply_next_to_a_question_is_no_error(api, boss, monkeypatch):
    asking = plan(question="Który okres?")
    asking.reply = ""
    body = run(api, boss, monkeypatch, asking, "Zmień to.")
    assert body["question"] == "Który okres?"
    assert "error" not in AssistantCommand.objects.get(pk=body["id"]).assistant_answer


@pytest.mark.parametrize(
    ("said", "shown"),
    [
        ("Pominąłem [TEL1] i [TEL2], bo już pracują.", "Pominąłem te numery, bo już pracują."),
        ("Zapraszam: Jan Testowy, [TEL1], Sprzedawca.", "Zapraszam: Jan Testowy, Sprzedawca."),
        ("Jan (Sprzedawca, [TEL1]) i Ewa ([TEL2]).", "Jan (Sprzedawca) i Ewa."),
    ],
)
def test_marks_of_phone_numbers_are_not_shown(said, shown):
    assert services.without_phone_marks(said) == shown


def test_words_of_a_reply_are_the_apps_own():
    said = "Naciśnij „Wyślij kierownikiem”. Obsadę zmieniasz sam w „Oddane zmiany” → „Zmień obsadę sam”."
    right = "Naciśnij „Wyślij kierownikowi”. Obsadę zmieniasz w „Oddane zmiany” → „Zmień obsadę sam”."
    assert services.right_words(said) == right


@pytest.mark.parametrize(
    ("said", "right"),
    [
        # 16 answers of 20 in the try-out of 2.01.2027.
        ("Na luty są 5 prośby: 3 odczytane i 2 czekają.", "Na luty jest 5 próśb: 3 odczytane i 2 czekają."),
        ("Są 5 odczytane prośby.", "Jest 5 odczytanych próśb."),
        ("Na luty: 12 prośby.", "Na luty: 12 próśb."),
        ("W sobotę są 7 osoby i 1 wolne miejsce.", "W sobotę jest 7 osób i 1 wolne miejsce."),
        ("Chce wziąć change Marty Kowalczyk.", "Chce wziąć zmianę Marty Kowalczyk."),
        # Right as they are, or a date.
        ("Są 3 prośby, 22 osoby i 1 prośba.", "Są 3 prośby, 22 osoby i 1 prośba."),
        ("Jest 5 próśb od 5 osób.", "Jest 5 próśb od 5 osób."),
        ("W dniu 5.02 zmiany są trzy, 06:05 zmiany nie ma, a dnia 5 zmiany są dwie.",) * 2,
    ],
)
def test_a_number_and_its_noun_agree(said, right):
    assert services.right_words(said) == right


def test_advice_about_the_rules_of_the_location_stays():
    advice = "Stały limit zapiszesz w „Zasadach” lokalu."
    assert services.SAVED_IN_RULES.sub("", advice) == advice


def test_rule_changes_are_said_to_go_to_the_agreements(api, boss, monkeypatch):
    change = plan(rule_changes=[rule_change("max_consecutive_days", number=5)])
    change.reply = "Ustawię limit 5 dni. Po zatwierdzeniu zapiszę to w „Zasadach” lokalu."
    assert run(api, boss, monkeypatch, change, "Najwyżej 5 dni z rzędu.")["reply"] == (
        "Ustawię limit 5 dni. Po zatwierdzeniu zapiszę to w „Ustaleniach” okresu."
    )


def test_a_question_that_says_there_is_none_does_not_stop_the_plan(api, boss, monkeypatch):
    for nothing in ("brak", "Brak.", "null", "-"):
        body = run(api, boss, monkeypatch, plan(question=nothing, new_instructions=[instruction()]))
        assert body["can_apply"] and body["question"] is None


def test_a_schedule_arranged_without_asking_has_its_own_agreements(api, boss, monkeypatch):
    period = boss["period"]
    SchedulePeriod.objects.filter(pk=period.pk).update(availability_requested_at=None)
    assert agreements.agreement_period(boss["location"], period.pk) is None  # nothing arranged yet: they wait
    SchedulePeriod.objects.filter(pk=period.pk).update(status="draft")
    ScheduleVersion.objects.create(period=period, number=1)
    monkeypatch.setattr(llm, "plan_command", lambda text, context, toolbox=None: plan(arrange="different"))
    body = {"text": "Ułóż inny grafik, żeby Anna miała mniej nocek.", "period_id": str(period.pk)}
    created = api.post(f"/api/locations/{boss['location'].pk}/assistant-commands", body).json()
    assert services.run_command(created["id"]) == "ready"
    shown = api.get(f"/api/assistant-commands/{created['id']}").json()
    assert shown["can_apply"] and "wyraźnie inny niż obecny" in shown["lines"][-1]


def test_agreements_about_days_outside_the_new_period_are_not_offered(api, boss, monkeypatch):
    start = boss["period"].start
    dated = instruction(type="wolne_dni", other_person=None, dates=[str(start)], place=None)
    accept(api, boss, monkeypatch, plan(new_instructions=[dated, days_off(2)]))
    draft = ScheduleVersion.objects.create(period=boss["period"], number=1)
    assert api.post(f"/api/versions/{draft.pk}/publish").status_code == 200
    first = boss["period"].end + timedelta(days=1)
    later = SchedulePeriod.objects.create(location=boss["location"], start=first, end=first + timedelta(days=27))
    assert api.post(f"/api/periods/{later.pk}/ask-availability").status_code == 200
    offer = api.get(f"/api/locations/{boss['location'].pk}/agreements/previous?period_id={later.pk}").json()
    assert [item["text"] for item in offer["items"]] == ["Anna: wolne we wtorki"]


def test_the_later_of_two_shifts_is_the_one_someone_stayed_on(boss):
    version = ScheduleVersion.objects.create(period=boss["period"], number=1, status="published")
    day = boss["period"].start
    add_shift(boss, version, boss["employee"], day, hours=4)  # 7:00–11:00
    later = add_shift(boss, version, boss["employee"], day, hours=4)
    later.start_at, later.end_at = later.start_at + timedelta(hours=8), later.end_at + timedelta(hours=8)
    later.save()
    morning, evening = Assignment.objects.order_by("shift__start_at").select_related("shift__location")
    [(found, _, _)] = services._given_hours([morning, evening], None, time(20))
    assert found == evening
    [(found, _, _)] = services._given_hours([morning, evening], time(5), None)
    assert found == morning
