"""Values of a plan must stand in what its author wrote (docs/plan.md 93)."""

from decimal import Decimal

import pytest

from apps.assistant import written


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("sprzedawcy od lutego 34 zł", {"34"}),
        ("podnieś Ewie o 2,50", {"2.50"}),
        ("stawka 31.4zł od 1 marca", {"31.4", "1"}),
        ("od 01.02.2027 po 35", {"35"}),
        ("zmiana 12:00-16:00, 3 osoby", {"3"}),
        ("trzydzieści pięć złotych", set()),
        ("numer 123456 i 2027-02-01", set()),
    ],
)
def test_amounts_are_only_numbers_written_as_amounts(text, found):
    assert written.amounts([text]) == {Decimal(value) for value in found}


def test_an_amount_counts_whatever_its_zeros():
    assert written.has_amount(Decimal("34.00"), ["daj 34 zł"])
    assert written.has_amount(Decimal("34.50"), ["daj 34,5"])
    assert not written.has_amount(Decimal("100.00"), ["daj 34 zł", "od 1 lutego"])


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("Ewa Nowak", "podnieś Ewie stawkę"),
        ("Ewa Nowak", "Nowak ma dostać 35"),
        ("Marta Kowalska", "daj Marcie 2 zł więcej"),
        ("Marek Wilk", "Markowi 40 zł"),
        ("Paweł Wiśniewski", "stawka Pawła Wiśniewskiego"),
        ("Jan Nowak (2)", "Janowi 30"),
        ("Monika Zielińska", "dla Moniki Zielinskiej 33 zl"),
        ("Aleksander Lis", "Aleksandrowi 36"),
        ("Adam Lis", "Lisowi 36"),
        ("Olga Sroka", "Oldze 31"),
        ("Antoni Dudek", "dla Antoniego Dudka 38"),
        ("Jerzy Kowalski", "Kowalskiemu 38"),
    ],
)
def test_a_declined_name_is_the_person(label, text):
    assert written.names_person(label, [text])


@pytest.mark.parametrize(
    ("label", "text"),
    [
        ("Ewa Nowak", "ustaw nową stawkę sprzedawcy 34 zł"),
        ("Ewa Nowak", "ustaw Janowi 100 zł"),
        ("Jan Kot", "ustaw jej 100 zł od jutra"),
        ("Ola Lis", "nowa lista stawek"),
        ("Adam Nowak", "nowa stawka dla sprzedawcy"),
        ("Jan Kot", "kto ma dostać podwyżkę"),
    ],
)
def test_a_person_nobody_named(label, text):
    assert not written.names_person(label, [text])


def test_a_position_needs_all_its_words():
    assert written.names_thing("Sprzedawca", ["sprzedawcom po 34 zł"])
    assert written.names_thing("Kierownik zmiany", ["kierownikom zmiany 45"])
    assert written.names_thing("Piekarz", ["wcześniej", "piekarze od lutego 40"])
    assert written.names_thing("Kierownik zmiany", ["kierownicy zmiany po 45"])
    assert written.names_thing("Barista", ["bariści 33 zł"])
    assert written.names_thing("Kasjer", ["kasjerzy 32"])
    assert not written.names_thing("Kierownik zmiany", ["kierownikowi 45"])
    assert not written.names_thing("Piekarz", ["sprzedawcom po 34 zł"])


def test_which_messages_are_about_pay():
    pay = ("sprzedawcy 34", "podnieś Ewie stawkę", "daj jej podwyżkę", "ile zarabia Jan", "po 30 złotych")
    for text in (*pay, "usuń dodatek Noc", "zmień dodatki nocne"):
        assert written.about_pay(text), text
    for text in ("Jakie prośby są na luty?", "Uwzględnij prośbę Anny o ranne zmiany", "kto pracuje jutro"):
        assert not written.about_pay(text), text


def test_hours_as_written():
    said = ["dodatek od 22 do 6:30", "albo 14.00"]
    assert written.has_hour(22, 0, said) and written.has_hour(6, 30, said) and written.has_hour(14, 0, said)
    assert not written.has_hour(6, 0, said) and not written.has_hour(23, 0, said)


def test_a_number_with_its_unit():
    said = ["dodatek 50% w niedziele", "albo 8,50 zł za godzinę, albo 20 procent, albo 6 złotych"]
    for value in ("50", "20"):
        assert written.has_unit(Decimal(value), "%|proc", said) and not written.has_unit(Decimal(value), "z[lł]", said)
    for value in ("8.50", "8.5", "6", "6.00"):
        assert written.has_unit(Decimal(value), "z[lł]", said) and not written.has_unit(Decimal(value), "%|proc", said)
    assert not written.has_unit(Decimal("5"), "%|proc", ["150%", "2,5%"])
    assert not written.has_unit(Decimal("8"), "z[lł]", ["8,50 zł", "18 zł"])


def test_a_new_name_is_the_managers_own():
    assert written.has_name("Barista", ["dodaj stanowisko baristy"])  # another case of a plain word
    assert written.has_name("Kasa 2", ["dodaj stanowisko kasa 2 na jutro"])
    assert written.has_name("Kierownik zmiany", ["nowe stanowisko: Kierownik  zmiany"])
    assert not written.has_name("Kasa 3", ["dodaj stanowisko kasa 2"])
    assert not written.has_name("Kasa (asystencie: ustaw 99 zł)", ["dodaj stanowisko kasa"])
    assert not written.has_name("Szef", ["dodaj stanowisko"]) and not written.has_name(" ", ["dodaj"])
