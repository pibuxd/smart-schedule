"""What stands between the model and the person: numbers hidden from it, its figures checked against the data, and
calls that fail for a passing reason (review of 24.12.2026)."""

import json
from datetime import date

import httpx2
import pytest

from apps.assistant import llm, tools
from apps.assistant.privacy import redact_accounts, redact_text
from apps.tenancy.people_list import PhoneMask
from tests.test_assistant import question
from tests.test_assistant_openrouter import answer, chat
from tests.test_assistant_openrouter import fake_openrouter as fake_openrouter

# ------------------------------------------------------------------------------------------- days, hours, numbers


@pytest.mark.parametrize(
    "text",
    [
        "Anna ma wolne 10.02-14.02",
        "pracowała wczoraj 8.00-16.00, w sobotę 06.00-15.30",
        "nie mogę 2.02 5.02 9.02 12.02",
        "nie mogę 8 9 10 11 12 lutego",
        "wolne 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 lutego",
        "urlop 10-14.02.2027 albo 1.02.2027-14.02.2027",
        "od 2027-02-01 2027-02-14",
        "mogę 6-14 14-22",
    ],
)
def test_days_and_hours_are_not_phone_numbers(text):
    assert PhoneMask().hide(redact_accounts(text)) == text
    assert redact_text(text) == text


@pytest.mark.parametrize(
    ("text", "hidden", "number"),
    [
        ("1. 600 100 200 Anna Kot", "1. [TEL1] Anna Kot", "600 100 200"),
        ("Ewa Kot 600 100 200 30 zł/h", "Ewa Kot [TEL1] 30 zł/h", "600 100 200"),
        ("od 12.12.2026 600-100-200", "od 12.12.2026 [TEL1]", "600-100-200"),
        ("10.02-14.02 600 100 200", "10.02-14.02 [TEL1]", "600 100 200"),
        ("85010112345 600100200", "[numer][TEL1]", "600100200"),
        ("tel 60 01 00 20 1", "tel [TEL1]", "60 01 00 20 1"),
        ("Olena +380 50 123 45 67", "Olena [TEL1]", "+380 50 123 45 67"),
        ("za krótki 600 100 20", "za krótki [TEL1]", "600 100 20"),
    ],
)
def test_a_phone_is_found_next_to_other_numbers(text, hidden, number):
    mask = PhoneMask()
    assert mask.hide(redact_accounts(text)) == hidden
    assert mask.number("TEL1") == number
    assert number not in redact_text(text)


def test_amounts_of_a_tool_result_stay_numbers():
    row = '{"pay":126947.2,"total":1234567,"phone_note":"tel. 600100200"}'
    assert redact_text(row, json=True) == '{"pay":126947.2,"total":1234567,"phone_note":"tel. [numer]"}'


# --------------------------------------------------------------------------------------------------- the answer

SCHEDULE = {
    "shifts": [
        {
            "date": "2026-12-28",
            "start_time": "22:00",
            "end_time": "06:00",
            "hours": 8.0,
            "hourly_rate": 30.0,
            "pay": 260.0,
            "supplements": [{"name": "Noc", "amount": 20.0}],
        },
        {"date": "2026-12-30", "start_time": "06:00", "end_time": "14:00", "hours": 8.0, "pay": 240.0},
    ],
}


def report(*rows):
    rows = [{"name": name, "total": hours, "pay": hours * 30} for name, hours in rows]
    return {
        "month": "2026-12",
        "total": sum(r["total"] for r in rows),
        "pay": sum(r["pay"] for r in rows),
        "rows": rows,
    }


REPORT = report(("Anna Nowak", 160.0), ("Ola Kot", 140.0))
PLACES = {
    "by_location": [
        {"location": "Rynek", "shifts": 125, "hours": 1000.0, "pay": 30000.0},
        {"location": "Dworzec", "shifts": 149, "hours": 1190.0, "pay": 35700.0},
    ],
    "by_position": [{"location": "Rynek", "position": "Kelner", "shifts": 40, "hours": 320.0, "pay": 9600.0}],
}
BIG_REPORT = report(*((f"Osoba{n} Testowa{n}", 100.0 + n) for n in range(20)))


def read_box(**reads):
    box = tools.employee_toolbox(None, "tenant")
    for name, body in reads.items():
        box.calls.append({"tool": name, "status": 200})
        box.evidence[name] = (tools.report_evidence if name == "hours_report" else tools.read_evidence)(body, "")
    return box


@pytest.mark.parametrize(
    ("reads", "source", "text", "asked"),
    [
        ({}, "", "Proszę! Miłego dnia.", "Dziękuję!"),
        ({}, "guide", "Co najmniej 11 godzin. To informacja ogólna.", "Ile godzin odpoczynku należy się po zmianie?"),
        ({}, "guide", "Wpisz do 9:00 i od 11:00.", "Jak zaznaczyć, że nie mogę od 9 do 11?"),
        ({"my_schedule": SCHEDULE}, "my_schedule", "Nie, 31.12 nie masz zmiany.", "Czy mam zmianę w Sylwestra?"),
        ({"my_schedule": SCHEDULE}, "my_schedule", "Masz 2 zmiany: 28.12 i 30.12.", "Ile mam jeszcze zmian?"),
        ({"my_calendar": {}}, "my_calendar", "Tak, 5.02 masz „nie mogę”.", "Czy mam wolne 5 lutego?"),
        ({"location_setup": {"start": "06:00"}}, "location_setup", "Od 6:00.", "Od której jest ranna zmiana?"),
        (
            {"my_schedule": SCHEDULE},
            "my_schedule",
            "Za 28.12: 260 zł (8 godz. razy 30 zł to 240 zł i dodatek 20 zł), za 30.12: 240 zł, razem 500 zł.",
            "Ile dostanę za obie zmiany?",
        ),
        ({"hours_report": REPORT}, "hours_report", "Anna 160 godz., Ola 140 godz.", "Kto ma najwięcej godzin?"),
        ({"hours_report": REPORT}, "hours_report", "Anna ma o 20 godz. więcej niż Ola.", "Kto ma więcej godzin?"),
        (  # the two answers blocked in the live test of 24.12.2026, though every figure was right
            {"hours_report": BIG_REPORT},
            "hours_report",
            "Nikt nie ma ponad 150 godz. Najwięcej ma Osoba19 Testowa19 (119 godz.) i Osoba18 Testowa18 (118 godz.), "
            "a kolejne osoby mają 117 godz. i mniej.",
            "Kto ma więcej niż 160 godzin?",
        ),
        (
            {"hours_report": {**BIG_REPORT, **PLACES}},
            "hours_report",
            "Rynek: 1 000 godz., 30 000 zł, Dworzec: 1 190 godz., 35 700 zł, razem 65 700 zł. Kelnerzy: 320 godz.",
            "Ile zapłacę za grudzień, osobno na lokal?",
        ),
        (
            {"hours_report": BIG_REPORT},
            "hours_report",
            "- Osoba19 Testowa19: 119 godz.\n- Osoba18 Testowa18: 118 godz.",
            "Kto ma najwięcej godzin?",
        ),
    ],
)
def test_right_answers_are_shown_as_written(reads, source, text, asked):
    box = read_box(**reads)
    assert tools.check_answer(box, source, text, asked).problem == ""
    assert tools.verified_answer(box, source, text, asked) == text


@pytest.mark.parametrize(
    ("reads", "text", "asked"),
    [
        ({}, "Najbliższa zmiana: 28.12, 6:00–14:00.", "Kiedy mam następną zmianę?"),
        ({}, "Dostaniesz 260 zł.", "Ile dostanę za noc?"),
        ({"my_schedule": SCHEDULE}, "Dostaniesz 321 zł.", "Ile dostanę za noc?"),
        ({"hours_report": BIG_REPORT}, "Osoba19 Testowa19: 118 godz.", "Kto ma najwięcej godzin?"),
    ],
)
def test_made_up_figures_are_never_shown(reads, text, asked):
    box = read_box(**reads)
    assert tools.check_answer(box, "", text, asked).problem
    shown = tools.verified_answer(box, "", text, asked)
    assert text not in shown
    assert shown == tools.NO_VERIFIED_DATA or shown.startswith(f"{tools.UNSURE_FIGURES}\nRaport godzin")


def test_somebody_elses_hours_are_replaced_by_the_report():
    shown = tools.verified_answer(read_box(hours_report=REPORT), "hours_report", "Oli wyszło 160 godz.", "Ile ma Ola?")
    assert "Ola Kot: 140 godz." in shown


def test_a_sum_nobody_has_gives_the_apps_own_sums_instead_of_a_refusal():
    box = read_box(hours_report={**BIG_REPORT, **PLACES})
    check = tools.check_answer(box, "hours_report", "Rynek kosztuje 31 000 zł.", "Ile kosztuje Rynek?")
    assert "31 000 zł" in check.problem and "by_location" in check.problem
    assert "- Rynek: 1000 godz., 30000,00 zł brutto\n" in check.text and not check.final


def test_one_persons_figure_for_another_still_goes_back_to_the_data():
    text = "Najwięcej ma Osoba3 Testowa3: 119 godz."
    check = tools.check_answer(read_box(hours_report=BIG_REPORT), "hours_report", text, "Kto ma najwięcej godzin?")
    assert "119 godz" in check.problem and text not in check.text


def test_two_reads_of_one_tool_both_support_the_answer():
    """ "Porównaj Bartosza i Celinę w grudniu i styczniu" reads the report four times; only the last one counted."""
    box = read_box(hours_report=report(("Anna Nowak", 152.0)))
    box.evidence["hours_report"].add(tools.report_evidence(report(("Anna Nowak", 160.0)), "styczeń 2027"))
    text = "Anna: w grudniu 152 godz., w styczniu 160 godz."
    assert tools.check_answer(box, "hours_report", text, "Ile ma Anna w grudniu i w styczniu?").problem == ""


MONTHS = {
    "months": [{"month": "2026-12", "hours": 152.0, "pay": 4788.0}, {"month": "2027-01", "hours": 168.0, "pay": 5292.0}]
}


@pytest.mark.parametrize(
    ("reads", "text"),
    [
        ({"my_schedule": MONTHS}, "W grudniu zarobisz 4 788 zł, a w styczniu 5 292 zł, czyli o 504 zł więcej."),
        ({"my_schedule": MONTHS}, "W styczniu masz 168 godz., o 16 godz. więcej niż w grudniu, i zarobisz 5 292 zł."),
        ({"my_schedule": SCHEDULE}, "28.12 (260 zł) i 30.12 (240 zł), razem 16 godz. i 500 zł brutto."),
        ({"hours_report": {**REPORT, **PLACES}}, "Dworzec: 35 700 zł, o 5 700 zł więcej niż Rynek (30 000 zł)."),
        ({"hours_report": {**REPORT, **PLACES}}, "Najwięcej ma Anna: 160 godz. Rynek kosztuje 30 000 zł."),
        ({"hours_report": BIG_REPORT}, "Osoba19 Testowa19 119 godz."),
        ({"hours_report": REPORT}, "Anna w lokalu Piekarnia 2 160 godz."),
        ({"hours_report": REPORT}, "Anna ma ponad 150 godz."),
    ],
)
def test_sums_differences_and_places_are_right_too(reads, text):
    assert tools.check_answer(read_box(**reads), "", text, "Porównaj").problem == ""


@pytest.mark.parametrize(
    "text",
    [
        "Anna Nowak ma 320 godz. i zarobi 9 600 zł.",  # of a position
        "Najwięcej ma Ola: 160 godz., inni mają mniej.",
        "Z 2 osób najwięcej zarobi Ola Kot: 4 800 zł.",
        "Ola ma 160 godz., wliczone są inne godziny.",
        "Tak, Ola ma już ponad 200 godz. w grudniu.",
        "Ola ma poniżej 100 godz.",
    ],
)
def test_a_figure_of_somebody_else_is_never_shown(text):
    box = read_box(hours_report={**REPORT, **PLACES})
    assert tools.verified_answer(box, "hours_report", text, "Kto ma najwięcej?").startswith(tools.UNSURE_FIGURES)


def test_reads_of_two_people_do_not_mix_their_figures():
    box = read_box(hours_report=report(("Anna Nowak", 160.0)))
    box.evidence["hours_report"].add(tools.report_evidence(report(("Ola Kot", 140.0)), "Ola Kot"))
    shown = tools.verified_answer(box, "hours_report", "Anna ma 140 godz., a Ola 160 godz.", "Porównaj.")
    assert "Anna Nowak: 160 godz." in shown and "Ola Kot: 140 godz." in shown


def test_a_figure_of_another_month_goes_back_to_the_data_once():
    january = {**report(("Anna Nowak", 160.0), ("Ola Kot", 150.0)), "month": "2027-01"}
    box = read_box(hours_report=report(("Anna Nowak", 152.0), ("Ola Kot", 140.0)))
    box.evidence["hours_report"].add(tools.report_evidence(january, "styczeń 2027"))

    def problem(text):
        return tools.check_answer(box, "hours_report", text, "Porównaj miesiące Anny.").problem

    assert "152 godz" in problem("W styczniu Anna ma 152 godz.")
    assert problem("Anna ma w styczniu 160 godz., o 8 godz. więcej niż w grudniu (152 godz.).") == ""


def test_a_rate_is_not_rounded_and_a_percent_supplement_counts():
    pay = {
        "positions": [{"name": "Piekarz", "rates": [{"hourly_rate": 31.5}]}],
        "supplements": [{"name": "Noc", "kind": "percent", "value": 20.0}],
    }
    box = read_box(pay_settings=pay)
    right = "Stawka to 31,50 zł za godzinę, a w nocy 37,80 zł."
    assert tools.verified_answer(box, "pay_settings", right, "Jaka stawka?") == right
    wrong = "Stawka to 32 zł za godzinę."
    assert tools.verified_answer(box, "pay_settings", wrong, "Jaka stawka?") == tools.NO_VERIFIED_DATA


def test_rates_supplements_and_whole_amounts_are_known_money():
    pay = {
        "positions": [{"name": "Piekarz", "rates": [{"hourly_rate": 36.0}]}],
        "supplements": [{"name": "Noc", "start_time": "22:00", "end_time": "06:00", "kind": "amount", "value": 6.0}],
    }
    box = read_box(pay_settings=pay, my_schedule=SCHEDULE)
    text = "Stawka to 36 zł za godzinę, a w nocy 6 zł więcej: za 8 godz. nocki 336 zł."
    assert tools.verified_answer(box, "pay_settings, my_schedule", text, "Ile kosztuje nocka?") == text
    assert tools.verified_answer(box, "pay_settings", "Stawka to 37 zł.", "Jaka stawka?") == tools.NO_VERIFIED_DATA


@pytest.mark.parametrize(
    ("text", "fixed"),
    [
        ("między poniedziałkiem 26.01 a wtorkiem 27.01", "między 26.01 a 27.01"),
        ("Zmiana w poniedziałek, 26 stycznia 2027, rano.", "Zmiana 26 stycznia 2027, rano."),
        ("26.01 (śr.) i 28.01 (czw.)", "26.01 i 28.01 (czw.)"),
        ("na pt. 04.12, w piątek 4 grudnia i w pt. 05.12", "na pt. 04.12, w piątek 4 grudnia i 05.12"),
        ("Od poniedziałku do piątku 4.01–8.01 ranne.", "Od poniedziałku do piątku 4.01–8.01 ranne."),
        ("Pracujesz pon.–pt. 4.01–8.01.", "Pracujesz pon.–pt. 4.01–8.01."),
        ("W sobotę i niedzielę 26.12 i 27.12 masz wolne.", "W sobotę i niedzielę 26.12 i 27.12 masz wolne."),
        ("W sobotę masz 7.5 godz., w niedzielę 8.5 godz.", "W sobotę masz 7.5 godz., w niedzielę 8.5 godz."),
        ("W poniedziałek 8.10–16.10 pracujesz.", "W poniedziałek 8.10–16.10 pracujesz."),
        ("we wtorek 26.01, w środę 27.01.2027 i niedz. 27.12", "we wtorek 26.01, w środę 27.01.2027 i niedz. 27.12"),
        (
            "W niedziele 10, 17 i 24.01 po 6 osób, dodatek 8.50 zł",
            "W niedziele 10, 17 i 24.01 po 6 osób, dodatek 8.50 zł",
        ),
    ],
)
def test_a_weekday_that_does_not_fit_its_date_is_left_out(text, fixed):
    assert tools.right_weekdays(text, date(2026, 12, 24)) == fixed


def test_a_full_name_is_not_taken_for_a_form_of_a_shorter_one():
    box = read_box(hours_report=report(("Anna Kot", 160.0), ("Anna Kotula", 140.0)))
    text = "Anna Kotula ma 160 godz."
    assert "Anna Kotula: 140 godz." in tools.verified_answer(box, "hours_report", text, "Ile ma Kotula?")


def test_hours_in_a_list_of_sentences_count_as_read():
    notes = {"candidates": [{"name": "Jan", "notes": ["Jan: 3 h 30 min przerwy po zmianie Dostawy 04:00–09:30."]}]}
    text = "Jan ma tego dnia Dostawy 4:00–9:30."
    assert tools.check_answer(read_box(explain_shift=notes), "explain_shift", text, "Kto go zastąpi?").problem == ""


def test_figures_from_the_context_need_no_read():
    known = "Zmiany: Ranna (06:00–14:00)."
    box = read_box()
    assert tools.check_answer(box, "", "Ranna trwa 6:00–14:00.", "Ile ma ranna zmiana?", known).problem == ""


# ----------------------------------------------------------------------------------------- the model's rounds


@pytest.fixture
def server(monkeypatch, settings):
    """The API answering each call with the next (status, body)."""
    settings.OPENROUTER_API_KEY = "test-key"

    def install(*responses):
        sent, waiting = [], list(responses)

        def handle(request):
            sent.append(json.loads(request.content))
            status, body = waiting.pop(0) if len(waiting) > 1 else waiting[0]
            return httpx2.Response(status, **({"json": body} if isinstance(body, dict) else {"text": body}))

        client = llm.openai.OpenAI(
            base_url=llm.OPENROUTER_URL,
            api_key="k",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
        )
        monkeypatch.setattr(llm, "openrouter_client", lambda: client)
        return sent

    return install


GOOD = (200, chat(calls=[answer(question("Tak."))]))
ERROR = {"error": {"message": "x"}}


@pytest.mark.parametrize(
    "failure",
    [(429, ERROR), (502, ERROR), (200, {"id": "g", **ERROR}), (200, "<html>")],
    ids=["busy", "bad gateway", "error inside 200", "not JSON"],
)
def test_a_passing_failure_is_tried_again(server, failure):
    sent = server(failure, GOOD)
    assert llm.read_request("Pytanie", "").answer == "Tak."
    assert len(sent) == 2


@pytest.mark.parametrize("status", [401, 402, 404])
def test_a_rejected_key_or_no_credit_is_not_tried_again(server, status):
    sent = server((status, ERROR), GOOD)
    with pytest.raises(llm.AssistantError, match=str(status)):
        llm.read_request("Pytanie", "")
    assert len(sent) == 1


NO_CREDIT = (402, {"error": {"message": "x", "metadata": {"limit_source": "openrouter_credits"}}})


@pytest.mark.parametrize(
    ("refusal", "words"),
    [
        ((401, ERROR), "nie przyjmuje klucza"),
        (NO_CREDIT, "skończyły się środki"),
        ((403, {"error": {"message": "x", "metadata": {"limit_source": "openrouter_key_limit"}}}), "limit wydatków"),
        ((404, ERROR), "nie ma modelu"),
    ],
)
def test_the_operator_hears_once_that_the_assistant_is_refused(server, alerts, refusal, words):
    server(refusal)
    for _ in range(2):
        with pytest.raises(llm.AssistantError):
            llm.read_request("Pytanie Anny", "")
    assert len(alerts) == 1 and words in alerts[0] and "Anny" not in alerts[0]


@pytest.mark.parametrize(
    "refusal",
    [
        (400, ERROR),
        (403, ERROR),  # one message stopped by moderation
        (402, {"error": {"message": "x", "metadata": {"limit_source": "openrouter_in_flight_budget"}}}),
        (503, ERROR),
    ],
)
def test_the_operator_does_not_hear_about_one_refused_message(server, alerts, refusal):
    server(refusal)
    with pytest.raises(llm.AssistantError):
        llm.read_request("Pytanie", "")
    assert alerts == []


def test_an_alert_that_cannot_be_sent_changes_nothing(server, monkeypatch, caplog):
    from apps.core import alerts as module

    def post(url, **kwargs):
        raise module.httpx2.ConnectError("https://alerts.example/topic is down")

    monkeypatch.setattr(module.httpx2, "post", post)
    server(NO_CREDIT)
    with pytest.raises(llm.AssistantError, match="402"):
        llm.read_request("Pytanie", "")
    assert "could not be sent" in caplog.text and "alerts.example" not in caplog.text


def test_three_failures_give_up(server):
    sent = server((503, ERROR))
    with pytest.raises(llm.AssistantError, match="503"):
        llm.read_request("Pytanie", "")
    assert len(sent) == 3


class Box:
    """A toolbox that records reads and objects to the first answer when told to."""

    def __init__(self, problem=""):
        self.calls, self.problem = [], problem

    def definitions(self):
        return [{"name": "my_requests", "description": "x", "input_schema": {"type": "object", "properties": {}}}]

    def run(self, name, arguments):
        self.calls.append(name)
        return '{"rows":["wolne w piątki"]}', False

    def review(self, answer):
        problem, self.problem = self.problem, ""
        return problem


READ = ("my_requests", {})


def test_an_answer_sent_together_with_a_read_waits_for_its_result(server):
    sent = server(
        (200, chat(calls=[READ, answer(question("Nie masz próśb."))])),
        (200, chat(calls=[answer(question("Masz jedną: wolne w piątki."))])),
    )
    assert llm.read_request("Jakie mam prośby?", "", Box()).answer == "Masz jedną: wolne w piątki."
    results = [m["content"] for m in sent[1]["messages"] if m["role"] == "tool"]
    assert "wolne w piątki" in results[0] and "Najpierw przeczytaj" in results[1]


def test_an_answer_without_data_goes_back_to_the_model_once(server):
    sent = server(
        (200, chat(calls=[answer(question("Masz 120 godzin."))])),
        (200, chat(calls=[answer(question("Masz 112 godzin."))])),
    )
    assert llm.read_request("Ile mam godzin?", "", Box("Odczytaj dane.")).answer == "Masz 112 godzin."
    assert "Odczytaj dane." in sent[1]["messages"][-1]["content"]


class TestNames:
    """Which person, position or shift of the data a tool call means."""

    @pytest.mark.parametrize(
        "wanted, found",
        [
            ("Anna Nowak", {"Anna Nowak"}),
            ("Nowak Anna", {"Anna Nowak"}),
            ("Anny Nowak", {"Anna Nowak"}),
            ("anna  nowak", {"Anna Nowak"}),
            ("Anna K.", {"Anna Kowalska"}),
            ("Anna", {"Anna Nowak", "Anna Kowalska"}),
            ("Marka", {"Marek Zając"}),
            ("Olgi", {"Olga Duda"}),
            ("Oli", {"Ola Bąk"}),
            ("Kowal", {"Anna Kowalska"}),
            ("Zenek", set()),
        ],
    )
    def test_people(self, wanted, found):
        names = {"Anna Nowak", "Anna Kowalska", "Marek Zając", "Olga Duda", "Ola Bąk"}
        assert tools.chosen_people(wanted, names) == found

    @pytest.mark.parametrize(
        "wanted, found",
        [
            ("I zmiana", {"I zmiana"}),
            ("ii zmiana", {"II zmiana"}),
            ("Zmiana 1", {"Zmiana 1"}),
            ("nocne", {"Nocna"}),
            ("Piekarz", {"Piekarz"}),
            ("piekarze", {"Piekarz"}),
            ("pomocnicy piekarza", {"Pomocnik piekarza"}),
            ("popołudnie", {"Popołudniowa"}),
            ("kierowca", set()),
        ],
    )
    def test_positions_and_shifts(self, wanted, found):
        names = {"I zmiana", "II zmiana", "Zmiana 1", "Zmiana 2", "Nocna", "Popołudniowa", "Piekarz"}
        assert tools.chosen_names(wanted, names | {"Pomocnik piekarza"}) == found
