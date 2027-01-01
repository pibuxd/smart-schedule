"""The manager asks the assistant for another schedule: the plan says so, and arranging starts only on acceptance."""

from datetime import timedelta

import pytest
from django.utils import timezone
from procrastinate.contrib.django.models import ProcrastinateJob

from apps.assistant import first_schedule, services
from apps.assistant.models import AssistantCommand, ManagerInstruction
from apps.availability.models import AvailabilitySubmission
from apps.scheduling.models import GenerationRun, SchedulePeriod, ScheduleVersion
from apps.staffing.models import StaffingRule
from tests.test_assistant import instruction, plan, run
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key

pytestmark = pytest.mark.django_db
MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec"]
MONTHS += ["lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"]


def label(period) -> str:
    return f"{period.start:%d.%m}–{period.end:%d.%m.%Y}"


@pytest.fixture
def drafted(shop):
    ScheduleVersion.objects.create(period=shop["period"], number=1)
    return shop


def test_another_schedule_with_a_change_starts_arranging_only_on_acceptance(api, drafted, with_key, monkeypatch):
    shop = drafted
    api.login(shop["manager"])
    body = run(
        api,
        shop,
        monkeypatch,
        plan(new_instructions=[instruction()], arrange="different"),
        text="Ten grafik mi nie pasuje. Ułóż inny, Anna i Kasia osobno.",
    )

    assert body["can_apply"] and body["arranges"] and body["changes_agreements"]
    assert body["lines"] == [
        "Nowe polecenie: Anna i Kasia: osobno, nie na tej samej zmianie.",
        f"Po zatwierdzeniu ułożę nowy grafik na okres {label(shop['period'])}, wyraźnie inny niż obecny.",
    ]
    assert body["notes"][1].startswith("Przypięte zmiany, osoby wpisane mimo przeszkód i minione dni zostają")
    assert "gotowy grafik" not in body["notes"][0]
    assert body["run_id"] is None and not GenerationRun.objects.exists()

    applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

    assert applied.status_code == 200, applied.json()
    run_row = GenerationRun.objects.get()
    assert applied.json()["run_id"] == str(run_row.pk)
    assert run_row.different and run_row.status == GenerationRun.Status.QUEUED
    assert list(run_row.periods.all()) == [shop["period"]]
    assert ProcrastinateJob.objects.filter(task_name="scheduling.solve_schedule").count() == 1
    assert ManagerInstruction.objects.count() == 1
    assert api.get(f"/api/generation-runs/{run_row.pk}").json()["different"] is True


def test_arranging_again_alone_keeps_the_agreements_as_they_are(api, drafted, with_key, monkeypatch):
    shop = drafted
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik jeszcze raz.")

    assert body["lines"] == [f"Po zatwierdzeniu ułożę grafik na okres {label(shop['period'])} od nowa."]
    assert body["can_apply"] and not body["changes_agreements"] and not body["hours_only"]

    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200

    assert not GenerationRun.objects.get().different
    assert AssistantCommand.objects.get(pk=body["id"]).rule_set.rules is None  # the location's rules still apply


def staffed(shop, **fields):
    """The location is set up: one place on every Monday morning."""
    values = {"shift_type": shop["shift_type"], "position": shop["position"], "weekday": 0, "count": 1, **fields}
    return StaffingRule.objects.create(location=shop["location"], **values)


class TestTheFirstSchedule:
    """ "Ułóż grafik na luty" for a period without any schedule (docs/plan.md 80)."""

    def test_it_is_arranged_only_on_acceptance(self, api, shop, with_key, monkeypatch):
        staffed(shop)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()], arrange="again"), text="Ułóż grafik.")

        period = shop["period"]
        assert body["can_apply"] and body["arranges"] and body["changes_agreements"]
        assert body["lines"][1] == f"Po zatwierdzeniu ułożę pierwszy grafik na okres {label(period)}."
        assert any(first_schedule.LOCKS_NOTE in note for note in body["notes"])
        assert not GenerationRun.objects.exists()

        applied = api.post(f"/api/assistant-commands/{body['id']}/apply")

        assert applied.status_code == 200, applied.json()
        made = GenerationRun.objects.get()
        assert applied.json()["run_id"] == str(made.pk) and list(made.periods.all()) == [period]
        assert not made.different and ManagerInstruction.objects.count() == 1

    def test_a_different_one_is_the_first_one_too(self, api, shop, with_key, monkeypatch):
        """There is nothing it could differ from."""
        staffed(shop)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(arrange="different"), text="Ułóż grafik.")
        assert "pierwszy grafik" in body["lines"][0]
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        assert not GenerationRun.objects.get().different

    def test_who_has_not_sent_their_availability_is_named(self, api, shop, with_key, monkeypatch):
        staffed(shop)
        AvailabilitySubmission.objects.create(employee=shop["kasia"], period=shop["period"])
        api.login(shop["manager"])
        period = shop["period"]
        period.availability_deadline = timezone.localdate() + timedelta(days=1)
        period.save()
        early = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        assert f"Termin dyspozycji ({period.deadline:%d.%m}) jeszcze nie minął" in early["notes"][0]
        assert "nie wysłali ich: Anna." in early["notes"][0] and "Kasia" not in early["notes"][0]
        assert early["warnings"] == early["notes"][:1] and early["info"] == [first_schedule.LOCKS_NOTE]

        period.availability_deadline = timezone.localdate() - timedelta(days=1)
        period.save()
        late = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        assert late["notes"][0].startswith("Dyspozycji nie wysłali: Anna.") and "„mogę”" in late["notes"][0]

        AvailabilitySubmission.objects.create(employee=shop["employee"], period=period)
        everyone = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        assert everyone["notes"][0].startswith(first_schedule.LOCKS_NOTE)

    def test_too_few_experienced_people_are_said_before(self, api, shop, with_key, monkeypatch):
        staffed(shop, count=2, experienced=2)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        assert any("Sprzedawca, zmiana Ranna: potrzeba 2, jest 0" in note for note in body["notes"])

    def test_a_location_that_is_not_set_up_yet(self, api, shop, with_key, monkeypatch):
        api.login(shop["manager"])
        asked = plan(arrange="again")
        asked.reply = "W lokalu są 2 osoby. Po zatwierdzeniu ułożę grafik."
        body = run(api, shop, monkeypatch, asked, text="Ilu mam ludzi? I ułóż grafik.")
        assert body["reply"] == f"W lokalu są 2 osoby. {first_schedule.NOT_READY.format(missing='obsady zmian')}"
        assert not body["can_apply"]

    def test_arranged_with_the_button_meanwhile(self, api, shop, with_key, monkeypatch):
        """The manager agreed to a first schedule, not to losing the changes made in one that came meanwhile."""
        staffed(shop)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        ScheduleVersion.objects.create(period=shop["period"], number=1)
        refused = api.post(f"/api/assistant-commands/{body['id']}/apply")
        assert refused.status_code == 409 and refused.json()["detail"] == services.STALE_ARRANGE
        assert not GenerationRun.objects.exists()

    def later(self, shop, **fields):
        """The month after the one availability is collected for; nobody has been asked about it yet."""
        start = shop["period"].end + timedelta(days=1)
        end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        return SchedulePeriod.objects.create(location=shop["location"], start=start, end=end, **fields)

    def test_the_month_named_is_the_one_arranged(self, api, shop, with_key, monkeypatch):
        """ "Ułóż grafik na marzec" while availability is collected for February: never February by surprise."""
        staffed(shop)
        later = self.later(shop)
        api.login(shop["manager"])
        said = f"Ułóż grafik na {MONTHS[later.start.month - 1]}."
        body = run(api, shop, monkeypatch, plan(arrange="again"), text=said)
        assert body["can_apply"] and f"pierwszy grafik na okres {label(later)}" in body["lines"][0]
        assert first_schedule.NOT_ASKED in body["notes"][0]
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
        assert list(GenerationRun.objects.get().periods.all()) == [later]

    def test_agreements_of_one_period_and_a_schedule_of_another(self, api, shop, with_key, monkeypatch):
        """An instruction saved for February would do nothing for March, which the same message arranges."""
        staffed(shop)
        later = self.later(shop)
        api.login(shop["manager"])
        said = f"Ułóż grafik na {MONTHS[later.start.month - 1]}, Anna i Kasia osobno."
        body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()], arrange="again"), text=said)
        assert not body["can_apply"] and first_schedule.TWO_PERIODS.format(label=label(later)) in body["notes"]

    def test_another_month_that_has_a_schedule_is_left_to_the_button(self, api, shop, with_key, monkeypatch):
        staffed(shop)
        later = self.later(shop, status=SchedulePeriod.Status.DRAFT)
        ScheduleVersion.objects.create(period=later, number=1)
        api.login(shop["manager"])
        said = f"Ułóż grafik na {MONTHS[later.start.month - 1]} od nowa."
        body = run(api, shop, monkeypatch, plan(arrange="again"), text=said)
        assert not body["can_apply"] and body["reply"] == first_schedule.OTHER_PERIOD.format(label=label(later))

    def test_a_period_nobody_was_asked_about(self, api, shop, with_key, monkeypatch):
        """A location may never ask for availability: "Ułóż grafik" works there like the button."""
        staffed(shop)
        SchedulePeriod.objects.filter(pk=shop["period"].pk).update(availability_requested_at=None)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(arrange="again"), text="Ułóż grafik.")
        assert body["can_apply"] and first_schedule.NOT_ASKED in body["notes"][0]
        assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200

    def test_a_different_one_instead_of_the_published(self, api, shop, with_key, monkeypatch):
        """ "Ułóż inaczej" is about the schedule people already see, not about the next month's first one."""
        staffed(shop)
        out = self.later(shop, status=SchedulePeriod.Status.PUBLISHED)
        api.login(shop["manager"])
        body = run(api, shop, monkeypatch, plan(arrange="different"), text="Nie podoba mi się. Ułóż inaczej.")
        assert not body["can_apply"] and body["reply"] == services.ARRANGE_PUBLISHED.format(label=label(out))
        named = f"Ułóż inaczej grafik na {MONTHS[shop['period'].start.month - 1]}."
        assert run(api, shop, monkeypatch, plan(arrange="different"), text=named)["can_apply"]


def test_agreements_waiting_for_a_period_cannot_arrange(api, drafted, with_key, monkeypatch):
    shop = drafted
    shop["period"].availability_requested_at = None
    shop["period"].save()
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(arrange="different"))

    assert not body["can_apply"]
    assert body["reply"] == services.ARRANGE_NO_PERIOD  # the reason is the answer, not "sprawdź uwagi"


def test_a_published_schedule_is_arranged_differently_with_the_button_not_the_chat(api, drafted, with_key, monkeypatch):
    shop = drafted
    ScheduleVersion.objects.filter(period=shop["period"]).update(published_at=timezone.now())
    shop["period"].status = SchedulePeriod.Status.PUBLISHED
    shop["period"].save()
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(arrange="different"), text="Ułóż inny grafik.")

    assert not body["can_apply"] and body["lines"] == []
    assert body["reply"] == services.ARRANGE_PUBLISHED.format(label=label(shop["period"]))


def test_arranging_already_under_way_blocks_the_plan(api, drafted, with_key, monkeypatch):
    shop = drafted
    busy = GenerationRun.objects.create(location=shop["location"])
    busy.periods.set([shop["period"]])
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(arrange="different"))

    assert not body["can_apply"] and body["reply"] == services.ARRANGE_BUSY and body["notes"] == []


def test_when_arranging_cannot_start_on_acceptance_nothing_is_saved(api, drafted, with_key, monkeypatch):
    shop = drafted
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()], arrange="different"))
    busy = GenerationRun.objects.create(location=shop["location"])
    busy.periods.set([shop["period"]])

    response = api.post(f"/api/assistant-commands/{body['id']}/apply")

    assert response.status_code == 409 and "już się układa" in response.json()["detail"]
    assert response.json()["detail"].endswith(services.NOTHING_SAVED)
    assert not ManagerInstruction.objects.exists() and list(GenerationRun.objects.all()) == [busy]
    assert AssistantCommand.objects.get(pk=body["id"]).status == AssistantCommand.Status.READY


def test_a_question_and_an_arrangement_cannot_be_accepted_together(api, drafted, with_key, monkeypatch):
    shop = drafted
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(arrange="different", question="O który tydzień chodzi?"))

    assert not body["can_apply"] and body["lines"] == []
    assert body["question"] == "O który tydzień chodzi?"


def test_without_being_asked_nothing_is_arranged(api, drafted, with_key, monkeypatch):
    shop = drafted
    api.login(shop["manager"])
    body = run(api, shop, monkeypatch, plan(new_instructions=[instruction()]))

    assert not body["arranges"]
    assert api.post(f"/api/assistant-commands/{body['id']}/apply").status_code == 200
    assert not GenerationRun.objects.exists()
    assert api.get(f"/api/assistant-commands/{body['id']}").json()["run_id"] is None
