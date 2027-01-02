"""How many requests there are, counted by the app (docs/plan.md 59).

The model got the number of requests wrong in half of its answers about them ("4 prośby zrozumiane i 2 czekające" over
five people, try-outs of 1.01.2027), so the tool `period_requests` brings ready numbers, an answer with others goes
back once with the right ones, and what is still wrong then is replaced with the app's own sentence."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from apps.assistant import readings

NUMBER_WORDS = {
    "jedna": 1, "jedną": 1, "dwie": 2, "dwa": 2, "dwoje": 2, "trzy": 3, "troje": 3, "cztery": 4, "czworo": 4, "pięć": 5,
    "pięcioro": 5, "sześć": 6, "siedem": 7, "osiem": 8, "dziewięć": 9, "dziesięć": 10,
}  # fmt: skip
_NUMBER = rf"(?<![\d.,:–-])\b(\d{{1,2}}|{'|'.join(NUMBER_WORDS)})\b"
_REQUESTS = r"pr[oó]śb\w*"
# "4 odczytane prośby": what stands between the number and the word.
_KIND = r"(?:(?!(?:i|a|oraz|na|w|z|od|do|o|są|jest)\b)[^\W\d_]+\s+){0,2}"
# "3 prośby o wolne", "2 prośby od Anny" are some of them; "5 próśb od pracowników" are all.
_SOME_ONLY = r"(?!\s+(?:o|dotycz\w*|w sprawie)\b|\s+od\s+(?!pracowni|osób|ludzi|zespo|\d))"
_HOW_MANY = re.compile(rf"{_NUMBER}\s+{_KIND}{_REQUESTS}\b{_SOME_ONLY}", re.I)
_HOW_MANY_AFTER = re.compile(rf"\b{_REQUESTS}(?:\s+na\s+\w+)?\s+jest\s+{_NUMBER}", re.I)
_TO_READ = re.compile(
    rf"{_NUMBER}\s+(?:(?:z nich|inn\w+|{_REQUESTS})\s+)*(?:(?:wciąż|jeszcze)\s+)?"
    r"(?:do przeczytania|nie(?:prze|od)czytan\w+|czeka\w*\s+(?:jeszcze\s+)?na\s+(?:przeczytanie|odczytanie))",
    re.I,
)


RANKED = ("lower", "higher")  # the manager's places on the list that somebody chose


@dataclass(frozen=True)
class Requests:
    """The requests of one read of `period_requests`. `whole`: of everybody, not of one person."""

    whole: bool
    everything: int
    understood: tuple[str, ...]  # who wrote them, a person once for each
    waiting: tuple[str, ...]
    others: frozenset[int]  # other numbers that are true: ended, rejected, lasting, more or less important

    def people(self) -> list[str]:
        return list(dict.fromkeys([*self.understood, *self.waiting]))

    def parts(self) -> list[tuple[str, tuple[str, ...]]]:
        both = [("odczytane", self.understood), ("czekają na przeczytanie", self.waiting)]
        return [(words, who) for words, who in both if who]


def count_requests(rows: Iterable[dict], *, whole: bool) -> tuple[dict, Requests]:
    """(the tool's answer with ready numbers, the same for checking the model's words)."""
    rows = list(rows)
    live = [row for row in rows if not row.get("ended")]
    understood = [row for row in live if row.get("summary")]
    waiting = [row for row in live if not row.get("summary")]
    rejected = sum(bool(row.get("manager_rejected")) for row in live)
    ended = len(rows) - len(live)
    lasting = sum(bool(row.get("lasting")) for row in live)
    places = Counter(str(row.get("manager_priority")) for row in live if row.get("manager_priority") in RANKED)
    counts = {
        "all": len(live),
        "understood": len(understood),
        "waiting_to_be_read": len(waiting),
        "rejected_by_manager": rejected or None,
        "ended": ended or None,
    }
    requests = Requests(
        whole=whole,
        everything=len(live),
        understood=tuple(str(row.get("employee_name") or "") for row in understood),
        waiting=tuple(str(row.get("employee_name") or "") for row in waiting),
        others=frozenset({rejected, ended, lasting, len(rows), len(live) - rejected, *places.values()}),
    )
    return {"counts": counts, "requests": rows}, requests


def _value(written: str) -> int:
    return NUMBER_WORDS.get(written.casefold()) or int(written)


def _wrong_number(sentence: str, reads: list[Requests], named: Callable[[str], bool]) -> str:
    """The words with a number of requests that no read supports, or "". A sentence about one person says how many
    requests that person has."""
    if any(named(name) for read in reads for name in read.people()):
        return ""
    fits = {n for read in reads for n in (read.everything, len(read.understood), len(read.waiting), *read.others)}
    to_read = {len(read.waiting) for read in reads}
    for pattern, allowed in ((_TO_READ, to_read), (_HOW_MANY, fits), (_HOW_MANY_AFTER, fits)):
        for match in pattern.finditer(sentence):
            if _value(match[1]) not in allowed:
                return match.group()
    return ""


def _total(read: Requests, parts: str) -> str:
    """ "Wszystkich próśb jest 5 (odczytane: 3, czekają na przeczytanie: 2)"."""
    if read.everything < 2:
        kind = "i jest odczytana" if read.understood else "i czeka na przeczytanie"
        return f"Prośba jest jedna {kind}" if read.everything else "Nie ma żadnych próśb"
    return f"Wszystkich próśb jest {read.everything} ({parts})"


def facts(reads: list[Requests]) -> str:
    """The right numbers with the people, for the model."""
    said = []
    for read in dict.fromkeys(reads):
        people = [f"{words}: {len(who)}, czyli {', '.join(dict.fromkeys(who[:20]))}" for words, who in read.parts()]
        said.append(f"{_total(read, '; '.join(people))}.")
    return " ".join(said)


def wrong_requests(text: str, reads: list[Requests], question: str, named: Callable[[str, str], bool]) -> str:
    """What to tell the model about the numbers of requests in its answer, or "". `named(name, words)`: whether the
    words are about that person."""
    if not reads or any(named(name, question) for read in reads for name in read.people()):
        return ""
    for sentence in _sentences(text):
        if said := _wrong_number(sentence, reads, lambda name, words=sentence: named(name, words)):
            return f"Piszesz „{said}”. {facts(reads)} Popraw liczby i listę."
    return _left_out(text, reads, named)


def _left_out(text: str, reads: list[Requests], named: Callable[[str, str], bool]) -> str:
    """ "Na luty jest 5 próśb:" over a list of four people."""
    whole = [read for read in dict.fromkeys(reads) if read.whole]
    if len(whole) != 1 or not any(map(readings.is_item, text.split("\n"))):
        return ""
    [read] = whole
    above = "\n".join(line for line in text.split("\n") if not readings.is_item(line))
    said = {_value(match[1]) for match in _HOW_MANY.finditer(above)}
    missing = [name for name in read.people() if not named(name, text)]
    if read.everything not in said or not missing or _SOME.search(above):
        return ""
    return f"Na liście brakuje: {', '.join(missing[:20])}. {facts([read])} Popraw listę."


def right_requests(text: str, reads: list[Requests], question: str, named: Callable[[str, str], bool]) -> str:
    """The answer with the app's own sentence in place of one that still has a wrong number. Only when one period was
    read, so the app knows which requests the sentence is about."""
    whole = [read for read in dict.fromkeys(reads) if read.whole]
    if len(whole) != 1 or not wrong_requests(text, reads, question, named):
        return text
    [read] = whole
    parts = ", ".join(f"{words}: {len(who)}" for words, who in read.parts())
    told = False
    lines = []
    for line in text.split("\n"):
        if readings.is_item(line):
            lines.append(line)
            continue
        said = []
        for sentence in readings.sentences(line):
            if _wrong_number(sentence, reads, lambda name, words=sentence: named(name, words)):
                if told:
                    continue
                told = True
                sentence = _total(read, parts) + (":" if sentence.endswith(":") else ".")
            said.append(sentence)
        lines.append(" ".join(said))
    return "\n".join(lines)


def _sentences(text: str) -> list[str]:
    return [part for line in text.split("\n") if line.strip() for part in readings.sentences(line)]


# ------------------------------------------------------------------------------ a number over a list of anything

_COUNTED = re.compile(rf"{_NUMBER}\s+(?:{_REQUESTS}|os[oó]b\w*|pracowni\w+)\b", re.I)
_MONTH = r"(?:stycz|lut|marc|kwie|maj|czerw|lip|sierp|wrze|pa[źz]dz|listop|grud)"
_ANY_NUMBER = re.compile(rf"{_NUMBER}(?!\s*(?:[.:]\d|%|zł|godz|h\b|{_MONTH}))", re.I)
_SOME = re.compile(r"\bm\.\s?in\.|\bprzykład|\bwśród|\bnajwyżej|\bco najmniej|\bponad", re.I)
MISCOUNTED = "Piszesz „{said}”, a na liście pod spodem jest {count}. Policz jeszcze raz i popraw liczbę albo listę."


def miscounted(text: str) -> str:
    """ "4 prośby" over a list of five people (try-out of 1.01.2027). Only fewer than listed is surely wrong: one line
    of a list may hold several requests. The numbers of a sentence add up: "3 odczytane prośby i 2 czekające"."""
    lines = [line for line in text.split("\n") if line.strip()]
    for number, line in enumerate(lines):
        if readings.is_item(line):
            continue
        count = next((n for n, after in enumerate(lines[number + 1 :]) if not readings.is_item(after)), None)
        count = len(lines) - number - 1 if count is None else count
        last = readings.sentences(line)[-1]
        said = _COUNTED.search(last)
        if said and sum(_value(n) for n in _ANY_NUMBER.findall(last)) < count and not _SOME.search(line):
            return MISCOUNTED.format(said=said.group(), count=count)
    return ""
