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
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations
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
                "description": "Tylko pozycje tej osoby: imię i nazwisko jak na liście osób (albo samo jedno z nich).",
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
        "liczba dni cannot_days i prefer_days (po zawężeniu datami: tylko w tych dniach). Kto jeszcze nie wysłał: "
        "not_submitted (imiona i nazwiska) i not_submitted_count.",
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
        "Zakładka „Pracownicy”: osoby lokalu, stanowiska (positions), stopień doświadczenia, maksimum i cel godzin. "
        "switched_off = na liście „Wyłączeni z grafiku”: nie dostaje zmian, więc nie licz tej osoby i nie proponuj "
        "o niej poleceń.",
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
        "godzin (total), ze stanowiskami (positions). Gotowe sumy: by_location (na lokal) i by_position (zmiany na "
        "danym stanowisku w danym lokalu); total osoby z kilkoma stanowiskami to jej wszystkie zmiany. "
        "by_day: godziny i koszt każdego dnia w bieżącym lokalu.",
        params={"month": {"type": "string", "description": "RRRR-MM"}},
        fixed=_company(),
        narrow=(
            Narrow("rows", person=("name",), position=("positions",)),
            Narrow("by_position", position=("position",)),
        ),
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
    # What the authorized reads of this turn had: only it can support statements about live data.
    evidence: dict[str, ReadEvidence] = field(default_factory=dict)
    # Looks at the model's final answer and says (in Polish) why it should read the data again, or "". Asked once.
    check: Callable[[Any], str] | None = None

    def review(self, answer: Any) -> str:
        check, self.check = self.check, None
        problem = check(answer) if check else ""
        if problem:
            logger.info("assistant answer sent back to the data: %s", problem)
        return problem

    def definitions(self) -> list[dict]:
        return [tool.schema() for tool in self.tools]

    def run(self, name: str, arguments: dict) -> tuple[str, bool]:
        """(text for the model, is_error). Never raises: a failing tool is an error result the model can read."""
        tool = next((t for t in self.tools if t.name == name), None)
        if tool is None:
            return "Nie ma takiego narzędzia.", True
        if isinstance(arguments, dict):
            arguments = {k: None if str(v).strip().casefold() in NO_VALUE else v for k, v in arguments.items()}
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
        nobody = missing_person(tool, body, arguments)
        body = narrowed(tool, body, arguments)
        if tool.name == "availability_grid":
            _count_days(body)
        cleaned = clean(body)
        scope = scope_words(arguments)
        read = report_evidence(body, scope) if name == "hours_report" else read_evidence(cleaned, scope)
        if name in self.evidence:
            self.evidence[name].add(read)  # two months or two people compared: both reads support the answer
        else:
            self.evidence[name] = read
        return fit(cleaned, hint=narrowing_hint(tool, arguments)) + nobody, False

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
        elif tool.name == "location_periods" and isinstance(body, list):
            for row in body:
                if isinstance(row, dict) and "id" in row:
                    row["period_id"] = row.pop("id")  # as the tools call it: the model passed it as version_id
        elif tool.name == "handover_shifts" and isinstance(body, list):
            for row in body:
                if isinstance(row, dict):
                    row.pop("id", None)  # of the assignment: the model took it for the shift's (explain_shift → 404)
        elif tool.name == "location_employees" and isinstance(body, list):
            names = self._position_names()
            for person in body:
                if not isinstance(person, dict):
                    continue
                person["positions"] = [names[pid] for pid in person.pop("position_ids", None) or [] if pid in names]
                if person.get("is_active") is False:
                    person["switched_off"] = True  # `clean` drops a false field, and "missing" reads as active
                for entry in person.get("position_experience") or []:
                    if isinstance(entry, dict) and entry.get("position_id") in names:
                        entry["position_name"] = names[entry["position_id"]]
        elif tool.name == "hours_report" and isinstance(body, dict) and isinstance(body.get("rows"), list):
            rows = [row for row in body["rows"] if isinstance(row, dict)]
            held = self._positions_of([row.get("employee_id") for row in rows])
            for row in rows:
                row["positions"] = held.get(row.pop("employee_id", None), [])
            body.update(self._hours_parts(str(body.get("month") or "")))
            body["rows"] = sorted(rows, key=lambda row: (-(row.get("total") or 0), str(row.get("name") or "")))
        return body

    def _hours_parts(self, month: str) -> dict[str, list[dict]]:
        """The month's hours and pay per location and per position, added up by the app: the model got such sums
        wrong or had to say it cannot tell (24.12.2026)."""
        from apps.reports.api import month_parts
        from apps.tenancy.context import tenant_context

        request = RequestFactory().get("/")
        request.user = self.user
        return month_parts(tenant_context(request, self.ids["company_id"]), month, daily=self.ids.get("location_id"))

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
RATE_FIELDS = {"hourly_rate", "rate"}
CENT = Decimal("0.01")
# A missing value some providers of the model write as a word.
NO_VALUE = ("null", "none", "undefined")
HOUR_FIELDS = {"hours", "total", "longer", "shorter", "unpriced_hours", "target_hours", "max_hours"}
# Reads that can support an amount of money.
PAY_TOOLS = ("my_schedule", "hours_report", "pay_settings", "personal_rates")
_AMOUNT = r"((?:\d{1,3}(?:[ \xa0\u202f]\d{3})+|\d+)(?:[.,]\d+)?)"  # also "11 728"
MONEY_CLAIM = re.compile(rf"(?<![\d.,]){_AMOUNT}\s*(?:zł|pln)", re.I)
HOUR_CLAIM = re.compile(rf"(?<![\d.,:]){_AMOUNT}\s*(?:godz\w*|h\b)", re.I)
NO_VERIFIED_DATA = (
    "Nie udało mi się potwierdzić tej odpowiedzi w aktualnych danych. Sprawdź okres i osobę lub spróbuj ponownie."
)
MONTH_NAMES = (
    "styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec",
    "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień",
)  # fmt: skip


@dataclass
class ReadEvidence:
    scope: str
    report: str = ""
    money: set[Decimal] = field(default_factory=set)
    hours: set[Decimal] = field(default_factory=set)
    # Money per hour, which the model may multiply by hours; `extras` come on top of a rate ("Noc" 6 zł).
    rates: set[Decimal] = field(default_factory=set)
    extras: set[Decimal] = field(default_factory=set)
    dates: set[str] = field(default_factory=set)
    times: set[str] = field(default_factory=set)
    # The hours report: each person's own figures, and the figures of the whole report.
    people: dict[str, set[Decimal]] = field(default_factory=dict)
    totals: set[Decimal] = field(default_factory=set)

    def add(self, other: ReadEvidence) -> None:
        """One more read of the same tool."""
        scopes = [scope for scope in (self.scope, other.scope) if scope]
        self.scope = "; ".join(dict.fromkeys(scopes))
        self.report = "\n".join(dict.fromkeys(filter(None, [self.report, other.report])))
        for name in ("money", "hours", "rates", "extras", "dates", "times", "totals"):
            getattr(self, name).update(getattr(other, name))
        for person, figures in other.people.items():
            self.people.setdefault(person, set()).update(figures)

    def worked_out(self, hours: set[Decimal]) -> set[Decimal]:
        """Hours times a rate, with or without a supplement: the guide lets the model multiply."""
        per_hour = self.rates | self.extras | {rate + extra for rate in self.rates for extra in self.extras}
        return {(h * rate).quantize(CENT) for h in hours for rate in per_hour}


CLOCK = re.compile(r"(?<![\d:])([01]?\d|2[0-4]):([0-5]\d)(?!\d)")
ISO_DAY = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
POLISH_DAY = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?(?!\d|\s*(?:zł|pln|h\b|godz))", re.I)
SHIFT_COUNT = re.compile(r"\b(\d+)\s+zmian(?:y|a|ę)?\b", re.I)
# Questions only live data can answer ("ile mam godzin", "kto pracuje", "czy mam zmianę").
LIVE_QUESTION = re.compile(
    r"\bkiedy\b.*\b(?:pracuj\w*|zaczyna\w*|kończ\w*)|\bkiedy (?:mam|jest|będzie|wypada)\b.*\bzmian\w*"
    r"|\bile\b.*\b(?:mam|masz|ma|mamy|mają|miał\w*|mieli|przepracowa\w*|zrobi\w*|zarobi\w*|dostan\w*|pracuje\w*)\b"
    r"|\bkto\b.*\b(?:pracuj\w*|ma|mają|miał\w*|był\w*|oddaj\w*|odda\w*|wysłał\w*)\b"
    r"|\bczy\b.*\b(?:pracuj\w*|mam|ma)\b.*\b(?:zmian\w*|woln\w*)|\bczy (?:ja )?pracuj\w*"
    r"|\b(?:najbliższ|następn)\w* zmian",
    re.I,
)
GENERAL_QUESTION = re.compile(r"odpoczyn|przerw|kodeks|praw\w* pracy|urlop|zasad\w*|aplikacj", re.I)


def read_evidence(value, scope: str) -> ReadEvidence:
    evidence = ReadEvidence(scope)

    def words(text: str) -> None:
        if ISO_DAY.fullmatch(text) and (day := _parse_day(text)) is not None:
            evidence.dates.update({text, f"{day.day}.{day.month}", f"{day.day}.{day.month}.{day.year}"})
        evidence.times.update(_clocks(text))

    def visit(item):
        if isinstance(item, str):
            words(item)  # also in a list: "notes": ["… Dostawy 04:00–09:30 …"]
        elif isinstance(item, list):
            for entry in item:
                visit(entry)
        elif isinstance(item, dict):
            extra = item.get("supplements_pay") or sum(
                s.get("amount") or 0 for s in item.get("supplements") or [] if isinstance(s, dict)
            )
            if extra and type(item.get("pay")) in (float, int):  # the base next to a supplement
                evidence.money.add((Decimal(str(item["pay"])) - Decimal(str(extra))).quantize(CENT))
            if item.get("kind") == "amount" and type(item.get("value")) in (float, int):  # a supplement in złoty
                evidence.money.add(Decimal(str(item["value"])))
                evidence.extras.add(Decimal(str(item["value"])))
            for key, entry in item.items():
                if type(entry) in (float, int):
                    if key in MONEY_FIELDS:
                        evidence.money.add(Decimal(str(entry)))
                    if key in RATE_FIELDS:
                        evidence.rates.add(Decimal(str(entry)))
                    if key in HOUR_FIELDS:
                        evidence.hours.add(Decimal(str(entry)))
                else:
                    visit(entry)

    visit(value)
    return evidence


def report_evidence(report: dict, scope: str) -> ReadEvidence:
    """The hours report: what each person has, so that a valid amount cannot be moved to somebody else."""
    evidence = read_evidence(report, scope)
    evidence.report = payroll_summary(report, scope)

    def figures(row: dict) -> set[Decimal]:
        found = read_evidence(row, "")
        return found.money | found.hours

    for row in report.get("rows") or []:
        evidence.people.setdefault(str(row.get("name") or ""), set()).update(figures(row))
    evidence.totals = figures({key: value for key, value in report.items() if key != "rows"})
    return evidence


def scope_words(arguments: dict) -> str:
    """What a read covered, for a person: "grudzień 2026, Anna Nowak", "1.12–14.12"."""

    def day(value: str) -> str:
        parsed = _parse_day(value)
        return f"{parsed.day}.{parsed.month:02}" if parsed else value

    words = []
    if month := re.fullmatch(r"(\d{4})-(0[1-9]|1[0-2])", str(arguments.get("month") or "")):
        words.append(f"{MONTH_NAMES[int(month[2]) - 1]} {month[1]}")
    start, end = (str(arguments.get(key) or "") for key in ("date_from", "date_to"))
    if start and end:
        words.append(day(start) if start == end else f"{day(start)}–{day(end)}")
    elif start or end:
        words.append(f"od {day(start)}" if start else f"do {day(end)}")
    words += [str(arguments[key]) for key in ("person", "position") if arguments.get(key)]
    return ", ".join(words)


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
    places = report.get("by_location") or report.get("by_position") or []
    rows = report.get("rows") or []
    if not rows:
        return f"{title} Brak osób w wybranym zakresie."
    lines = [title, f"Razem: {amounts(report)}."]
    if len(rows) <= 10:
        lines.extend(f"{row['name']}: {amounts(row)}." for row in rows)
    else:
        if len(places) > 1:
            for place in places[:20]:
                where = ", ".join(filter(None, [place["location"], place.get("position")]))
                lines.append(f"{where}: {amounts({**place, 'total': place['hours']})}.")
        lines.append(f"Raport obejmuje {len(rows)} osób. Podaj nazwisko, aby sprawdzić konkretną osobę.")
    return "\n".join(lines)


def _number(text: str) -> Decimal:
    return Decimal("".join(text.split()).replace(",", "."))


def _clocks(text: str) -> set[str]:
    return {f"{int(h) % 24:02}:{m}" for h, m in CLOCK.findall(text)}


def _days(text: str) -> set[str]:
    days = set(ISO_DAY.findall(text))
    return days | {".".join(str(int(part)) for part in match if part) for match in POLISH_DAY.findall(text)}


def _name_forms(word: str) -> str:
    """A regex for a name in any Polish case: "Ola" also as "Oli", "Marek" as "Marka", "Nowak" as "Nowakowi"."""
    stem = word[:-2] if word.endswith(("ek", "eł", "ec")) else word[:-1] if word[-1] in "aeiouy" else word
    return re.escape(stem) + r"\w{0,4}"


def _named_figures(text: str, people: dict[str, set[Decimal]]) -> list[tuple[list[str], str]]:
    """The text in pieces, each with the people it is about: a line, or, in a line that names several people before
    their figures ("Anna: 320 zł, Ola: 160 zł"), one piece per person."""
    first_names = Counter(name.split()[0] for name in people if name.split())
    patterns = {}
    for name in people:
        if words := name.split():
            forms = [r"\s+".join(_name_forms(word) for word in words)]
            if first_names[words[0]] == 1:
                forms.append(_name_forms(words[0]))
            patterns[name] = re.compile(r"(?<!\w)(?:" + "|".join(forms) + r")(?!\w)")
    pieces: list[tuple[list[str], str]] = []
    for line in re.split(r"\n|;", text):
        found = sorted((m.start(), name) for name, form in patterns.items() if (m := form.search(line)))
        # "Anna Kotula" also looks like a form of "Anna Kot": the name written in full wins.
        full = {at: name for at, name in found if re.match(re.escape(name) + r"(?!\w)", line[at:], re.I)}
        found = [(at, name) for at, name in found if full.get(at, name) == name]
        starts = sorted({at for at, _ in found})
        chunks = [line[at:end] for at, end in zip(starts, [*starts, len(line)][1:], strict=True)]
        names_first = starts and not re.search(r"\d", line[: starts[0]])
        if len(starts) > 1 and names_first and all(re.search(r"\d", chunk) for chunk in chunks):
            pieces += [([n for a, n in found if a == at], chunk) for at, chunk in zip(starts, chunks, strict=True)]
        else:
            pieces.append(([name for _, name in found], line))
    return pieces


@dataclass
class WrongFigure:
    said: str  # as written: "152 godziny"
    names: list[str]  # the people of that piece of the text
    known: bool  # the report has it, about somebody else

    @property
    def misplaced(self) -> bool:
        """Said about one person, or about people while nobody has it. With several people in one sentence the app
        cannot tell whose it is ("po Leszku jest Paulina ze 152 godz.")."""
        return bool(self.names) and (len(self.names) == 1 or not self.known)


# "Bartosz ma 160 godz., a kolejne osoby po 144": a figure about others than the people named.
OTHER_PEOPLE = re.compile(
    r"\b(?:kolejn|pozosta|reszt|następn|inn[iey]|nikt|każd|większoś|średni)\w*|\bos(?:oby|ób|obom|obami|obach)\b", re.I
)
# "powyżej 150 godz.": a limit, not what somebody has.
LIMIT_BEFORE = re.compile(r"(?:\bniż|\bponad|\bpowyżej|\bponiżej)\s+$", re.I)


def _wrong_figure(text: str, evidence: ReadEvidence, allowed: set[Decimal]) -> WrongFigure | None:
    """The first figure of an answer that does not fit the hours report."""
    allowed = _rounded(evidence.totals | allowed)
    everything = _rounded(set().union(allowed, *evidence.people.values()))
    for names, piece in _named_figures(text, evidence.people):
        own = [evidence.people[name] for name in names]
        fits = everything if not own or OTHER_PEOPLE.search(piece) else _rounded(set().union(allowed, *own))
        if len(own) == 2:  # "Anna ma o 8 godz. więcej niż Ola"
            fits |= {abs(a - b) for a in own[0] for b in own[1]}
        limits = [m for m in HOUR_CLAIM.finditer(piece) if LIMIT_BEFORE.search(piece[: m.start()])]
        hours = [m for m in HOUR_CLAIM.finditer(piece) if m.start() not in {limit.start() for limit in limits}]
        claims = [*MONEY_CLAIM.finditer(piece), *hours]
        for match in claims:
            others = [_number(m[1]) for m in claims if m is not match]
            if _number(match[1]) not in fits and not _sum_of(_number(match[1]), others, fits):
                return WrongFigure(match.group().strip(), names, _number(match[1]) in everything)
    return None


def _rounded(figures: set[Decimal]) -> set[Decimal]:
    """Also in whole złoty (or hours): "68 320 zł" for 68 319,60."""
    return figures | {n.quantize(Decimal(1), rounding=ROUND_HALF_UP) for n in figures}


def _sum_of(total: Decimal, others: list[Decimal], known: set[Decimal]) -> bool:
    """ "320 zł i 160 zł, razem 480 zł": the sum of some of the other figures, known ones."""
    parts = [n for n in others if n in known][:8]
    return any(sum(some) == total for size in range(2, len(parts) + 1) for some in combinations(parts, size))


@dataclass
class AnswerCheck:
    """What a check of the assistant's words gives: `text` to show, and `problem` (Polish, for the model) when it
    should look at the data once more. `final`: the words must not be shown even if the model repeats them."""

    text: str
    problem: str = ""
    final: bool = False


NOT_IN_REPORT = (
    "„{}” nie zgadza się z raportem godzin. Sumy na lokal i stanowisko są w by_location i by_position; sam nie sumuj."
)
UNSURE_FIGURES = "Nie wszystkie liczby w odpowiedzi zgadzały się z danymi, więc podaję to, co liczy aplikacja."
READ_FIRST = "Ta odpowiedź mówi o danych, których w tej rozmowie nie odczytano. Odczytaj je narzędziem i odpowiedz."


def check_answer(box: Toolbox, source: str, text: str, question: str, known: str = "") -> AnswerCheck:
    """Check the figures of an answer against what was read in this turn. `known`: what the app itself told the model
    (its context); figures from there and from the person's own message need no read.

    Money must come from the data, and in the hours report from the right person. Other figures only send the model
    back to the data once: it may count or conclude ("nie masz wtedy zmiany"), and until 24.12.2026 a strict check
    replaced even "Proszę!" or "11 godzin odpoczynku" with an error."""
    read = any(call.get("status") == 200 for call in box.calls)
    given = f"{known}\n{question}"
    said_hours = {_number(n) for n in HOUR_CLAIM.findall(given)}
    said_money = {_number(n) for n in MONEY_CLAIM.findall(question)}
    money = {_number(n) for n in MONEY_CLAIM.findall(text)} - said_money
    hours = {_number(n) for n in HOUR_CLAIM.findall(text)} - said_hours
    clocks = _clocks(text) - _clocks(given)
    if money:
        return _check_money(box, source, text, money, hours, said_hours | said_money, _days(given))
    report = box.evidence.get("hours_report")
    if report is not None and hours and (wrong := _wrong_figure(text, report, said_hours | _other_hours(box))):
        shown = f"{UNSURE_FIGURES}\n{report.report}" if wrong.misplaced else text
        return AnswerCheck(shown, NOT_IN_REPORT.format(wrong.said))
    if read:
        times = set().union(*(e.times for e in box.evidence.values()))
        if missing := sorted(clocks - times):
            return AnswerCheck(text, f"Godzin {', '.join(missing)} nie ma w odczytanych danych. Sprawdź to.")
        return AnswerCheck(text)
    figures = bool(hours or clocks or _days(text) - _days(given) or SHIFT_COUNT.search(text))
    live = bool(LIVE_QUESTION.search(question)) and not GENERAL_QUESTION.search(question)
    if live and (figures or not _known_figures(text, given)):
        asks_back = not figures and text.rstrip().endswith("?")
        return AnswerCheck(text) if asks_back else AnswerCheck(text, READ_FIRST, figures or source != "guide")
    if figures and source not in ("", "guide"):
        return AnswerCheck(text, READ_FIRST, True)
    return AnswerCheck(text)


def _known_figures(text: str, given: str) -> bool:
    """The answer states something with a figure, all of it from the context."""
    return bool(HOUR_CLAIM.search(text) or _clocks(text) or _days(text) or SHIFT_COUNT.search(text)) and bool(given)


def _other_hours(box: Toolbox) -> set[Decimal]:
    return set().union(*(e.hours for name, e in box.evidence.items() if name != "hours_report"))


def _check_money(
    box: Toolbox,
    source: str,
    text: str,
    money: set[Decimal],
    hours: set[Decimal],
    said: set[Decimal],
    said_days: set[str],
) -> AnswerCheck:
    refused = AnswerCheck(text, "Kwoty muszą pochodzić z odczytu w tej rozmowie. Odczytaj je narzędziem.", True)
    reads = {name: box.evidence[name] for name in PAY_TOOLS if name in box.evidence}
    if not reads or (source in PAY_TOOLS and source not in reads):
        return refused
    known_hours = set().union(*(e.hours for e in box.evidence.values())) | said
    every = ReadEvidence("")
    for evidence in reads.values():
        every.add(evidence)
    worked_out = every.worked_out(known_hours)
    report = reads.get("hours_report")
    if report is not None:
        others = set().union(*(e.money | e.hours for name, e in reads.items() if name != "hours_report"))
        if wrong := _wrong_figure(text, report, others | worked_out | said):
            shown = f"{UNSURE_FIGURES}\n{report.report}" if wrong.misplaced or not wrong.known else text
            return AnswerCheck(shown, NOT_IN_REPORT.format(wrong.said))
    else:
        allowed = _rounded(every.money | worked_out | said)
        stated = [_number(n) for n in MONEY_CLAIM.findall(text)]
        for amount in money - allowed:
            if not _sum_of(amount, [n for n in stated if n != amount], allowed):
                return refused
        days = _days(text) - said_days - set().union(*(e.dates for e in box.evidence.values()))
        # The first and the last day of a month name the month, not a shift.
        if not hours <= known_hours or any(not re.match(r"(?:1|28|29|30|31)\.", day) for day in days):
            return refused
    scope = (reads.get(source) or next(iter(reads.values()))).scope
    return AnswerCheck(f"{text} (Zakres: {scope}.)" if scope else text)


def verified_answer(box: Toolbox, source: str, text: str, question: str, known: str = "") -> str:
    """The words to show: the answer, the app's own hours report instead of misplaced figures, or a refusal."""
    check = check_answer(box, source, text, question, known)
    return NO_VERIFIED_DATA if check.final and check.text == text else check.text


_MONTHS = (
    "stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
    "lipca", "sierpnia", "września", "października", "listopada", "grudnia",
)  # fmt: skip
_WEEKDAY_STARTS = (("po",), ("wt",), ("śr",), ("cz",), ("pi", "pt"), ("so",), ("ni",))
_WEEKDAY = (
    r"(?:we?\s+)?(?P<{0}>poniedzia\w+|wtor\w+|śro(?:d[aęyą]|dzie)|czwart\w+|piąt\w+|sobo\w+|niedziel\w+"
    r"|(?:pon|wt|śr|czw|pt|sob|niedz)\.)"
)
DAY_WITH_WEEKDAY = re.compile(
    rf"(?<!\w)(?:{_WEEKDAY.format('before')},?\s+)?(?<![\d.])(?P<day>\d{{1,2}})"
    rf"(?:\.(?P<month>\d{{1,2}})(?:\.(?P<year>\d{{4}}))?(?!\d)|\s+(?P<name>{'|'.join(_MONTHS)})(?:\s+(?P<full>\d{{4}}))?)"
    rf"(?:\s*\({_WEEKDAY.format('after')}\))?",
    re.I,
)


def right_weekdays(text: str, today: date) -> str:
    """The text without weekdays that do not fit their dates ("poniedziałkiem 26.01" for a Tuesday, live test of
    24.12.2026): the date stays, so nothing false is left."""

    def fixed(match: re.Match) -> str:
        said = [match[key] for key in ("before", "after") if match[key]]
        month = int(match["month"]) if match["month"] else _MONTHS.index(match["name"].casefold()) + 1
        year = match["year"] or match["full"]
        days = []
        for y in [int(year)] if year else [today.year - 1, today.year, today.year + 1]:
            try:
                days.append(date(y, month, int(match["day"])))
            except ValueError:
                continue
        if not said or not days:
            return match.group()
        starts = _WEEKDAY_STARTS[min(days, key=lambda d: abs(d - today)).weekday()]
        if all(word.casefold().startswith(starts) for word in said):
            return match.group()
        start = match.start("day") - match.start()
        end = match.end("full") if match["full"] else match.end("name") if match["name"] else -1
        end = end if end >= 0 else match.end("year") if match["year"] else match.end("month")
        return match.group()[start : end - match.start()]

    return DAY_WITH_WEEKDAY.sub(fixed, text)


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


def _words(text: Any) -> list[str]:
    return re.findall(r"\w+", str(text or "").casefold())


def _common(a: str, b: str) -> int:
    """How many letters two words share from the start."""
    return next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))


def _same_word(a: str, b: str) -> bool:
    """One Polish word in two forms ("nocne" / "nocna", "piekarze" / "piekarz"); numbers and short words only when
    equal ("Zmiana 1" is not "Zmiana 2", "I zmiana" is not "II zmiana")."""
    if a == b:
        return True
    shorter = min(len(a), len(b))
    if shorter < 3 or abs(len(a) - len(b)) > 3 or any(c.isdigit() for c in a + b):
        return False
    return _common(a, b) >= max(3, shorter - 1)


def _loosely(wanted: str, name: str) -> bool:
    """The last try for a position or a shift: one is a part of the other, or they start alike."""
    wanted, name = " ".join(_words(wanted)), " ".join(_words(name))
    if not wanted or not name:
        return False
    return wanted in name or name in wanted or _common(wanted, name) >= max(4, min(len(wanted), len(name)) - 1)


def chosen_names(wanted: str, names: set[str]) -> set[str]:
    """The positions or shifts of the data that the model means, in any Polish form: the same name when there is one
    ("Piekarz" is not "Pomocnik piekarza"), else the same words, else anything alike."""
    said = _words(wanted)
    for fits in (
        lambda name: _words(name) == said,
        lambda name: len(_words(name)) == len(said) and all(map(_same_word, said, _words(name))),
        lambda name: _loosely(wanted, name),
    ):
        if found := {name for name in names if fits(name)}:
            return found
    return set()


def chosen_people(wanted: str, names: set[str]) -> set[str]:
    """The people of the data that the model means: "Nowak Anna", "Anny Nowak", "Anna K." and "Now" too."""
    said = _words(wanted)
    if found := {name for name in names if set(said) <= set(_words(name))}:
        return found
    if found := {name for name in names if " ".join(said) in " ".join(_words(name))}:
        return found

    def likeness(name: str) -> int:
        total = 0
        for word in said:
            forms = [
                _common(word, own)
                for own in _words(name)
                if (len(word) == 1 and own.startswith(word))
                or _same_word(word, own)
                or re.fullmatch(_name_forms(own), word)
            ]
            if not forms:
                return 0
            total += max(forms)
        return total

    scores = {name: likeness(name) for name in names}
    best = max(scores.values(), default=0)
    return {name for name, score in scores.items() if best and score == best}


def _names_in(tool: ApiTool, body: Any, param: str) -> set[str]:
    """Every person, position or shift named in the lists of a result."""
    names: set[str] = set()
    for rule in tool.narrow:
        fields = getattr(rule, param)
        for container, key in _lists(body, rule.path) if fields else []:
            items = body if container is None else container[key]
            for item in items if isinstance(items, list) else []:
                if param == "person":
                    names.add(_person_of(item, rule))
                    continue
                for dotted in fields:
                    value = _field(item, dotted)
                    names.update(str(v) for v in (value if isinstance(value, list) else [value]) if v)
    return names - {""}


def _person_of(item: Any, rule: Narrow) -> str:
    return " ".join(str(_field(item, f) or "") for f in rule.person).strip()


NAMED = (("position", "stanowiska", "Stanowiska"), ("shift_type", "zmiany", "Zmiany"))


def narrowing_error(tool: ApiTool, body: Any, arguments: dict) -> str | None:
    """A position or shift the result does not have at all: an error that lists the names, so the model corrects
    the call instead of reading an empty list as "nobody"."""
    for param, of, title in NAMED:
        wanted = str(arguments.get(param) or "").strip()
        names = _names_in(tool, body, param) if wanted else set()
        if names and not chosen_names(wanted, names):
            return f"Błąd: nie ma tu {of} „{arguments[param]}”. {title}: {', '.join(sorted(names))}."
    return None


def missing_person(tool: ApiTool, body: Any, arguments: dict) -> str:
    """A note when nobody in the result has the name asked about: an empty list may mean "no shifts" as well as a
    name written differently, and the model has to say which it could not tell."""
    wanted = str(arguments.get("person") or "").strip()
    if not wanted or chosen_people(wanted, _names_in(tool, body, "person")):
        return ""
    return (
        f"\n[W tym wyniku nie ma osoby „{wanted}”: albo nie ma tu o niej danych, albo nazywa się inaczej. Porównaj "
        "z listą osób.]"
    )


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
    person, position, shift_type = (
        str(arguments.get(name) or "").strip() for name in ("person", "position", "shift_type")
    )
    if not (start or end or person or position or shift_type):
        return body
    people = chosen_people(person, _names_in(tool, body, "person")) if person else set()
    named = {
        name: chosen_names(wanted, _names_in(tool, body, name))
        for name, wanted in (("position", position), ("shift_type", shift_type))
        if wanted
    }

    def has(item, dotted: str, wanted: set[str]) -> bool:
        value = _field(item, dotted)
        return any(str(v) in wanted for v in (value if isinstance(value, list) else [value]) if v)

    def keep(item, rule: Narrow) -> bool:
        if (start or end) and rule.date:
            day = _parse_day(_field(item, rule.date))
            if day is None or (start and day < start) or (end and day > end):
                return False
        if person and rule.person and _person_of(item, rule) not in people:
            return False
        return all(
            any(has(item, dotted, wanted) for dotted in getattr(rule, name))
            for name, wanted in named.items()
            if getattr(rule, name)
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
        # The sums of the whole month say nothing about one person; about a position there is its own sum.
        body.pop("by_location", None)
        body.pop("by_day", None)
        if person:
            body.pop("by_position", None)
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
    if isinstance(body, dict) and isinstance(body.get("employees"), list):
        people = [p for p in body["employees"] if isinstance(p, dict)]
        body["not_submitted"] = [p.get("name") for p in people if not p.get("submitted_at")]
        body["not_submitted_count"] = len(body["not_submitted"])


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
