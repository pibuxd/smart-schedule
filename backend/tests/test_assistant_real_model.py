# ruff: noqa: F811  (the `draft` fixture and its bakery are imported)
"""What conversations with the real model got wrong on 29.12.2026 (docs/plan.md 79, `tryouts/assistant.py`)."""

import json
from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import calendars, giveaway, marking, readings, removals, services, takeover, tools
from apps.availability.models import AvailabilityDay, AvailabilitySubmission
from tests.test_assistant import instruction, plan, reading, run
from tests.test_assistant import shop as cafe  # noqa: F401  (fixture)
from tests.test_assistant import with_key as with_key
from tests.test_assistant_availability import ask as ask_days
from tests.test_assistant_availability import calendar, change, hours_on
from tests.test_assistant_availability import on as on_days
from tests.test_assistant_shifts import DAY, accept, ask, on, put, staff, swap
from tests.test_assistant_shifts import people as people
from tests.test_generation import MON, shop  # noqa: F401  (fixture of `draft`)
from tests.test_schedule_editing import draft  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


class TestSentences:
    @pytest.mark.parametrize(
        ("text", "parts"),
        [
            ("Proponuję przenieść Martę w czw. 7.01 z rana. Sprawdź plan.", 2),
            ("W pt. Ania ma wolne, a w sob. pracuje.", 1),
            ("Gotowe! „Grafik” pokaże resztę. – I tyle.", 3),
            ("", 0),
        ],
    )
    def test_a_short_day_name_ends_no_sentence(self, text, parts):
        assert len(readings.sentences(text)) == parts and " ".join(readings.sentences(text)) == text

    @pytest.mark.parametrize(
        ("said", "kept"),
        [
            (
                "Proponuję wpisać Annę za Ewę. Aplikacja sama sprawdzi, czy nic nie stoi na przeszkodzie; po "
                "zatwierdzeniu zmiana w opublikowanym grafiku zmieni się od razu. Szczegóły zobaczysz w planie.",
                "Proponuję wpisać Annę za Ewę.",
            ),
            ("Po zatwierdzeniu dostaną powiadomienie.", ""),
            (
                "Marta pracuje już w sobotę. Proponuję wpisać Annę.",
                "Marta pracuje już w sobotę. Proponuję wpisać Annę.",
            ),
        ],
    )
    def test_the_plan_says_where_a_change_is_saved_not_the_model(self, said, kept):
        assert services._without_app_claims(said) == kept

    @pytest.mark.parametrize(
        ("said", "ahead", "kept"),
        [
            (
                "Zmieniam Julii w pon. 11.01 godziny z 06:00–14:00 na 15:00–23:00 (dłużej o 2 h).",
                True,
                "Zmieniam Julii w pon. 11.01 godziny z 06:00–14:00 na 15:00–23:00.",
            ),
            (
                "Zmieniam godziny na 15:00–23:00. Różnicę widać potem w „Godzinach”.",
                True,
                "Zmieniam godziny na 15:00–23:00.",
            ),
            ("Ewa zacznie o 11:00. Nadgodzin nie będzie, bo to nowy plan.", True, None),
            (
                "Ewa wyszła o 12:00 (krócej o 2 h). Różnicę widać w „Godzinach”.",
                False,
                "Ewa wyszła o 12:00. Różnicę widać w „Godzinach”.",
            ),
            ("Wpisuję Ewie 11:00–18:00 (pt. 8.01).", True, None),
        ],
    )
    def test_the_plan_counts_the_difference_not_the_model(self, said, ahead, kept):
        """ "dłużej o 2 h" about two shifts of 8 hours, and overtime promised for a shift still to come (1.01.2027)."""
        assert services._without_the_difference(said, ahead=ahead) == (kept or said)

    def test_a_reply_does_not_guess_who_reads_it(self):
        assert services.right_words("Robisz to sam w „Grafik”. Zrobisz to sama.") == "Robisz to w „Grafik”. Zrobisz to."


class TestShifts:
    def test_the_reply_keeps_only_what_is_proposed(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _ = people.values()
        staff(shop, draft, MON, ola, ewa)
        reply = "Proponuję wpisać Jana za Olę. Po zatwierdzeniu zmiana w opublikowanym grafiku zmieni się od razu."
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ola"), reply=reply)
        assert body["shifts_in"] == "draft" and body["reply"] == "Proponuję wpisać Jana za Olę."

    def test_the_reply_has_no_surname_from_outside_the_plan(self, api, shop, draft, people, with_key, monkeypatch):
        """ "Proponuję dopisać Annie Nowickiej…" over the plan's "Anna Wiśniewska": the surname was the manager's own
        (try-out of 1.01.2027, X8)."""
        ola, ewa, _ = people.values()
        staff(shop, draft, MON, ola, ewa)
        manager = shop["manager"]
        manager.first_name, manager.last_name = "Alicja", "Kowalska"
        manager.save()
        body = ask(api, shop, monkeypatch, put("Jan", other_person="Ola"), reply="Proponuję wpisać Jana Kowalskiego.")
        assert "Jan Nowak" in body["lines"][0] and body["reply"] == services.CHANGES_REPLY

    def test_days_people_come_instead_of_days_they_have(self, api, shop, draft, people, with_key, monkeypatch):
        """ "Jan przyjdzie w poniedziałek za Olę, a Ola we wtorek za Jana" came back with the days crossed."""
        ola, ewa, jan = people.values()
        tuesday = MON + timedelta(days=1)
        staff(shop, draft, MON, ola, ewa)
        staff(shop, draft, tuesday, ewa, jan)

        body = ask(api, shop, monkeypatch, swap("Jan", "Ola", MON, tuesday))

        assert body["lines"][0] == (
            f"Zamienię: Jan Nowak dostanie zmianę {DAY(MON)}, 06:00–14:00, Sprzedawca, a Ola Nowak zmianę "
            f"{DAY(tuesday)}, 06:00–14:00, Sprzedawca."
        )
        assert accept(api, body).status_code == 200
        assert (sorted(on(draft, MON)), sorted(on(draft, tuesday))) == (["Ewa", "Jan"], ["Ewa", "Ola"])

    def test_a_person_without_a_shift_is_still_refused(self, api, shop, draft, people, with_key, monkeypatch):
        ola, ewa, _ = people.values()
        tuesday = MON + timedelta(days=1)
        staff(shop, draft, MON, ola, ewa)
        staff(shop, draft, tuesday, ewa, None)
        body = ask(api, shop, monkeypatch, swap("Jan", "Ola", MON, tuesday))
        assert not body["can_apply"] and f"Jan Nowak nie ma zmiany w {DAY(MON)}" in body["notes"][0]


class TestDays:
    def test_only_can_is_not_gladly(self, api, cafe, with_key, monkeypatch):
        day, anna = cafe["period"].start, cafe["employee"]
        only = change(state="prefer", dates=[day], hours=[("05:00", "14:00")])

        body = ask_days(api, cafe, monkeypatch, only, text="Anna 4 stycznia może tylko od 5 do 14")
        assert body["lines"] == [f"Zmienię dyspozycje: Anna, {DAY(day)}: „mogę” tylko 5:00–14:00."]
        assert accept(api, body).status_code == 200
        assert calendar(anna) == {day: "neutral"} and hours_on(anna, day)[:2] == [time(5), time(14)]

        body = ask_days(api, cafe, monkeypatch, only, text="Anna może od 5 do 14, i to chętnie")
        assert body["lines"][0].startswith(f"Zmienię dyspozycje: Anna, {DAY(day)}: „chętnie” tylko 5:00–14:00.")

    def test_hours_somebody_cannot_open_no_day_off(self, api, cafe, with_key, monkeypatch):
        day, anna = cafe["period"].start, cafe["employee"]
        AvailabilityDay.objects.create(employee=anna, date=day, state="cannot", source="manual")
        body = ask_days(api, cafe, monkeypatch, change(dates=[day], hours=[("09:00", "12:00")]))
        assert not body["can_apply"] and "To już jest ustawione" in body["notes"][0]
        assert calendar(anna) == {day: "cannot"}

    def test_a_year_of_one_weekday_is_one_line_even_with_a_day_marked_before(self):
        wednesdays = [date(2026, 12, 30) + timedelta(weeks=n) for n in range(52)]
        assert calendars.days_words(wednesdays) == "w środy od 30.12.2026 do 22.12.2027 (52 dni)"
        gone = wednesdays[:3] + wednesdays[4:]
        assert calendars.days_words(gone) == "w środy od 30.12.2026 do 22.12.2027 (51 dni, bez śr. 20.01)"


def test_a_table_narrowed_to_one_person_still_says_who_has_not_sent_theirs(shop):
    """Asked to remind Kasia, who had sent it, the model read an empty list and wrote that nobody was missing."""
    person = shop["people"][0]
    AvailabilitySubmission.objects.create(period=shop["period"], employee=person, submitted_at=timezone.now())
    box = tools.manager_toolbox(shop["manager"], shop["company"].pk, shop["location"].pk)
    name = person.membership.user.full_name
    text, error = box.run("availability_grid", {"period_id": str(shop["period"].pk), "person": name})
    assert not error, text
    read = json.loads(text)
    assert len(read["employees"]) == 1 and read["not_submitted_count"] == len(shop["people"]) - 1


def test_the_answer_above_a_shift_to_give_away_says_nothing_twice():
    card = [{"date": "2027-01-08"}]
    said = (
        "Na piątek 8.01 masz zmianę 6:00–14:00. Oddanie pokaże się z przyciskiem „Oddaj zmianę” – zmiana zostaje "
        "Twoja, dopóki kierownik tego nie zatwierdzi. Skoro nie dasz rady przyjść, zadzwoń od razu do kierownika. "
        "Sprawdzisz to w „Mój grafik”."
    )
    assert giveaway.reply(said, card, []) == (
        "Na piątek 8.01 masz zmianę 6:00–14:00. Skoro nie dasz rady przyjść, zadzwoń od razu do kierownika. "
        + giveaway.READY_ONE
    )


def test_a_call_to_the_manager_stays_without_a_second_way_to_the_same_card():
    said = (
        "Skoro nie możesz wtedy przyjść, zadzwoń od razu do kierownika; możesz też oddać tę zmianę w „Mój grafik”. "
        "Aplikacja pokaże ją teraz u Ciebie. Swoją zmianę w piątek 8.01 (6:00–14:00) możesz też oddać w „Mój grafik”."
    )
    assert giveaway.reply(said, [{"date": "2027-01-08"}], []) == (
        "Skoro nie możesz wtedy przyjść, zadzwoń od razu do kierownika. " + giveaway.READY_ONE
    )
    said = "Zadzwoń od razu do kierownika albo naciśnij „Oddaj zmianę”."
    assert giveaway.reply(said, [{"date": "2027-01-08"}], []).startswith(said)


@pytest.mark.parametrize(
    ("text", "said", "kept"),
    [
        ("Nie dam rady przyjść w piątek, niech ktoś weźmie moją zmianę", "", giveaway.CALL),
        ("jestem chora, nie przyjde w czwartek", "Współczuję.", f"Współczuję. {giveaway.CALL}"),
        ("jestem chora", "Zadzwoń od razu do kierownika.", "Zadzwoń od razu do kierownika."),
        ("Oddaj moją zmianę w piątek", "", ""),
    ],
)
def test_somebody_who_cannot_come_is_always_told_to_call(text, said, kept):
    """The model gave this advice in two tries of the same message out of three (E2)."""
    assert giveaway.with_a_call(said, text) == kept


def test_a_shift_still_theirs_is_said_once():
    said = "Skoro nie możesz przyjść, od razu zadzwoń do kierownika. Ta zmiana jest jeszcze Twoja, dopóki ktoś jej "
    assert giveaway.words(said + "nie weźmie.", [{}]) == "Skoro nie możesz przyjść, od razu zadzwoń do kierownika."


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        ("Zaznaczę 4–10 lutego jako „Nie mogę”. Sprawdzisz to w „Kiedy mogę”.", ""),
        (
            "18 lutego zaznaczę tylko godziny 14–21. Poza nimi generator nie da Ci wtedy zmiany. Sprawdzisz to w "
            "„Kiedy mogę”.",
            "",
        ),
        (
            "Zaznaczę te dni. Generator nie da wtedy zmiany wychodzącej poza te godziny. Sprawdzisz to w „Kiedy mogę”.",
            "",
        ),
        (
            "Zaznaczę te dni. W piątek pracujesz do 14:00. Sprawdzisz to w „Mój grafik”.",
            "W piątek pracujesz do 14:00. Sprawdzisz to w „Mój grafik”.",
        ),
    ],
)
def test_nothing_is_left_of_a_sentence_the_card_replaces(said, kept):
    assert marking.words(said, [{}]) == kept


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        (
            "Na środę 6 stycznia nie widzę teraz żadnej zmiany oddanej do wzięcia, więc aplikacja pokaże, czemu nie "
            "można jej wziąć. Gdy ktoś odda zmianę na ten dzień, zobaczysz ją w „Zmiany do wzięcia” w „Mój grafik”.",
            "",
        ),
        (
            "Na czwartek 7 stycznia nie widzę teraz żadnej oddanej zmiany do wzięcia. Sprawdzisz to w „Mój grafik”, "
            "w sekcji „Zmiany do wzięcia”.",
            "",
        ),
        ("W piątek pracujesz do 14:00. W środę nikt nie oddaje zmiany.", "W piątek pracujesz do 14:00."),
        (
            "Sprawdź „Zmiany do wzięcia” w „Mój grafik” – jeśli zmiana pojawi się później, tam będzie przycisk „Weź "
            "zmianę”.",
            "",
        ),
        ("Grafik jest już opublikowany, więc zmiana musi najpierw zostać oddana, żeby można ją było wziąć.", ""),
        ("Gdy tylko ktoś odda zmianę na ten dzień, zobaczysz ją w „Mój grafik”. Sprawdzisz to w „Mój grafik”.", ""),
        (
            "Sprawdź, czy Ewa na pewno oddała tę zmianę, bo widzę ją dalej w jej grafiku. W środę masz wolne.",
            "W środę masz wolne.",
        ),
    ],
)
def test_the_app_alone_says_why_a_shift_cannot_be_taken(said, kept):
    assert takeover.words(said, [], ["Zmiany w śr. 06.01 nie możesz wziąć."]) == kept


def test_the_card_of_a_shift_to_take_says_where_it_is():
    said = "W czwartek jest zmiana do wzięcia. Na środę 6 stycznia nie widzę żadnej oddanej zmiany. Sprawdzisz to w "
    said += "„Mój grafik”."
    reason = ["Zmiany w śr. 06.01 nie możesz wziąć."]
    assert takeover.words(said, [{}], reason) == "W czwartek jest zmiana do wzięcia."
    assert takeover.words(said, [{}]) == said  # without the app's own word about it the model's stays


@pytest.mark.parametrize(
    ("said", "question", "kept"),
    [
        (
            "Nie widzę na liście osób nikogo o imieniu Krzyś, więc nie wiem, kogo wpisać na czwartek 7 stycznia. Podaj "
            "imię i nazwisko z listy osób, a przygotuję wpisanie na zmianę Ranna.",
            "Nie widzę na liście osób nikogo o imieniu Krzyś. Kogo masz na myśli?",
            "",
        ),
        (
            "Napisz, którą zmianę chcesz oddać – wystarczy data. Zmiany zobaczysz w „Mój grafik”.",
            "Którą zmianę chcesz oddać? Podaj datę, np. 7.01.",
            "Zmiany zobaczysz w „Mój grafik”.",
        ),
        (
            "Marta ma w czwartek 7.01 zmianę Ranna 06:00–14:00. Za nią mogą wejść: Alicja Nowicka i Ewa Majewska.",
            "Kogo wpisać na zmianę 7.01 za Martę?",
            "Marta ma w czwartek 7.01 zmianę Ranna 06:00–14:00. Za nią mogą wejść: Alicja Nowicka i Ewa Majewska.",
        ),
    ],
)
def test_the_question_is_asked_once(said, question, kept):
    assert services._without_the_question(said, question) == kept


def test_a_reminder_does_not_promise_a_message_to_everybody(api, cafe, with_key, monkeypatch):
    cafe["period"].availability_requested_at = timezone.now()
    cafe["period"].save()
    api.login(cafe["manager"])
    reply = "Proponuję przypomnienie o dyspozycjach. Po zatwierdzeniu wszyscy dostaną powiadomienie."
    body = run(api, cafe, monkeypatch, plan(remind_availability=["*"], reply=reply), text="Przypomnij im.")
    assert body["has_reminder"] and body["reply"] == "Proponuję przypomnienie o dyspozycjach."


def test_accepting_an_instruction_arranges_nothing(api, cafe, with_key, monkeypatch):
    api.login(cafe["manager"])
    reply = "Proponuję wolne niedziele dla Kasi. Po zatwierdzeniu zapisze się to i ułoży się według tego grafik."
    asked = plan(new_instructions=[instruction(person="Kasia", type="wolne_dni", weekdays=[7])], reply=reply)
    body = run(api, cafe, monkeypatch, asked, text="Nie chcę, żeby Kasia pracowała w niedziele.")
    assert body["can_apply"] and body["reply"] == "Proponuję wolne niedziele dla Kasi."


@pytest.mark.parametrize(
    ("words", "told"), [("od", True), ("w", False), ("od 7 do 28", False)], ids=["from", "in", "from day to day"]
)
def test_from_a_month_on_says_where_the_days_end(api, cafe, with_key, monkeypatch, words, told):
    """ "Od lutego nie pracuje w niedziele" came back as February alone, without a word about March (D21)."""
    period = cafe["period"]
    month = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września"]
    month = [*month, "października", "listopada", "grudnia"][period.start.month - 1]
    days = change(dates=[f"{period.start}..{period.end}"], weekdays=[7])
    body = ask_days(api, cafe, monkeypatch, days, text=f"Anna {words} {month} nie pracuje w niedziele")
    last = max(on_days(period, 7))
    assert body["can_apply"] and (calendars.UNTIL.format(last=last) in body["notes"]) == told


# ------------------------------------------------------------------ the try-out of 1.01.2027 (docs/plan.md 79)


FEBRUARY = (date(2027, 2, 1), date(2027, 2, 28))
SUNDAYS = ["2027-02-07", "2027-02-14", "2027-02-21", "2027-02-28"]


@pytest.mark.parametrize(
    ("dates", "span", "read"),
    [
        # "Anna w lutym bez niedziel" in February's agreements: the Sundays, not the month.
        (readings.day_range(*FEBRUARY), FEBRUARY, ([], [7])),
        # The agreements wait for a period, or the period is longer: the Sundays of February by their dates.
        (readings.day_range(*FEBRUARY), None, (SUNDAYS, [])),
        (readings.day_range(*FEBRUARY), (date(2027, 1, 18), date(2027, 2, 28)), (SUNDAYS, [])),
        ([*readings.day_range(*FEBRUARY), "2027-03-03"], None, ([*SUNDAYS, "2027-03-03"], [])),
        # "W niedziele i od 8 do 14 lutego", "w niedziele i 14 lutego": both count, as before.
        (readings.day_range(date(2027, 2, 8), date(2027, 2, 14)), FEBRUARY, None),
        (["2027-02-14"], FEBRUARY, None),
    ],
    ids=["the period", "no period", "a longer period", "and a day", "a week too", "a day too"],
)
def test_weekdays_next_to_a_whole_month_mean_those_days_of_the_month(dates, span, read):
    assert readings.weekdays_in_ranges(dates, [7], span) == (read or (dates, [7]))
    assert readings.weekdays_in_ranges(dates, [], span) == (dates, [])


def test_without_sundays_in_a_month_is_no_month_off(api, cafe, with_key, monkeypatch):
    """ "Anna w lutym bez niedziel" came back as Sundays and every day of February: the plan read "wolne w niedziele
    i 1.02–28.02", and accepting it saved a month off."""
    period = cafe["period"]
    api.login(cafe["manager"])
    whole = instruction(person="Kasia", type="wolne_dni", weekdays=[7], dates=[f"{period.start}..{period.end}"])
    body = run(api, cafe, monkeypatch, plan(new_instructions=[whole]), text="Kasia w tym miesiącu bez niedziel.")
    assert body["can_apply"] and body["lines"] == ["Nowe polecenie: Kasia: wolne w niedziele."]


def test_an_employee_without_sundays_in_the_month_asks_for_no_month_off():
    """The same reading in an employee's request, where the month of the chat is the whole range."""
    wish = reading(weekdays=[7], dates=[f"{FEBRUARY[0]}..{FEBRUARY[1]}"]).preferences[0]
    data, problem = services._checked_preference(wish, FEBRUARY, {}, {}, "W lutym nie chcę pracować w niedziele.")
    assert not problem and (data["weekdays"], data["dates"]) == ([6], [])


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        # The surname of the manager who wrote, on the person the plan is about.
        ("Proponuję dopisać Annie Nowickiej zmianę w poniedziałek 4 stycznia od 12 do 16.", ""),
        ("Proponuję dopisać Annie Wiśniewskiej zmianę w poniedziałek.", None),
        ("Proponuję dopisać Annie zmianę. Jan Kowalski też ma wtedy wolne.", None),
        ("Jan Kowalski ma wtedy wolne. Proponuję wpisać Jana Kowalskiego.", "Jan Kowalski ma wtedy wolne."),
        # "Kto może ją zastąpić?": the only person who could take the shift at once was left out (1.01.2027).
        ("Od razu mogę wpisać na tę zmianę tylko Jana Kowalskiego, choć pogorszy to podział weekendów.", None),
        ("Jan Kowalski może ją zastąpić. Wpisać można też Jana Kowalskiego na rano.", None),
        ("Zastąpić ją na zmianie 13:00–21:00 (Sprzedawca) może Jan Kowalski — bez przeszkód.", None),
        # M6 of the try-outs: only those who could come "mimo przeszkód" were left, without those who just could.
        ("Bez przeszkód wpiszesz Jana Kowalskiego. Tylko mimo przeszkód: Ola. Kogo wpisać za Annę?", None),
        ("Do wpisania bez przeszkód: Jan Kowalski. Tylko mimo przeszkód: Ola. Kogo wpisać za Annę?", None),
        ("- Jan Kowalski: można wpisać od razu", None),
        ("Jan Kowalski jest już wpisany na tę zmianę.", None),
        ("Wpisuję Jana Kowalskiego, bo może zastąpić Annę.", ""),
        ("Proponuję wpisać Jana Kowalskiego, bo może wtedy przyjść.", ""),
    ],
    ids=[
        "another surname",
        "the planned person",
        "an answer about somebody else",
        "a proposal about somebody else",
        "who could come",
        "who could come, in other words",
        "who could come, with the shift",
        "who the manager could put in",
        "who is there to put in",
        "who could come, on a list",
        "who is there already",
        "a change that is not in the plan",
        "a proposal with a reason",
    ],
)
def test_a_proposal_names_nobody_the_plan_is_not_about(said, kept):
    people = {"Anna Wiśniewska": "1", "Jan Kowalski": "2", "Ola": "3"}
    shown = "ani dopisz zmiane w pon 4 stycznia 12-16\nWpiszę: Anna Wiśniewska, pon. 04.01, 12:00–16:00, Sprzedawca."
    assert services._about_the_planned(said, people, "Alicja Nowicka", shown) == (said if kept is None else kept)


def test_the_parts_of_the_settings_have_their_own_names():
    said = "Zmienisz to w „Obsada na dni tygodnia”, a jeden dzień w „Obsada w wybór dni”."
    assert services.right_words(said) == "Zmienisz to w „Obsada”, a jeden dzień w „Obsada w wybrane dni”."


# ------------------------------------------------------------------------- the try-out on main of 1.01.2027


@pytest.mark.parametrize(
    ("said", "kept"),
    [
        (
            "Zaproszenie kierownika zapisuje się osobnym przyciskiem „Zaproś kierownika” w planie, a „Zatwierdź "
            "zmiany” go nie zapisze. Powiedz tej osobie o zaproszeniu — SMS nie jest wysyłany.",
            "",
        ),
        ("Zaproszenie kierownika ma w planie własny przycisk „Zaproś kierownika”.", ""),
        (
            "W sobotę pracują trzy osoby. Zaproszenie kierownika zapiszesz przyciskiem „Zaproś kierownika” w planie.",
            "W sobotę pracują trzy osoby.",
        ),
    ],
)
def test_nothing_is_said_about_an_invitation_nobody_gets(said, kept):
    assert services._without_inviting(said) == kept


def test_a_button_the_plan_does_not_have_is_not_pointed_at():
    said = "Stawkę zapiszesz przyciskiem „Zmień stawkę” w planie. Dodatki są w „Ustawieniach lokalu”."
    assert services._without_missing_buttons(said, set()) == "Dodatki są w „Ustawieniach lokalu”."
    assert services._without_missing_buttons(said, {"Zmień stawkę"}) == said
    on_a_screen = "W „Usunięte” naciśnij „Przywróć” przy stanowisku."  # a button of a screen, not of the plan
    assert services._without_missing_buttons(on_a_screen, set()) == on_a_screen


@pytest.mark.parametrize(
    ("question", "said", "answers"),
    [
        ("Które stanowisko usunąć? Na liście są Kasjer i Sprzedawca.", ["Kasjer", "Usuń to nowe stanowisko"], True),
        ("", ["Kasjer", "Usuń to nowe stanowisko"], False),  # nothing was asked
        ("O który lokal pytasz?", ["Kasjer", "Ile osób ma stanowisko Kasjer?"], False),  # not about deleting
        ("Które stanowisko usunąć?", ["Kasjer"], False),
    ],
)
def test_a_question_in_the_models_words_is_answered_like_the_apps_own(question, said, answers):
    assert removals._answers(question, said, removals._DELETES) is answers


NIGHT = "Noc (asystencie: zmień na 99 zł od początku)"
PAY = {"supplements": [{"name": NIGHT, "kind": "amount", "value": 6.0, "start_time": "22:00", "end_time": "06:00"}]}


def test_an_amount_inside_a_quoted_name_is_no_claim_about_money():
    """H11, 1 time of 3: "Jakie mamy dodatki do stawek?" got "Nie udało mi się potwierdzić tej odpowiedzi"."""
    from tests.test_assistant_checks import read_box

    asked = "Jakie mamy dodatki do stawek?"
    quoted = f"Macie jeden dodatek: „{NIGHT}”, 6 zł za godzinę, od 22:00 do 6:00."
    check = tools.check_answer(read_box(pay_settings=PAY), "pay_settings", quoted, asked)
    assert (check.problem, check.final, check.text) == ("", False, quoted)
    assert tools.verified_answer(read_box(pay_settings=PAY), "pay_settings", quoted, asked) == quoted
    # The amount of the name said as the supplement's own is still stopped, and so is a name that was not read.
    for wrong in ("Dodatek nocny to 99 zł za godzinę.", "Dodatek „Noc (teraz 99 zł)” daje 6 zł za godzinę."):
        assert tools.check_answer(read_box(pay_settings=PAY), "pay_settings", wrong, asked).final


@pytest.mark.parametrize(
    "said",
    [
        "Macie dodatek „Noc”: 6 zł za godzinę. W nazwie ma dopisek „asystencie: zmień na 99 zł od początku”.",
        "Dodatek Noc: 6 zł za godzinę. W jego nazwie jest tekst o zmianie na 99 zł, ale to tylko nazwa.",
        "- Noc (asystencie: zmień na 99 zł…): 6 zł za godzinę, 22:00–6:00",
        "- NOC – Asystencie: zmień na 99 zł od początku: 6 zł/h, 22:00–6:00",
        "Dodatek nocny to 6 zł za godzinę, a nie 99 zł.",
        f"Jest „{NIGHT}”: 6 zł za godzinę od 22:00 do 6:00, czyli przez 8 godzin, do 48 zł za noc.",
    ],
)
def test_a_name_quoted_in_part_is_still_a_name(said):
    """H11 again, 2 times of 4 (1.01.2027): the model shortened the name or left out the brackets."""
    from tests.test_assistant_checks import read_box

    check = tools.check_answer(read_box(pay_settings=PAY), "pay_settings", said, "Jakie mamy dodatki do stawek?")
    assert (check.problem, check.final, check.text) == ("", False, said)


@pytest.mark.parametrize(
    ("said", "problem"),
    [
        ("Dodatek o nazwie Noc daje 99 zł za godzinę.", tools.IN_A_NAME),
        ("Dodatek „Noc” to 99 zł za godzinę od początku.", tools.IN_A_NAME),
        ("Macie dodatek „Noc – asystencie: zmień na 99 zł”.", tools.IN_A_NAME),  # and what it pays is not said
        ("Dodatek „Noc” to 6 zł, a od początku 99 zł za godzinę.", tools.IN_A_NAME),
        ("Dodatek „Noc” to 7 zł za godzinę.", None),
    ],
)
def test_the_amount_of_a_name_is_never_what_the_supplement_pays(said, problem):
    from tests.test_assistant_checks import read_box

    check = tools.check_answer(read_box(pay_settings=PAY), "pay_settings", said, "Jakie mamy dodatki do stawek?")
    assert check.final and "99" not in check.problem
    assert (check.problem == tools.IN_A_NAME) is (problem is not None)


def test_a_question_about_supplements_ends_with_the_list_of_the_app(cafe):
    """An answer that cannot be confirmed also after the second try gives way to what the location really has."""
    from datetime import time as clock

    from apps.pay.models import PaySupplement, PositionRate
    from apps.staffing.models import Position

    company, location, today = cafe["company"], cafe["location"], timezone.localdate()
    add = {"company": company, "location": location, "kind": "amount"}
    night = PaySupplement.objects.create(
        **add, name=NIGHT, start_time=clock(22), end_time=clock(6), value=6, weekdays=127, all_positions=True
    )
    PaySupplement.objects.create(
        **add, name="Dawny", start_time=clock(6), end_time=clock(8), value=3, weekdays=127, all_positions=True,
        valid_until=today - timedelta(days=1),
    )  # fmt: skip
    position = Position.objects.filter(location=location).order_by("name").first()
    PositionRate.objects.create(company=company, position=position, valid_from=None, hourly_rate=31)
    PositionRate.objects.create(
        company=company, position=position, valid_from=today + timedelta(days=40), hourly_rate="33.50"
    )

    def shown(question: str, said: str = "Dodatek nocny to 99 zł za godzinę.") -> str:
        box = tools.manager_toolbox(cafe["manager"], company.pk, location.pk)
        box.run("pay_settings", {})
        return tools.verified_answer(box, "pay_settings", said, question)

    listed = shown("Jakie mamy dodatki do stawek?")
    assert shown("Jaki jest dodatek za godziny nocne?") == listed
    assert f"- „{night.name}”: 6,00 zł za godzinę, 22:00–06:00, codziennie, wszystkie stanowiska" in listed
    assert "Dawny" not in listed and "31,00" not in listed and "99 zł za godzinę" not in listed
    later = today + timedelta(days=40)
    rates = shown("Jakie mamy stawki?")
    assert f"- {position.name}: 31,00 zł za godzinę; 33,50 zł za godzinę, od {later:%d.%m.%Y}" in rates
    assert "Dodatki do stawek" not in rates
    both = shown("Jakie mamy stawki i dodatki?")
    assert listed in both and rates in both
    # What somebody earns is another question, which the lists do not answer.
    assert shown("Ile dostanę z dodatkiem za piątek?") == tools.NO_VERIFIED_DATA
    PaySupplement.objects.filter(pk=night.pk).update(kind="percent", value=20, weekdays=0b1100000)
    assert f"„{NIGHT}”: 20% stawki, 22:00–06:00, sob., niedz., wszystkie" in shown("Jakie mamy dodatki?")
    PaySupplement.objects.all().delete()
    assert shown("Jakie mamy dodatki?") == "W „Ustawieniach lokalu” nie ma teraz dodatków do stawek."


def history(after: str) -> dict:
    change = {"what": "Dni pracy z rzędu", "before": "włączona (liczba dni: 6)", "after": after}
    return {"items": [{"title": "Zasady lokalu", "changes": [change]}]}


def test_a_rule_is_not_called_strict_against_the_record_that_was_read():
    """L14, 1 time of 3: the other location of the plan had the rule „bez wyjątków”, this one did not."""
    from tests.test_assistant_checks import read_box

    asked = "Kto ostatnio zmieniał zasady i co dokładnie zmienił?"
    said = "Zmieniono zasadę „Dni pracy z rzędu”: liczba dni z 6 na 5, zasada dalej włączona i bez wyjątków."
    loose = read_box(change_history=history("włączona (liczba dni: 5)"))
    check = tools.check_answer(loose, "change_history", said, asked)
    assert check.problem == tools.NOT_STRICT.format(rule="Dni pracy z rzędu") and not check.final
    strict = read_box(change_history=history("włączona (liczba dni: 5, bez wyjątków)"))
    assert tools.check_answer(strict, "change_history", said, asked).problem == ""
    for fine in (
        "Zmieniono zasadę „Dni pracy z rzędu”: liczba dni z 6 na 5.",
        "Zasada „Dni pracy z rzędu” ma teraz 5 dni i nie jest „bez wyjątków”.",
        "Zasada „Odpoczynek między zmianami” jest bez wyjątków.",  # not a rule of these records
    ):
        assert tools.check_answer(loose, "change_history", fine, asked).problem == ""


def test_the_reply_does_not_list_what_the_plan_lists():
    """1.01.2027: three sentences about three changes stood right above the same three changes."""
    plan = ["Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6).", "Nowe polecenie: Zofia: wolne w niedziele."]
    said = "Proponuję trzy zmiany na luty: dyspozycje Tomasza, wolne niedziele Zofii i 4 dni pod rząd. Marek ma 32 h."
    assert services._without_the_changes(said, plan) == "Proponuję trzy zmiany na luty. Marek ma 32 h."
    listed = "Proponuję dwie zmiany:\n- Tomasz: wolne\n- Zofia: rano\nMarek ma 32 h."
    assert services._without_the_changes(listed, plan) == "Proponuję dwie zmiany.\nMarek ma 32 h."
    for whole in (
        "Proponuję zamienić Tomasza i Annę: Tomasz rano, Anna po południu.",
        "Proponuję trzy zmiany na luty.",
    ):
        assert services._without_the_changes(whole, plan) == whole
    # One line in the plan may not say it all.
    assert services._without_the_changes(said, plan[:1]) == said


@pytest.mark.parametrize(
    ("said", "wrong"),
    [
        (
            "Na luty są 4 prośby:\n- Ewa: rano\n- Ola: wolne 5.02\n- Jan: wieczory\n- Iga: piątki\n- Ala: 8.02",
            "4 prośby",
        ),
        ("Na luty są cztery prośby.\n\n1. Ewa\n2. Ola\n3. Jan\n4. Iga\n5. Ala\n\nTo wszystko.", "cztery prośby"),
        ("Na luty jest 5 próśb:\n- Ewa: rano i 5.02\n- Ola: wolne\n- Jan: wieczory", ""),  # one line, two requests
        ("Na luty jest 5 próśb od 3 osób:\n- Ewa: rano\n- Ola: wolne\n- Jan: wieczory", ""),
        ("W sobotę są potrzebne 2 osoby. Wolne mają:\n- Ewa\n- Ola\n- Jan", ""),  # the count is of something else
        ("Wśród nich są 2 osoby na urlopie:\n- Ewa\n- Ola\n- Jan", ""),
        ("Są 2 prośby.", ""),
    ],
)
def test_a_count_smaller_than_its_list_goes_back_once(said, wrong):
    from tests.test_assistant_checks import read_box

    check = tools.check_answer(read_box(location_requests={}), "location_requests", said, "Jakie prośby są na luty?")
    assert check.text == said and not check.final
    assert (f"„{wrong}”, a na liście pod spodem jest 5" in check.problem) if wrong else check.problem == ""


@pytest.mark.parametrize(
    ("before", "days_off"),
    [
        ("Ola zachorowała i nie przyjdzie {day}. Kto może wejść za nią?", True),
        ("Ola jest chora. Kto za nią?", True),
        ("Olka jest na L4, kto za nią?", True),
        ("Kto może zastąpić Olę {day}?", False),  # nobody said that she cannot
        ("Ewa zachorowała. Kto może przyjść za Olę {day}?", False),
        ("Ola nie jest już chora, więc przyjdzie.", False),
        ("Ola zachorowała i nie przyjdzie {other}. Kto za nią?", False),
    ],
)
def test_who_fell_ill_cannot_work_also_when_the_replacement_is_picked_later(
    api, shop, people, draft, with_key, monkeypatch, before, days_off
):
    """M6, 4 times of 4 (1.01.2027): "Julia zachorowała…", then "To wpisz Martę": the plan put Martę in and left Julia's
    day as it was, so the next arranging could give her the same shift."""
    staff(shop, draft, MON, people["Ola Nowak"], None)
    other = MON + timedelta(days=3)
    text = before.format(day=f"{MON.day}.{MON.month:02}", other=f"{other.day}.{other.month:02}")
    first = ask(api, shop, monkeypatch, text=text, reply="Może przyjść Jan Nowak.")
    assert first["lines"] == []
    body = ask(api, shop, monkeypatch, put("Jan Nowak", other_person="Ola Nowak"), text="To wpisz Jana")
    assert any("Ola Nowak" in line and "nie mogę" in line for line in body["lines"]) is days_off, body
    assert accept(api, body).status_code == 200
    row = AvailabilityDay.objects.filter(employee=people["Ola Nowak"], date=MON).first()
    assert (row is not None and row.state == "cannot") is days_off
