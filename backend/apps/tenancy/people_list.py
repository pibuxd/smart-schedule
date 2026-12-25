"""Lists of people to invite: reading a file (CSV, XLSX, PDF, plain text), finding people in it without a language
model, and hiding phone numbers from the assistant.

The manager either pastes a list or sends a file ("Zaproś kilka osób" in "Pracownicy"), or gives the file to the
assistant in the chat. This module only reads; `invitations.check_people` / `invite_people` decide who can be invited.
Nothing is stored here: the file is read in memory and dropped.
"""

from __future__ import annotations

import csv
import io
import re
import time
import unicodedata
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import islice
from xml.etree import ElementTree

from ninja.errors import HttpError

MAX_FILE_BYTES = 2 * 1024 * 1024
# Characters of text kept from one file or paste, and lines (rows) read from it.
MAX_TEXT = 40_000
MAX_LINES = 400
MAX_ROW = 1_000  # characters: a longer row is a page of text, not a person
MAX_PDF_PAGES = 30
# What one packed page of a PDF may unpack to: bytes, and words of its drawing language (the library keeps them all).
MAX_PDF_STREAM = 10 * 1024 * 1024
MAX_PDF_TOKENS = 200_000
# A normal list takes under a second; a page made to be slow takes about one, and there can be 30 of them.
MAX_PDF_SECONDS = 8
# Bytes of one XML part of an .xlsx read after unpacking (a small file can unpack to gigabytes).
MAX_XLSX_PART = 20 * 1024 * 1024
# XML elements of one row (or one shared text) kept in memory at a time; the widest sheet has 16,384 columns.
MAX_XLSX_ELEMENTS = 100_000
# The cells of a sheet, together: one long shared text may stand in thousands of them.
MAX_XLSX_TEXT = 200_000

UNREADABLE = "Nie umiem przeczytać tego pliku. Wgraj CSV, XLSX albo PDF albo wklej listę."
TOO_BIG = "Plik jest za duży. Najwyżej 2 MB: podziel listę na mniejsze części."
OLD_EXCEL = "To stary plik Excela (.xls). Zapisz go jako .xlsx albo CSV i wgraj jeszcze raz."
LOCKED_XLSX = "Ten plik Excela jest zabezpieczony hasłem. Zdejmij hasło albo wgraj CSV."
INCOMPLETE = "Lista przekracza limit odczytu. Podziel ją na mniejsze pliki i wyślij ponownie."
SCANNED_PDF = "W tym PDF-ie nie ma tekstu, pewnie to skan. Wgraj CSV albo XLSX albo wklej listę."
LOCKED_PDF = "Ten PDF jest zabezpieczony hasłem. Zdejmij hasło albo wgraj CSV."

# --------------------------------------------------------------------------------------------- reading a file


def file_lines(name: str, data: bytes) -> list[list[str]]:
    """The file's rows as lists of cells (one cell when the line has no column separator). Raises HttpError(400)."""
    if len(data) > MAX_FILE_BYTES:
        raise HttpError(400, TOO_BIG)
    suffix = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if data.startswith(b"%PDF") or suffix == "pdf":
        return text_lines(_pdf_text(data))
    if data.startswith(b"PK\x03\x04"):
        if suffix in ("xlsx", "xlsm", "") or not suffix:
            return _xlsx_rows(data)
        raise HttpError(400, UNREADABLE)
    if suffix in ("xls",) or data.startswith(b"\xd0\xcf\x11\xe0"):
        # Excel keeps an .xlsx with a password in the container of the old .xls.
        raise HttpError(400, LOCKED_XLSX if suffix in ("xlsx", "xlsm") else OLD_EXCEL)
    if suffix not in ("csv", "txt", "tsv", ""):
        raise HttpError(400, UNREADABLE)
    if b"\x00" in data:
        raise HttpError(400, UNREADABLE)
    return text_lines(decode(data))


def decode(data: bytes) -> str:
    """UTF-8 (with or without BOM), else Windows-1250: Polish Excel saves CSV that way."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1250", errors="replace")


SEPARATORS = ("\t", ";", "|", ",")


def text_lines(text: str) -> list[list[str]]:
    """Rows of a pasted list or a text file. Columns are split by the separator most lines share (tab, semicolon,
    vertical bar or comma); a list without one gives one cell per line."""
    if len(text) > MAX_TEXT:
        raise HttpError(400, INCOMPLETE)
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > MAX_LINES:
        raise HttpError(400, INCOMPLETE)
    if not lines:
        return []
    sample = lines[:30]
    separator = next((sep for sep in SEPARATORS if sum(sep in line for line in sample) * 2 >= len(sample)), None)
    if separator is None:
        return [[line.strip()] for line in lines]
    rows = []
    for line in lines:
        try:
            cells = next(csv.reader([line], delimiter=separator))
        except csv.Error:
            cells = line.split(separator)
        rows.append([cell.strip() for cell in cells])
    return rows


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader, apply_configuration

    limits = {"zlib_maximum_output_length": MAX_PDF_STREAM, "stream_parsing_work_maximum_count": MAX_PDF_TOKENS}
    try:
        with apply_configuration(**limits):
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted and not reader.decrypt(""):
                raise HttpError(400, LOCKED_PDF)
            parts = []
            if len(reader.pages) > MAX_PDF_PAGES:
                raise HttpError(400, INCOMPLETE)
            started = time.monotonic()
            for page in reader.pages:
                parts.append(page.extract_text() or "")
                if sum(map(len, parts)) > MAX_TEXT or time.monotonic() - started > MAX_PDF_SECONDS:
                    raise HttpError(400, INCOMPLETE)
    except HttpError:
        raise
    except Exception as exc:  # the library fails in many ways on a damaged file or an unknown kind of protection
        raise HttpError(400, "Nie udało się przeczytać tego PDF-a. Wgraj CSV albo XLSX albo wklej listę.") from exc
    text = "\n".join(parts).replace("\x00", "")
    if not text.strip():
        raise HttpError(400, SCANNED_PDF)
    return text


def _elements(book: zipfile.ZipFile, part: str, name: str) -> Iterator[ElementTree.Element]:
    """The part's elements called `name`, one at a time, each forgotten after use: a few kilobytes can unpack to
    millions of elements, which kept together would take the server's whole memory. Nothing when there is no such
    part."""
    try:
        with book.open(part) as stream:
            raw = stream.read(MAX_XLSX_PART + 1)
    except KeyError:
        return
    if len(raw) > MAX_XLSX_PART:
        raise HttpError(400, TOO_BIG)
    # Spreadsheet parts are UTF-8 and never declare a DTD; refusing one (and UTF-16, which would hide it from this
    # check) rules out entity tricks in a crafted file.
    if b"\x00" in raw or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise HttpError(400, UNREADABLE)
    around: list[tuple[ElementTree.Element, int]] = []  # open elements, each with how many were kept with it
    kept = 0
    for event, element in ElementTree.iterparse(io.BytesIO(raw), events=("start", "end")):  # noqa: S314  # no DTD
        if event == "start":
            kept += 1
            if kept > MAX_XLSX_ELEMENTS:
                raise HttpError(400, TOO_BIG)
            around.append((element, kept))
            continue
        around.pop()
        if element.tag.rpartition("}")[2] == name:
            yield element
            if around:
                parent, kept = around[-1]
                parent.clear()


def _column(ref: str) -> int:
    """ "C7" → 2."""
    number = 0
    for char in ref:
        if not char.isalpha():
            break
        number = number * 26 + (ord(char.upper()) - 64)
    return max(number - 1, 0)


def _xlsx_rows(data: bytes) -> list[list[str]]:
    """The first sheet of an .xlsx file, read with the standard library (cells as text, no formulas)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            return _first_sheet(book)
    except HttpError:
        raise
    except Exception as exc:  # damaged, cut or with a password: `zipfile`, `zlib` and the XML parser fail in many ways
        raise HttpError(400, UNREADABLE) from exc


def _first_sheet(book: zipfile.ZipFile) -> list[list[str]]:
    sheets = sorted(
        (n for n in book.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
        key=lambda n: int(re.sub(r"\D", "", n.rsplit("/", 1)[-1]) or 0),
    )
    if not sheets:
        raise HttpError(400, UNREADABLE)
    shared = [
        "".join(t.text or "" for t in item.iterfind(".//{*}t"))
        for item in _elements(book, "xl/sharedStrings.xml", "si")
    ]
    rows: list[list[str]] = []
    letters = 0
    for row in _elements(book, sheets[0], "row"):
        cells: dict[int, str] = {}
        for position, cell in enumerate(row.iterfind("{*}c")):
            kind = cell.get("t", "n")
            if kind == "inlineStr":
                value = "".join(t.text or "" for t in cell.iterfind(".//{*}t"))
            else:
                found = cell.find("{*}v")
                value = found.text or "" if found is not None else ""
                if kind == "s" and value.isdigit():
                    index = int(value)
                    value = shared[index] if index < len(shared) else ""
                elif kind == "n" and re.fullmatch(r"\d+\.0+", value):
                    value = value.split(".")[0]  # 512345678.0 → 512345678
            letters += len(value)
            if letters > MAX_XLSX_TEXT:
                raise HttpError(400, INCOMPLETE)
            column = _column(cell.get("r", "")) if cell.get("r") else position
            if value.strip() and column >= 50:
                raise HttpError(400, INCOMPLETE)
            if value.strip():
                cells[column] = value.strip()
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
        if len(rows) > MAX_LINES:
            raise HttpError(400, INCOMPLETE)
    return rows


def as_text(rows: list[list[str]]) -> str:
    """Rows as plain lines for the assistant: cells joined with " | "."""
    text = "\n".join(" | ".join(cell for cell in row) for row in rows)
    if len(text) > MAX_TEXT:
        raise HttpError(400, INCOMPLETE)
    return text


# ------------------------------------------------------------------------------------------- phone numbers

# 7 digits or more, optionally with +, 00, spaces (also non-breaking), dashes, dots or brackets between them, on one
# line. `number_spans` finds the number itself in it (a date or an amount may stand right next to it).
PHONE_LIKE = re.compile(r"(?<![\w+])(?:\+|00)?\(?\d(?:[ \t\u00a0\-./()]{0,2}\d){6,}(?![\w])")
MAX_PHONE_DIGITS = 15
# So many groups of digits are looked at when a number is searched in a run, so a line of a thousand numbers takes a
# second, not minutes.
_GROUPS_AHEAD = 20


# A group of digits inside a PHONE_LIKE match.
_DIGITS = re.compile(r"\d+")


# "12.12.2026 600 100 200": the day before a number.
_LEADING_DATE = re.compile(
    r"(?:0?[1-9]|[12]\d|3[01])[./](?:0?[1-9]|1[0-2])(?:[./](?:19|20)\d{2})?[ \t\u00a0\-]+(?=[+(\d])"
)


@dataclass(frozen=True)
class NumberSpan:
    """Where one identifying number stands in a text: `phone` (also a mistyped one) or another long number (PESEL)."""

    start: int
    end: int
    raw: str
    phone: bool


def is_calendar(raw: str) -> bool:
    """Days, dates and hours that only look like a phone number: "10.02-14.02", "8.00-16.00", "8 9 10 11 12".
    Every group is a day, a month or an hour (at most 31), a year, or minutes after a dot ("6.45"). A Polish mobile
    number written in pairs starts with a pair above 31 ("60 01 00 20 1"), so it never fits."""
    if raw.lstrip().startswith("+"):
        return False
    groups = list(_DIGITS.finditer(raw))
    for n, group in enumerate(groups):
        text, value = group.group(), int(group.group())
        if len(text) == 4 and text[:2] in ("19", "20"):
            continue
        after_dot = n > 0 and raw[groups[n - 1].end() : group.start()] == "."
        if len(text) > 2 or (value > 31 and not (after_dot and len(text) == 2 and value <= 59)):
            return False
    return len(groups) > 1


def _number_in(text: str, start: int, groups: list[re.Match]) -> tuple[int, int] | None:
    """The longest phone number that can be read from the groups (the first of those), as its start and end."""
    # A number with its country code starts at the "+": what follows may only be cut off its end.
    coded = text[start : groups[0].end()].lstrip("(").startswith(("+", "00"))
    for size in range(min(len(groups) - 1, MAX_PHONE_DIGITS), 0, -1):
        for n in range(1 if coded else len(groups) - size + 1):
            first = start if n == 0 else groups[n].start()
            last = groups[n + size - 1].end()
            digits = sum(len(g.group()) for g in groups[n : n + size])
            if 7 <= digits <= MAX_PHONE_DIGITS and _e164(text[first:last]) is not None:
                return first, last
    return None


def number_spans(text: str) -> list[NumberSpan]:
    """Every phone-like number of a text, without what only stands next to it: in "1. 600 100 200 30 zł" only
    "600 100 200" is the phone. Dates, hours and lists of days are no numbers."""
    spans: list[NumberSpan] = []

    def add(start: int, end: int, phone: bool) -> None:
        spans.append(NumberSpan(start, end, text[start:end], phone))

    def split(start: int, end: int) -> None:
        """Read the run from its start: the best number among the groups ahead, then go on behind it."""
        while True:
            groups = list(islice(_DIGITS.finditer(text, start, end), _GROUPS_AHEAD + 1))
            whole = len(groups) <= _GROUPS_AHEAD
            groups = groups[:_GROUPS_AHEAD]
            stop = end if whole else groups[-1].end()
            raw = text[start:stop]
            if whole and sum(len(g.group()) for g in groups) < 7:
                return
            if is_calendar(raw):
                if whole:
                    return
                start = groups[-MAX_PHONE_DIGITS].start()
                continue
            if _e164(raw) is not None:
                add(start, stop, True)
            elif leading := _LEADING_DATE.match(raw):
                stop = start + leading.end()
            elif found := _number_in(text, start, groups):
                split(start, found[0])
                add(*found, True)
                stop = found[1]
            elif whole:
                # One unbroken run of 10 digits or more without "+" is a PESEL or an account, not a mistyped phone.
                unbroken = len(groups) == 1 and len(groups[0].group()) >= 10 and raw.strip()[0] not in "+0"
                return add(start, stop, not unbroken)
            else:  # no number starts in the first groups; one may start in the last ones
                stop = groups[-MAX_PHONE_DIGITS].start()
                if not is_calendar(text[start:stop]):
                    add(start, stop, True)
            start = stop

    for match in PHONE_LIKE.finditer(text):
        split(match.start(), match.end())
    return spans


def replace_numbers(text: str, replacement) -> str:
    """Text with every number of `number_spans` replaced by `replacement(span)`."""
    out, at = [], 0
    for span in number_spans(text):
        out += [text[at : span.start], replacement(span)]
        at = span.end
    return "".join([*out, text[at:]])


def phone_spans(text: str) -> list[NumberSpan]:
    return [span for span in number_spans(text) if span.phone]


def _e164(raw: str, region: str = "PL") -> str | None:
    from django.core.exceptions import ValidationError

    from apps.accounts.models import normalize_phone

    try:
        return normalize_phone(raw, region=region)
    except ValidationError:
        return None


def count_planned_file_numbers(text: str, invites: list[dict]) -> int:
    file_numbers = {_e164(span.raw) for span in phone_spans(text)}
    return len(file_numbers.intersection(invite["phone"] for invite in invites))


def is_phone(raw: str, region: str = "PL") -> bool:
    return _e164(raw, region) is not None


def without_numbers(text: str) -> str:
    """Text with every phone-like number replaced by "[numer]" (earlier messages the assistant reads again)."""
    return replace_numbers(text, lambda span: "[numer]")


def _number_key(raw: str) -> str:
    """ "600-100-200", "600 100 200" and "+48 600100200" are one number (one mark for the model); "+380 501 234 567"
    is another one."""
    return _e164(raw) or re.sub(r"\D", "", raw)


class PhoneMask:
    """Replaces every phone-like number with a mark ([TEL1], [TEL2]…) before text goes to the assistant: the model
    never sees a number, and the numbers in its answer can only be ones from the manager's own text."""

    def __init__(self) -> None:
        self.numbers: dict[str, str] = {}
        self._marks: dict[str, str] = {}  # _number_key → mark
        # Marks first seen in a file, not in the manager's own words (hide the message first).
        self.from_file: set[str] = set()

    def hide(self, text: str, *, file: bool = False) -> str:
        def mark(span: NumberSpan) -> str:
            if not span.phone:
                return "[numer]"  # a PESEL is nobody's phone: no mark to invite with
            raw = span.raw
            key = _number_key(raw)
            token = self._marks.get(key)
            if token is None:
                token = f"TEL{len(self.numbers) + 1}"
                self.numbers[token] = raw
                self._marks[key] = token
                if file:
                    self.from_file.add(token)
            return f"[{token}]"

        return replace_numbers(text, mark)

    @staticmethod
    def _token(mark: str) -> str:
        return re.sub(r"[\s\[\]]", "", mark or "").upper()

    def number(self, mark: str) -> str | None:
        """The number behind "[TEL3]" (also "TEL3", "tel 3"); None for anything else."""
        return self.numbers.get(self._token(mark))

    def only_in_file(self, mark: str) -> bool:
        """The number comes from the file alone: the manager did not write it."""
        return self._token(mark) in self.from_file


# ------------------------------------------------------------------------------- finding people without a model


@dataclass
class Listed:
    """One person found in a list. Ids are of the given positions and locations; `phone` is as written."""

    first_name: str = ""
    last_name: str = ""
    phone: str = ""
    position_ids: list = field(default_factory=list)
    location_id: object = None
    # Positions named in the list that the location does not have.
    unknown_positions: list[str] = field(default_factory=list)


def fold(text: str) -> str:
    """Lower case without Polish letters, for comparing names ("Kasa" = "kasa", "Wieliczka" = "wieliczka")."""
    text = text.replace("ł", "l").replace("Ł", "L")
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)).strip()


HEADERS = {
    "full": ("imie i nazwisko", "nazwisko i imie", "pracownik", "osoba", "imiona i nazwisko", "name", "full name"),
    "first": ("imie", "imiona", "first name"),
    "last": ("nazwisko", "last name", "surname"),
    "phone": ("telefon", "tel", "tel.", "nr tel", "nr tel.", "nr telefonu", "numer", "numer telefonu", "komorka",
              "phone", "mobile", "kontakt"),
    "positions": ("stanowisko", "stanowiska", "funkcja", "position", "stanowisko pracy"),
    "location": ("lokal", "sklep", "punkt", "placowka", "oddzial", "location", "lokalizacja", "piekarnia"),
}  # fmt: skip


def _header(row: list[str]) -> dict[str, int] | None:
    """Column numbers by meaning, when the row is a header ("Imię;Nazwisko;Telefon…")."""
    if phone_spans(" ".join(row)):
        return None
    columns: dict[str, int] = {}
    for index, cell in enumerate(row):
        name = fold(cell).rstrip(":")
        for meaning, words in HEADERS.items():
            if name in words and meaning not in columns:
                columns[meaning] = index
                if meaning == "full" and name.startswith("nazwisko"):
                    columns["last_first"] = index
                break
    return columns if len(columns) >= 2 or "phone" in columns else None


def _find_names(text: str, known: dict[str, object]) -> tuple[list[object], str]:
    """Known names (positions or locations) in `text`, longest first, and the text without them."""
    found = []
    for name in sorted(known, key=len, reverse=True):
        pattern = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)
        if pattern.search(text):
            found.append(known[name])
            text = pattern.sub(" ", text)
    return found, text


def _with_short_names(known: dict[str, object]) -> dict[str, object]:
    """Names plus the words that only one of them has ("Piekarnia Wieliczka" is also "Wieliczka" when no other
    location has that word), so a row may name a location the way people say it."""
    words: dict[str, set] = {}
    for name, value in known.items():
        for word in NAME_WORD.findall(name):
            if len(word) >= 4:
                words.setdefault(word, set()).add(value)
    short = {word: values.pop() for word, values in words.items() if len(values) == 1}
    return {**short, **known}


def _split_list(cell: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,/;+&\n]| i | oraz ", cell) if part.strip()]


EMAIL = re.compile(r"\S+@\S+")
ROW_NUMBER = re.compile(r"^\s*\d{1,3}\s*[.)]?\s+")
NAME_WORD = re.compile(r"[^\W\d_][^\W\d_'’\-.]*(?:[-'’][^\W\d_]+)*")


def _name_parts(text: str, last_first: bool = False) -> tuple[str, str]:
    words = NAME_WORD.findall(EMAIL.sub(" ", ROW_NUMBER.sub(" ", text)))
    if not words:
        return "", ""
    if last_first and len(words) > 1:
        return words[-1][:80], " ".join(words[:-1])[:120]
    return words[0][:80], " ".join(words[1:])[:120]


def _match(cell: str, known: dict[str, object]) -> object | None:
    """A known name equal to the cell, or the only one containing it ("Wieliczka" → "Piekarnia Wieliczka")."""
    key = fold(cell)
    if not key:
        return None
    exact = [value for name, value in known.items() if fold(name) == key]
    if exact:
        return exact[0]
    partial = {value for name, value in known.items() if key in fold(name) or fold(name) in key}
    return partial.pop() if len(partial) == 1 else None


def find_people(
    rows: list[list[str]],
    positions: dict[str, object],
    locations: dict[str, object] | None = None,
    region: str = "PL",
) -> tuple[list[Listed], int]:
    """People in the rows, and how many non-empty rows were not a person (titles, headers, notes).

    `positions` and `locations` map names to ids. With a header row, its columns say what is where, and a person
    without a number is kept (the manager types it in). Without one, a row is a person only when it has a phone
    number: the rest of the row gives positions, the location and the name (first word = first name). Numbers
    without a country code are from `region`.
    """
    locations = locations or {}
    people: list[Listed] = []
    skipped = 0
    header: dict[str, int] | None = None
    for row in rows:
        if not any(cell.strip() for cell in row):
            continue
        if sum(map(len, row)) > MAX_ROW:
            skipped += 1
            continue
        if header is None and not people:
            found = _header(row)
            if found is not None:
                header = found
                continue
        person = (
            _from_columns(row, header, positions, locations)
            if header
            else _from_text(row, positions, locations, region)
        )
        if person is None:
            skipped += 1
        else:
            people.append(person)
    return people, skipped


def _cell(row: list[str], header: dict[str, int], meaning: str) -> str:
    index = header.get(meaning)
    return row[index].strip() if index is not None and index < len(row) else ""


def _from_columns(row, header, positions, locations) -> Listed | None:
    person = Listed()
    phone = _cell(row, header, "phone")
    spans = phone_spans(phone)
    person.phone = spans[0].raw.strip() if spans else phone
    if "full" in header:
        person.first_name, person.last_name = _name_parts(_cell(row, header, "full"), "last_first" in header)
    else:
        person.first_name = " ".join(NAME_WORD.findall(_cell(row, header, "first")))[:80]
        person.last_name = " ".join(NAME_WORD.findall(_cell(row, header, "last")))[:120]
    for name in _split_list(_cell(row, header, "positions")):
        found = _match(name, positions)
        if found is None:
            person.unknown_positions.append(name[:100])
        elif found not in person.position_ids:
            person.position_ids.append(found)
    place = _cell(row, header, "location")
    if place:
        person.location_id = _match(place, locations)
    if not (person.phone or person.first_name or person.last_name):
        return None
    return person


def _from_text(row, positions, locations, region="PL") -> Listed | None:
    text = " | ".join(cell for cell in row if cell.strip())
    spans = phone_spans(text)
    if not spans:
        return None
    # Another long number (PESEL, an account) may come first: take the first one that is a phone number.
    person = Listed(phone=next((m.raw.strip() for m in spans if is_phone(m.raw, region)), spans[0].raw.strip()))
    for match in reversed(spans):
        text = text[: match.start] + " " + text[match.end :]
    found, text = _find_names(text, _with_short_names(locations))
    person.location_id = found[0] if found else None
    person.position_ids, text = _find_names(text, positions)
    person.first_name, person.last_name = _name_parts(text)
    return person
