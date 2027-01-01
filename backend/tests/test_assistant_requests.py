"""What becomes of an employee's message when the plain case does not fit: a schedule that is already out, days of
another month, corrections across chats, several wishes at once (the review of 24.12.2026, docs/plan.md section 59)."""

from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from apps.assistant import llm, readings, services, tools
from apps.availability.models import TextRequest
from apps.notifications.models import Notification
from apps.scheduling.models import SchedulePeriod
from apps.scheduling.problem_builder import build_problem
from apps.staffing.models import Position, ShiftType, StaffingRule
from apps.tenancy.models import Location
from tests.test_assistant import question, reading
from tests.test_assistant import shop as shop
from tests.test_assistant import with_key as with_key
from tests.test_assistant_questions import WHEN, Model, manager_requests, my_requests, write


@pytest.fixture
def ola(api, shop, with_key):
    api.login(shop["worker"])
    return shop


def several(*preferences: llm.EmployeeReply, **changes) -> llm.EmployeeReply:
    """One reply with the wishes of all the given ones."""
    wishes = [p for reply in preferences for p in reply.preferences]
    return preferences[0].model_copy(update={"preferences": wishes, **changes})


def write_for_month(api, shop, month: date, text: str) -> TextRequest:
    body = {"company_id": str(shop["company"].pk), "month": str(month), "text": text}
    pk = api.post("/api/me/requests", body).json()["id"]
    services.interpret_request(pk)
    return TextRequest.objects.get(pk=pk)


def published_month(shop, location=None) -> date:
    """The month after the collecting period, with its schedule already published; its first day."""
    start = shop["period"].end + timedelta(days=1)
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    SchedulePeriod.objects.create(location=location or shop["location"], start=start, end=end, status="published")
    return start


class TestPublishedSchedule:
    def test_a_wish_about_its_days_goes_to_the_managers_and_says_so(self, api, ola, monkeypatch):
        month = published_month(ola)
        day = month + timedelta(days=9)
        model = Model(monkeypatch, reading(weekdays=[], dates=[str(day)], cannot=True, answer="Zapisałem wolne."))
        row = write_for_month(api, ola, month, "Dziesiątego nie mogę.")
        assert "Grafik jest już opublikowany na dni" in model.seen[0][1]
        assert row.status == "needs_manager" and row.interpretation is None
        assert row.reply == services.PUBLISHED_REPLY  # not "Zapisałem wolne."
        [notice] = Notification.objects.filter(kind="request_for_manager")
        assert notice.user_id == ola["manager"].pk and notice.payload["text"] == "Dziesiątego nie mogę."

    def test_from_another_months_chat_the_managers_get_the_published_part(self, api, ola, monkeypatch):
        """24.12.2026, live: "nie mogę 31 stycznia" in the February chat was sent to mark a published January."""
        out = published_month(ola)
        later = out + timedelta(days=45)  # nothing published there yet
        model = Model(monkeypatch, reading(weekdays=[], dates=[str(out), str(later)], cannot=True, answer=""))
        row = write(api, ola, "Pierwszego i w połowie następnego nie mogę.")
        assert "Poza okresem tej wiadomości grafik jest już opublikowany" in model.seen[0][1]
        assert row.status == "needs_manager"
        assert Notification.objects.filter(kind="request_for_manager").count() == 1
        assert services.PUBLISHED_NOTE.format(days=readings._date_words([out])) in row.reply
        assert services.OTHER_MONTH_NOTE.format(days=readings._date_words([later])) in row.reply

    def test_an_offer_to_work_is_not_told_how_to_give_a_shift_away(self, api, ola, monkeypatch):
        month = published_month(ola)
        Model(monkeypatch, reading(type="chce_pracowac", weekdays=[], dates=[str(month)], answer="Zapisałem."))
        row = write_for_month(api, ola, month, "Pierwszego mogę przyjść, jakby kogoś brakowało.")
        assert row.status == "needs_manager" and row.reply == services.PUBLISHED_OFFER_REPLY
        assert Notification.objects.filter(kind="request_for_manager").count() == 1

    @pytest.mark.parametrize("failure", ["unreadable", "service"])
    def test_a_message_nobody_could_read_reaches_them_too(self, api, ola, monkeypatch, failure):
        month = published_month(ola)
        if failure == "service":
            Model(monkeypatch, llm.AssistantError("503"))
        else:
            Model(monkeypatch, reading(type="limit_godzin", weekdays=[], max_hours=None))
        row = write_for_month(api, ola, month, "Pierwszego jakoś mniej.")
        assert row.status == "needs_manager"
        assert Notification.objects.filter(kind="request_for_manager").count() == 1

    def test_a_wish_left_to_the_manager_reaches_them(self, api, ola, monkeypatch):
        month = published_month(ola)
        Model(monkeypatch, question("Grafik jest już gotowy.").model_copy(update={"leave_to_manager": True}))
        row = write_for_month(api, ola, month, "Mam za dużo zamknięć.")
        assert row.status == "needs_manager"
        assert Notification.objects.filter(kind="request_for_manager").count() == 1

    def test_a_lasting_wish_is_saved_for_the_next_months(self, api, ola, monkeypatch):
        month = published_month(ola)
        Model(monkeypatch, reading(lasting=True))
        row = write_for_month(api, ola, month, "Nie pracuję w piątki.")
        assert row.status == "interpreted" and row.lasting
        assert row.interpretation["notes"] == [services.PUBLISHED_LASTING_NOTE]
        assert not Notification.objects.filter(kind="request_for_manager").exists()

    def test_only_the_part_about_published_days_goes_to_the_managers(self, api, ola, monkeypatch):
        month = published_month(ola)
        late = reading(weekdays=[], dates=[str(month)])
        Model(monkeypatch, several(late, reading(weekdays=[6], lasting=True)))
        row = write_for_month(api, ola, month, "Pierwszego wolne, a soboty nigdy.")
        assert row.status == "interpreted" and row.interpretation["summary"] == "Wolne w soboty."
        assert row.interpretation["partial"] is True
        assert "jest już opublikowany" in row.interpretation["notes"][0]
        assert Notification.objects.filter(kind="request_for_manager").count() == 1

    def test_another_location_that_may_still_use_the_wish_keeps_it(self, api, ola, monkeypatch):
        ola["employee"].extra_locations.add(Location.objects.create(company=ola["company"], name="Rynek"))
        month = published_month(ola)
        Model(monkeypatch, reading(weekdays=[], dates=[str(month)]))
        assert write_for_month(api, ola, month, "Pierwszego wolne.").status == "interpreted"


class TestDays:
    def test_every_listed_friday_is_the_weekday(self, api, ola, monkeypatch):
        start, end = ola["period"].start, ola["period"].end
        fridays = [str(d) for d in sorted(readings.dates_in({"weekdays": [4]}, start, end))]
        Model(monkeypatch, reading(dates=fridays, lasting=True))
        row = write(api, ola, "Piątki wolne.")
        assert row.interpretation["dates"] == [] and row.interpretation["weekdays"] == [4]
        assert row.lasting  # the dates only repeated the weekday

    def test_some_listed_fridays_are_only_those(self, api, ola, monkeypatch):
        fridays = sorted(readings.dates_in({"weekdays": [4]}, ola["period"].start, ola["period"].end))
        Model(monkeypatch, reading(dates=[str(d) for d in fridays[:2]], lasting=True))
        row = write(api, ola, "Dwa pierwsze piątki wolne.")
        assert row.interpretation["dates"] == [str(d) for d in fridays[:2]]
        assert row.interpretation["weekdays"] == [] and not row.lasting

    def test_a_weekday_and_another_date_stay_together(self, api, ola, monkeypatch):
        monday = min(readings.dates_in({"weekdays": [0]}, ola["period"].start, ola["period"].end))
        Model(monkeypatch, reading(dates=[str(monday)]))
        data = write(api, ola, "Piątki i pierwszy poniedziałek.").interpretation
        assert data["dates"] == [str(monday)] and data["weekdays"] == [4]


class TestSeveralWishes:
    def test_more_wishes_than_fit_are_saved_up_to_the_limit(self, api, ola, monkeypatch):
        days = [str(ola["period"].start + timedelta(days=n)) for n in range(services.MAX_PREFERENCES + 1)]
        Model(monkeypatch, several(*(reading(weekdays=[], dates=[d]) for d in days)))
        data = write(api, ola, "Dużo próśb.").interpretation
        assert len(data["more"]) == services.MAX_PREFERENCES - 1
        assert data["partial"] is True and data["notes"] == [services.MANY_NOTE]

    def test_a_note_about_one_of_them_stays_when_another_is_saved(self, api, ola, monkeypatch):
        mine = reading(type="stanowisko", position=ola["position"].name, weekdays=[])
        Model(monkeypatch, several(mine, reading()))
        row = write(api, ola, "Tylko na swoim stanowisku i wolne piątki.")
        assert row.interpretation["summary"] == "Wolne w piątki."
        assert row.interpretation["notes"][0].startswith("Masz tylko jedno stanowisko")

    def test_a_correction_may_have_several_wishes(self, api, ola, monkeypatch):
        Model(
            monkeypatch,
            several(reading(), reading(weekdays=[6])),
            several(reading(weekdays=[1]), reading(weekdays=[2]), replaces_request=1),
            reading(weekdays=[3], replaces_request=1),
        )
        first = write(api, ola, "Wolne piątki i soboty.")
        second = write(api, ola, "Jednak poniedziałki i wtorki.")
        assert second.status == "interpreted" and second.supersedes_id == first.pk
        assert "notes" not in second.interpretation
        third = write(api, ola, "Jednak środy.")
        assert (
            "To zastępuje całą wcześniejszą prośbę („wolne w poniedziałki; wolne we wtorki”)"
            in (third.interpretation["notes"][0])
        )


class TestCorrectionsAcrossChats:
    def test_a_request_written_before_the_period_can_be_corrected_in_it(self, api, ola, monkeypatch):
        month = ola["period"].start
        ola["period"].delete()
        model = Model(monkeypatch, reading(), reading(weekdays=[6], replaces_request=1))
        early = write_for_month(api, ola, month, "Wolne piątki.")
        ola["period"] = SchedulePeriod.objects.create(
            location=ola["location"],
            start=month,
            end=(month + timedelta(days=32)).replace(day=1) - timedelta(days=1),
            availability_requested_at=timezone.now(),
        )
        row = write(api, ola, "Jednak soboty, nie piątki.")
        assert '"text": "Wolne piątki."' in model.seen[1][1] and "from_earlier_month" not in model.seen[1][1]
        early.refresh_from_db()
        assert early.status == "superseded" and row.supersedes_id == early.pk
        [request] = build_problem([ola["period"]]).problem.requests
        assert {d.weekday() for d in request.dates} == {5}

    def test_a_question_asked_before_the_period_can_be_answered_in_it(self, api, ola, monkeypatch):
        month = ola["period"].start
        ola["period"].delete()
        Model(monkeypatch, reading(confidence=0.4))
        write_for_month(api, ola, month, "piątki raczej nie")
        ola["period"] = SchedulePeriod.objects.create(
            location=ola["location"],
            start=month,
            end=(month + timedelta(days=32)).replace(day=1) - timedelta(days=1),
            availability_requested_at=timezone.now(),
        )
        assert [r["can_answer"] for r in my_requests(api, ola)] == [True]
        assert write(api, ola, "tak").status == "interpreted"

    def test_a_week_with_its_own_limit_is_named_and_counts_instead_of_the_general_one(self, api, ola, monkeypatch):
        """Live, 24.12.2026: "najwyżej 3 zmiany w tygodniu, ale w ostatnim nawet 6" saved two limits that both bound."""
        monday = ola["period"].start + timedelta(days=(7 - ola["period"].start.weekday()) % 7 + 7)
        week = [str(monday + timedelta(days=n)) for n in range(7)]
        limit = {"type": "limit_zmian", "weekdays": [], "hours_period": "week"}
        Model(
            monkeypatch,
            several(
                reading(**limit, max_shifts=3, lasting=True),
                reading(**limit, max_shifts=6, dates=week),
            ),
        )
        row = write(api, ola, "Max 3 zmiany w tygodniu, ale w trzecim tygodniu mogę nawet 6.")
        words = readings._date_words([date.fromisoformat(d) for d in week])
        assert row.interpretation["notes"] == [
            f"W dniach {words} obowiązuje osobna liczba z tej prośby, a w pozostałych ta ogólna."
        ]
        general, own = build_problem([ola["period"]]).problem.requests
        assert (general.max_shifts, own.max_shifts) == (3, 6)
        assert general.excepted == own.dates == {date.fromisoformat(d) for d in week}


class TestPause:
    """An exception for one month interrupts a lasting request instead of ending it (Piotr, 25.12.2026)."""

    @pytest.fixture
    def months(self, ola):
        """The first days of the two months after the collecting period, each with a period of its own."""
        first = ola["period"].end + timedelta(days=1)
        second = (first + timedelta(days=32)).replace(day=1)
        third = (second + timedelta(days=32)).replace(day=1)
        self.periods = [
            SchedulePeriod.objects.create(
                location=ola["location"],
                start=start,
                end=end - timedelta(days=1),
                availability_requested_at=timezone.now(),
            )
            for start, end in ((first, second), (second, third))
        ]
        return first, second

    def days(self):
        """The weekdays off that count in the two periods."""
        return [
            sorted({d.weekday() for r in build_problem([p]).problem.requests for d in r.dates}) for p in self.periods
        ]

    def exception(self, api, ola, monkeypatch, months, answer, text="W tym miesiącu soboty zamiast piątków."):
        Model(monkeypatch, reading(lasting=True), answer)
        first = write(api, ola, "Nie pracuję w piątki.")
        assert self.days() == [[4], [4]]
        second = write_for_month(api, ola, months[0], text)
        first.refresh_from_db()
        return first, second

    def test_it_counts_for_that_month_and_the_lasting_request_comes_back(self, api, ola, months, monkeypatch):
        first, second = self.exception(api, ola, monkeypatch, months, reading(weekdays=[6], replaces_request=1))
        assert first.ends_from is None and second.pauses == first and second.supersedes == first
        assert second.interpretation["notes"] == [
            "Prośba na stałe („wolne w piątki”) ma teraz przerwę, a po tym miesiącu znów obowiązuje."
        ]
        assert self.days() == [[5], [4]]
        # In that month only the exception is on the person's and the managers' lists.
        assert [r["id"] for r in my_requests(api, {**ola, "period": self.periods[0]})] == [str(second.pk)]
        assert [r["id"] for r in my_requests(api, {**ola, "period": self.periods[1]})] == [str(first.pk)]
        assert [r["id"] for r in manager_requests(api, {**ola, "period": self.periods[0]})] == [str(second.pk)]

    def test_a_pause_alone_needs_no_new_wish(self, api, ola, months, monkeypatch):
        answer = reading(replaces_request=1, answer="Dobrze.").model_copy(
            update={"preferences": [], "only_pauses": True}
        )
        first, second = self.exception(api, ola, monkeypatch, months, answer, "W tym miesiącu mogę w piątki.")
        assert second.status == "interpreted" and second.pauses == first and not second.can_last
        assert second.interpretation["summary"] == (
            "W tym miesiącu przerwa w prośbie na stałe („wolne w piątki”), potem znów obowiązuje."
        )
        assert self.days() == [[], [4]]
        assert not build_problem([self.periods[0]]).problem.requests

    def test_deleting_or_rejecting_the_exception_brings_the_lasting_request_back(self, api, ola, months, monkeypatch):
        first, second = self.exception(api, ola, monkeypatch, months, reading(weekdays=[6], replaces_request=1))
        TextRequest.objects.filter(pk=second.pk).update(manager_rejected=True)
        assert self.days() == [[4], [4]]
        api.login(ola["worker"])
        assert api.client.delete(f"/api/me/requests/{second.pk}").status_code == 204
        assert self.days() == [[4], [4]]
        assert TextRequest.objects.get() == first

    def test_the_exception_can_be_corrected_and_made_lasting(self, api, ola, months, monkeypatch):
        first, second = self.exception(api, ola, monkeypatch, months, reading(weekdays=[6], replaces_request=1))
        Model(monkeypatch, reading(weekdays=[7], replaces_request=1))
        third = write_for_month(api, ola, months[0], "Jednak niedziele, nie soboty.")
        second.refresh_from_db()
        assert second.status == "superseded" and third.pauses == first
        assert self.days() == [[6], [4]]
        assert api.patch(f"/api/me/requests/{third.pk}", {"lasting": True}).status_code == 200
        assert self.days() == [[6], [6]]

    def test_it_stays_when_the_lasting_request_is_corrected_where_it_was_written(self, api, ola, months, monkeypatch):
        _, second = self.exception(api, ola, monkeypatch, months, reading(weekdays=[6], replaces_request=1))
        Model(monkeypatch, reading(weekdays=[1], lasting=True, replaces_request=1))
        new = write(api, ola, "Jednak na stałe poniedziałki.")
        second.refresh_from_db()
        assert second.pauses == new and self.days() == [[5], [0]]

    def test_a_pause_in_the_month_the_request_was_written_for_works_too(self, api, ola, months, monkeypatch):
        # Until 27.12.2026 it saved nothing, and the assistant said "Zapisałem…".
        answer = reading(replaces_request=1, answer="Dobrze.").model_copy(
            update={"preferences": [], "only_pauses": True}
        )
        Model(monkeypatch, reading(lasting=True), answer)
        first = write(api, ola, "Nie pracuję w piątki.")
        second = write(api, ola, "W tym miesiącu mogę w piątki.")
        first.refresh_from_db()
        assert (second.status, second.pauses, first.status) == ("interpreted", first, "interpreted")
        assert not build_problem([ola["period"]]).problem.requests and self.days() == [[4], [4]]
        # Both stay in the chat; the paused one says so, and the manager reads only what counts.
        assert [r["summary"] for r in my_requests(api, ola)] == [
            "Wolne w piątki. W tym okresie ma przerwę.",
            second.interpretation["summary"],
        ]
        assert [r["id"] for r in manager_requests(api, ola)] == [str(second.pk)]


class TestWords:
    @pytest.mark.parametrize(
        ("text", "lasting"),
        [
            ("{when} wolałabym wolne piątki", False),
            ("na {month} poproszę wolne piątki", False),
            ("Wolne piątki.", True),
            ("od {since} mam zajęcia w piątki", True),
            ("{when} i zawsze potem wolne piątki", True),
            ("{when} zaczynam studia, więc piątki wolne", True),
        ],
    )
    def test_a_wish_for_a_named_month_is_not_lasting(self, api, ola, monkeypatch, text, lasting):
        Model(monkeypatch, reading(lasting=True))
        n = ola["period"].start.month - 1
        words = text.format(when=WHEN[n], month=tools.MONTH_NAMES[n], since=tools._MONTHS[n])
        assert write(api, ola, words).lasting is lasting

    def test_the_answer_does_not_call_a_wish_for_one_month_lasting(self, api, ola, monkeypatch):
        words = "Zapisałem wolne piątki. Ta prośba jest na stałe, więc działa też w kolejnych miesiącach."
        Model(monkeypatch, reading(lasting=True, answer=words))
        text = f"{WHEN[ola['period'].start.month - 1]} wolne piątki."
        assert write(api, ola, text).reply == "Zapisałem wolne piątki."

    @pytest.mark.parametrize("words", ["wolne srody", "w środę wolne", "wolne śr.", "środy i 24.12 wolne"])
    def test_a_weekday_is_the_one_the_person_wrote(self, api, ola, monkeypatch, words):
        """Live, 24.12.2026: "wolne srody" was once saved as Thursdays while the answer said "środy"."""
        Model(monkeypatch, reading(weekdays=[4], answer="Zapisuję wolne środy."))
        assert write(api, ola, words).interpretation["weekdays"] == [2]

    def test_a_weekday_the_answer_explains_is_meant(self, api, ola, monkeypatch):
        Model(monkeypatch, reading(weekdays=[4], answer="Zapisuję wolne czwartki."))
        assert write(api, ola, "Po nocce w środę chcę wolne.").interpretation["weekdays"] == [3]

    def test_the_days_left_by_a_correction_stay(self, api, ola, monkeypatch):
        corrected = reading(weekdays=[1], answer="W środy możesz pracować.", replaces_request=1)
        Model(monkeypatch, reading(weekdays=[1, 3]), corrected)
        write(api, ola, "Poniedziałki i środy wolne.")
        assert write(api, ola, "W środy jednak mogę.").interpretation["weekdays"] == [0]

    def test_other_weekdays_than_written_are_asked_about(self, api, ola, monkeypatch):
        Model(monkeypatch, reading(weekdays=[1, 5]))
        row = write(api, ola, "Wolne środy i czwartki.")
        assert row.status == "answered" and row.question.startswith("Czy dobrze rozumiem")

    def test_a_complaint_about_the_manager_never_reaches_them(self, api, ola, monkeypatch):
        words = "Przykro mi. Nie przekazuję tej wiadomości kierownikowi, pomogą kadry. Zapisuję wolne środy."
        Model(monkeypatch, reading(weekdays=[3], answer=words, leave_to_manager=True))
        row = write(api, ola, "Kierownik mnie obraża. I chcę wolne środy.")
        assert row.status == "answered" and row.interpretation is None
        kept = "Przykro mi. Nie przekazuję tej wiadomości kierownikowi, pomogą kadry."
        assert row.reply == f"{kept} {services.COMPLAINT_NOTE}"
        assert manager_requests(api, ola) == []

    def test_nothing_more_is_not_said_above_a_button_to_press(self, api, ola, monkeypatch):
        words = "Zapisałem prośbę na 14–17.02. Nic więcej nie trzeba, kalendarz masz w „Kiedy mogę”."
        Model(monkeypatch, reading(cannot=True, answer=words))
        row = write(api, ola, "Nie mogę w piątki.")
        assert row.reply == "Zapisałem prośbę na 14–17.02. Kalendarz masz w „Kiedy mogę”."

    def test_only_promises_about_the_generator_are_left_out(self):
        text = "Generator spróbuje dać Ci wolne. Grafik układa generator, gdy kierownik o to poprosi."
        assert services.without_promises(text) == "Grafik układa generator, gdy kierownik o to poprosi."

    def test_a_wish_for_another_month_is_not_said_to_count(self, api, ola, monkeypatch):
        """1.01.2027: "kierownik weźmie ją pod uwagę" stood next to "Dni … nie zapisuję tutaj"."""
        out = published_month(ola)
        later = out + timedelta(days=45)
        said = (
            "Luty jest już ułożony, więc kierownik weźmie ją pod uwagę, gdy ułoży go od nowa. "
            "Sprawdzisz to w „Mój grafik”."
        )
        Model(monkeypatch, reading(weekdays=[], dates=[str(later)], answer=said))
        row = write(api, ola, "Wolę wtedy rano.")
        assert row.status == "answered" and row.interpretation is None
        assert row.reply == services.OTHER_MONTH_NOTE.format(days=readings._date_words([later]))

    def test_a_shift_the_person_always_has_is_no_wish(self, api, ola, monkeypatch):
        shift, name = ShiftType.objects.get(location=ola["location"]), "Ranna"
        StaffingRule.objects.create(
            location=ola["location"], shift_type=shift, position=ola["position"], weekday=0, count=1
        )
        Model(monkeypatch, reading(type="typ_zmiany", shift_type=name, weekdays=[], rather=True))
        [note] = write(api, ola, "Jak najwięcej rannych.").interpretation["notes"]
        assert note == f"Na Twoim stanowisku są tylko zmiany „{name}”, więc ta prośba niczego nie zmieni."

    def test_the_apps_own_question_is_not_preceded_by_a_promise(self, api, ola, monkeypatch):
        words = "Zapisałem Twoją prośbę. W piątek masz zmianę 6:00–14:00."
        Model(monkeypatch, reading(confidence=0.4, answer=words))
        row = write(api, ola, "piątki raczej nie")
        assert row.question.startswith("Czy dobrze rozumiem") and row.reply == "W piątek masz zmianę 6:00–14:00."

    def test_a_wish_with_an_unrelated_topic_is_not_lost(self, api, ola, monkeypatch):
        Model(monkeypatch, reading().model_copy(update={"topic": "unrelated"}))
        assert write(api, ola, "Jaka pogoda? I wolne piątki.").status == "interpreted"

    def test_not_this_position_is_never_saved_as_only_this_one(self, api, ola, monkeypatch):
        other = Position.objects.create(location=ola["location"], name="Magazynier")
        ola["employee"].positions.add(other)
        Model(monkeypatch, reading(type="stanowisko", position="Magazynier", avoid=True, weekdays=[]))
        assert write(api, ola, "Nie na magazynie.").interpretation["summary"] == "Bez stanowiska „Magazynier”."

    def test_a_rewritten_message_does_not_show_the_old_answer(self, api, ola, monkeypatch):
        Model(monkeypatch, question())
        row = write(api, ola, "Kiedy pracuję?")
        assert row.reply
        body = api.patch(f"/api/me/requests/{row.pk}", {"text": "Wolne piątki."}).json()
        assert body["status"] == "new" and body["reply"] is None

    def test_only_a_shift_nobody_on_the_position_works_cannot_be_met(self, api, ola, monkeypatch):
        ShiftType.objects.create(location=ola["location"], name="Nocna", start_time=time(22), end_time=time(6))
        Model(
            monkeypatch,
            reading(type="typ_zmiany", shift_type="Nocna", weekdays=[]),
            reading(type="typ_zmiany", shift_type="Nocna", avoid_shift_type=True, weekdays=[]),
        )
        assert "nie da się spełnić" in write(api, ola, "Tylko nocki.").interpretation["notes"][0]
        assert "niczego nie zmieni" in write(api, ola, "Bez nocek.").interpretation["notes"][0]


@pytest.mark.parametrize(
    "wish",
    [
        {"type": "typ_zmiany", "rather": True},
        {"type": "chce_pracowac"},  # live 24.12.2026: the days are missing, the shift is the whole wish
    ],
)
def test_as_many_nights_as_possible_is_a_wish_for_the_shift(api, ola, monkeypatch, wish):
    name = ShiftType.objects.get(location=ola["location"]).name
    Model(monkeypatch, reading(shift_type=name, weekdays=[], level="mile_widziane", **wish))
    ShiftType.objects.create(location=ola["location"], name="Nocna", start_time=time(22), end_time=time(6))
    row = write(api, ola, "Chcę jak najwięcej takich zmian.")
    assert row.status == "interpreted"
    assert row.interpretation["summary"] == f"Chętniej zmiana „{name}” (inne też mogą być)."
    assert row.interpretation["type"] == "typ_zmiany" and row.interpretation["avoid"] is False


def test_a_shift_not_wanted_is_never_saved_as_wanted(api, ola, monkeypatch):
    name = ShiftType.objects.get(location=ola["location"]).name
    Model(monkeypatch, reading(type="chce_pracowac", shift_type=name, weekdays=[], avoid_shift_type=True))
    assert write(api, ola, "Nie chcę takich zmian.").status == "needs_manager"


def test_a_shift_wish_counts_in_the_second_location_by_the_name_of_the_shift(api, ola, monkeypatch):
    market = Location.objects.create(company=ola["company"], name="Rynek")
    ola["employee"].extra_locations.add(market)
    position = Position.objects.create(location=market, name="Sprzedawca")
    ola["employee"].positions.add(position)
    morning = ShiftType.objects.create(location=market, name="ranna", start_time=time(7), end_time=time(15))
    StaffingRule.objects.create(location=market, shift_type=morning, position=position, weekday=0, count=1)
    period = SchedulePeriod.objects.create(location=market, start=ola["period"].start, end=ola["period"].end)
    ShiftType.objects.create(location=ola["location"], name="Nocna", start_time=time(22), end_time=time(6))
    Model(
        monkeypatch,
        reading(type="typ_zmiany", shift_type="Ranna", weekdays=[], lasting=True),
        reading(type="typ_zmiany", shift_type="Nocna", avoid_shift_type=True, weekdays=[], lasting=True),
    )
    write(api, ola, "Tylko rano.")
    write(api, ola, "Bez nocek.")
    [request] = build_problem([period]).problem.requests  # there is no night shift in Rynek
    assert request.shift_type == str(morning.pk)
    assert len(build_problem([ola["period"]]).problem.requests) == 2
