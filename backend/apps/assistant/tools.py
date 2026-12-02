"""Read-only tools for the assistant: the app's own `GET /api/...` endpoints, run as the person who wrote.

Each tool is one existing endpoint (the tool name is its operation id). The worker builds a GET request with
`RequestFactory`, sets `request.user` to the author of the message and dispatches it through Django's URL resolver,
so the endpoint checks permissions exactly as for the app: an employee sees what the employee's screens show, a
manager what the manager's screens show, and a 403/404 goes back to the model as a tool error. The server fills in
the company and the location; the model picks only periods, versions, shifts, months and how to narrow long lists.

There are no write tools on purpose: changes go through the manager's proposals (`services.check_plan`) or the
employee's preferences, and everything else the assistant only explains (where in the app to do it).
"""

from __future__ import annotations

import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import quote

from django.test import RequestFactory
from django.urls import Resolver404, resolve

logger = logging.getLogger(__name__)

# One tool result goes back to the model in full up to this size (about 45 thousand tokens; the model takes a million);
# larger ones are cut with a note that says how much is missing. 40 000 was too little: in a hotel of 150 people one
# day of the schedule came back cut and the model answered from half of it (docs/plan.md section 51).
MAX_RESULT_CHARS = 120_000
# Never sent to the model: phone and bank account numbers (personal data) and fields that only drive the screens.
# Pay, rates and supplements are sent since 23.11.2026 (Piotr: the assistant works out earnings; personal-data rules
# come later, docs/plan.md section 35).
DROPPED_KEYS = frozenset({"phone", "phone_e164", "bank_account", "revision", "headers", "link", "assignment_id"})
# `<x>_id` next to `<x>_name` is dropped (the model reads the name), except the ids it passes to other tools.
KEPT_IDS = ("version_id", "period_id", "shift_id")
# What `unstaffed_shifts` says about each hole of a schedule version (`id` goes to explain_shift).
UNSTAFFED_KEYS = ("id", "date", "start_time", "end_time", "shift_type_name", "position_name")

NULLABLE_DATE = {"anyOf": [{"type": "string"}, {"type": "null"}], "description": "YYYY-MM-DD albo null"}
NULLABLE_ID = {"anyOf": [{"type": "string"}, {"type": "null"}], "description": "Identyfikator (UUID) albo null"}
ID = {"type": "string", "description": "Identyfikator (UUID) z kontekstu albo z wyniku innego narzędzia"}


@dataclass(frozen=True)
class Narrow:
    """How a long list in a result can be narrowed: `path` to the list ("" = the result itself, "a[].b" = list b of
    each item of list a) and the fields holding the date, the person's name, the position and the shift's name
    (dotted for nested objects; a position field may hold a list of names)."""

    path: str
    date: str | None = None
    person: tuple[str, ...] = ()
    position: tuple[str, ...] = ()
    shift_type: tuple[str, ...] = ()


@dataclass(frozen=True)
class Follow:
    """A side list that follows the main list when that is narrowed by date, position or shift: `path` keeps only
    the people (`field`) left in `source` (their `source_field`), and `count`, when set, says how many items of
    `source` each one has. Without it a day of a big schedule came with the hours of all 150 people."""

    path: str
    field: str
    source: str
    source_field: str
    count: str = ""


@dataclass(frozen=True)
class ApiTool:
    name: str
    path: str  # with {placeholders}; the rest of the parameters go to the query string
    description: str
    params: dict[str, dict] = field(default_factory=dict)  # what the model chooses (JSON schema of each value)
    fixed: dict[str, str] = field(default_factory=dict)  # filled by the server: name -> key in `Toolbox.ids`
    narrow: tuple[Narrow, ...] = ()
    follow: tuple[Follow, ...] = ()

    def schema(self) -> dict:
        properties = dict(self.params)
        if any(n.date for n in self.narrow):
            properties["date_from"] = {**NULLABLE_DATE, "description": "Tylko pozycje od tego dnia (YYYY-MM-DD)."}
            properties["date_to"] = {**NULLABLE_DATE, "description": "Tylko pozycje do tego dnia (YYYY-MM-DD)."}
        if any(n.person for n in self.narrow):
            properties["person"] = {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "description": "Tylko pozycje osoby, której imię lub nazwisko zawiera ten tekst.",
            }
        if any(n.position for n in self.narrow):
            properties["position"] = {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "description": "Tylko pozycje tego stanowiska (nazwa jak na liście stanowisk, np. Kucharz).",
            }
        if any(n.shift_type for n in self.narrow):
            properties["shift_type"] = {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "description": "Tylko zmiany o tej nazwie (np. Nocna).",
            }
        # Not `strict`: the API allows at most 16 union-typed parameters across all strict schemas of a request,
        # and the answer schema (`output_config.format`) already uses most of them. `argument_error` checks each
        # call against this schema instead, and a wrong argument comes back to the model as a tool error.
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
                "additionalProperties": False,
            },
        }


def _company(**more) -> dict[str, str]:
    return {"company_id": "company_id", **more}


EMPLOYEE_TOOLS = (
    ApiTool(
        "my_schedule",
        "/api/me/schedule",
        "Ekran „Mój grafik”: moje opublikowane zmiany, które się nie skończyły (shifts: data, godziny z grafiku, "
        "lokal, stanowisko, kto jest ze mną, czy oddaję zmianę), moje zmiany z ostatnich 14 dni (recent), przy "
        "zmianie godziny naprawdę zatwierdzone przez kierownika (worked), moje zgłoszenie czekające na kierownika "
        "(report), moja stawka za godzinę (hourly_rate) i wypłata brutto za zmianę z dodatkami (pay; dodatki tej "
        "zmiany w supplements: nazwa, godziny dodatku, ile godzin zmiany obejmuje, kwota), suma moich "
        "godzin i wypłata brutto w każdym miesiącu (months: hours, pay, z tego dodatki supplements_pay, godziny bez "
        "stawki unpriced_hours) oraz grafiki ułożone, ale jeszcze nieopublikowane (preparing).",
        fixed=_company(),
        narrow=(Narrow("shifts", date="date"), Narrow("recent", date="date")),
    ),
    ApiTool(
        "my_availability",
        "/api/me/availability",
        "Okres, o który kierownik prosi o dyspozycje (daty, termin zaznaczania, czy wysłałem je przyciskiem "
        "„Wyślij kierownikowi”) i moje zaznaczenia w nim. Bez period_id: najbliższy okres, który zbiera dyspozycje.",
        params={"period_id": NULLABLE_ID},
        fixed=_company(),
        narrow=(Narrow("days", date="date"),),
    ),
    ApiTool(
        "my_calendar",
        "/api/me/calendar",
        "Ekran „Kiedy mogę”: moje zaznaczenia (cannot = nie mogę, prefer = chętnie; dzień bez wpisu = mogę) "
        "między dwiema datami, najwyżej 62 dni.",
        params={"start": {"type": "string", "description": "YYYY-MM-DD"}, "end": {"type": "string"}},
        fixed=_company(),
    ),
    ApiTool(
        "my_requests",
        "/api/me/requests",
        "Moje prośby tekstem na okres (period_id) albo na miesiąc bez okresu (month = pierwszy dzień miesiąca).",
        params={"period_id": NULLABLE_ID, "month": NULLABLE_DATE},
        fixed=_company(),
    ),
    ApiTool(
        "available_offers",
        "/api/me/offers",
        "„Zmiany do wzięcia”: zmiany oddane przez innych w firmie, które mogę teraz wziąć.",
        fixed=_company(),
        narrow=(Narrow("", date="shift.date"),),
    ),
    ApiTool(
        "my_notifications",
        "/api/me/notifications",
        "Moje najnowsze powiadomienia w aplikacji.",
        fixed=_company(),
    ),
)

MANAGER_TOOLS = (
    ApiTool(
        "manager_overview",
        "/api/manager/overview",
        "Ekran „Lokale”: moje lokale, bieżący okres każdego (status, termin, ile osób wysłało dyspozycje, "
        "ostatnia wersja grafiku) i stan dostępu firmy.",
        fixed=_company(),
    ),
    ApiTool(
        "location_periods",
        "/api/locations/{location_id}/periods",
        "Okresy grafiku tego lokalu z identyfikatorami wersji (published_version_id, latest_version_id), "
        "terminem dyspozycji i listą osób bez dyspozycji.",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "schedule_version",
        "/api/versions/{version_id}",
        "Jedna wersja grafiku (zakładka „Grafik”): zmiany z osobami, godziny osób w okresie (employees), trzy "
        "oceny, zasady i ich złamania, niespełnione prośby. Zmiany bez obsady mają unstaffed i są wszystkie w "
        "unstaffed_shifts, także gdy lista zmian jest przycięta (dlaczego nikt: explain_shift). Długi: zawęź datami, "
        "osobą, stanowiskiem albo zmianą. Po zawężeniu datami, stanowiskiem albo zmianą employees i unmet_requests "
        "mają tylko osoby z pokazanych zmian, a listed_shifts mówi, ile z tych zmian ma każda (wszystkie osoby lokalu: "
        "location_employees).",
        params={"version_id": ID},
        narrow=(
            Narrow(
                "shifts",
                date="date",
                person=("employee_name",),
                position=("position_name",),
                shift_type=("shift_type_name",),
            ),
            Narrow("unstaffed_shifts", date="date", position=("position_name",), shift_type=("shift_type_name",)),
            Narrow("employees", person=("name",)),
            Narrow("unmet_requests", person=("employee_name",)),
        ),
        follow=(
            Follow("employees", "name", "shifts", "employee_name", count="listed_shifts"),
            Follow("unmet_requests", "employee_name", "shifts", "employee_name"),
        ),
    ),
    ApiTool(
        "explain_shift",
        "/api/versions/{version_id}/shifts/{shift_id}/explain",
        "Dlaczego na tej zmianie jest ta osoba albo nikt: powody i kto inny mógłby ją wziąć.",
        params={"version_id": ID, "shift_id": ID},
    ),
    ApiTool(
        "availability_grid",
        "/api/periods/{period_id}/availability",
        "Zakładka „Dyspozycje”: kto co zaznaczył w okresie (cannot = nie może, prefer = chętnie, brak = może), "
        "kto wysłał dyspozycje przyciskiem „Wyślij kierownikowi” (submitted_at) i zmiany po terminie. Przy osobie "
        "liczba dni cannot_days i prefer_days (po zawężeniu datami: tylko w tych dniach).",
        params={"period_id": ID},
        narrow=(
            Narrow("employees[].days", date="date"),
            Narrow("employees", person=("name",), position=("positions",)),
        ),
    ),
    ApiTool(
        "period_requests",
        "/api/periods/{period_id}/requests",
        "Prośby tekstem pracowników na okres i to, jak asystent je zrozumiał.",
        params={"period_id": ID},
        narrow=(Narrow("", person=("employee_name",)),),
    ),
    ApiTool(
        "location_employees",
        "/api/locations/{location_id}/employees",
        "Zakładka „Pracownicy”: osoby lokalu, stanowiska (positions), stopień doświadczenia, maksimum i cel godzin.",
        fixed={"location_id": "location_id"},
        narrow=(Narrow("", person=("first_name", "last_name"), position=("positions",)),),
    ),
    ApiTool(
        "location_invitations",
        "/api/locations/{location_id}/invitations",
        "Zaproszenia do lokalu i to, czy ktoś je przyjął.",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "location_setup",
        "/api/locations/{location_id}/setup",
        "„Ustawienia lokalu”: stanowiska, zmiany z godzinami, obsada na dni tygodnia, inna obsada w wybrane dni, "
        "dni zamknięcia.",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "location_rules",
        "/api/scopes/location/{location_id}/rules",
        "Zakładka „Zasady”: zasady lokalu z katalogu, ich kolejność, liczby i „bez wyjątków”.",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "location_instructions",
        "/api/locations/{location_id}/instructions",
        "Zakładka „Ustalenia”: zasady i polecenia o osobach ustalone z asystentem na okres (bez period_id: bieżący).",
        params={"period_id": NULLABLE_ID},
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "pay_settings",
        "/api/locations/{location_id}/pay-settings",
        "Ustawienia lokalu: stawki stanowisk za godzinę w złotych brutto „od dnia” (przy stanowiskach) "
        "(valid_from null = od początku) i dodatki za porę dnia (kind amount = zł za godzinę, percent = % stawki; "
        "weekdays 0 = poniedziałek; valid_until = do kiedy).",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "personal_rates",
        "/api/locations/{location_id}/personal-rates",
        "Własne stawki osób na stanowiskach lokalu (np. za staż), „od dnia”; hourly_rate null = znów stawka "
        "stanowiska. employee_id to id z location_employees, position_id z pay_settings.",
        fixed={"location_id": "location_id"},
    ),
    ApiTool(
        "hours_report",
        "/api/reports/hours",
        "Ekran „Godziny”: godziny z opublikowanych grafików w miesiącu na osobę i lokal (zatwierdzone inne godziny "
        "liczą się zamiast grafiku; longer = nadgodziny, shorter = krótsze zmiany, w godzinach) i wypłata brutto "
        "(pay, z tego dodatki supplements_pay; unpriced_hours = godziny bez stawki). Osoby od największej liczby "
        "godzin (total), ze stanowiskami (positions).",
        params={"month": {"type": "string", "description": "RRRR-MM"}},
        fixed=_company(),
        narrow=(Narrow("rows", person=("name",), position=("positions",)),),
    ),
    ApiTool(
        "manager_offers",
        "/api/manager/offers",
        "Ekran „Oddane zmiany”: kto oddaje zmianę, kto chce ją wziąć, co czeka na decyzję.",
        fixed=_company(),
        narrow=(
            Narrow(
                "offers",
                date="shift.date",
                person=("offered_by_name",),
                position=("shift.position_name",),
                shift_type=("shift.shift_type_name",),
            ),
        ),
    ),
    ApiTool(
        "manager_hours_changes",
        "/api/manager/hours-changes",
        "Ekran „Godziny”: zgłoszenia innych godzin (nadgodziny, wcześniejsze wyjście) czekające na decyzję "
        "(pending) i rozstrzygnięte w ostatnich 14 dniach (recent), z godzinami z grafiku i naprawdę.",
        fixed=_company(),
        narrow=(
            Narrow("pending", date="date", person=("employee_name",)),
            Narrow("recent", date="date", person=("employee_name",)),
        ),
    ),
    ApiTool(
        "handover_shifts",
        "/api/locations/{location_id}/handover-shifts",
        "Opublikowane zmiany lokalu (dwa tygodnie wstecz, dwa miesiące naprzód) z osobami, godzinami naprawdę "
        "(worked) i czekającym zgłoszeniem innych godzin (hours_report).",
        fixed={"location_id": "location_id"},
        narrow=(
            Narrow(
                "",
                date="shift.date",
                person=("employee_name",),
                position=("shift.position_name",),
                shift_type=("shift.shift_type_name",),
            ),
        ),
    ),
    ApiTool(
        "subscription",
        "/api/companies/{company_id}/subscription",
        "Dostęp firmy: do kiedy działa i czy to okres próbny.",
        fixed=_company(),
    ),
    ApiTool(
        "my_notifications",
        "/api/me/notifications",
        "Moje najnowsze powiadomienia w aplikacji.",
        fixed=_company(),
    ),
    ApiTool(
        "my_schedule",
        "/api/me/schedule",
        "Moje własne opublikowane zmiany, jeśli sam pracuję na zmianach.",
        fixed=_company(),
        narrow=(Narrow("shifts", date="date"),),
    ),
)


JSON_TYPES = {"string": str, "null": type(None)}


def argument_error(tool: ApiTool, arguments: Any) -> str | None:
    """Why these arguments do not fit the tool's schema, or None. Tools are not `strict`, so the model may send a key
    the tool does not have (`employee_name` instead of `person`): the endpoint would ignore it and answer about
    everyone. Such a call is an error result the model can correct instead."""
    if not isinstance(arguments, dict):
        return "Błąd: argumenty muszą być obiektem JSON."
    properties = tool.schema()["input_schema"]["properties"]
    unknown = sorted(set(arguments) - set(properties))
    if unknown:
        accepted = ", ".join(properties) or "żadnych parametrów"
        return f"Błąd: nieznany parametr {', '.join(unknown)}. To narzędzie przyjmuje: {accepted}."
    for name, schema in properties.items():
        kinds = [option.get("type") for option in schema.get("anyOf", [schema])]
        if name not in arguments:
            if "null" not in kinds:
                return f"Błąd: brakuje parametru {name}."
            continue
        if not isinstance(arguments[name], tuple(JSON_TYPES[kind] for kind in kinds if kind in JSON_TYPES)):
            return f"Błąd: parametr {name} musi być typu {' albo '.join(kinds)}."
    for key in ("date_from", "date_to"):
        value = arguments.get(key)
        if value is not None:
            parsed = _parse_day(value)
            if parsed is None or parsed.isoformat() != value:
                return f"Błąd: {key} musi być poprawną datą YYYY-MM-DD."
    if arguments.get("date_from") and arguments.get("date_to") and arguments["date_from"] > arguments["date_to"]:
        return "Błąd: data końcowa poprzedza początkową."
    return None


@dataclass
class Toolbox:
    """The tools of one role, run as `user`. `ids` fills the fixed parameters (company_id, location_id)."""

    user: Any
    tools: tuple[ApiTool, ...]
    ids: dict[str, str]
    calls: list[dict] = field(default_factory=list)
    # Only complete, authorized reads from this turn can support statements about live data.
    evidence: dict[str, ReadEvidence] = field(default_factory=dict)

    def definitions(self) -> list[dict]:
        return [tool.schema() for tool in self.tools]

    def run(self, name: str, arguments: dict) -> tuple[str, bool]:
        """(text for the model, is_error). Never raises: a failing tool is an error result the model can read."""
        self.evidence.pop(name, None)
        tool = next((t for t in self.tools if t.name == name), None)
        if tool is None:
            return "Nie ma takiego narzędzia.", True
        problem = argument_error(tool, arguments)
        if problem:
            self.calls.append({"tool": name, "status": 400})
            return problem, True
        arguments = dict(arguments or {})
        status, body = self._get(tool, arguments)
        self.calls.append({"tool": name, "status": status})
        if status != 200:
            detail = body.get("detail") if isinstance(body, dict) else None
            return f"Błąd {status}: {detail or 'nie udało się odczytać danych'}", True
        body = self._prepared(tool, body)
        problem = narrowing_error(tool, body, arguments)
        if problem:
            self.calls[-1]["status"] = 400
            return problem, True
        body = narrowed(tool, body, arguments)
        if tool.name == "availability_grid":
            _count_days(body)
        cleaned = clean(body)
        result = fit(cleaned, hint=narrowing_hint(tool, arguments))
        if "\n[Wynik przycięty:" not in result:
            scope = ", ".join(
                str(arguments[key])
                for key in ("month", "date_from", "date_to", "person", "position")
                if arguments.get(key)
            )
            evidence = read_evidence(cleaned, scope)
            if name == "hours_report":
                evidence.report = payroll_summary(body, scope)
            self.evidence[name] = evidence
        return result, False

    def _prepared(self, tool: ApiTool, body: Any) -> Any:
        """Position names instead of ids where people are listed (to read and to narrow by), and the hours report
        from the most hours down, so "who has the most hours" never depends on a cut."""
        if tool.name == "schedule_version" and isinstance(body, dict):
            # A week of a 150-person hotel fits whole only without what the model never reads: the people's ids
            # and "neutral" wishes (no mark = "mogę", as the prompt says).
            names = {p.get("id"): p.get("name") for p in body.get("positions") or [] if isinstance(p, dict)}
            for person in body.get("employees") or []:
                if isinstance(person, dict):
                    person.pop("id", None)
                    person["positions"] = [names[pid] for pid in person.pop("position_ids", None) or [] if pid in names]
            unstaffed = []
            for shift in body.get("shifts") or []:
                if not isinstance(shift, dict):
                    continue
                if shift.get("wish") == "neutral":
                    del shift["wish"]
                if not shift.get("employee_id") and not shift.get("employee_name"):
                    # An empty name is dropped by `clean`, so a hole needs a mark of its own, and a list that a cut
                    # of `shifts` never reaches (the 28.11 retest could not find the one hole of a month).
                    shift["unstaffed"] = True
                    unstaffed.append({key: shift.get(key) for key in UNSTAFFED_KEYS})
            body["unstaffed_shifts"] = unstaffed
        elif tool.name == "location_employees" and isinstance(body, list):
            names = self._position_names()
            for person in body:
                if not isinstance(person, dict):
                    continue
                person["positions"] = [names[pid] for pid in person.pop("position_ids", None) or [] if pid in names]
                for entry in person.get("position_experience") or []:
                    if isinstance(entry, dict) and entry.get("position_id") in names:
                        entry["position_name"] = names[entry["position_id"]]
        elif tool.name == "hours_report" and isinstance(body, dict) and isinstance(body.get("rows"), list):
            rows = [row for row in body["rows"] if isinstance(row, dict)]
            held = self._positions_of([row.get("employee_id") for row in rows])
            for row in rows:
                row["positions"] = held.get(row.pop("employee_id", None), [])
            body["rows"] = sorted(rows, key=lambda row: (-(row.get("total") or 0), str(row.get("name") or "")))
        return body

    def _position_names(self) -> dict[str, str]:
        from apps.staffing.models import Position

        rows = Position.objects.for_company(self.ids["company_id"]).values_list("pk", "name")
        return {str(pk): name for pk, name in rows}

    def _positions_of(self, profile_ids: list[Any]) -> dict[str, list[str]]:
        """Profile id -> names of the person's live positions (in all locations of the company)."""
        from apps.staffing.models import EmployeeProfile

        ids = [str(pid) for pid in profile_ids if pid]
        from apps.tenancy.context import tenant_context

        request = RequestFactory().get("/")
        request.user = self.user
        visible = tenant_context(request, self.ids["company_id"]).managed_locations()
        rows = (
            EmployeeProfile.objects.for_company(self.ids["company_id"])
            .filter(pk__in=ids, positions__location__in=visible, positions__removed_at__isnull=True)
            .values_list("pk", "positions__name")
            .distinct()
        )
        held = {}
        for pk, name in rows.order_by("positions__name"):
            held.setdefault(str(pk), []).append(name)
        return held

    def _get(self, tool: ApiTool, arguments: dict) -> tuple[int, Any]:
        values = {name: self.ids[key] for name, key in tool.fixed.items()}
        for name in tool.params:
            value = arguments.get(name)
            if value not in (None, ""):
                values[name] = str(value)
        path = tool.path
        for name in list(values):
            placeholder = "{" + name + "}"
            if placeholder in path:
                path = path.replace(placeholder, quote(values.pop(name), safe=""))
        if "{" in path:
            return 400, {"detail": "Brakuje identyfikatora w zapytaniu."}
        request = RequestFactory().get(path, values)
        request.user = self.user
        try:
            match = resolve(path)
        except Resolver404:
            return 404, {"detail": "Nie znaleziono."}
        try:
            response = match.func(request, *match.args, **match.kwargs)
            return response.status_code, json.loads(response.content or b"null")
        except Exception:
            logger.exception("assistant tool %s failed", tool.name)
            return 500, {"detail": "Błąd aplikacji."}


MONEY_FIELDS = {"pay", "hourly_rate", "supplements_pay", "amount", "rate"}
HOUR_FIELDS = {"hours", "total", "longer", "shorter", "unpriced_hours", "target_hours", "max_hours"}
MONEY_CLAIM = re.compile(r"(?<![\d.,])(\d+(?:[ \xa0]\d{3})*(?:[.,]\d+)?)\s*(?:zł|pln)", re.I)
HOUR_CLAIM = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(?:godz\w*|h\b)", re.I)
NO_VERIFIED_DATA = (
    "Nie udało mi się potwierdzić tej odpowiedzi w aktualnych danych. Sprawdź okres i osobę lub spróbuj ponownie."
)


@dataclass
class ReadEvidence:
    scope: str
    report: str = ""
    money: set[Decimal] = field(default_factory=set)
    hours: set[Decimal] = field(default_factory=set)
    dates: set[str] = field(default_factory=set)
    times: set[str] = field(default_factory=set)
    shifts: set[int] = field(default_factory=set)


CLOCK = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")
ISO_DAY = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
POLISH_DAY = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?(?!\d|\s*(?:zł|pln|h\b|godz))", re.I)
SHIFT_COUNT = re.compile(r"\b(\d+)\s+zmian(?:y|a|ę)?\b", re.I)


def read_evidence(value, scope: str) -> ReadEvidence:
    evidence = ReadEvidence(scope)

    def visit(item):
        if isinstance(item, list):
            for entry in item:
                visit(entry)
        elif isinstance(item, dict):
            for key, entry in item.items():
                if type(entry) in (float, int):
                    if key in MONEY_FIELDS:
                        evidence.money.add(Decimal(str(entry)))
                    if key in HOUR_FIELDS:
                        evidence.hours.add(Decimal(str(entry)))
                    if key == "shifts" and isinstance(entry, int):
                        evidence.shifts.add(entry)
                else:
                    if key in {"shifts", "recent"} and isinstance(entry, list):
                        evidence.shifts.add(len(entry))
                    if isinstance(entry, str):
                        if ISO_DAY.fullmatch(entry) and (day := _parse_day(entry)) is not None:
                            evidence.dates.update(
                                {entry, f"{day.day}.{day.month}", f"{day.day}.{day.month}.{day.year}"}
                            )
                        if CLOCK.fullmatch(entry):
                            evidence.times.add(entry.zfill(5))
                    visit(entry)

    visit(value)
    return evidence


def payroll_summary(report: dict, scope: str) -> str:
    """Render the authenticated, filtered report. A model must not move one person's valid amount to another."""

    def amounts(row):
        hours = f"{row.get('total', 0):g}".replace(".", ",")
        pay = row.get("pay")
        payout = "brak stawki" if pay is None else f"{pay:.2f} zł brutto".replace(".", ",")
        parts = [hours + " godz.", payout]
        if row.get("supplements_pay"):
            parts.append(f"w tym dodatki {row['supplements_pay']:.2f} zł".replace(".", ","))
        if row.get("unpriced_hours"):
            parts.append(f"{row['unpriced_hours']:g} godz. bez ustalonej stawki".replace(".", ","))
        if row.get("elsewhere"):
            parts.append("część godzin poza zarządzanymi lokalami")
        return ", ".join(parts)

    title = f"Raport godzin ({scope or report.get('month') or 'wybrany okres'})."
    rows = report.get("rows") or []
    if not rows:
        return f"{title} Brak osób w wybranym zakresie."
    lines = [title, f"Razem: {amounts(report)}."]
    if len(rows) <= 10:
        lines.extend(f"{row['name']}: {amounts(row)}." for row in rows)
    else:
        lines.append(f"Raport obejmuje {len(rows)} osób. Podaj nazwisko, aby sprawdzić konkretną osobę.")
    return "\n".join(lines)


def verified_answer(box: Toolbox, source: str, text: str, question: str) -> str:
    """Check a live-data answer against a complete read and its typed figures. Guide answers need no read."""
    query = question.casefold()
    money = MONEY_CLAIM.findall(text)
    hours = HOUR_CLAIM.findall(text)
    payroll = bool(money) or bool(re.search(r"ile.*(?:zarobi|dostan|wypłat|złot)|(?:jaka|moja) wypłata", query))
    schedule = bool(hours) or bool(re.search(r"kiedy pracuj|ile.*(?:godzin|zmian)|kto (?:pracuje|ma zmian)", query))
    dates = ISO_DAY.findall(text)
    dates.extend(".".join(str(int(part)) for part in match if part) for match in POLISH_DAY.findall(text))
    clocks = {f"{int(h):02}:{m}" for h, m in CLOCK.findall(text)}
    counts = {int(n) for n in SHIFT_COUNT.findall(text)}
    schedule |= bool(clocks or counts or re.search(r"kiedy.*zmian|czy (?:mam|pracuj)|obsad|najbliższ.*zmian", query))
    if not payroll and not schedule and source == "guide":
        return text
    if not (payroll or schedule or dates or source) and text.rstrip().endswith("?"):
        return text
    candidates = set(box.evidence)
    if source and source != "guide":
        candidates &= {source}
    if payroll:
        candidates &= {"my_schedule", "hours_report", "pay_settings", "personal_rates"}
    elif schedule:
        candidates &= {"my_schedule", "schedule_version", "hours_report", "handover_shifts", "manager_hours_changes"}
    for name in sorted(candidates):
        evidence = box.evidence[name]
        if evidence.report and (payroll or hours):
            return evidence.report
        if not (set(dates) <= evidence.dates and clocks <= evidence.times and counts <= evidence.shifts):
            continue
        if all(Decimal("".join(n.split()).replace(",", ".")) in evidence.money for n in money) and all(
            Decimal(n.replace(",", ".")) in evidence.hours for n in hours
        ):
            return f"{text} (Zakres: {evidence.scope}.)" if evidence.scope else text
    return NO_VERIFIED_DATA


def employee_toolbox(user, company_id) -> Toolbox:
    return Toolbox(user=user, tools=EMPLOYEE_TOOLS, ids={"company_id": str(company_id)})


def manager_toolbox(user, company_id, location_id) -> Toolbox:
    return Toolbox(user=user, tools=MANAGER_TOOLS, ids={"company_id": str(company_id), "location_id": str(location_id)})


# --------------------------------------------------------------------------------------------- shaping results


WEEKDAYS = ("poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela")


def clean(value: Any) -> Any:
    """Without personal and screen-only fields, empty values, nulls, `false` and ids the model never needs next to
    their names: shorter for the model, same meaning (the prompt says a missing yes/no field means no). Every `date`
    gets its Polish weekday next to it, so the model never works out "sobota 21.11" by itself."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in DROPPED_KEYS or _named_id(key, value):
                continue
            item = clean(item)
            if item is None or item is False or item == [] or item == {} or item == "":
                continue
            result[key] = item
        weekday = _weekday(result.get("date"))
        if weekday and "weekday" not in result:
            result["weekday"] = weekday
        return result
    if isinstance(value, list):
        return [clean(item) for item in value]
    return value


def _named_id(key: str, siblings: dict) -> bool:
    """`position_id` next to `position_name` (the model reads the name), but never an id it passes to a tool."""
    if not key.endswith("_id") or key.endswith(KEPT_IDS):
        return False
    return bool(siblings.get(key.removesuffix("_id") + "_name"))


def _field(item: Any, dotted: str) -> Any:
    for part in dotted.split("."):
        if not isinstance(item, dict):
            return None
        item = item.get(part)
    return item


def _parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _lists(body: Any, path: str):
    """Yield (container, key) pairs holding the lists at `path` ("" = the result itself, key None)."""
    if path == "":
        yield None, None
        return
    head, _, rest = path.partition(".")
    nested = head.endswith("[]")
    key = head.removesuffix("[]")
    if not isinstance(body, dict) or not isinstance(body.get(key), list):
        return
    if not rest:
        yield body, key
        return
    for item in body[key] if nested else []:
        yield from _lists(item, rest)


def _weekday(value: Any) -> str | None:
    day = _parse_day(value) if isinstance(value, str) and len(value) == 10 else None
    return WEEKDAYS[day.weekday()] if day else None


def _matches(wanted: str, value: Any) -> bool:
    """A position or shift name as the model wrote it, in any Polish form ("kucharze", "pokojowe", "nocne"), against
    a name from the data (or a list of names)."""
    if isinstance(value, list):
        return any(_matches(wanted, item) for item in value)
    name = str(value or "").strip().casefold()
    if not name or not wanted:
        return False
    if wanted in name or name in wanted:
        return True
    same = next((i for i, (a, b) in enumerate(zip(wanted, name, strict=False)) if a != b), min(len(wanted), len(name)))
    return same >= max(4, min(len(wanted), len(name)) - 1)


NAMED = (("position", "stanowiska", "Stanowiska"), ("shift_type", "zmiany", "Zmiany"))


def narrowing_error(tool: ApiTool, body: Any, arguments: dict) -> str | None:
    """A position or shift the result does not have at all: an error that lists the names, so the model corrects
    the call instead of reading an empty list as "nobody"."""
    for param, of, title in NAMED:
        wanted = str(arguments.get(param) or "").strip().casefold()
        if not wanted:
            continue
        names: set[str] = set()
        for rule in tool.narrow:
            for dotted in getattr(rule, param):
                for container, key in _lists(body, rule.path):
                    items = body if container is None else container[key]
                    for item in items if isinstance(items, list) else []:
                        value = _field(item, dotted)
                        names.update(str(v) for v in (value if isinstance(value, list) else [value]) if v)
        if names and not any(_matches(wanted, name) for name in names):
            return f"Błąd: nie ma tu {of} „{arguments[param]}”. {title}: {', '.join(sorted(names))}."
    return None


def narrowing_hint(tool: ApiTool, arguments: dict) -> str:
    """What the model can still narrow by, for the note on a cut result."""
    properties = tool.schema()["input_schema"]["properties"]
    unused = [
        words
        for names, words in (
            (("date_from", "date_to"), "datami (date_from, date_to)"),
            (("person",), "osobą (person)"),
            (("position",), "stanowiskiem (position)"),
            (("shift_type",), "zmianą (shift_type)"),
        )
        if names[0] in properties and not any(arguments.get(name) for name in names)
    ]
    if not unused:
        return "Powiedz, że widzisz tylko część danych, albo zapytaj o krótszy czas."
    return f"Zawęź zapytanie {', '.join(unused)}."


def narrowed(tool: ApiTool, body: Any, arguments: dict) -> Any:
    start, end = _parse_day(arguments.get("date_from")), _parse_day(arguments.get("date_to"))
    person = str(arguments.get("person") or "").strip().lower()
    position = str(arguments.get("position") or "").strip().casefold()
    shift_type = str(arguments.get("shift_type") or "").strip().casefold()
    if not (start or end or person or position or shift_type):
        return body

    def keep(item, rule: Narrow) -> bool:
        if (start or end) and rule.date:
            day = _parse_day(_field(item, rule.date))
            if day is None or (start and day < start) or (end and day > end):
                return False
        if person and rule.person:
            words = " ".join(str(_field(item, f) or "") for f in rule.person).lower()
            if person not in words:
                return False
        return all(
            any(_matches(wanted, _field(item, f)) for f in fields)
            for wanted, fields in ((position, rule.position), (shift_type, rule.shift_type))
            if wanted and fields
        )

    for rule in tool.narrow:
        for container, key in _lists(body, rule.path):
            if container is None:
                if isinstance(body, list):
                    body = [item for item in body if keep(item, rule)]
            else:
                container[key] = [item for item in container[key] if keep(item, rule)]
    if tool.name == "hours_report" and (person or position):
        from apps.pay.services import amounts_total

        rows = body.get("rows", [])
        for key in ("total", "unpriced_hours"):
            body[key] = round(sum(row.get(key) or 0 for row in rows), 2)
        for key in ("pay", "supplements_pay"):
            body[key] = amounts_total(row.get(key) for row in rows)
    if start or end or position or shift_type:
        for follow in tool.follow:
            _follow(body, follow)
    return body


def _follow(body: Any, follow: Follow) -> None:
    if not isinstance(body, dict) or not isinstance(body.get(follow.path), list):
        return
    source = body.get(follow.source)
    if not isinstance(source, list):
        return
    counts = Counter(item.get(follow.source_field) for item in source if isinstance(item, dict))
    kept = []
    for item in body[follow.path]:
        name = item.get(follow.field) if isinstance(item, dict) else None
        if name and counts.get(name):
            if follow.count:
                item[follow.count] = counts[name]
            kept.append(item)
    body[follow.path] = kept


def _count_days(body: Any) -> None:
    """Days of "nie mogę" and "chętnie" of each person in the availability grid (after narrowing by dates), so
    "who cannot most often" needs no counting by the model."""
    for person in body.get("employees") or [] if isinstance(body, dict) else []:
        if isinstance(person, dict) and isinstance(person.get("days"), list):
            states = Counter(day.get("state") for day in person["days"] if isinstance(day, dict))
            person["cannot_days"], person["prefer_days"] = states["cannot"], states["prefer"]


# Room left for the note that follows a cut result.
NOTE_ROOM = 400


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def fit(body: Any, limit: int = MAX_RESULT_CHARS, hint: str = "Zawęź zapytanie.") -> str:
    """JSON text no longer than `limit`. Too long: the biggest list loses items from its end until the text fits,
    and a note says how many of how many items are shown and how to narrow the query."""
    text = _dump(body)
    if len(text) <= limit:
        return text
    totals: dict[tuple[int, Any], tuple[str, int]] = {}  # (container, key) -> (list name, items before the cut)
    shown: dict[tuple[int, Any], int] = {}
    for _ in range(40):
        biggest = _biggest_list(body)
        if biggest is None:
            break
        container, key = biggest
        items = body if container is None else container[key]
        place = (id(container), key)
        totals.setdefault(place, (key or "wynik", len(items)))
        overflow = len(text) - limit + NOTE_ROOM
        keep, removed = len(items), 0
        while keep > 1 and removed < overflow:
            keep -= 1
            removed += len(_dump(items[keep])) + 1
        if container is None:
            body = items[:keep]
        else:
            container[key] = items[:keep]
        shown[place] = keep
        text = _dump(body)
        if len(text) + NOTE_ROOM <= limit:
            break
    text = text[: limit - NOTE_ROOM]
    parts = [f"{shown[place]} z {total} pozycji ({name})" for place, (name, total) in totals.items()]
    return text + f"\n[Wynik przycięty: pokazano {', '.join(parts) or 'część'}. {hint}]"


def _biggest_list(body: Any):
    """(container, key) of the list with the longest JSON text that still has two items or more (None, None for
    the result itself)."""
    best, best_size = None, 0

    def walk(value, container, key):
        nonlocal best, best_size
        if isinstance(value, list):
            if len(value) > 1:
                size = len(_dump(value))
                if size > best_size:
                    best, best_size = (container, key), size
            for item in value:
                children(item)
        elif isinstance(value, dict):
            children(value)

    def children(value):
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, value, k)
        elif isinstance(value, list):
            for item in value:
                children(item)

    walk(body, None, None)
    return best
