"""What stands between the model and the person: numbers hidden from it, its figures checked against the data, and
calls that fail for a passing reason (review of 24.12.2026)."""

import json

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
    assert tools.verified_answer(box, "", text, asked) == tools.NO_VERIFIED_DATA


def test_somebody_elses_hours_are_replaced_by_the_report():
    shown = tools.verified_answer(read_box(hours_report=REPORT), "hours_report", "Oli wyszło 160 godz.", "Ile ma Ola?")
    assert "Ola Kot: 140 godz." in shown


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
