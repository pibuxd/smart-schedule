"""Polish names for model fields that have none of their own, for the lists, filters and forms of the admin.

Given while the server starts, not on the models: there each name would take a migration that changes nothing in the
database. `makemigrations` does not see them."""

from django.apps import apps

LABELS = {
    "assignment": "zmiana",
    "at": "kiedy",
    "attempts": "próby",
    "by": "kto zmienił",
    "code": "kod",
    "code_hash": "skrót kodu",
    "created_at": "kiedy",
    "created_by": "kto dodał",
    "date": "dzień",
    "days_added": "dodane dni",
    "decided_at": "rozpatrzone",
    "decided_by": "kto rozpatrzył",
    "employee": "pracownik",
    "end_at": "koniec",
    "ended_by": "kto zakończył",
    "error": "błąd",
    "expires_at": "ważny do",
    "finished_at": "zakończone",
    "for_testers": "dla testerów",
    "from_employee": "kto wcześniej",
    "from_run": "z układania",
    "from_time": "od godziny",
    "from_time_2": "drugie godziny od",
    "generation_run": "układanie grafiku",
    "group": "grupa",
    "invited_by": "kto zaprosił",
    "ip": "adres IP",
    "location": "lokal",
    "membership": "członkostwo",
    "offer": "oddana zmiana",
    "offered_by": "kto oddaje",
    "one_shift": "najwyżej jedna zmiana",
    "payload": "dane",
    "period": "okres grafiku",
    "periods": "okresy grafiku",
    "phone_e164": "numer telefonu",
    "position": "stanowisko",
    "position_tiebreak": "kolejność przy tym samym miejscu",
    "processing_started_at": "początek odczytu",
    "published_at": "opublikowana",
    "queue_name": "kolejka",
    "read_at": "przeczytane",
    "reason": "powód",
    "redeemed_at": "kiedy",
    "requested_by": "kto zlecił",
    "rule_set": "ustalenia",
    "sandbox": "tryb testowy",
    "screen_period": "okres na ekranie",
    "shift": "zmiana",
    "shift_type": "typ zmiany",
    "slot_key": "klucz miejsca",
    "solver_status": "wynik układania",
    "source": "skąd",
    "source_request": "z wiadomości",
    "start_at": "początek",
    "started_at": "rozpoczęte",
    "state": "zaznaczenie",
    "status": "stan",
    "submitted_at": "kiedy",
    "success": "udana",
    "supersedes": "zastępuje",
    "task_name": "zadanie",
    "time_ms": "czas (ms)",
    "to_employee": "kto teraz",
    "to_time": "do godziny",
    "to_time_2": "drugie godziny do",
    "updated_at": "zmienione",
    "used_at": "użyty",
    "user": "osoba",
    "version": "wersja grafiku",
    "weekday": "dzień tygodnia",
    # Where the common name says too little.
    "notifications.PushDevice.created_at": "dodany",
    "scheduling.ScheduleVersion.status": "stan wersji",
    "tenancy.Company.created_at": "założona",
    "tenancy.Company.created_by": "kto założył",
    "worktime.HoursChange.requested_by": "kto zgłosił",
}


def name_fields() -> None:
    for model in apps.get_models():
        if not model.__module__.startswith(("apps.", "procrastinate.")):
            continue
        for field in (*model._meta.fields, *model._meta.many_to_many):
            label = LABELS.get(f"{model._meta.label}.{field.name}") or LABELS.get(field.name)
            if label and field._verbose_name is None:
                field.verbose_name = label
