"""Regression cases for the privacy, scheduling and assistant review."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time
from threading import Barrier
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.db import connections
from ninja.errors import HttpError

from apps.accounts.deletion import delete_account
from apps.assistant import llm, services, tools
from apps.assistant.models import AssistantCommand
from apps.assistant.privacy import redact_accounts, redact_text
from apps.availability.models import TextRequest
from apps.pay.services import seconds_inside
from apps.scheduling import editing, generation
from apps.scheduling.models import Assignment
from apps.tenancy.models import Location, Membership, Role
from apps.tenancy.people_list import MAX_LINES, text_lines
from apps.worktime import services as worktime
from tests.test_assistant import question
from tests.test_generation import TODAY, _ctx
from tests.test_generation import shop as shop


@pytest.mark.parametrize(
    ("start", "end", "elapsed"),
    [
        ((2026, 10, 24), (2026, 10, 25), 9),
        ((2026, 3, 28), (2026, 3, 29), 7),
    ],
)
def test_night_pay_uses_elapsed_time(start, end, elapsed):
    tz = ZoneInfo("Europe/Warsaw")
    window = SimpleNamespace(start_time=time(22), end_time=time(6), weekdays=127)
    actual = seconds_inside(window, datetime(*start, 21, tzinfo=tz), datetime(*end, 7, tzinfo=tz), tz)
    assert actual / 3600 == elapsed


def test_nonexistent_wall_time_cannot_be_submitted():
    tz = ZoneInfo("Europe/Warsaw")
    start_at = datetime(2026, 3, 29, 1, tzinfo=tz)
    shift = SimpleNamespace(location=SimpleNamespace(timezone=tz.key), date=start_at.date(), start_at=start_at)
    with pytest.raises(HttpError, match="nie istnieje"):
        worktime.resolve(shift, time(2, 30), time(3, 15))
    start, end = worktime.resolve(shift, time(1, 30), time(3, 15))
    assert (end - start).total_seconds() == 45 * 60


def test_privacy_keeps_calendar_and_routing_data():
    uid = "12345678-1234-1234-1234-123456789012"
    details = f"{uid}, 2026-03-29. PL61 1090 1014 0000 0712 1981 2874 jutro, tel. +48 500 123 456."
    clean = redact_text(details)
    assert clean == f"{uid}, 2026-03-29. [rachunek] jutro, tel. [numer]."
    assert redact_accounts(details) == clean.replace("[numer]", "+48 500 123 456")
    assert redact_text("61 1090 1014 0000 0712 1981 2874") == "[rachunek]"


def test_tool_totals_and_filter_validation():
    report = next(t for t in tools.MANAGER_TOOLS if t.name == "hours_report")
    body = {
        "total": 100,
        "pay": 3000,
        "rows": [{"name": "Anna", "total": 10, "pay": 300}, {"name": "Ola", "total": 90, "pay": 2700}],
    }
    filtered = tools.narrowed(report, body, {"person": "Anna"})
    assert filtered["total"] == 10 and filtered["pay"] == 300
    assert [r["name"] for r in filtered["rows"]] == ["Anna"]
    schedule = next(t for t in tools.MANAGER_TOOLS if t.name == "schedule_version")
    args = {"version_id": "00000000-0000-0000-0000-000000000001"}
    for filters in (
        {"date_from": "2026-02-31"},
        {"date_to": "2026-03-01extra"},
        {"date_from": "2026-04-04", "date_to": "2026-04-03"},
    ):
        assert tools.argument_error(schedule, {**args, **filters})


def test_grounding_requires_a_complete_related_read():
    reply = "Za 8 godzin dostaniesz 320 zł."
    box = tools.employee_toolbox(None, "tenant")

    def verify(message):
        return tools.verified_answer(box, "my_schedule", message, "Ile dostanę za zmianę?")

    assert verify(reply) == tools.NO_VERIFIED_DATA
    box.evidence["my_schedule"] = tools.read_evidence(
        {"hours": 8, "pay": 320, "shifts": [{"date": "2026-03-14"}]}, "marzec"
    )
    assert verify(reply) == reply + " (Zakres: marzec.)"
    for unsupported in ("Za 9 godzin dostaniesz 320 zł.", "Dostaniesz 321 zł.", "14.04 dostaniesz 320 zł."):
        assert verify(unsupported) == tools.NO_VERIFIED_DATA
    assert tools.verified_answer(box, "hours_report", reply, "Ile dostanę?") == tools.NO_VERIFIED_DATA


def test_oversized_people_list_is_rejected_as_a_whole():
    with pytest.raises(HttpError) as err:
        text_lines("\n".join(f"Osoba {n}" for n in range(MAX_LINES + 1)))
    assert err.value.status_code == 400


def test_deleting_author_scrubs_chat_and_preserves_company(shop):
    loc, owner, heir = shop["location"], shop["manager"], shop["worker"]
    Membership.objects.filter(user=heir, company=loc.company).update(role=Role.MANAGER)
    command = AssistantCommand.objects.create(location=loc, created_by=owner, text="Moja wiadomość")
    assert delete_account(owner, {str(loc.company_id): str(heir.pk)})
    assert not AssistantCommand.objects.filter(pk=command.pk).exists()
    assert Membership.objects.get(user=heir, company=loc.company).role == Role.OWNER


def test_command_is_private_and_dismissal_clears_the_file(api, shop):
    loc, owner, other = shop["location"], shop["manager"], shop["worker"]
    membership = Membership.objects.get(user=other, company=loc.company)
    membership.role = Role.MANAGER
    membership.save()
    membership.locations.add(loc)
    row = AssistantCommand.objects.create(
        location=loc,
        created_by=owner,
        text="Załączam plik",
        attachment={"name": "lista.txt", "text": "Dane syntetyczne"},
    )
    url = f"/api/assistant-commands/{row.pk}"
    api.login(other)
    assert (
        api.get(url).status_code
        == api.post(url + "/apply", {}).status_code
        == api.post(url + "/dismiss", {}).status_code
        == 404
    )
    api.login(owner)
    assert api.post(url + "/dismiss", {}).status_code == 200
    assert services.run_command(row.pk) == "skipped"
    row.refresh_from_db()
    assert row.status == "dismissed" and row.attachment == {"name": "lista.txt"}


def test_revoking_management_stops_the_worker_before_context(shop, monkeypatch):
    owner = shop["manager"]
    row = AssistantCommand.objects.create(location=shop["location"], created_by=owner, text="Odczytaj grafik")
    Membership.objects.filter(user=owner, company=shop["company"]).update(role=Role.EMPLOYEE)
    monkeypatch.setattr(services, "command_context", lambda *args: pytest.fail("context after revocation"))
    assert services.run_command(row.pk) == "failed"


def test_pin_and_generation_cannot_race(shop):
    ctx, period = _ctx(shop), shop["period"]
    first = generation.request_generation(ctx, [period])[0]
    draft = generation.run_generation(first.pk, workers=1, time_limit_s=2, today=TODAY).versions.get()
    assignment = Assignment.objects.filter(shift__version=draft, employee__isnull=False).first()
    pending = generation.request_generation(ctx, [period])[0]
    with pytest.raises(HttpError) as exc:
        editing.set_pinned(draft, str(assignment.shift_id), True)
    assert exc.value.status_code == 409
    generation.cancel_generation(ctx, pending)
    assert editing.set_pinned(draft, str(assignment.shift_id), True).pinned


def test_worker_uses_the_local_day_of_the_message(shop, settings, monkeypatch):
    settings.OPENROUTER_API_KEY = "test-key"
    tz = ZoneInfo("Europe/Warsaw")
    shop["location"].timezone = tz.key
    shop["location"].save()
    written = datetime(2026, 12, 7, 23, 59, tzinfo=tz).astimezone(UTC)
    row = TextRequest.objects.create(
        employee=shop["employee"], period=shop["period"], text="A jutro?", created_at=written
    )
    seen = []

    def read(text, context, toolbox):
        seen.append(context)
        return question("O który lokal pytasz?")

    monkeypatch.setattr(llm, "read_request", read)
    assert services.interpret_request(row.pk) == "answered"
    assert "Dzisiaj: 2026-12-07" in seen[0] and "Teraz: 23:59" in seen[0]
    assert services.interpret_request(row.pk) == "skipped" and len(seen) == 1


@pytest.mark.django_db(transaction=True)
def test_monthly_limit_is_shared_by_competing_locations(shop, settings):
    settings.ASSISTANT_COMMANDS_MONTHLY_LIMIT = 1
    ctx = _ctx(shop)
    locations = [shop["location"], Location.objects.create(company=shop["company"], name="Drugi lokal")]
    start = Barrier(2, timeout=10)

    def submit(location):
        try:
            start.wait()
            services.submit_command(ctx, location, "Jak działa grafik?")
            return 201
        except HttpError as exc:
            return exc.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(submit, locations)) == [201, 429]
    assert AssistantCommand.objects.filter(company=shop["company"]).count() == 1


def test_payroll_reply_keeps_each_amount_with_the_right_person():
    report = {
        "month": "2026-12",
        "total": 12,
        "pay": 480,
        "rows": [
            {"name": "Anna", "total": 8, "pay": 320},
            {"name": "Ola", "total": 4, "pay": 160},
        ],
    }
    box = tools.employee_toolbox(None, "tenant")
    evidence = tools.read_evidence(report, "2026-12")
    evidence.report = tools.payroll_summary(report, evidence.scope)
    box.evidence["hours_report"] = evidence
    reply = tools.verified_answer(box, "hours_report", "Ola dostanie 320 zł.", "Ile dostanie Ola?")
    assert "Ola: 4 godz., 160,00 zł brutto" in reply and "Anna: 8 godz., 320,00 zł brutto" in reply
    assert "2026-12" in reply and "Ola dostanie 320" not in reply
