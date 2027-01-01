""" "Historia zmian": who changed the rules, the rates and the schedules, and what was before (docs/plan.md 91)."""

from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.accounts.deletion import delete_account
from apps.accounts.models import User
from apps.assistant import tools
from apps.assistant.models import AssistantCommand
from apps.history import services as history
from apps.history import words
from apps.history.models import ChangeRecord
from apps.notifications.models import Notification
from apps.notifications.services import notification_text, push_path
from apps.pay.models import PaySupplement
from apps.scheduling import editing
from apps.scheduling.models import SchedulePeriod, ScheduleVersion
from apps.staffing.models import EmployeeProfile, Position
from apps.tenancy.invitations import create_invitation
from apps.tenancy.models import LocationGroup, Membership, Role
from tests.conftest import next_phone
from tests.test_assistant import with_key as with_key
from tests.test_assistant_company_rules import accept, ask, manager_of, owner_of, rule
from tests.test_assistant_company_rules import change as company_change
from tests.test_assistant_company_rules import foreign as foreign
from tests.test_assistant_company_rules import shop as shop

pytestmark = pytest.mark.django_db
DAYS = "Dni pracy z rzędu"


def read(api, shop, user=None, **params):
    api.login(user or shop["manager"])
    answer = api.client.get(f"/api/companies/{shop['company'].pk}/changes", params)
    assert answer.status_code == 200, answer.json()
    return answer.json()["items"]


def save_days(api, scope, obj, days, user, **more):
    """ "Zasady" → at most `days` days in a row → "Zapisz"."""
    api.login(user)
    url = f"/api/scopes/{scope}/{obj.pk}/rules"
    items = api.get(url).json()["items"]
    keep = ("code", "enabled", "is_hard", "params")
    items = [{key: item[key] for key in keep} for item in items]
    for item in items:
        if item["code"] == "max_consecutive_days":
            item.update(enabled=days is not None, params={"days": days or 6}, **more)
    answer = api.client.put(url, {"items": items}, content_type="application/json")
    assert answer.status_code == 200, answer.json()


def worker(shop, first, last) -> EmployeeProfile:
    user = User.objects.create_user(next_phone(), first_name=first, last_name=last)
    membership = Membership.objects.create(company=shop["company"], user=user, role=Role.EMPLOYEE)
    return EmployeeProfile.objects.create(membership=membership, home_location=shop["bibice"])


def told(user) -> list[str]:
    rows = Notification.objects.filter(user=user, kind="rules_changed").order_by("created_at")
    return [notification_text(row.kind, row.payload) for row in rows]


class TestRules:
    def test_a_saved_rule_says_who_and_what_it_was_before(self, api, shop):
        rule(shop["bibice"], "max_consecutive_days", params={"days": 6})
        manager, other = manager_of(shop, shop["bibice"], shop["centrum"]), manager_of(shop, shop["centrum"])

        save_days(api, "location", shop["bibice"], 5, shop["manager"], is_hard=True)

        [row] = read(api, shop)
        assert (row["title"], row["location_name"]) == ("Zasady lokalu", "Bibice")
        assert row["changes"] == [
            {"what": DAYS, "before": "włączona (liczba dni: 6)", "after": "włączona (liczba dni: 5, bez wyjątków)"}
        ]
        assert (row["by_name"], row["by_role"], row["via"]) == ("Menedżer", "owner", "screen")
        assert told(manager) == [f"Zmiana w „Zasadach” lokalu Bibice: „{DAYS}”. Zapisane przez: Menedżer."]
        assert told(other) == told(shop["manager"]) == []
        sent = Notification.objects.get(kind="rules_changed")
        assert push_path(sent.kind, sent.payload) == f"/kierownik/historia?lokal={shop['bibice'].pk}"
        api.login(manager)
        [seen] = api.get(f"/api/me/notifications?company_id={shop['company'].pk}").json()["notifications"]
        assert seen["link"] == "changes"

    def test_saving_the_same_list_or_failing_leaves_no_record(self, api, shop):
        rule(shop["bibice"], "max_consecutive_days", params={"days": 6})
        save_days(api, "location", shop["bibice"], 6, shop["manager"])
        url = f"/api/scopes/location/{shop['bibice'].pk}/rules"
        bad = {"items": [{"code": "no_such_rule", "enabled": True}]}
        assert api.client.put(url, bad, content_type="application/json").status_code == 400
        assert not ChangeRecord.objects.exists() and not Notification.objects.exists()

    def test_a_managers_own_change_is_recorded_without_a_notification(self, api, shop):
        manager, second = manager_of(shop, shop["bibice"]), manager_of(shop, shop["bibice"])
        save_days(api, "location", shop["bibice"], 5, manager)
        [row] = read(api, shop, second)
        assert (row["by_role"], row["changes"][0]["before"]) == ("manager", "wyłączona")
        assert told(second) == []

    def test_a_group_changes_all_its_locations(self, api, shop):
        group = LocationGroup.objects.create(company=shop["company"], name="Kraków")
        for name in ("bibice", "centrum"):
            shop[name].group = group
            shop[name].save()
        manager, outside = manager_of(shop, shop["centrum"]), manager_of(shop, shop["zabierzów"])

        save_days(api, "group", group, 5, shop["manager"])

        [row] = read(api, shop, manager)
        assert (row["title"], row["location_id"]) == ("Zasady grupy „Kraków”", None)
        assert read(api, shop, manager, location_id=str(shop["centrum"].pk)) == [row]
        assert read(api, shop, outside) == [] == read(api, shop, location_id=str(shop["zabierzów"].pk))
        assert len(told(manager)) == 1 and told(outside) == []

    def test_the_order_and_handing_over_without_approval(self, api, shop):
        rule(shop["bibice"], "max_consecutive_days", 1)
        rule(shop["bibice"], "fair_weekends", 2)
        api.login(shop["manager"])
        url = f"/api/scopes/location/{shop['bibice'].pk}/rules"
        items = [{"code": code, "enabled": True} for code in ("fair_weekends", "max_consecutive_days")]
        assert api.client.put(url, {"items": items}, content_type="application/json").status_code == 200
        assert api.patch(f"/api/locations/{shop['bibice'].pk}", {"handover_without_approval": True}).status_code == 200

        handover, order = read(api, shop)

        assert handover["changes"] == [
            {"what": "Przejęcie oddanej zmiany bez zatwierdzania", "before": "wyłączone", "after": "włączone"}
        ]
        [line] = order["changes"]
        assert line["what"] == "Kolejność zasad" and line["before"].startswith(f"1. {DAYS}")
        assert line["after"].endswith(f"2. {DAYS}")
        assert api.patch(f"/api/locations/{shop['bibice'].pk}", {"address": "ul. Nowa 1"}).status_code == 200
        assert len(read(api, shop)) == 2

    def test_approving_leaves_automatically(self, api, shop):
        manager = manager_of(shop, shop["bibice"])
        url = f"/api/locations/{shop['bibice'].pk}"
        api.login(shop["manager"])
        for on in (True, True, False):
            assert api.patch(url, {"leave_without_approval": on}).status_code == 200

        what = "Automatyczne zatwierdzanie urlopów"
        off, switched_on = (row["changes"] for row in read(api, shop))  # the second "True" changed nothing
        assert switched_on == [{"what": what, "before": "wyłączone", "after": "włączone"}]
        assert off == [{"what": what, "before": "włączone", "after": "wyłączone"}]
        assert len(told(manager)) == 2

    def test_a_plan_of_the_assistant_is_one_notification_for_each_manager(self, api, shop, with_key, monkeypatch):
        rule(shop["bibice"], "max_consecutive_days", params={"days": 5})
        both = manager_of(shop, shop["centrum"], shop["zabierzów"])
        body = ask(api, shop, monkeypatch, company_change("*", copy_from="Bibice"))
        assert not ChangeRecord.objects.exists()

        assert accept(api, body).status_code == 200

        rows = read(api, shop)
        assert {row["location_name"] for row in rows} == {"Centrum", "Zabierzów"}
        assert {row["via"] for row in rows} == {"assistant"}
        assert {str(row.command_id) for row in ChangeRecord.objects.all()} == {body["id"]}
        assert told(both) == [
            f"Zmiana w „Zasadach” 2 Twoich lokali (Centrum, Zabierzów): „{DAYS}”. Zapisane przez: Menedżer."
        ]
        save_days(api, "location", shop["bibice"], 6, shop["manager"])  # the next change is from the screen again
        assert read(api, shop)[0]["via"] == "screen"

    def test_the_team_signs_as_the_team(self, api, shop):
        team = manager_of(shop)
        type(team).objects.filter(pk=team.pk).update(is_support=True)
        Membership.objects.filter(user=team).update(hidden=True, role=Role.OWNER)
        team.refresh_from_db()
        manager = manager_of(shop, shop["bibice"])
        save_days(api, "location", shop["bibice"], 5, team)
        [row] = read(api, shop, manager)
        assert (row["by_name"], row["by_role"]) == ("Zespół Grafikomatu", "support")
        assert told(manager)[0].endswith("Zapisane przez: Zespół Grafikomatu.")


class TestPay:
    def test_a_rate_from_a_day_on(self, api, shop):
        position = Position.objects.get(location=shop["bibice"])
        api.login(shop["manager"])
        url = f"/api/positions/{position.pk}/rates"
        for body in (
            {"hourly_rate": 30, "valid_from": None},
            {"hourly_rate": 32.5, "valid_from": "2027-02-01"},
            {"hourly_rate": 32.5, "valid_from": "2027-02-01"},  # saved again: nothing changes
        ):
            assert api.post(url, body).status_code == 200
        step = position.rates.get(valid_from=date(2027, 2, 1))
        assert api.client.delete(f"/api/position-rates/{step.pk}").status_code == 200

        removed, raised, first = read(api, shop)

        what = {"what": "Stawka za godzinę"}
        assert (first["title"], first["changes"]) == (
            "Stawka stanowiska: Sprzedawca",
            [{**what, "before": "bez stawki", "after": "30,00 zł"}],
        )
        assert (raised["title"], raised["changes"]) == (
            "Stawka stanowiska: Sprzedawca, od 1.02.2027",
            [{**what, "before": "30,00 zł", "after": "32,50 zł"}],
        )
        assert removed["changes"] == [{**what, "before": "32,50 zł", "after": "30,00 zł"}]

    def test_a_restored_rate_is_a_change_too(self, api, shop):
        """ "Usunięte" → "Przywróć": without a record the list would end with a rate that no longer counts."""
        position, person = Position.objects.get(location=shop["bibice"]), shop["employee"]
        person.positions.add(position)
        api.login(shop["manager"])
        assert (
            api.post(f"/api/positions/{position.pk}/rates", {"hourly_rate": 30, "valid_from": None}).status_code == 200
        )
        own = {"position_id": str(position.pk), "hourly_rate": 35, "valid_from": "2027-01-01"}
        assert api.post(f"/api/employees/{person.pk}/rates", own).status_code == 200
        for url in (
            f"/api/position-rates/{position.rates.get().pk}",
            f"/api/personal-rates/{person.personal_rates.get().pk}",
        ):
            deleted = api.client.delete(url)
            assert deleted.status_code == 200, deleted.json()
            assert api.post(f"/api/deletions/{deleted.json()['deletion_id']}/restore").status_code == 200

        own_back, own_gone, back, gone = [(row["title"], row["changes"][0]) for row in read(api, shop)][:4]

        what = {"what": "Stawka za godzinę"}
        assert gone == ("Stawka stanowiska: Sprzedawca", {**what, "before": "30,00 zł", "after": "bez stawki"})
        assert back == ("Stawka stanowiska: Sprzedawca", {**what, "before": "bez stawki", "after": "30,00 zł"})
        title = "Stawka osoby: Pracownik, Sprzedawca, od 1.01.2027"
        assert own_gone == (title, {**what, "before": "35,00 zł", "after": "taka jak na stanowisku"})
        assert own_back == (title, {**what, "before": "taka jak na stanowisku", "after": "35,00 zł"})

    def test_a_persons_rate_names_them_only_while_they_have_an_account(self, api, shop):
        position, person = Position.objects.get(location=shop["bibice"]), shop["employee"]
        person.positions.add(position)
        api.login(shop["manager"])
        body = {"position_id": str(position.pk), "hourly_rate": 35, "valid_from": "2027-01-01"}
        assert api.post(f"/api/employees/{person.pk}/rates", body).status_code == 200

        [row] = read(api, shop)

        assert row["title"] == "Stawka osoby: Pracownik, Sprzedawca, od 1.01.2027"
        assert row["changes"][0]["before"] == "taka jak na stanowisku" and row["changes"][0]["after"] == "35,00 zł"
        kept = ChangeRecord.objects.get()
        assert "Pracownik" not in f"{kept.facts} {kept.changes}"
        delete_account(shop["worker"], {})
        assert not EmployeeProfile.objects.filter(pk=person.pk).exists()
        assert read(api, shop)[0]["title"].startswith(f"Stawka osoby: {words.GONE}")

    def test_a_supplement_from_its_start_to_its_end(self, api, shop):
        api.login(shop["manager"])
        night = {
            "name": "Noc",
            "start_time": "22:00",
            "end_time": "06:00",
            "weekdays": [4, 5],
            "kind": "amount",
            "value": 6,
            "all_positions": True,
        }
        made = api.post(f"/api/locations/{shop['bibice'].pk}/supplements", night).json()
        url = f"/api/supplements/{made['id']}"
        assert api.patch(url, {**night, "name": "Nocki"}).status_code == 200
        more = {**night, "name": "Nocki", "value": 20, "kind": "percent", "change_from": "2027-03-01"}
        changed = api.patch(url, more).json()
        end = api.client.delete(f"/api/supplements/{changed['id']}?end_from=2027-04-01")
        assert end.status_code == 200, end.json()

        ended, dearer, renamed, new = [(row["title"], row["changes"]) for row in read(api, shop)]

        terms = "+6,00 zł za godzinę, 22:00–06:00, pt., sob., wszystkie stanowiska"
        percent = "+20% stawki, 22:00–06:00, pt., sob., wszystkie stanowiska"
        assert new == ("Dodatek do stawek: Noc", [{"what": "Dodatek", "before": "", "after": terms}])
        assert renamed == ("Dodatek do stawek: Nocki", [{"what": "Nazwa", "before": "Noc", "after": "Nocki"}])
        assert dearer == (
            "Dodatek do stawek: Nocki, od 1.03.2027",
            [{"what": "Dodatek", "before": terms, "after": percent}],
        )
        assert ended == (
            "Dodatek do stawek: Nocki, od 1.04.2027",
            [{"what": "Dodatek", "before": percent, "after": "zakończony"}],
        )

        # "Przywróć" in "Usunięte" is a change as well: the ending is undone, then the supplement goes and comes back.
        assert api.post(f"/api/deletions/{end.json()['deletion_id']}/restore").status_code == 200
        gone = api.client.delete(f"/api/supplements/{changed['id']}")
        assert api.post(f"/api/deletions/{gone.json()['deletion_id']}/restore").status_code == 200
        assert api.client.delete(f"/api/supplements/{changed['id']}?end_from=2020-01-01").json()["deletion_id"]
        assert not PaySupplement.objects.filter(pk=changed["id"]).exists()

        again, back, deleted, longer = [(row["title"], row["changes"]) for row in read(api, shop)][:4]

        since = "Dodatek do stawek: Nocki, od 1.03.2027"
        assert longer == (
            "Dodatek do stawek: Nocki, od 1.04.2027",
            [{"what": "Dodatek", "before": "zakończony", "after": percent}],
        )
        assert deleted == (since, [{"what": "Dodatek", "before": percent, "after": "usunięty"}])
        assert back == (since, [{"what": "Dodatek", "before": "usunięty", "after": percent}])
        assert again == deleted


def test_publishing_and_inviting_a_manager(api, shop):
    start = date(2027, 3, 1)
    period = SchedulePeriod.objects.create(location=shop["bibice"], start=start, end=start + timedelta(days=30))
    for number in (1, 2):
        editing.publish(ScheduleVersion.objects.create(period=period, number=number), shop["manager"])
    create_invitation(shop["bibice"], "+48600100202", Role.MANAGER, shop["manager"], "Olek", "Próbny")
    create_invitation(shop["bibice"], "+48600100203", Role.EMPLOYEE, shop["manager"], "Iga", "Próbna", [])

    assert [row["title"] for row in read(api, shop)] == [
        "Zaproszenie kierownika: Olek Próbny",
        "Publikacja poprawionego grafiku na 1.03.2027 – 31.03.2027",
        "Publikacja grafiku na 1.03.2027 – 31.03.2027",
    ]
    kept = ChangeRecord.objects.get(kind="manager_invited")
    assert "Olek" not in f"{kept.facts} {kept.changes}" and "600" not in f"{kept.facts} {kept.changes}"


class TestRolesAndDeletions:
    """A role given or taken, and everything "Usunięte" knows, written by `history/deleted.py`."""

    def test_a_role_given_taken_and_given_back(self, api, shop):
        ola = worker(shop, "Ola", "Nowak")
        url = f"/api/locations/{shop['bibice'].pk}/managers"
        api.login(shop["manager"])
        made = api.post(url, {"employee_id": str(ola.pk)}).json()
        taken = api.client.delete(f"{url}/{made['id']}").json()
        assert api.post(f"/api/deletions/{taken['deletion_id']}/restore").status_code == 200
        assert {row["title"] for row in read(api, shop)} == {"Rola kierownika: Ola Nowak"}
        api.client.delete(f"{url}/{made['id']}?leave=true")

        rows = read(api, shop)

        role = "Rola w lokalu"
        assert [(row["title"], row["changes"]) for row in rows] == [
            # Nobody with no shifts behind them stays in the company, so there is nobody left to name.
            (f"Usunięcie z lokalu: {words.GONE}", [{"what": role, "before": "kierownik", "after": ""}]),
            (f"Rola kierownika: {words.GONE}", [{"what": role, "before": "pracownik", "after": "kierownik"}]),
            (f"Rola kierownika: {words.GONE}", [{"what": role, "before": "kierownik", "after": "pracownik"}]),
            (f"Rola kierownika: {words.GONE}", [{"what": role, "before": "pracownik", "after": "kierownik"}]),
        ]
        assert {(row["by_name"], row["by_role"], row["location_name"]) for row in rows} == {
            ("Menedżer", "owner", "Bibice")
        }
        assert "Ola" not in str(list(ChangeRecord.objects.values_list("facts", "changes")))

    def test_a_person_and_a_draft_deleted_and_restored(self, api, shop):
        ola = worker(shop, "Ola", "Nowak")
        start = date(2027, 3, 1)
        period = SchedulePeriod.objects.create(location=shop["bibice"], start=start, end=date(2027, 3, 31))
        version = ScheduleVersion.objects.create(period=period, number=1, status="draft")
        manager = manager_of(shop, shop["bibice"])
        api.login(manager)
        gone = api.client.delete(f"/api/employees/{ola.pk}?location_id={shop['bibice'].pk}").json()
        draft = api.client.delete(f"/api/versions/{version.pk}").json()
        for answer in (gone, draft):
            assert api.post(f"/api/deletions/{answer['deletion_id']}/restore").status_code == 200

        assert [row["title"] for row in read(api, shop, manager)] == [
            "Przywrócono: Szkic grafiku na 1.03.2027 – 31.03.2027 (wersja 1)",
            "Powrót do lokalu: Ola Nowak",
            "Usunięto: Szkic grafiku na 1.03.2027 – 31.03.2027 (wersja 1)",
            f"Usunięcie z lokalu: {words.GONE}",
        ]
        assert read(api, shop, manager_of(shop, shop["centrum"])) == []

        delete_account(ola.membership.user, {})
        titles = [row["title"] for row in read(api, shop, manager)]
        assert "Ola" not in str(titles) and f"Powrót do lokalu: {words.GONE}" in titles

    def test_what_did_not_happen_is_not_written(self, api, shop):
        position = Position.objects.create(location=shop["bibice"], name="Kasa")
        api.login(shop["manager"])
        gone = api.client.delete(f"/api/positions/{position.pk}").json()
        Position.objects.create(location=shop["bibice"], name="Kasa")  # in the way
        assert api.post(f"/api/deletions/{gone['deletion_id']}/restore").status_code == 409
        assert [row["title"] for row in read(api, shop)] == ["Usunięto: Stanowisko „Kasa”"]


def test_every_kind_has_words(shop):
    facts = {"start": "2027-01-01", "end": "2027-01-31", "position": "Kasa", "name": "Noc", "deleted": "position"}
    titles = [words.title(ChangeRecord(kind=kind, facts=facts)) for kind in words.KINDS]
    assert "Zmiana" not in titles and len(set(titles)) == len(titles)


class TestAccess:
    def test_a_manager_reads_their_locations_and_nobody_else_reads_anything(self, api, shop, foreign):
        for name in ("bibice", "centrum"):
            save_days(api, "location", shop[name], 5, shop["manager"])
        save_days(api, "location", foreign["location"], 4, foreign["manager"])
        manager = manager_of(shop, shop["centrum"])

        assert [row["location_name"] for row in read(api, shop, manager)] == ["Centrum"]
        assert [row["location_name"] for row in read(api, shop)] == ["Centrum", "Bibice"]
        url = f"/api/companies/{shop['company'].pk}/changes"
        api.login(manager)
        assert api.client.get(url, {"location_id": str(shop["bibice"].pk)}).status_code == 403
        api.login(shop["manager"])
        assert api.client.get(url, {"location_id": str(foreign["location"].pk)}).status_code == 404
        api.login(shop["worker"])
        assert api.get(url).status_code == 403
        api.login(foreign["manager"])
        assert api.get(url).status_code == 404

    def test_pages_and_days(self, api, shop):
        now = timezone.now()
        for days in range(4):
            history.record("rules", company_id=shop["company"].pk, user=shop["manager"], location=shop["bibice"])
            ChangeRecord.objects.filter(at__gt=now - timedelta(hours=1)).update(at=now - timedelta(days=days + 1))
        api.login(shop["manager"])
        url = f"/api/companies/{shop['company'].pk}/changes"
        first = api.client.get(url, {"limit": 3}).json()
        rest = api.client.get(url, {"limit": 3, "before": first["older_before"]}).json()
        assert (len(first["items"]), len(rest["items"]), rest["older_before"]) == (3, 1, None)
        day = timezone.localdate(now - timedelta(days=2)).isoformat()
        assert len(api.client.get(url, {"date_from": day, "date_to": day}).json()["items"]) == 1

    def test_a_record_is_never_changed_or_removed(self, shop):
        row = history.record("rules", company_id=shop["company"].pk, user=shop["manager"], location=shop["bibice"])
        with pytest.raises(TypeError):
            row.save()
        with pytest.raises(TypeError):
            row.delete()


def test_the_assistant_reads_who_changed_a_rate_and_may_say_the_amounts(api, shop):
    position = Position.objects.get(location=shop["bibice"])
    api.login(shop["manager"])
    for rate, day in ((30, None), (32.5, "2027-02-01")):
        api.post(f"/api/positions/{position.pk}/rates", {"hourly_rate": rate, "valid_from": day})
    save_days(api, "location", shop["centrum"], 5, shop["manager"])
    box = tools.manager_toolbox(shop["manager"], shop["company"].pk, shop["bibice"].pk)

    text, failed = box.run("change_history", {"date_from": None, "date_to": None})

    assert not failed and "32,50 zł" in text and "Centrum" not in text
    question = "Kto zmienił stawkę sprzedawcy?"
    said = "Stawkę zmienił właściciel (Menedżer): od 1.02 jest 32,50 zł, wcześniej 30 zł."
    assert not tools.check_answer(box, "change_history", said, question).problem
    assert tools.check_answer(box, "change_history", said.replace("32,50", "41"), question).problem


def test_a_record_knows_the_accepted_plan_only_while_it_is_being_saved(shop):
    command = AssistantCommand.objects.create(location=shop["bibice"], created_by=shop["manager"], text="x")
    facts = {"company_id": shop["company"].pk, "user": owner_of(shop).user, "location": shop["bibice"]}
    with pytest.raises(ValueError), history.through_assistant(command):
        assert history.record("rules", **facts).command == command
        raise ValueError
    assert history.record("rules", **facts).via == "screen"
