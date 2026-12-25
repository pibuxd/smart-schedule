"""The store reviewers' account and its demo company (apps/core/review_data.py, docs/mobile.md).

    python manage.py review_account           # create it (refuses when it already exists)
    python manage.py review_account --reset   # build it again with today's dates (before every submission)
    python manage.py review_account --delete  # remove it

Needs REVIEW_LOGIN_PHONE and REVIEW_LOGIN_CODE in .env. Touches nothing outside the demo company.
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.login import review_phone
from apps.core import review_data


class Command(BaseCommand):
    help = "Konto dla recenzentów App Store i Google Play z firmą przykładową (bez prawdziwych ludzi)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Usuń firmę przykładową i utwórz ją od nowa.")
        parser.add_argument("--delete", action="store_true", help="Tylko usuń firmę przykładową i konto recenzenta.")
        parser.add_argument("--seconds", type=float, default=review_data.SOLVER_SECONDS, help="Limit czasu układania.")

    def handle(self, *args, reset=False, delete=False, seconds=review_data.SOLVER_SECONDS, **options):
        phone = review_phone()
        if delete:
            removed = review_data.delete(phone)
            self.stdout.write("Usunięto firmę przykładową." if removed else "Firmy przykładowej nie było.")
            return
        if phone is None:
            raise CommandError(
                "Ustaw w .env REVIEW_LOGIN_PHONE (numer) i REVIEW_LOGIN_CODE (6 cyfr), potem uruchom ponownie."
            )
        if not reset and review_data.exists():
            raise CommandError(
                "Firma przykładowa już jest. Użyj --reset, żeby utworzyć ją od nowa z dzisiejszymi datami."
            )
        taken = review_data.conflicts(phone)
        if taken:
            raise CommandError(
                "Te numery należą do ludzi z innych firm albo do zespołu Grafikomatu i recenzent nie może ich użyć: "
                + ", ".join(taken)
            )
        if reset:
            review_data.delete(phone)

        self.stdout.write("Tworzę firmę przykładową i układam grafik (do pół minuty)…")
        built = review_data.build(phone, seconds=seconds)
        for line in built.lines:
            self.stdout.write("  " + line)
        self.stdout.write(self.style.SUCCESS(f"\nKonto recenzenta gotowe: {review_data.COMPANY_NAME}."))
        self.stdout.write(
            f"Grafik opublikowany: {built.published.start:%d.%m}–{built.published.end:%d.%m.%Y}; "
            f"dyspozycje na {built.next.start:%d.%m}–{built.next.end:%d.%m.%Y}."
        )
        self.stdout.write("Dane logowania do App Store Connect i Konsoli Play (po angielsku):")
        number = f"{phone[3:]} (the country is already Poland, +48)" if phone.startswith("+48") else phone
        self.stdout.write(
            f"  Phone number: {number}. Tap »Wyślij kod SMS«, then enter the code {settings.REVIEW_LOGIN_CODE}. "
            "No SMS is sent to this number; the code never changes."
        )
