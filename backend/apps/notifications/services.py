"""Writing in-app notifications and turning them into Polish sentences for the screen.

Notifications are rows: nothing goes out by SMS or e-mail (only login codes do). A person with the iOS or Android
app also gets each one as a push notification on their phone (`push.py`), which opens the screen it is about
(`push_path`). The text is built when the notification is read or sent, from its kind and payload, so a wording
fix also changes old notifications.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from urllib.parse import quote

from django.utils import timezone

from apps.accounts.models import User
from apps.notifications import push
from apps.notifications.models import Notification
from apps.tenancy.models import Location, Membership, Role

WEEKDAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")
MONTHS = (
    "stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
    "lipca", "sierpnia", "września", "października", "listopada", "grudnia",
)  # fmt: skip

# Where the screen sends the person from a notification.
LINKS = {
    "availability_requested": "availability",
    "availability_set": "availability",
    "schedule_published": "schedule",
    "schedule_restored": "schedule",
    "schedule_deleted": "schedule",
    "shift_offered": "schedule",
    "shift_claimed": "offers",
    "offer_made": "offers",
    "borrowed": "none",
    "claim_approved": "schedule",
    "claim_rejected": "schedule",
    "offer_taken": "schedule",
    "offer_cancelled": "schedule",
    "offer_expired": "schedule",
    "offer_opened_for_you": "schedule",
    "offer_closed": "schedule",
    "shift_assigned": "schedule",
    "shift_unassigned": "schedule",
    "shift_swapped": "schedule",
    "hours_reported": "hours",
    "hours_approved": "schedule",
    "hours_rejected": "schedule",
    "hours_set": "schedule",
    "hours_lost": "schedule",
    "bank_account_set": "none",
    "shifts_taken_off": "schedule",
    "made_manager": "none",
    "back_in_location": "schedule",
    "person_back": "none",
    "manager_role_taken": "none",
    "leave_requested": "leaves",
    "leave_auto_approved": "leaves",
    "leave_cancelled": "leaves",
    "leave_approved": "availability",
    "leave_rejected": "availability",
    "rules_changed": "changes",
}


def notify(company_id, user_ids: Iterable, kind: str, payload: dict) -> int:
    """One notification per person (duplicates dropped). Returns how many were written. People with the app get
    a push notification too, queued in the caller's transaction. Somebody who has not accepted the company's
    invitation yet gets none: they have nowhere to read it."""
    ids = {str(u) for u in user_ids if u}
    waiting = User.objects.filter(pk__in=ids).exclude(invited_phone="").values_list("pk", flat=True)
    unique = sorted(ids - {str(pk) for pk in waiting})
    rows = Notification.objects.for_company(company_id).bulk_create(
        Notification(company_id=company_id, user_id=user_id, kind=kind, payload=payload) for user_id in unique
    )
    push.queue(rows)
    return len(unique)


# Notifications about one shift of the person's own schedule: tapping opens it in "Mój grafik".
MY_SHIFT_KINDS = {
    "claim_approved",
    "claim_rejected",
    "offer_taken",
    "offer_claimed",
    "claim_taken",
    "offer_taken_auto",
    "offer_cancelled",
    "offer_expired",
    "offer_opened_for_you",
    "offer_closed",
    "shift_assigned",
    "shift_unassigned",
    "shift_swapped",
    "shift_removed",
    "hours_approved",
    "hours_rejected",
    "hours_set",
    "hours_lost",
}
# About a shift someone gave away, for the managers who decide.
OFFER_KINDS = {"offer_made", "shift_claimed", "handover_done"}


HOME = "/"


def month_to_open(day) -> str | None:
    """ "2026-12-01" -> "2026-12"; the month "Kiedy mogę" opens on (today's when the period has started)."""
    try:
        start = date.fromisoformat(str(day))
    except ValueError:
        return None
    return max(start, timezone.localdate()).strftime("%Y-%m")


def first_day_set(payload: dict) -> str | None:
    """The first day the manager changed in the person's availability, else the period they completed."""
    return next(iter(payload.get("days") or ()), None) or payload.get("start")


def push_path(kind: str, payload: dict) -> str:
    """The app's screen a push notification opens: the shift or period it is about, else the closest screen.

    Routes and their search parameters are the SPA's (`frontend/src/routes`); unknown ids only open the screen.
    `closed`: set by the list of notifications when the period asked about is not open any more.
    """
    p = payload or {}

    def q(value) -> str:
        return quote(str(value), safe="")

    match kind:
        case "availability_requested" if p.get("closed") != "published":
            month = month_to_open(p.get("start"))
            return f"/kiedy-moge?miesiac={month}" if month else "/kiedy-moge"
        case "availability_set" | "leave_approved" | "leave_rejected":
            month = month_to_open(first_day_set(p))
            return f"/kiedy-moge?miesiac={month}" if month else "/kiedy-moge"
        case "schedule_published" | "availability_requested":
            start = p.get("start")
            return f"/grafik?dzien={q(max(str(start), timezone.localdate().isoformat()))}" if start else "/grafik"
        case "schedule_deleted" | "shifts_taken_off":
            return "/grafik"
        case "schedule_restored":
            return "/grafik"
        case "back_in_location":
            return "/grafik"
        case "shift_offered":
            return f"/grafik?oferta={q(p['offer_id'])}" if p.get("offer_id") else "/grafik"
        case "request_ended" | "request_to_assistant":
            return "/kiedy-moge"
        case "hours_reported":
            return "/kierownik/godziny"
        case "leave_requested" | "leave_auto_approved" | "leave_cancelled":
            return "/kierownik/urlopy"
        case "request_for_manager":
            if p.get("location_id"):
                return f"/kierownik/lokal/{q(p['location_id'])}/dyspozycje"
            return "/kierownik"
        case "person_back":
            return f"/kierownik/lokal/{q(p['location_id'])}/grafik" if p.get("location_id") else "/kierownik"
        case "shift_emptied" | "account_deleted" | "shifts_freed":
            if p.get("location_id") and p.get("period_id"):
                return f"/kierownik/lokal/{q(p['location_id'])}/grafik?okres={q(p['period_id'])}"
            return "/kierownik"
        case "invitation_declined":
            return f"/kierownik/lokal/{q(p['location_id'])}/pracownicy" if p.get("location_id") else "/kierownik"
        case "rules_changed":
            return f"/kierownik/historia?lokal={q(p['location_id'])}" if p.get("location_id") else "/kierownik/historia"
        case "borrowed":
            return "/kierownik/oddane-zmiany"
        case "company_taken_over" | "made_manager":
            return "/kierownik"
    if kind in OFFER_KINDS:
        return (
            f"/kierownik/oddane-zmiany?oferta={q(p['offer_id'])}" if p.get("offer_id") else "/kierownik/oddane-zmiany"
        )
    if kind in MY_SHIFT_KINDS and p.get("date"):
        return f"/grafik?dzien={q(p['date'])}"
    return "/grafik" if kind in MY_SHIFT_KINDS or kind == "bank_account_set" else HOME


# Nothing behind these in the app: the offer of a borrowed shift is another location's, the account number is in
# "Twoje dane" at the top of every screen. Their push still opens the app.
_NOTHING_TO_OPEN = {"borrowed", "bank_account_set"}


def notification_path(kind: str, payload: dict) -> str | None:
    """What a tap opens in the list of notifications: the same as from the push, None when there is nothing to open."""
    if kind in _NOTHING_TO_OPEN or (payload or {}).get("closed") == "arranging":
        return None
    path = push_path(kind, payload)
    return None if path == HOME else path


APP = "Grafikomat"
# The bold first line of a push: two or three words that say what happened, so that it makes sense on a lock screen
# without opening the phone. The system shows the app's name above it by itself.
TITLES = {
    "availability_requested": "Podaj dyspozycje",
    "availability_set": "Zmienione dyspozycje",
    "schedule_published": "Nowy grafik",
    "schedule_restored": "Grafik przywrócony",
    "schedule_deleted": "Grafik usunięty",
    "shift_offered": "Zmiana do wzięcia",
    "offer_made": "Oddana zmiana",
    "borrowed": "Zmiana w innym lokalu",
    "shift_claimed": "Zmiana do decyzji",
    "offer_claimed": "Ktoś chce Twoją zmianę",
    "claim_approved": "Bierzesz zmianę",
    "claim_rejected": "Brak zgody na zmianę",
    "offer_taken": "Zmiana oddana",
    "claim_taken": "Bierzesz zmianę",
    "offer_taken_auto": "Zmiana oddana",
    "handover_done": "Zmiana przejęta",
    "offer_cancelled": "Nie musisz brać zmiany",
    "request_for_manager": "Prośba do przeczytania",
    "request_ended": "Prośba zakończona",
    "request_to_assistant": "Twoja prośba",
    "offer_opened_for_you": "Twoja zmiana do wzięcia",
    "offer_closed": "Zmiana zostaje Twoja",
    "shift_assigned": "Nowa zmiana",
    "shift_unassigned": "Jedna zmiana mniej",
    "shift_swapped": "Zamiana zmian",
    "offer_expired": "Oddanie nieaktualne",
    "shift_removed": "Jedna zmiana mniej",
    "hours_reported": "Godziny do decyzji",
    "leave_requested": "Urlop do decyzji",
    "leave_auto_approved": "Nowy urlop",
    "leave_cancelled": "Urlop odwołany",
    "leave_approved": "Urlop zatwierdzony",
    "leave_rejected": "Brak zgody na urlop",
    "hours_approved": "Godziny zatwierdzone",
    "hours_rejected": "Brak zgody na godziny",
    "hours_set": "Zmienione godziny",
    "hours_lost": "Godziny nieaktualne",
    "shift_emptied": "Zmiana bez obsady",
    "account_deleted": "Usunięte konto",
    "invitation_declined": "Odrzucone zaproszenie",
    "shifts_freed": "Zmiany bez obsady",
    "shifts_taken_off": "Mój grafik",
    "back_in_location": "Wracasz do lokalu",
    "person_back": "Powrót do lokalu",
    "made_manager": "Nowa rola: kierownik",
    "manager_role_taken": "Zmiana roli",
    "company_taken_over": "Firma należy do Ciebie",
    "rules_changed": "Zmiana zasad",
    "bank_account_set": "Numer konta do wypłaty",
}


def push_title(kind: str, payload: dict) -> str:
    p = payload or {}
    if (kind == "schedule_published" and p.get("changed")) or (
        kind in ("shift_assigned", "shift_unassigned") and p.get("past")
    ):
        return "Grafik poprawiony"
    return TITLES.get(kind, APP)


def push_text(kind: str, payload: dict) -> str:
    """What a push shows on the lock screen and passes through Apple's and Google's servers: the app's text, except
    for the payout account, whose digits stay in the app."""
    if kind == "bank_account_set":
        return "Kierownik zmienił Twój numer konta do wypłaty. Sprawdź w „Twoje dane” w aplikacji."
    return notification_text(kind, payload)


def location_manager_ids(location: Location) -> list:
    """Users who decide about a location: the company's owners and the managers assigned to it (never the
    Grafikomat team's hidden access)."""
    rows = Membership.objects.for_company(location.company_id).filter(role__in=(Role.OWNER, Role.MANAGER), hidden=False)
    owners = rows.filter(role=Role.OWNER).values_list("user_id", flat=True)
    managers = rows.filter(role=Role.MANAGER, locations=location).values_list("user_id", flat=True)
    return list(owners) + list(managers)


def tell_managers_of_request(row) -> None:
    """An employee's message the managers of its location have to read themselves (`TextRequest`)."""
    location = row.location
    notify(
        row.company_id,
        location_manager_ids(location),
        "request_for_manager",
        {
            "employee_name": row.employee.membership.user.full_name or "Pracownik",
            "text": row.text[:80],
            "location_name": location.name,
            "location_id": str(location.pk),
        },
    )


def _day(value: str | None) -> str:
    """ "czw. 4 lutego", as on the screens."""
    if not value:
        return ""
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return value
    return f"{WEEKDAYS[day.weekday()]} {_day_and_month(day)}"


def _day_and_month(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]}"


def _date(value: str | None) -> str:
    """ "1 grudnia 2026" (no weekday: the first day of a period or month)."""
    try:
        day = date.fromisoformat(value or "")
    except ValueError:
        return value or ""
    return f"{_day_and_month(day)} {day.year}"


def _span(first: date, last: date) -> str:
    """ "1–28 lutego", "28 stycznia – 3 lutego", "4 lutego"."""
    if first == last:
        return _day_and_month(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day}–{_day_and_month(last)}"
    return f"{_day_and_month(first)} – {_day_and_month(last)}"


def _range(payload: dict) -> str:
    start, end = payload.get("start"), payload.get("end")
    try:
        return _span(date.fromisoformat(start or ""), date.fromisoformat(end or ""))
    except ValueError:
        return f"{_day(start)} – {_day(end)}"


def _hours(start: str | None, end: str | None) -> str:
    """ "06:00", "14:00" -> "6:00–14:00"."""
    return f"{(start or '').removeprefix('0')}–{(end or '').removeprefix('0')}"


def shift_words(payload: dict) -> str:
    """'pt. 11 grudnia, 6:00–14:00, Sprzedawca, Piekarnia Rynek'"""
    parts = [f"{_day(payload.get('date'))}, {_hours(payload.get('start_time'), payload.get('end_time'))}"]
    parts += [str(payload[key]) for key in ("position_name", "location_name") if payload.get(key)]
    return ", ".join(parts)


def length_words(minutes: int) -> str:
    """90 -> "1 h 30 min", 120 -> "2 h", 45 -> "45 min" (the sign is dropped)."""
    hours, rest = divmod(abs(minutes), 60)
    if hours and rest:
        return f"{hours} h {rest} min"
    return f"{hours} h" if hours else f"{rest} min"


def difference_words(minutes: int) -> str:
    """+60 -> "nadgodziny: +1 h", -120 -> "krócej o 2 h", 0 -> "tyle samo godzin"."""
    if minutes > 0:
        return f"nadgodziny: +{length_words(minutes)}"
    if minutes < 0:
        return f"krócej o {length_words(minutes)}"
    return "tyle samo godzin"


def hours_words(payload: dict) -> str:
    """'pt. 20 listopada, 6:00–15:00 zamiast 6:00–14:00 (nadgodziny: +1 h)'; without the difference when the manager
    only changed the plan of a shift that has not started (`in_advance`)."""
    words = (
        f"{_day(payload.get('date'))}, {_hours(payload.get('start_time'), payload.get('end_time'))} zamiast "
        f"{_hours(payload.get('planned_start_time'), payload.get('planned_end_time'))}"
    )
    if payload.get("in_advance"):
        return words
    return f"{words} ({difference_words(int(payload.get('difference') or 0))})"


# Days named in one sentence; the rest are counted.
DAYS_NAMED = 5


def _days_words(days: list[str]) -> str:
    """'pt. 2 stycznia, sob. 3 stycznia', 'pt. 2 stycznia, … i jeszcze 12 dni'."""
    if len(days) <= DAYS_NAMED + 1:
        return ", ".join(_day(day) for day in days)
    return f"{', '.join(_day(day) for day in days[:DAYS_NAMED])} i jeszcze {len(days) - DAYS_NAMED} dni"


# Stretches of days named in one sentence; the days after them are counted.
STRETCHES_NAMED = 3


def stretches_words(days: list[str], span: Callable[[date, date], str] = _span) -> str:
    """Leave in words: '1–5 lutego', '1 lutego, 3–5 lutego'. `span` writes one stretch: its first day and last."""
    stretches: list[list[date]] = []
    for day in map(date.fromisoformat, days):
        if stretches and (day - stretches[-1][-1]).days == 1:
            stretches[-1].append(day)
        else:
            stretches.append([day])
    named, rest = stretches[:STRETCHES_NAMED], sum(len(s) for s in stretches[STRETCHES_NAMED:])
    words = ", ".join(span(stretch[0], stretch[-1]) for stretch in named)
    if rest:
        words += f" i jeszcze {rest} {'dzień' if rest == 1 else 'dni'}"
    return words


def _told(count: int) -> str:
    """'Powiadomienie poszło do jednej osoby', 'Powiadomienie poszło do 38 osób'."""
    return f"Powiadomienie poszło do {'jednej osoby' if count == 1 else f'{count} osób'}"


def _free_shifts(payload: dict) -> str:
    """'jest wolna zmiana pt. 4 lutego', 'są wolne zmiany (3), najbliższa pt. 4 lutego'."""
    count, nearest = int(payload.get("count") or 1), _day(payload.get("date"))
    return f"jest wolna zmiana {nearest}" if count == 1 else f"są wolne zmiany ({count}), najbliższa {nearest}"


def notification_text(kind: str, payload: dict) -> str:
    p = payload or {}
    shift = shift_words(p)
    giver = p.get("offered_by_name") or "Ktoś"
    taker = p.get("claimed_by_name") or "Ktoś"
    match kind:
        case "availability_requested":
            asked = f"o dyspozycje na okres {_range(p)} ({p.get('location_name', '')})"
            if p.get("closed") == "published":
                return f"Kierownik prosił {asked}. Grafik na ten okres jest już opublikowany. Sprawdź swoje zmiany."
            if p.get("closed"):
                return (
                    f"Kierownik prosił {asked}. Grafik na ten okres jest już układany, więc tych dni nie zmienisz. "
                    "Swoje zmiany zobaczysz w „Mój grafik”, gdy kierownik go opublikuje."
                )
            text = f"Kierownik prosi {asked}. Zaznacz, kiedy możesz pracować, najpóźniej do {_day(p.get('deadline'))}."
            if p.get("lasting_cannot"):
                text += " Masz prośbę na stałe „nie mogę”. Zaznacz ją w kalendarzu przyciskiem w „Twoje prośby”."
            return text
        case "availability_set":
            if p.get("complete"):
                # The same save may change days of other months, which "na okres" does not cover.
                others = [d for d in p.get("days") or [] if not str(p.get("start")) <= d <= str(p.get("end"))]
                return (
                    f"Kierownik wpisał za Ciebie dyspozycje na okres {_range(p)} ({p.get('location_name', '')}). "
                    + (f"Zmienił też inne dni: {_days_words(others)}. " if others else "")
                    + "Nie musisz ich już wysyłać. Sprawdź je w „Kiedy mogę”."
                )
            return f"Kierownik zmienił Twoje dyspozycje: {_days_words(p.get('days') or [])}. Sprawdź je w „Kiedy mogę”."
        case "schedule_published":
            where = f"na okres {_range(p)} ({p.get('location_name', '')})"
            if p.get("changed"):
                return f"Grafik {where} został poprawiony. Sprawdź swoje zmiany."
            return f"Jest nowy grafik {where}. Sprawdź swoje zmiany."
        case "schedule_deleted":
            where = f"na okres {_range(p)} ({p.get('location_name', '')})"
            if p.get("started_stay"):
                return (
                    f"Kierownik usunął grafik {where}. Zostały tylko zmiany, które już się zaczęły. "
                    "Poczekaj na nowy grafik."
                )
            return f"Kierownik usunął grafik {where}. Te zmiany są nieaktualne. Poczekaj na nowy grafik."
        case "schedule_restored":
            where = f"na okres {_range(p)} ({p.get('location_name', '')})"
            return f"Kierownik przywrócił usunięty grafik {where}. Jest znowu aktualny. Sprawdź swoje zmiany."
        case "shift_offered":
            return f"{giver} oddaje zmianę: {shift}. Jeśli możesz ją wziąć, naciśnij „Weź zmianę” w „Mój grafik”."
        case "offer_made":
            if not p.get("able"):
                return (
                    f"{giver} oddaje zmianę {shift}, ale nikt inny nie może jej teraz wziąć. "
                    "Do decyzji ta osoba nadal ma tę zmianę; może warto porozmawiać."
                )
            who = "która może" if p["able"] == 1 else "które mogą"
            return f"{giver} oddaje zmianę {shift}. {_told(p['able'])}, {who} ją wziąć."
        case "borrowed":
            if p.get("auto"):
                return (
                    f"{taker} (Twój lokal) bierze zmianę w innym lokalu: {shift}. "
                    "Tamten lokal przekazuje oddane zmiany bez zatwierdzania."
                )
            return (
                f"{taker} (Twój lokal) bierze zmianę w innym lokalu: {shift}. Zatwierdził to kierownik tamtego lokalu."
            )
        case "shift_claimed":
            return f"{taker} chce wziąć zmianę od: {giver} ({shift}). Zatwierdź albo odrzuć w „Oddane zmiany”."
        case "offer_claimed":
            return (
                f"{taker} chce wziąć Twoją zmianę {shift}. Teraz zdecyduje kierownik. Do decyzji to nadal Twoja zmiana."
            )
        case "claim_approved":
            return f"Kierownik zatwierdził: bierzesz zmianę {shift}. Jest już w Twoim grafiku."
        case "claim_rejected":
            return f"Kierownik nie zatwierdził wzięcia zmiany {shift}. Ta zmiana nie jest Twoja."
        case "offer_taken":
            return f"Kierownik zatwierdził: Twoją zmianę {shift} bierze {taker}. Nie musisz na nią przychodzić."
        case "claim_taken":
            return f"Bierzesz zmianę {shift}. Jest już w Twoim grafiku."
        case "offer_taken_auto":
            return f"Twoją zmianę {shift} bierze {taker}. Nie musisz na nią przychodzić."
        case "handover_done":
            return (
                f"{taker} bierze zmianę od: {giver} ({shift}). Grafik już się zmienił, bo w zasadach lokalu "
                "przejęcie oddanej zmiany jest bez zatwierdzania."
            )
        case "offer_cancelled":
            return f"{giver} jednak zostaje na zmianie {shift}. Nie musisz jej brać."
        case "request_for_manager":
            where = f" lokalu {p['location_name']}" if p.get("location_name") else ""
            return (
                f"Nowa prośba do przeczytania. {p.get('employee_name') or 'Pracownik'} pisze: „{p.get('text', '')}”. "
                f"Znajdziesz ją w zakładce „Dyspozycje”{where}."
            )
        case "request_ended":
            where = f" ({p['location_name']})" if p.get("location_name") else ""
            return (
                f"Kierownik zakończył Twoją prośbę na stałe „{p.get('text', '')}”{where}. "
                f"Od {_date(p.get('from'))} nie liczy się przy układaniu grafiku."
            )
        case "request_to_assistant":
            return (
                f"Kierownik dał Twoją prośbę „{p.get('text', '')}” do przeczytania asystentowi AI (zewnętrzna "
                "usługa), żeby generator mógł ją uwzględnić."
            )
        case "offer_opened_for_you":
            if not p.get("able"):
                return (
                    f"Kierownik szuka kogoś na Twoją zmianę {shift}, ale nikt inny nie może jej teraz wziąć. "
                    "To nadal Twoja zmiana."
                )
            return (
                f"Kierownik szuka kogoś na Twoją zmianę {shift}. {_told(p['able'])}. "
                "Dopóki nikt jej nie weźmie, to nadal Twoja zmiana."
            )
        case "offer_closed":
            return f"Kierownik zakończył oddawanie zmiany {shift}. To nadal Twoja zmiana."
        case "shift_assigned":
            if p.get("past"):
                return f"Kierownik poprawił grafik: zmiana {shift} jest teraz zapisana na Ciebie."
            return f"Kierownik wpisał Cię na zmianę {shift}. Jest już w Twoim grafiku."
        case "shift_unassigned":
            if p.get("past"):
                return f"Kierownik poprawił grafik: zmiana {shift} jest teraz zapisana na inną osobę ({taker})."
            return f"Kierownik zdjął Cię ze zmiany {shift}. Bierze ją {taker}. Nie musisz na nią przychodzić."
        case "shift_swapped":
            return (
                f"Kierownik zamienił Twoje zmiany z: {p.get('with_name') or 'inna osoba'}. "
                f"Zamiast {shift_words(p.get('given') or {})} masz teraz {shift}."
            )
        case "offer_expired":
            return f"Oddanie zmiany {shift} jest nieaktualne, bo grafik się zmienił. Sprawdź „Mój grafik”."
        case "shift_removed":
            return (
                f"Kierownik zdjął Cię ze zmiany {shift}, bo w tym czasie pracujesz w lokalu {p.get('moved_to', '')}. "
                "Sprawdź „Mój grafik”."
            )
        case "hours_reported":
            # The full stop comes after the closing quotation mark, so not also the person's own before it.
            reason = f" Powód: „{p['reason'].strip().removesuffix('.')}”." if p.get("reason") else ""
            where = f" ({p['location_name']})" if p.get("location_name") else ""
            return (
                f"{p.get('employee_name') or 'Pracownik'} zgłasza inne godziny{where}: {hours_words(p)}.{reason} "
                "Zatwierdź albo odrzuć w „Godziny”."
            )
        case "leave_requested":
            reason = {
                "shift": "Ta osoba ma wtedy zmianę w grafiku",
                "refused": "Na któryś z tych dni nie było wcześniej zgody",
            }.get(p.get("waits"))
            why = f"{reason}, więc urlop nie zatwierdził się automatycznie. " if reason else ""
            return (
                f"{p.get('employee_name') or 'Pracownik'} prosi o urlop: {stretches_words(p.get('days') or [])}. "
                f"{why}Zatwierdź albo odrzuć w „Urlopy”."
            )
        case "leave_auto_approved":
            return (
                f"{p.get('employee_name') or 'Pracownik'} ma urlop: {stretches_words(p.get('days') or [])}. "
                "Zatwierdził się automatycznie. Zgodę możesz cofnąć w „Urlopy”."
            )
        case "leave_cancelled":
            if p.get("opened"):
                return (
                    f"{p.get('employee_name') or 'Pracownik'} nie ma już urlopu: "
                    f"{stretches_words(p.get('days') or [])}. Inny kierownik zmienił te dni w dyspozycjach."
                )
            return (
                f"{p.get('employee_name') or 'Pracownik'} rezygnuje z zatwierdzonego urlopu: "
                f"{stretches_words(p.get('days') or [])}."
            )
        case "leave_approved":
            return f"Kierownik zatwierdził Twój urlop: {stretches_words(p.get('days') or [])}."
        case "leave_rejected":
            what = "cofnął zgodę na Twój urlop" if p.get("withdrawn") else "nie zatwierdził Twojego urlopu"
            return (
                f"Kierownik {what}: {stretches_words(p.get('days') or [])}. W kalendarzu te dni to nadal „nie mogę”. "
                "Jeśli możesz wtedy pracować, zmień je w „Kiedy mogę”."
            )
        case "hours_approved":
            return f"Kierownik zatwierdził Twoje godziny: {hours_words(p)}. Tak liczy się ta zmiana."
        case "hours_rejected":
            return (
                f"Kierownik nie zatwierdził zgłoszonych godzin: {hours_words(p)}. "
                "Ta zmiana liczy się tak, jak przed zgłoszeniem."
            )
        case "hours_set":
            if p.get("start_time") == p.get("planned_start_time") and p.get("end_time") == p.get("planned_end_time"):
                return (
                    f"Kierownik przywrócił poprzednie godziny Twojej zmiany {_day(p.get('date'))}: "
                    f"{_hours(p.get('start_time'), p.get('end_time'))}."
                )
            if p.get("in_advance"):
                return f"Kierownik zmienił w grafiku godziny Twojej zmiany: {hours_words(p)}."
            return f"Kierownik zmienił godziny Twojej zmiany: {hours_words(p)}. Tak liczy się ta zmiana."
        case "hours_lost":
            if p.get("overlap"):  # written until 1.01.2027
                return (
                    f"Po zmianie grafiku Twoje zatwierdzone godziny nachodzą na inną Twoją zmianę, więc już się nie "
                    f"liczą: {hours_words(p)}. Liczą się godziny z grafiku."
                )
            if p.get("replanned"):
                what = "zatwierdzone godziny już się nie liczą" if p.get("approved") else "zgłoszenie godzin wygasło"
                return (
                    f"Kierownik zmienił w grafiku godziny tej zmiany, więc Twoje {what}: {hours_words(p)}. "
                    "Liczą się godziny z grafiku."
                )
            where = f" lokalu {p['location_name']}" if p.get("location_name") else ""
            if p.get("approved"):
                return (
                    f"Nie masz już tej zmiany w grafiku{where}, więc jej zatwierdzone godziny już się nie liczą: "
                    f"{hours_words(p)}."
                )
            return f"Nie masz już tej zmiany w grafiku{where}, więc Twoje zgłoszenie godzin wygasło: {hours_words(p)}."
        case "shift_emptied":
            return (
                f"{p.get('employee_name') or 'Ktoś'} pracuje w tym czasie w lokalu {p.get('moved_to', '')}, "
                f"więc zmiana {shift} jest pusta. Znajdź kogoś na nią w „Grafik”."
            )
        case "account_deleted":
            count = int(p.get("count") or 1)
            shifts = "zmianę" if count == 1 else f"zmiany ({count}), najbliższą"
            return (
                f"Ktoś z lokalu {p.get('location_name', '')} usunął konto, a ma jeszcze {shifts} "
                f"{_day(p.get('date'))}. W „Grafik” zobaczysz tam „Osoba usunięta”. Wpisz kogoś innego."
            )
        case "invitation_declined":
            text = (
                f"{p.get('name') or 'Ktoś'}: zaproszenie do lokalu {p.get('location_name', '')} odrzucone. "
                "Tej osoby nie ma już na liście pracowników."
            )
            if count := int(p.get("count") or 0):
                if p.get("freed"):
                    text += f" W grafiku {_free_shifts(p)}. Wpisz kogoś innego w „Grafik”."
                else:
                    shifts = "zmianę" if count == 1 else f"zmiany ({count}), najbliższą"
                    text += f" W grafiku ma jeszcze {shifts} {_day(p.get('date'))}. Wpisz kogoś innego."
            return text
        case "shifts_freed":
            return (
                f"{p.get('name') or 'Ktoś'} nie będzie już pracować w lokalu {p.get('location_name', '')}, "
                f"więc w grafiku {_free_shifts(p)}. Wpisz kogoś innego w „Grafik”."
            )
        case "shifts_taken_off":
            return (
                f"Nie pracujesz już w lokalu {p.get('location_name', '')}, więc nie masz tam zmian. "
                "Sprawdź „Mój grafik”."
            )
        case "back_in_location":
            shifts = " Twoje zmiany, które były jeszcze wolne, wróciły do Ciebie." if p.get("shifts") else ""
            return (
                f"Znowu pracujesz w lokalu {p.get('location_name', '')}. Usunięcie zostało cofnięte.{shifts} "
                "Sprawdź „Mój grafik”."
            )
        case "person_back":
            return (
                f"{p.get('name') or 'Ktoś'} znowu pracuje w lokalu {p.get('location_name', '')}: usunięcie zostało "
                "cofnięte. Zmiany tej osoby, które były jeszcze wolne, wróciły do niej."
            )
        case "made_manager":
            return f"Jesteś teraz kierownikiem lokalu {p.get('location_name', '')}. Znajdziesz go w panelu kierownika."
        case "manager_role_taken":
            return f"Nie jesteś już kierownikiem lokalu {p.get('location_name', '')}."
        case "company_taken_over":
            return (
                f"Firma „{p.get('company_name', '')}” należy teraz do Ciebie, bo dotychczasowy właściciel usunął konto."
            )
        case "rules_changed":
            names = [str(name) for name in p.get("location_names") or ()]
            rules = [f"„{rule}”" for rule in p.get("rules") or ()]
            where = f"lokalu {names[0]}" if len(names) == 1 else f"{len(names)} Twoich lokali ({', '.join(names)})"
            what = ", ".join(rules[:3]) + (f" i jeszcze {len(rules) - 3}" if len(rules) > 3 else "")
            return f"Zmiana w „Zasadach” {where}: {what}. Zapisane przez: {p.get('by') or 'właściciel'}."
        case "bank_account_set":
            if not p.get("ending"):
                return "Kierownik usunął Twój numer konta do wypłaty. Możesz go wpisać w „Twoje dane” na górze ekranu."
            return (
                f"Kierownik zapisał Twój numer konta do wypłaty (kończy się na {p['ending']}). Jeśli to pomyłka, "
                "popraw go w „Twoje dane” na górze ekranu."
            )
    return "Masz nowe powiadomienie."
