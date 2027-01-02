# Karta w App Store i Google Play

Teksty do wklejenia w App Store Connect i Google Play Console (język polski, Polska). Zasady pisania jak w
aplikacji: krótkie zdania, forma „ty”, te same słowa (dyspozycje, kierownik, lokal). Limity znaków sprawdza
`python3 tool/store_lengths.py`. Co jest w aplikacji, opisuje docs/spec.md; gdy coś się zmieni, popraw też ten plik.

Adresy:

| Pole | Wartość |
|---|---|
| Polityka prywatności (oba sklepy) | `https://grafikomat.app/prywatnosc` |
| Usuwanie konta (Google Play) | `https://grafikomat.app/usuwanie-konta` |
| Wsparcie (App Store, Support URL) | `https://grafikomat.app/prywatnosc#kto` (adres e-mail do kontaktu) |
| Strona aplikacji (App Store, Marketing URL; zmienia się tylko razem z nową wersją) | `https://www.grafikomat.app` |
| Strona aplikacji (Google Play, Ustawienia sklepu → Dane kontaktowe → Witryna; od razu) | `https://www.grafikomat.app` |
| E-mail kontaktowy (Google Play, publiczny) | ten z polityki prywatności (`frontend/src/features/legal/operator.ts`) |

## Wspólne

### Nazwa (App Store i Google Play, do 30 znaków)

<!-- name -->
Grafikomat: grafik pracy
<!-- /name -->

### Pełny opis (App Store „Opis”, Google Play „Pełny opis”, do 4000 znaków)

<!-- description -->
Grafikomat to aplikacja dla lokali, w których pracuje się na zmiany: piekarni, kawiarni, restauracji czy hoteli.

Piszesz prośbę zwykłymi słowami
To odróżnia Grafikomat od innych aplikacji. Napisz na przykład „w pierwszym tygodniu mogę pracować tylko 10h, a w drugim 30h” albo „nie mogę być kelnerem, bo mam skręconą kostkę”. Asystent AI przeczyta prośbę i zamieni ją na dyspozycję do grafiku. Nikt nie przepisuje wiadomości z czatu.

Kierownik układa grafik jednym przyciskiem
Program bierze pod uwagę dyspozycje, prośby i zasady lokalu. Kierownik sprawdza gotowy grafik, poprawia go i publikuje, a zespół dostaje powiadomienie.

Dla pracownika
• Mój grafik: Twoje zmiany, godziny i wypłata brutto w jednym miejscu.
• Kiedy mogę: zaznacz dni, w które możesz pracować, i wyślij kierownikowi. Tu też poprosisz o urlop.
• Zmiany do wzięcia: oddaj zmianę, której nie dasz rady wziąć, albo weź zmianę kogoś z zespołu.
• Inne godziny: zgłoś kierownikowi nadgodziny albo wcześniejsze wyjście.
• AI: napisz prośbę zwykłymi słowami, a asystent zamieni ją na dyspozycję do grafiku. Zapytaj też, kiedy pracujesz albo ile godzin masz w tym miesiącu.
• Powiadomienia: od razu wiesz o nowym grafiku, oddanej zmianie i decyzji kierownika.

Dla kierownika
• Grafik jednym przyciskiem: na stronie Grafikomatu program układa go z dyspozycji zespołu i Twoich zasad. Poprawisz go przeciąganiem.
• AI: ustal zasady grafiku w rozmowie, na przykład „Ania nie może być sama na zamknięciu”, i zapytaj, kto jeszcze nie wysłał dyspozycji.
• Oddane zmiany: zatwierdzaj zamiany i przejęcia zmian jednym dotknięciem.
• Urlopy: zatwierdzaj prośby o urlop jednym dotknięciem albo automatycznie.
• Godziny: sprawdzaj przepracowane godziny i decyduj o nadgodzinach.

Prosto i bezpiecznie
• Logujesz się numerem telefonu i kodem z SMS-a, bez haseł.
• Bez reklam i bez śledzenia. Konto usuniesz sam w „Twoje dane”.

Aplikacja jest dla osób z firm, które korzystają z Grafikomatu. Do firmy zaprasza Cię kierownik, podając Twój numer telefonu. Firmę zakłada się na stronie Grafikomatu.

Strona: www.grafikomat.app
<!-- /description -->

## App Store

### Podtytuł (do 30 znaków)

<!-- subtitle -->
Grafik zmian dla zespołu
<!-- /subtitle -->

### Tekst promocyjny (do 170 znaków; można go zmieniać bez nowej wersji)

<!-- promotional -->
Zaznacz, kiedy możesz pracować, a resztę napisz asystentowi zwykłymi słowami. Kierownik układa grafik jednym przyciskiem, a Ty widzisz swoje zmiany w telefonie.
<!-- /promotional -->

### Słowa kluczowe (do 100 znaków, po przecinkach bez spacji; nie powtarzaj słów z nazwy)

<!-- keywords -->
zmiany,dyspozycje,piekarnia,kawiarnia,restauracja,hotel,zespół,godziny,nadgodziny,kierownik,dyżur
<!-- /keywords -->

### Co nowego w tej wersji (1.0.7)

<!-- release_notes -->
• Nowy wygląd. W „Mój grafik” stuknij zmianę i zobacz, z kim pracujesz. W „Kiedy mogę” przyciski są zawsze na dole.
• Urlop: zaznacz „nie mogę” albo napisz do asystenta i jednym przyciskiem poproś o urlop. Kierownik decyduje w „Urlopach” albo włącza automatyczną zgodę.
• Asystent przygotuje dni do zaznaczenia i zmianę do oddania lub wzięcia. Ty potwierdzasz przyciskiem.
• Kierownik w czacie wpisze kogoś na zmianę, poprosi o dyspozycje, zmieni stawkę i zasady.
<!-- /release_notes -->

### Pozostałe pola

- Kategoria główna: **Biznes**; dodatkowa: **Produktywność**.
- Cena: bezpłatna. Bez zakupów w aplikacji. Dostępność: Polska.
- Prawa autorskie: `2026 Piotr Bublik`.
- Wiek: w kwestionariuszu same odpowiedzi „nie” (brak przemocy, treści dla dorosłych, hazardu, nieograniczonego
  internetu). Na pytanie o czat z AI albo treści tworzone przez AI odpowiedz zgodnie z prawdą: jest asystent AI,
  który rozmawia tylko o pracy w Grafikomacie, a inne pytania odrzuca stałą odpowiedzią aplikacji.
- Logowanie dla recenzenta: włącz „Sign-in required”, w polu „User name” numer z `REVIEW_LOGIN_PHONE` (9 cyfr, bez
  +48), w „Password” kod z `REVIEW_LOGIN_CODE`. Notatki niżej.
- Zrzuty: iPhone (1206×2622) i iPad 13" (2064×2752), po polsku, najwyżej 10; kolejność niżej.

### Notatki dla recenzenta (App Review Information → Notes, po angielsku)

<!-- review_notes -->
Grafikomat is a work-schedule app for shift-based venues (bakeries, cafés, restaurants, hotels). Staff see their shifts, mark the days they can work, give away or take shifts, and report overtime; managers approve shift handovers, leave and hours. The app is in Polish.

SIGN-IN: the app signs in with a phone number and a one-time SMS code only (no passwords). The demo account below never gets an SMS and its code never changes:
1. On the first screen the country is already Poland (+48). Type the phone number from the user name field (9 digits).
2. Tap "Wyślij kod SMS", then type the code from the password field.
The account is a manager of a demo bakery with made-up people, a published schedule, a shift to approve and notifications. The manager's tabs are "Oddane zmiany" (shifts given away), "Urlopy" (leave requests), "Godziny" (hours), "Powiadomienia" (notifications) and "Asystent". The account also works shifts there: the "Mój grafik" button at the top opens the employee's tabs, "Mój grafik" (my schedule), "Kiedy mogę" (availability) and "Powiadomienia"; "Przejdź do panelu kierownika" goes back.

AI ASSISTANT: the "Asystent" tab is a chat with a third-party AI model (via OpenRouter). Before the first message the app shows who receives which data and asks for consent ("Zgadzam się" / "Nie teraz"). Phone numbers and bank account numbers are never sent. The consent can be withdrawn in "Twoje dane" ("Wycofaj zgodę na asystenta").

ACCOUNT DELETION: "Twoje dane" (at the top, the person icon) → "Usuń konto" → "Usuń konto na zawsze".

PAYMENTS: Grafikomat is sold directly to businesses for their own staff (guideline 3.1.3(c)). The app sells nothing and shows no prices or purchase links. Building and publishing schedules is done by managers on the website, which the app opens in the browser.
<!-- /review_notes -->

## Google Play

### Krótki opis (do 80 znaków)

<!-- short_description -->
Napisz, kiedy możesz. Kierownik układa grafik i każdy widzi swoje zmiany.
<!-- /short_description -->

### Informacje o wersji (1.0.7)

Ten sam tekst co „Co nowego” w App Store; `tool/play_upload.py` bierze go z tego pliku.

### Pozostałe pola

- Kategoria: **Biznes**. Tagi: Planowanie, Zarządzanie zespołem (o ile są na liście).
- Aplikacja bezpłatna, bez reklam (deklaracja „Reklamy”: nie).
- Grupa docelowa: **18 lat i więcej** (narzędzie do pracy; nie dla dzieci).
- Dostęp do aplikacji: „Wszystkie lub niektóre funkcje są ograniczone” → instrukcja jak w notatkach dla recenzenta
  App Store (numer i kod konta recenzenta).
- Kwestionariusz IARC: kategoria „Wszystkie inne typy aplikacji”; same odpowiedzi „nie”, poza „użytkownicy mogą się
  komunikować”: tak (prośby pracowników trafiają do kierownika; nie ma czatu między pracownikami). Asystent AI:
  tak, jeśli kwestionariusz o to pyta, z opisem jak w App Store.
- Funkcje finansowe: „Moja aplikacja nie ma żadnych funkcji finansowych” (pokazuje wypłatę brutto i numer konta
  do wypłaty, ale nie przelewa pieniędzy).
- Aplikacja rządowa, zdrowotna, informacyjna: nie.
- Zrzuty telefonu: 1080×1920 albo większe (9:16), od 2 do 8. Google Play nie przyjmie zrzutu, którego dłuższy bok
  jest więcej niż dwa razy dłuższy od krótszego, więc 1080×2400 prosto z emulatora odpada. Ekran emulatora
  zmienia na czas przeglądu `python3 tool/tour.py --device emulator-5554 --screen 1080x1920` (z równym paskiem
  stanu: 9:41, pełna bateria i zasięg, bez powiadomień). Grafika promocyjna 1024×500
  (`mobile/store/google-play-feature.jpg`, `node tool/store_graphic.mjs`); ikona 512 px (`mobile/store/google-play-icon-512.png`).

## Prywatność w formularzach sklepów

Dane i powody są te same co w polityce prywatności (`/prywatnosc`) i w `ios/Runner/PrivacyInfo.xcprivacy`.

### App Store Connect → App Privacy

- Śledzenie (tracking): **nie**. Reklamy, analityka: brak.
- Zbierane dane, wszystkie **powiązane z osobą**, cel **App Functionality**:

| Kategoria Apple | Co to jest w Grafikomacie |
|---|---|
| Contact Info → Name | imię i nazwisko |
| Contact Info → Phone Number | numer do logowania |
| Financial Info → Other Financial Info | numer konta do wypłaty, stawki i wypłaty |
| User Content → Other User Content | dyspozycje, prośby i wiadomości do asystenta |
| Identifiers → Device ID | identyfikator do powiadomień push |

### Google Play → Bezpieczeństwo danych

- Zbieranie: **tak**. Udostępnianie: **nie** (OpenRouter, bramka SMS, serwer, Cloudflare i Apple/Google przetwarzają dane w
  naszym imieniu, co według Google nie jest udostępnianiem).
- Szyfrowanie w przesyłaniu: **tak**. Usunięcie danych na prośbę: **tak** (w aplikacji i pod adresem
  `https://grafikomat.app/usuwanie-konta`).
- Typy danych (wszystkie wymagane, nie opcjonalne, poza numerem konta; przetwarzane, nie tymczasowo):

| Typ Google | Co to jest | Cel |
|---|---|---|
| Dane osobowe → Imię i nazwisko | imię i nazwisko | Działanie aplikacji, Zarządzanie kontem |
| Dane osobowe → Numer telefonu | numer do logowania | Działanie aplikacji, Zarządzanie kontem |
| Informacje finansowe → Inne informacje finansowe | numer konta do wypłaty (opcjonalny), stawki, wypłaty | Działanie aplikacji |
| Wiadomości → Inne wiadomości w aplikacji | prośby i wiadomości do asystenta | Działanie aplikacji |
| Identyfikatory urządzenia lub inne | identyfikator do powiadomień push | Działanie aplikacji |

## Zrzuty ekranu

Obecne są z 28.12.2026, sprzed nowego wyglądu: 8 w Google Play, 10 na iPhone'a i 9 na iPada. Do wersji 1.0.7 trzeba
zrobić wszystkie od nowa. Powstały na Macu Piotra, na symulatorach i emulatorze z lokalnym serwerem:

- **Dane**: osobna lokalna baza `grafikomat_sklep`, wypełniona własnym skryptem (nie `seed_demo`): firma „Piekarnia
  Przykładowa”, lokal „Rynek”, zmyślone osoby, grudzień i styczeń opublikowane, luty zbiera dyspozycje.
- **Rozmowy z asystentem**: odpowiedzi są wpisane w skrypcie zamiast modelu, a sprawdzanie, odczyty i karty robi
  prawdziwy kod serwera.
- **Skrypty**: nakładka na `tool/tour.py` z testem `sklep_test.dart`. Są tylko na Macu, w
  `~/grafikomat-ssh/store-screenshots/narzedzia` (opis w `CZYTAJ.md`), nie w repozytorium.

Na zrzutach mogą być tylko zmyślone osoby. Kolejność w obu sklepach:

1. „Mój grafik”.
2. „Kiedy mogę”, z dniami „Nie mogę”, „Mogę” i „Chętnie”.
3. Pracownik pisze prośbę do asystenta.
4. „Powiadomienia” pracownika.
5. Pracownik pyta asystenta.
6. Kierownik ustala zasadę z asystentem.
7. „Oddane zmiany” kierownika.
8. „Powiadomienia” kierownika.

Google Play przyjmuje najwyżej 8 zrzutów, więc tylko w App Store są jeszcze:

9. Kierownik pyta asystenta (tylko iPhone).
10. „Godziny” kierownika.
