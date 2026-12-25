"""Polish alphabetical order. The database compares characters by their codes, which puts "Łuczak" and "Ćwikła" after
"Zieliński", where a manager looking for them in a long list does not look."""

import unicodedata

_LETTERS = {letter: chr(0xE000 + place) for place, letter in enumerate("aąbcćdeęfghijklłmnńoópqrsśtuvwxyzźż")}


def polish_order(text: str) -> str:
    """A sort key: Lis, Łuczak, Malinowska. Letters of other languages go with the plain ones (é with e)."""
    letters = (ch if ch in _LETTERS else unicodedata.normalize("NFKD", ch)[0] for ch in text.casefold())
    return "".join(_LETTERS.get(ch, ch) for ch in letters)


def by_surname(user) -> tuple[str, str]:
    return polish_order(user.last_name), polish_order(user.first_name)
