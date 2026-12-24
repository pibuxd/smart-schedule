"""Regressions from the independent QA: preserved intent, factual reads and conversational corrections."""

from datetime import UTC, datetime, timedelta

import pytest
from django.utils import timezone

from apps.assistant import context, llm, services
from apps.assistant.management.commands.assistant_misses import _command_reason, misses
from apps.assistant.models import AssistantCommand, AssistantRuleSet, ManagerInstruction
from apps.availability.models import AvailabilityDay, TextRequest
from apps.scheduling.models import Assignment, Shift
from apps.scheduling.problem_builder import build_problem
from engine.problem import RequestType
from tests.test_assistant import instruction, plan, reading, rule_change, run, send_request
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key


def submit_and_read(api, shop, monkeypatch, answer, text="Prośba"):
    api.login(shop["worker"])
    monkeypatch.setattr(llm, "read_request", lambda text, context, toolbox=None: answer)
    pk = send_request(api, shop, text).json()["id"]
    services.interpret_request(pk)
    return TextRequest.objects.get(pk=pk)


def test_work_on_a_specific_shift_survives_approval_and_reaches_engine(api, shop, with_key, monkeypatch):
    day = shop["period"].start.isoformat()
    AvailabilityDay.objects.create(employee=shop["employee"], date=day, state="cannot")
    api.login(shop["manager"])
    body = run(
        api,
        shop,
        monkeypatch,
        plan(
            reply="Dopisuję Annie poranną zmianę w tym dniu.",
            new_instructions=[
                instruction(
                    type="chce_pracowac",
                    other_person=None,
                    shift_type="Ranna",
                    dates=[day],
                )
            ],
        ),
    )
    assert "Ranna" in body["lines"][0]
    assert body["reply"] == "Dopisuję Annie poranną zmianę w tym dniu."  # the assistant's own words
    assert "nie gwarantują przydziału" in body["notes"][0]  # ... never read as a promise of a shift
    assert any("nie mogę" in n for n in body["notes"])
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
    [saved] = build_problem([shop["period"]]).problem.requests
    assert saved.type == "want_work" and saved.shift_type == str(shop["shift_type"].pk)


def test_incomplete_correction_does_not_remove_the_previous_instruction(api, shop, with_key, monkeypatch):
    old = ManagerInstruction.objects.create(
        rule_set=AssistantRuleSet.objects.get_or_create(
            company=shop["company"], location=shop["location"], period=shop["period"]
        )[0],
        employee=shop["employee"],
        location=shop["location"],
        position=1,
        data={"type": "wolne_dni", "weekdays": [4], "dates": []},
    )
    api.login(shop["manager"])
    body = run(
        api,
        shop,
        monkeypatch,
        plan(
            remove_instructions=[1],
            new_instructions=[
                instruction(
                    type="chce_pracowac",
                    other_person=None,
                    shift_type="Nieistniejąca",
                    dates=[str(shop["period"].start)],
                )
            ],
        ),
    )
    assert not body["can_apply"] and body["lines"] == []
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409
    assert ManagerInstruction.objects.get().pk == old.pk


def test_days_of_another_month_are_named_and_unrepresentable_fields_block(api, shop, with_key, monkeypatch):
    after = shop["period"].end + timedelta(days=1)
    row = submit_and_read(
        api,
        shop,
        monkeypatch,
        reading(
            dates=[str(shop["period"].start), str(after)],
            weekdays=[],
        ),
    )
    assert row.status == "interpreted" and row.interpretation["dates"] == [str(shop["period"].start)]
    assert f"Dni {after.day}.{after:%m} nie zapisuję tutaj" in row.interpretation["notes"][0]
    row = submit_and_read(api, shop, monkeypatch, reading(dates=[str(after), "2020-01-01"], weekdays=[]))
    assert row.status == "answered" and row.interpretation is None
    assert row.reply.startswith("Dni 1.01 już minęły") and "nie zapisuję tutaj" in row.reply
    row = submit_and_read(api, shop, monkeypatch, reading(shift_type="Ranna"))
    assert row.status == "needs_manager"  # days off plus shift restriction cannot be represented


@pytest.mark.parametrize("invalid", ["rule", "removal", "question", "too_many"])
def test_one_unusable_part_blocks_all_changes(api, shop, with_key, monkeypatch, invalid):
    api.login(shop["manager"])
    changes = {"new_instructions": [instruction()]}
    if invalid == "rule":
        changes["rule_changes"] = [rule_change("unknown", enabled=True)]
    elif invalid == "removal":
        changes["remove_instructions"] = [42]
    elif invalid == "question":
        changes["question"] = "Czy na pewno?"
    else:
        changes["new_instructions"] *= services.MAX_ACTIONS + 1
    body = run(api, shop, monkeypatch, plan(**changes))
    assert not body["can_apply"] and not body["lines"]
    assert _command_reason(AssistantCommand.objects.get(pk=body["id"])).startswith("rejected_plan:")
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409


def test_rule_explanation_is_not_reported_as_a_miss(api, shop, with_key, monkeypatch):
    api.login(shop["manager"])
    body = run(
        api,
        shop,
        monkeypatch,
        plan(
            informational=True,
            answer_source="guide",
            reply="Zasada odpoczynku określa minimalną przerwę między zmianami.",
        ),
    )
    assert not body["can_apply"] and body["reply"] == "Zasada odpoczynku określa minimalną przerwę między zmianami."
    assert _command_reason(AssistantCommand.objects.get(pk=body["id"])) == ""


def test_rejected_message_reaches_the_manager_only_when_forwarded_and_never_the_solver(
    api, shop, with_key, monkeypatch
):
    row = submit_and_read(
        api,
        shop,
        monkeypatch,
        reading(scope="out_of_scope"),
        "Jaka będzie jutro pogoda?",
    )
    assert row.status == "rejected"
    assert not build_problem([shop["period"]]).problem.requests
    mine = api.get(f"/api/me/requests?company_id={shop['company'].pk}&period_id={shop['period'].pk}").json()
    assert mine[0]["status"] == "rejected" and mine[0]["summary"] == services.OUT_OF_SCOPE_REQUEST_REPLY
    api.login(shop["manager"])
    assert api.get(f"/api/periods/{shop['period'].pk}/requests").json() == []
    api.login(shop["worker"])
    forwarded = api.patch(f"/api/me/requests/{row.pk}", {"understood": False}).json()
    assert forwarded["status"] == "needs_manager" and forwarded["summary"] is None
    api.login(shop["manager"])
    (seen,) = api.get(f"/api/periods/{shop['period'].pk}/requests").json()
    assert seen["text"] == "Jaka będzie jutro pogoda?" and seen["unread_reason"] == "rejected"
    assert seen["summary"] is None and seen["employee_corrected"] and not seen["can_reread"]
    # Forwarding is only a note for the manager: the generator still scores nothing from it.
    (unscored,) = build_problem([shop["period"]]).problem.requests
    assert unscored.type == RequestType.OTHER
    assert ("request", "rejected") in {(r[1], r[5]) for r in misses(timezone.now() - timedelta(days=1))}


def test_correction_replaces_old_days_and_preserves_audit_and_manager_priority(api, shop, with_key, monkeypatch):
    days = [str(shop["period"].start + timedelta(days=n)) for n in (17, 18, 19)]
    old = submit_and_read(api, shop, monkeypatch, reading(dates=days, weekdays=[]), "Wolne 18–20.")
    old.manager_priority = "higher"
    old.save()
    seen = {}

    def corrected(text, ctx, toolbox=None):
        seen["context"] = ctx
        return reading(dates=days[:2], weekdays=[], replaces_request=1)

    monkeypatch.setattr(llm, "read_request", corrected)
    pk = send_request(api, shop, "Wyjazd się skrócił: wolne tylko 18 i 19.").json()["id"]
    assert services.interpret_request(pk) == "interpreted"
    old.refresh_from_db()
    new = TextRequest.objects.get(pk=pk)
    assert "Wolne 18–20." in seen["context"]
    assert old.status == "superseded" and old.text == "Wolne 18–20."
    assert new.supersedes == old and new.manager_priority == "higher"
    [wish] = build_problem([shop["period"]]).problem.requests
    assert wish.id == pk and sorted(map(str, wish.dates)) == days[:2]
    assert services.interpret_request(pk) == "skipped"
    assert api.patch(f"/api/me/requests/{old.pk}", {"text": "Przywracam"}).status_code == 409
    api.login(shop["manager"])
    assert api.patch(f"/api/requests/{old.pk}", {"manager_rejected": True}).status_code == 409


@pytest.mark.parametrize("change", ["edit", "reject", "supersede", "delete"])
def test_stale_correction_cannot_override_concurrent_change(api, shop, with_key, monkeypatch, change):
    old = submit_and_read(api, shop, monkeypatch, reading(), "Poprzednia prośba")

    def answer(text, ctx, toolbox=None):
        if change == "delete":
            old.delete()
        else:
            if change == "edit":
                old.text = "Nowa treść"
            elif change == "reject":
                old.manager_rejected = True
            else:
                old.status = "superseded"
            old.save()
        return reading(replaces_request=1)

    monkeypatch.setattr(llm, "read_request", answer)
    pk = send_request(api, shop, "Poprawiam poprzednią prośbę").json()["id"]
    assert services.interpret_request(pk) == "needs_manager"
    assert TextRequest.objects.get(pk=pk).supersedes_id is None


def test_correction_keeps_rejection_and_never_matches_another_employee(api, shop, with_key, monkeypatch):
    old = submit_and_read(api, shop, monkeypatch, reading())
    old.manager_rejected = True
    old.save()
    new = submit_and_read(api, shop, monkeypatch, reading(replaces_request=1))
    assert new.manager_rejected and not build_problem([shop["period"]]).problem.requests
    new.employee = shop["kasia"]
    new.save()
    attempt = submit_and_read(api, shop, monkeypatch, reading(replaces_request=1))
    assert attempt.status == "needs_manager" and attempt.supersedes_id is None


def test_inflight_read_does_not_overwrite_employee_edit(api, shop, with_key, monkeypatch):
    api.login(shop["worker"])
    pk = send_request(api, shop).json()["id"]

    def answer(text, ctx, toolbox=None):
        api.patch(f"/api/me/requests/{pk}", {"text": "Nowa treść"})
        return reading()

    monkeypatch.setattr(llm, "read_request", answer)
    assert services.interpret_request(pk) == "skipped"
    row = TextRequest.objects.get(pk=pk)
    assert row.status == "new" and row.text == "Nowa treść"


def test_manager_decision_during_read_is_preserved_without_leaving_request_queued(api, shop, with_key, monkeypatch):
    api.login(shop["worker"])
    pk = send_request(api, shop).json()["id"]

    def answer(text, ctx, toolbox=None):
        api.login(shop["manager"])
        api.patch(f"/api/requests/{pk}", {"manager_rejected": True, "manager_priority": "higher"})
        return reading()

    monkeypatch.setattr(llm, "read_request", answer)
    assert services.interpret_request(pk) == "interpreted"
    row = TextRequest.objects.get(pk=pk)
    assert row.manager_rejected and row.manager_priority == "higher"
    assert not build_problem([shop["period"]]).problem.requests


@pytest.mark.parametrize("changed", ["instruction", "shift", "employee"])
def test_changed_plan_dependencies_cannot_be_approved(api, shop, with_key, monkeypatch, changed):
    old = ManagerInstruction.objects.create(
        rule_set=AssistantRuleSet.objects.get_or_create(
            company=shop["company"], location=shop["location"], period=shop["period"]
        )[0],
        employee=shop["employee"],
        location=shop["location"],
        position=1,
        data={"type": "wolne_dni", "weekdays": [4], "dates": []},
    )
    api.login(shop["manager"])
    body = run(
        api,
        shop,
        monkeypatch,
        plan(
            remove_instructions=[1],
            new_instructions=[
                instruction(
                    type="chce_pracowac",
                    shift_type="Ranna",
                    dates=[str(shop["period"].start)],
                )
            ],
        ),
    )
    assert body["can_apply"]
    if changed == "instruction":
        old.delete()
    elif changed == "shift":
        shop["shift_type"].delete()
    else:
        shop["employee"].is_active = False
        shop["employee"].save()
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 409
    assert AssistantCommand.objects.get(pk=body["id"]).status == "ready"
    assert not ManagerInstruction.objects.filter(data__type="chce_pracowac").exists()


def test_history_is_scoped_to_period_but_availability_is_not_sent(shop):
    month = (shop["period"].end + timedelta(days=32)).replace(day=1)
    old = TextRequest.objects.create(
        employee=shop["employee"], period=shop["period"], text="Inny okres", status="interpreted"
    )
    own = TextRequest.objects.create(employee=shop["employee"], month=month, text="Własny miesiąc")
    AvailabilityDay.objects.create(employee=shop["employee"], date=month, state="cannot")
    assert context.prior_requests(own) == []
    sent, _, _ = services.request_context(own, timezone.localdate())
    assert old.text not in sent and str(month) in sent and '"state": "cannot"' not in sent


def add_shift(shop, version, employee, *, hours=8, day_offset=0):
    start = datetime.combine(shop["period"].start + timedelta(days=day_offset), datetime.min.time(), tzinfo=UTC)
    shift = Shift.objects.create(
        version=version,
        location=shop["location"],
        date=start.date(),
        shift_type=shop["shift_type"],
        position=shop["position"],
        start_at=start,
        end_at=start + timedelta(hours=hours),
        slot_key=f"s{Shift.objects.count()}",
    )
    Assignment.objects.create(shift=shift, employee=employee)
    return shift


def test_employee_context_has_no_private_data_of_others(api, shop, make_company):
    other = make_company("SecretCompany")
    TextRequest.objects.create(employee=other["employee"], month=shop["period"].start, text="Secret")
    private = TextRequest.objects.create(employee=shop["kasia"], period=shop["period"], text="Private medical reason")
    own = TextRequest.objects.create(employee=shop["employee"], period=shop["period"], text="Ile godzin?")
    sent, _, _ = services.request_context(own, timezone.localdate())
    assert private.text not in sent and "SecretCompany" not in sent and "+48" not in sent and "Secret" not in sent
    assert "manager_priority" not in sent and "manager_rejected" not in sent and "experience" not in sent


def test_conversation_brings_the_last_replies_of_the_same_chat(shop):
    now = timezone.now()
    base = {"employee": shop["employee"], "period": shop["period"]}
    TextRequest.objects.create(
        **base, text="Kiedy pracuję?", status="answered", reply="W sobotę 21.11.", created_at=now - timedelta(hours=1)
    )
    TextRequest.objects.create(**base, text="Sprzed tygodnia", status="answered", created_at=now - timedelta(days=7))
    for n in range(context.MAX_CONVERSATION):
        TextRequest.objects.create(
            **base, text=f"Bardzo dawno {n}", status="answered", created_at=now - timedelta(days=30 + n)
        )
    TextRequest.objects.create(employee=shop["kasia"], period=shop["period"], text="Cudza", created_at=now)
    current = TextRequest.objects.create(**base, text="A z kim?", created_at=now)
    talk = context.conversation(current)
    assert "Kiedy pracuję?" in talk and "W sobotę 21.11." in talk
    assert "Sprzed tygodnia" in talk  # no time limit, only the last MAX_CONVERSATION messages
    week_ago = timezone.localtime(now - timedelta(days=7))
    assert f'"sent_at": "{week_ago:%d.%m.%Y %H:%M}", "text": "Sprzed tygodnia"' in talk  # the model sees its age
    assert "Bardzo dawno 7" in talk and "Bardzo dawno 8" not in talk
    assert all(text not in talk for text in ("Cudza", "A z kim?"))


def test_a_corrected_request_counts_from_its_correction_in_later_context(api, shop, with_key, monkeypatch):
    """Codex on #48: a request from 13.11 rewritten on 20.11 as "Jutro jednak mogę przyjść" kept the 13.11 date, so
    "jutro" pointed a week too early. The correction's time is kept apart from `updated_at`, which also moves when
    the assistant or the manager handles the request."""
    week_ago = timezone.now() - timedelta(days=7)
    row = submit_and_read(api, shop, monkeypatch, reading())
    TextRequest.objects.filter(pk=row.pk).update(created_at=week_ago)
    assert api.patch(f"/api/me/requests/{row.pk}", {"text": "Jutro jednak mogę przyjść"}).status_code == 200
    services.interpret_request(row.pk)
    row.refresh_from_db()
    assert row.created_at == week_ago and row.text_edited_at > week_ago + timedelta(days=6)
    current = TextRequest.objects.create(employee=shop["employee"], period=shop["period"], text="A w sobotę?")
    written = f"{timezone.localtime(row.text_edited_at):%d.%m.%Y %H:%M}"
    assert f'"sent_at": "{written}", "text": "Jutro jednak mogę przyjść"' in context.conversation(current)
    assert f'"sent_at": "{written}"' in context.request_history(context.prior_requests(current))
    # A manager's decision moves `updated_at` but not the date of the words.
    api.login(shop["manager"])
    api.patch(f"/api/requests/{row.pk}", {"manager_priority": "higher"})
    row.refresh_from_db()
    assert row.written_at == row.text_edited_at < row.updated_at


def test_command_history_is_only_same_author_location_and_the_last_ten(shop, make_company):
    now = timezone.now()
    base = {"location": shop["location"], "created_by": shop["manager"], "status": "ready"}
    AssistantCommand.objects.create(**base, text="Moja poprzednia", created_at=now - timedelta(minutes=1))
    AssistantCommand.objects.create(**base, text="Sprzed tygodnia", created_at=now - timedelta(days=7))
    for n in range(context.MAX_CONVERSATION - 1):
        AssistantCommand.objects.create(**base, text=f"Dawna {n}", created_at=now - timedelta(days=30 + n))
    AssistantCommand.objects.create(**{**base, "created_by": shop["worker"]}, text="Cudza")
    other = make_company("Inna")
    AssistantCommand.objects.create(
        location=other["location"], created_by=shop["manager"], status="ready", text="Inny lokal"
    )
    current = AssistantCommand.objects.create(**base, text="Teraz", created_at=now)
    history = context.command_history(current)
    assert "Moja poprzednia" in history and "Sprzed tygodnia" in history and "Dawna 7" in history
    assert all(text not in history for text in ("Dawna 8", "Cudza", "Inny lokal", "Teraz"))
    # Hours may have changed outside the chat since: the model is told to read the current state.
    assert "godziny i grafik mogły się potem zmienić, także poza czatem" in history
