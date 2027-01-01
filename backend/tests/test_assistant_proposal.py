"""How the chat draws a plan (docs/plan.md 105): who or what first, and information apart from warnings."""

from pathlib import Path

import pytest

from apps.assistant import claims, companywide, leaves, proposal, reminders, services, shifts

SOURCES = "\n".join(path.read_text() for path in Path(services.__file__).parent.glob("*.py") if path.stem != "proposal")


@pytest.mark.parametrize(
    "line, title, text, before",
    [
        (
            "Zmienię dyspozycje: Tomasz Wójcik, śr. 10.02–pt. 12.02: „nie mogę”. Było: pt. 12.02 „chętnie”.",
            "Tomasz Wójcik",
            "śr. 10.02–pt. 12.02: „nie mogę”.",
            "Teraz: pt. 12.02 „chętnie”",
        ),
        ("Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6).", "Dni pracy z rzędu", "liczba dni: 4.", "Teraz: 6"),
        ("Zasada „Równy podział weekendów”: wyłączę.", "Równy podział weekendów", "wyłączę.", ""),
        ("Nowe polecenie: Zofia Krawczyk: wolne w niedziele.", "Zofia Krawczyk", "wolne w niedziele.", ""),
        (
            "Nowe polecenie: Anna i Kasia: osobno, nie na tej samej zmianie.",
            "Anna i Kasia",
            "osobno, nie na tej samej zmianie.",
            "",
        ),
        (
            "Usunę polecenie: Zofia Krawczyk: wolne w niedziele.",
            "Usunę polecenie",
            "Zofia Krawczyk: wolne w niedziele.",
            "",
        ),
        (
            "Wpiszę do grafiku: Jan Nowak, pon. 04.01, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak.",
            "Jan Nowak",
            "wpiszę na pon. 04.01, 06:00–14:00, Sprzedawca. Zastąpi osobę: Ewa Nowak.",
            "",
        ),
        (
            "Zamienię: Ola Nowak dostanie zmianę wt. 05.01, 06:00–14:00, Sprzedawca, a Jan Nowak zmianę pon. 04.01, "
            "06:00–14:00, Sprzedawca.",
            "Ola Nowak i Jan Nowak",
            "zamienię zmiany. Ola Nowak dostanie wt. 05.01, 06:00–14:00, Sprzedawca; Jan Nowak dostanie pon. 04.01, "
            "06:00–14:00, Sprzedawca.",
            "",
        ),
        ("Zaproszę: Anna Kowalska, 512 345 678, Kasa.", "Anna Kowalska", "zaproszenie, 512 345 678, Kasa.", ""),
        ("Zatwierdzę urlop: Ewa Kowalska, 1–5 lutego.", "Ewa Kowalska", "zatwierdzę urlop, 1–5 lutego.", ""),
        (
            "Obsada: Bibice, wt. 05.01, „Ranna”, Sprzedawca: 3 osoby (teraz 2).",
            "Bibice, wt. 05.01, „Ranna”, Sprzedawca",
            "3 osoby.",
            "Teraz: 2",
        ),
        # Two old values: which is which is clear only where they stand.
        (
            "Bibice: „Dni pracy z rzędu”: liczba dni: 4 (teraz 6); „Zmiany w tygodniu”: liczba zmian: 4 (teraz 5).",
            "Bibice",
            "„Dni pracy z rzędu”: liczba dni: 4 (teraz 6); „Zmiany w tygodniu”: liczba zmian: 4 (teraz 5).",
            "",
        ),
        ("Po zatwierdzeniu ułożę grafik na okres 1–28 lutego od nowa.", "", None, ""),
        # A colon inside a name of the manager's own is not the end of a title.
        ("Stanowisko „Kasa: rano” zmieni nazwę na „Kasa”.", "", None, ""),
    ],
)
def test_a_line_starts_with_who_or_what_it_is_about(line, title, text, before):
    (change,), problems = proposal.changes([line], saved=False)
    assert change == (title, text or line, before) and problems == []


def test_an_accepted_plan_says_what_there_was():
    (change,), _ = proposal.changes(["Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6)."], saved=True)
    assert change.before == "Było: 6"


def test_what_is_saved_in_spite_of_something_is_a_warning():
    lines = [
        "Wpiszę do grafiku: Jan Nowak, pon. 04.01, 06:00–14:00, Sprzedawca.",
        "Zapiszę to mimo przeszkód: Jan Nowak ma 7 h przerwy między zmianami.",
        "Zmienię godziny: Ewa Nowak, pon. 04.01, 06:00–16:00. Zapiszę to mimo przeszkód: To 10 h bez przerwy.",
    ]
    found, problems = proposal.changes(lines, saved=False)
    assert [change.title for change in found] == ["Jan Nowak", "Ewa Nowak"]
    assert found[1].text == "pon. 04.01, 06:00–16:00."
    assert problems == [
        "Zapiszę to mimo przeszkód: Jan Nowak ma 7 h przerwy między zmianami.",
        "Ewa Nowak. Zapiszę to mimo przeszkód: To 10 h bez przerwy.",
    ]
    assert proposal.changes(lines, saved=True)[1][0].startswith("Zapisane mimo przeszkód: Jan Nowak")


def test_the_starts_of_lines_are_the_ones_the_app_writes():
    """A line worded anew in its own module must not quietly lose its title here."""
    for lead in [*proposal.LEADS, "Zamienię: ", proposal.STAFFING, proposal.IN_SPITE_OF, "Zasada „", " Było: "]:
        # "Zatwierdzę zgłoszenie: " and "Nowe polecenie: " are put together from a verb and the rest.
        verb, _, rest = lead.partition(" ")
        assert lead in SOURCES or (f'"{verb}"' in SOURCES and rest in SOURCES), lead
    assert f'"{proposal.NEW_INSTRUCTION.removesuffix(": ")}"' in SOURCES


def test_only_what_tells_how_it_is_saved_is_information():
    information = [
        services.RULES_GO_TO_AGREEMENTS + services.SOFT_RULES_NOTE,
        companywide.SAVED_NOTE + companywide.STRICT_RULES_NOTE,
        shifts.NOTES[shifts.DRAFT].format(label="1–28 lutego"),
        reminders.SENT_NOTE,
        leaves.SAVED_NOTE,
    ]
    warnings = [
        leaves.FINAL_NOTE,
        claims.OTHERS_NOTE.format(names="Jan Nowak"),
        services.MIXED_COUNTRIES_NOTE,
        "Stracisz ręczne poprawki bez przypięcia: 3.",
        "A sentence nobody has sorted yet.",
    ]
    already = [services.ALREADY_SET.format(what="polecenie: Anna: wolne w piątki")]
    assert proposal.sorted_notes([*warnings, *information, *already]) == (already, warnings, information)


def test_no_information_starts_with_an_empty_text():
    """ "" starts every sentence, so one such entry would make every warning look harmless."""
    assert all(len(start) > 15 for start in (*proposal.INFORMATION, *proposal.ALREADY))
