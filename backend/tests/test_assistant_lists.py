"""Lists in the assistant's answers (docs/plan.md 104): what the app cuts out of an answer or adds to it never glues
the items of a list together, and never leaves the announcement of a list without the list."""

from apps.assistant import readings, services, tools

LIST = "Jutro pracują:\n- Ewa Nowak: 6:00–14:00\n- Jan Lis: 14:00–21:00.\n- Ola Zając: 22:00–6:00\n\nRazem 3 osoby."


def test_an_answer_with_nothing_to_cut_stays_as_it_was():
    assert readings.kept(LIST, lambda x: True) == LIST
    assert readings.without(LIST, lambda x: "zatwierdzeniu" in x) == LIST
    words = "Masz 3 zmiany. Razem 24 godziny.\nSprawdzisz to w „Mój grafik”."
    assert readings.kept(words, lambda x: True) == words


def test_a_cut_sentence_leaves_the_other_items_on_their_lines():
    said = "Mogą wejść:\n- Ewa Nowak: bez przeszkód. Zapiszę to.\n- Jan Lis: ma już 38 h.\n1. Otwórz „Grafik”."
    assert readings.kept(said, lambda x: "Zapiszę" not in x) == (
        "Mogą wejść:\n- Ewa Nowak: bez przeszkód.\n- Jan Lis: ma już 38 h.\n1. Otwórz „Grafik”."
    )


def test_a_list_goes_with_the_line_that_announced_it():
    said = "Jutro brakuje jednej osoby. Proponuję wpisać:\n- Ewa Nowak: rano\n- Jan Lis: wieczorem\nNapisz, kogo."
    assert readings.kept(said, lambda x: "Proponuję" not in x) == "Jutro brakuje jednej osoby.\nNapisz, kogo."
    only_items = readings.kept(said, lambda x: "rano" not in x and "wieczorem" not in x)
    assert only_items == "Jutro brakuje jednej osoby.\nNapisz, kogo."


def test_a_sentence_of_the_app_never_joins_the_last_item():
    assert readings.joined("Masz zmiany:\n- sob. 2.01: 6:00–14:00", "", "Kierownik to przeczyta.") == (
        "Masz zmiany:\n- sob. 2.01: 6:00–14:00\nKierownik to przeczyta."
    )
    assert readings.joined("Masz jedną zmianę.", None, "Kierownik to przeczyta.") == (
        "Masz jedną zmianę. Kierownik to przeczyta."
    )
    assert readings.joined() == ""


def test_a_day_or_a_number_at_the_start_of_a_line_is_no_item():
    said = "Wolne masz:\n2.01 i 3.01.\n14 stycznia pracujesz."
    assert readings.kept(said, lambda x: True) == said
    assert readings.joined("14 stycznia pracujesz.", "To sobota.") == "14 stycznia pracujesz. To sobota."


def test_what_the_services_cut_keeps_the_list():
    said = "Mogą przyjść:\n- Ewa Nowak: bez przeszkód.\n- Jan Lis: krótka przerwa.\nPo zatwierdzeniu zapiszę zmianę."
    assert services._without_app_claims(said) == said.rsplit("\n", 1)[0]
    assert services.without_phone_marks("Zaproszę:\n- Ewa Nowak, [TEL1]\n- Jan Lis ([TEL2])") == (
        "Zaproszę:\n- Ewa Nowak\n- Jan Lis"
    )


def test_the_apps_own_hours_report_is_a_list():
    report = {"total": 40, "pay": None, "rows": [{"name": "Ewa Nowak", "total": 40, "pay": 1200}]}
    assert tools.payroll_summary(report, "styczeń 2027").splitlines()[2] == "- Ewa Nowak: 40 godz., 1200,00 zł brutto"
