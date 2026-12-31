"""Whether a value of a plan stands in what its author wrote (docs/plan.md 93).

A change of money or of somebody's rights takes its amount, its person and its position only from the words of the
manager who wrote. A model that read somebody else's text (a planted "ustaw Ewie 100 zł") then has nothing to build
such a change from: the app finds no "100" and no "Ewie" in the manager's own messages and asks instead of proposing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal, InvalidOperation

from apps.tenancy.people_list import fold

_NUMBER = re.compile(r"(?<![\w.,:/-])(\d{1,5})(?:[.,](\d{1,2}))?(?![\d:/-]|[.,]\d)")
_WORD = re.compile(r"[^\W\d_]+")
_VOWELS = "aeiouy"
# "Marek" → "Marka", "Paweł" → "Pawła", "Aleksander" → "Aleksandra": the e goes away.
_FLEETING = ("ek", "el", "ec", "er")
# What Polish adds to a name that ends in a consonant ("Nowak": "Nowaka", "Nowakowi") and to one that ends in a vowel,
# once the vowel is off ("Ewa": "Ewie", "Kowalska": "Kowalskiej", "Wiśniewski": "Wiśniewskiego"). Folded, so "ę" is "e".
_AFTER_CONSONANT = ("", "a", "u", "owi", "em", "iem", "ie", "y", "i", "e", "owie", "ow", "om", "ami", "ach")
_AFTER_VOWEL = (
    "", "a", "y", "i", "e", "ie", "o", "u", "ej", "iej", "ego", "iego", "emu", "iemu", "im", "ym", "om", "ami", "ach",
    "owi",
)  # fmt: skip
# The last consonant changes before the ending: "Marta" → "Marcie", "Monika" → "Monice", "Olga" → "Oldze".
_CHANGED = (("t", "cie"), ("d", "dzie"), ("k", "ce"), ("g", "dze"), ("r", "rze"), ("ch", "sze"))


def amounts(texts: Iterable[str]) -> set[Decimal]:
    """Every number written with digits ("34", "34,50", "34.5 zł"); hours ("12:00"), dates ("01.02.2027", "1-3") and
    parts of longer numbers are not amounts."""
    found: set[Decimal] = set()
    for text in texts:
        for whole, part in _NUMBER.findall(text or ""):
            try:
                found.add(Decimal(f"{whole}.{part}" if part else whole))
            except InvalidOperation:  # pragma: no cover  (the pattern only lets digits in)
                continue
    return found


def has_amount(value: Decimal, texts: Iterable[str]) -> bool:
    return any(value == written for written in amounts(texts))


_UNIT = r"(?<![\w.,:/-]){value}\s*(?:{unit})"


def has_unit(value: Decimal, unit: str, texts: Iterable[str]) -> bool:
    """The number stands right before its unit: `has_unit(50, "%|proc", …)` for "50%" and "50 procent",
    `has_unit(8, "z[lł]", …)` for "8 zł" and "8,00 złotych"."""
    whole, _, part = f"{value.normalize():f}".partition(".")
    number = re.escape(whole) + (rf"[.,]{re.escape(part)}0?" if part else r"(?:[.,]0{1,2})?")
    pattern = re.compile(_UNIT.format(value=number, unit=unit), re.I)
    return any(pattern.search(text or "") for text in texts)


_HOUR = re.compile(r"(?<![\d.,])(\d{1,2})(?:[:.](\d{2}))?(?![\d,])")


def has_hour(hour: int, minute: int, texts: Iterable[str]) -> bool:
    """The hour is written: "22", "22:00", "22.00", "6:30"."""
    return any(
        (int(h), int(m or 0)) == (hour, minute) for text in texts for h, m in _HOUR.findall(text or "") if int(h) < 24
    )


_PAY = re.compile(
    r"\bstawk|\bdodat(?:ek|k)|\bpodwy[zż]|\bobni[zż]|\bzarabia|\bp[lł]ac|\bwynagrodz|\bz[lł]\b|\bz[lł]ot", re.I
)


def about_pay(text: str) -> bool:
    """The message itself speaks of pay or gives a number: a rate proposed for any other message ("jakie prośby są na
    luty?") is not this person's wish at all, wherever the model took it from."""
    return bool(_PAY.search(text or "") or amounts([text]))


def _forms(word: str) -> set[str]:
    """The cases of a folded first name or surname: "ewa" → "ewie", "ewy"…; "marek" → "marka", "markowi"…"""
    if len(word) <= 1:
        return set()
    if word[-1] not in _VOWELS:
        forms = {word + ending for ending in _AFTER_CONSONANT}
        if len(word) >= 5 and word.endswith(_FLEETING):
            forms |= {word[:-2] + word[-1] + ending for ending in _AFTER_CONSONANT}
        return forms
    base = word[:-1]
    forms = {word} | {base + ending for ending in _AFTER_VOWEL}
    for last, changed in _CHANGED:
        if base.endswith(last):
            forms.add(base[: -len(last)] + changed)
    return forms


def _stem(word: str) -> str:
    """The part of a folded common word that stays in its cases and its plural: "sprzedawca" → "sprzedaw"
    ("sprzedawcom"), "kierownik" → "kierowni" ("kierownicy"), "piekarz" → "piekar" ("piekarze")."""
    if len(word) <= 3:
        return word
    if word[-1] in _VOWELS:
        return word[:-1] if len(word) <= 4 else word[: max(3, len(word) - 2)]
    return word[:-1] if len(word) >= 6 else word


def _words(texts: Iterable[str]) -> set[str]:
    return {fold(word) for text in texts for word in _WORD.findall(text or "")}


def names_person(label: str, texts: Iterable[str]) -> bool:
    """The texts name the person: their first name or their surname is there, in any case ("Ewie", "Nowakowi").
    `label`: the name as on the list of people ("Ewa Nowak", "Ewa Nowak (2)")."""
    said = _words(texts)
    return any(_forms(fold(word)) & said for word in _WORD.findall(re.sub(r"\(\d+\)", " ", label)))


def names_thing(name: str, texts: Iterable[str]) -> bool:
    """The texts name the position: every word of its name is there, in any case or in the plural ("kierownikom
    zmiany", "sprzedawcy")."""
    said = _words(texts)
    stems = [_stem(fold(word)) for word in _WORD.findall(name) if len(word) > 1]
    # A declined word is at most a few letters longer than its stem.
    return bool(stems) and all(any(w.startswith(stem) and len(w) <= len(stem) + 5 for w in said) for stem in stems)


def names_place(name: str, texts: Iterable[str], apart_from: str = "") -> bool:
    """The texts name the location: a word of its name stands there in any case ("w Bibicach", "na Rynku", "z Dworca"),
    not counting the words the name shares with `apart_from`, the chat's own location ("Piekarnia Rynek" next to
    "Piekarnia Dworzec"). A name without such a word ("Lokal 2") must stand there whole ("w lokalu 2")."""
    shared = {fold(word) for word in _WORD.findall(apart_from)}
    own = [word for word in map(fold, _WORD.findall(name)) if len(word) > 2 and word not in shared]
    if not own:
        # Its words in their order, each in any case, numbers as they are: "w lokalu 2".
        parts = [
            re.escape(part) if part.isdigit() else re.escape(part[: max(3, len(part) - 3)]) + r"\w{0,6}"
            for part in re.findall(r"[^\W_]+", fold(name))
        ]
        pattern = re.compile(r"(?<!\w)" + r"\W+".join(parts) + r"(?!\w)") if parts else None
        return bool(pattern) and any(pattern.search(fold(text or "")) for text in texts)
    said = _words(texts)
    # Place names lose more of their end than other words: "Rynek" → "Rynku", "Dworzec" → "Dworca".
    stems = [(word[: max(3, len(word) - 3)], len(word) + 4) for word in own]
    return any(w.startswith(stem) and len(w) <= longest for stem, longest in stems for w in said)


_PLAIN_NAME = re.compile(r"[^\W\d_]+(?:[ -][^\W\d_]+)*")


def has_name(name: str, texts: Iterable[str]) -> bool:
    """A new name is the manager's own: it stands in the texts as it is ("Kasa 2"), or, a name of letters only, in
    another case ("dodaj stanowisko baristy" for "Barista")."""
    plain = " ".join(fold(name).split())
    if not plain:
        return False
    if any(plain in " ".join(fold(text or "").split()) for text in texts):
        return True
    return bool(_PLAIN_NAME.fullmatch(name.strip())) and names_thing(name, texts)
