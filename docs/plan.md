# Grafikomat: plan techniczny

Jak Grafikomat jest zbudowany i dlaczego tak. Co ma robić, mówi [spec.md](spec.md). Kod, nazwy w kodzie i commity są po
angielsku, teksty interfejsu po polsku.

- **Sekcje 1–8** opisują stan obecny. Gdy coś się zmienia, poprawiamy je na miejscu.
- **Sekcje od 9** to zapis kolejnych zmian: co powstało, w których plikach i jakie przyjęto założenia. Numery są stałe, bo
  odwołuje się do nich kod i CLAUDE.md. Gdy nowsza sekcja zmienia starszą, mówi o tym dopisek. Gdy sekcja i kod się
  różnią, rację ma kod.

**Gdzie czego szukać**

| Temat | Sekcje |
|---|---|
| Logowanie, numery, sesja, konto | [9](#s9) logowanie · [43](#s43) numery z innych krajów · [57](#s57) sesja · [52](#s52) usuwanie konta · [53](#s53) i [56](#s56) bramka SMS, testerzy, konto recenzenta |
| Firma, dostęp, zespół | [14](#s14) okres próbny · [58](#s58) konto zespołu · [62](#s62) panel zespołu · [85](#s85) panel admina · [71](#s71) środki na kontach usług · [66](#s66) umowa powierzenia · [91](#s91) historia zmian · [111](#s111) rejestracja i nowa firma |
| Lokal i ludzie | [13](#s13) ekrany kierownika · [111](#s111) pierwsza godzina: pięć kroków, wiadomość dla pracowników, ustawienia lokalu · [26](#s26) obsada dnia · [83](#s83) zestawy zmian · [16](#s16) i [21](#s21) doświadczenie · [27](#s27) kilka lokali · [40](#s40) i [69](#s69) zaproszenia · [87](#s87) i [96](#s96) cofanie usunięć · [25](#s25) usuwanie · [84](#s84) awans, odebranie roli, zwalnianie zmian · [42](#s42) numer konta i stawki · [72](#s72) cel godzin z etatu |
| Dyspozycje | [12](#s12), [15](#s15), [15a](#s15a) i [108](#s108) „Kiedy mogę” · [44](#s44) i [45](#s45) „nie mogę” na cały dzień · [68](#s68) zmiany przez kierownika · [74](#s74) zmiany przez asystenta · [77](#s77) i [80](#s80) przypomnienie i prośba z rozmowy, zaznaczanie z rozmowy · [86](#s86) urlopy |
| Silnik i układanie | [10](#s10) walidator i ocena · [11](#s11) generator · [17](#s17) zasady zamiast Kodeksu pracy · [73](#s73) jedna zmiana dziennie · [83](#s83) wybór zestawu zmian · [36](#s36) „Ułóż inaczej” · [97](#s97) „Ułóż z widełkami” · [39](#s39) bez limitu · [33](#s33) usuwanie szkicu i opublikowanego grafiku |
| Grafik, oddawanie, godziny, pieniądze | [14](#s14) edycja i publikacja · [109](#s109) ekran „Grafik”: karta, droga do problemu, karta zmiany · [75](#s75) dowolne godziny · [18](#s18), [23](#s23) i [24](#s24) oddawanie i zamiany · [76](#s76), [78](#s78) i [80](#s80) to samo z rozmowy z asystentem · [31](#s31) i [98](#s98) nadgodziny i zmiana godzin · [35](#s35) wypłata · [82](#s82) suma godzin i niedobory · [108](#s108) „Mój grafik”: wiersze, kreska doby, „Z Tobą” · [106](#s106) kogo objęła publikacja, których zmian dotyczy złamana zasada |
| Asystent | [20](#s20) podstawy · [20a](#s20a) rozmowa, ustalenia, odczyt danych · [30](#s30) OpenRouter · [29](#s29), [47](#s47) i [50](#s50) rodzaje próśb · [34](#s34) dopytywanie · [37](#s37) prośby na stałe · [38](#s38) koszty · [51](#s51) duże lokale · [74](#s74) zmiana dyspozycji za kierownika · [76](#s76) obsada zmian · [81](#s81) zasady wielu lokali · [77](#s77) przypomnienie o dyspozycjach · [78](#s78) oddanie zmiany · [80](#s80) cały miesiąc w rozmowie · [79](#s79) próba na prawdziwym modelu · [59](#s59), [63](#s63) i [70](#s70) przeglądy · [88](#s88) lista działań i dwie części · [89](#s89) potrzebne godziny, dni zamknięcia i obsada dnia · [90](#s90) zabezpieczenia · [92](#s92) jak długo trzymamy rozmowy · [93](#s93) stawki, dodatki i stanowiska z rozmowy · [94](#s94) mniej danych dla modelu · [95](#s95) kierownik kilku lokali · [99](#s99) zdania po zatwierdzeniu z serwera · [100](#s100) własne sprawy kierownika na zmianach · [101](#s101) urlopy bez danych w modelu · [103](#s103) urlop z rozmowy pracownika · [102](#s102) usuwanie i przywracanie z rozmowy · [104](#s104) listy w odpowiedziach · [105](#s105) wygląd propozycji zmian |
| Aplikacje i sklepy | [46](#s46) sesja aplikacji i push po stronie serwera · [48](#s48) przełącznik push · [49](#s49) Flutter · [112](#s112) wygląd i słowa aplikacji · [54](#s54) sklepy |
| Strona i wygląd | [107](#s107) wygląd strony: tokeny, części i kiedy której użyć · [108](#s108) ekrany pracownika na stronie · [112](#s112) to samo w aplikacji · [109](#s109) „Grafik” · [110](#s110) ekrany kierownika: siatka dyspozycji, „Lokale”, „Godziny”, menu, nazwy kart i okresów · [12](#s12) początki · [28](#s28) i [32](#s32) zwijane sekcje, mniej napisów · [64](#s64) przyciski · [65](#s65) układ ekranów · [55](#s55) ikony i tytuł karty przeglądarki · [67](#s67) strona główna · [113](#s113) obrazek linku · [106](#s106) dane dla ekranów, tytuły powiadomień, głos |
| Serwer i niezawodność | [19](#s19) wdrożenie · [63a](#s63a) kopia bazy · [60](#s60) i [61](#s61) przeglądy, blokady i wyścigi |
| Przeglądy zbiorcze | [22](#s22) audyt · [41](#s41) test na telefonie · [44](#s44) i [45](#s45) raporty z testów |

## 1. Architektura

```
przeglądarka (telefon, komputer)          aplikacja Flutter (iPhone, iPad, Android)
        │  https, ciasteczko sesji                │  https, klucz sesji w nagłówku
        └───────────────────┬────────────────────┘
                            ▼
                          Caddy ── /       → zbudowany frontend (React + Vite)
                            │
                            └───── /api/*  → api: Django + Django Ninja (gunicorn)
                                                │
                                                ▼
                                           PostgreSQL (dane i kolejka zadań Procrastinate)
                                                ▲
             ┌──────────────────────────────────┼──────────────────────────────────┐
  worker (kolejka default)          assistant (kolejka assistant)         solver (kolejka solver)
  push, sprzątanie, reszta          model językowy przez OpenRouter       OR-Tools CP-SAT + walidator
```

Kontenery Docker Compose: `caddy`, `api`, `worker`, `assistant`, `solver`, `db`. Cztery środkowe to ten sam kod Django.
Osobne kolejki pilnują, żeby długie układanie grafiku nie wstrzymywało odpowiedzi asystenta ani powiadomień. Na serwerze
`docker-compose.prod.yml` dokłada porty 80 i 443 i zamyka port bazy. Przy pracy nad kodem Vite przekazuje `/api` do Django.

### Układ repozytorium

```
backend/
  config/            ustawienia Django, adresy, api.py (NinjaAPI z routerami aplikacji)
  apps/
    accounts/        User (numer telefonu), logowanie kodem SMS, usuwanie konta
    tenancy/         firma, grupa, lokal, członkostwo, zaproszenia, umowa powierzenia, izolacja firm
    billing/         dostęp, kody, okres próbny
    support/         panel zespołu Grafikomatu
    staffing/        stanowiska, zmiany, obsada, pracownicy, usuwanie
    availability/    dyspozycje i prośby tekstem
    rules/           zasady lokalu i grupy, profil wag
    scheduling/      okresy, układanie, wersje grafiku, edycja, publikacja
    marketplace/     oddawanie i zamiany zmian
    worktime/        zmiany godzin w opublikowanym grafiku, nadgodziny
    pay/             stawki, dodatki, wypłata
    deletions/       usunięte rzeczy przez 24 godziny i ich przywracanie
    reports/         „Godziny” i CSV (grafik do Excela: scheduling/export.py)
    assistant/       model językowy, odczyt próśb i poleceń, ustalenia, koszty
    notifications/   powiadomienia w aplikacji i push
    core/            sesja aplikacji, alerty, święta, dane przykładowe, wspólne pomoce
  engine/            czysty Python bez Django: problem, validator, scoring, solver, explain, rules_catalog
  tests/             pytest z prawdziwym Postgresem; tests/engine bez bazy
frontend/
  src/routes/        trasy TanStack Router (pliki tylko łączą ekrany)
  src/features/      ekrany według obszarów
  src/components/ui/ wspólne klocki
  src/api/           klient wygenerowany przez orval z openapi.json
  src/styles/        tokeny wyglądu
  grafik-pracy.html  podstrona dla wyszukiwarek, bez skryptów
mobile/              aplikacja Flutter (mobile/README.md, docs/mobile.md)
deploy/              Caddy, pierwsze uruchomienie serwera, aktualizacja, kopia bazy
docs/                spec.md, plan.md, deploy.md, mobile.md
```

`engine/` nie zna Django. Warstwa `scheduling` buduje z bazy obiekt `Problem`, a solver, walidator, ocena i wyjaśnienia
pracują tylko na nim. Dzięki temu silnik testuje się szybko, bez bazy, a walidator jest naprawdę niezależny od solvera: osobny
kod, ten sam opis zadania.

### Izolacja firm

- Każda tabela z danymi firmy ma `company_id` (NOT NULL, indeks), także tabele podrzędne. `CompanyOwnedModel` uzupełnia firmę
  z rodzica i odrzuca powiązania między firmami, także wiele-do-wielu.
- Endpoint zaczyna od `tenant_context(request, company_id)` albo `context_for(request, Model, id)` i czyta dane tylko przez
  `ctx.qs(Model)` i `ctx.get(Model, …)`. Obiekt innej firmy daje 404.
- `tests/test_tenant_guard.py` zatrzymuje zwykłe `Model.objects` w `api.py`. Każdy endpoint ma test z drugą firmą.
- Row Level Security w Postgresie nie jest włączone.

### Kolejka

- Zapis danych i dodanie zadania są w jednej transakcji.
- `POST /periods/generate` zapisuje `GenerationRun` i zleca zadanie w kolejce `solver`. Ekran pyta o wynik co 1,5 s, bez
  websocketów.
- Zadania okresowe tylko sprzątają: stare kody logowania, zakończone zadania, wygasłe sesje, rozmowy sprzed 180 dni
  ([92](#s92)) oraz układania i wiadomości, które utknęły. Nic nie układa grafiku samo.

## 2. Modele danych

Tabele firmowe mają `company`, pominięte niżej. `id` to UUID, czasy `timestamptz`, daty `date`.

| Model | Najważniejsze pola | Uwagi |
|---|---|---|
| **Konta** | | |
| `User` | phone_e164, first_name, last_name, bank_account, is_support, invited_phone, deleted_at | jedno konto na numer w całym systemie; `invited_phone` = zastępcze konto zaproszonej osoby ([69](#s69)) |
| `LoginCode` | phone_e164, code_hash, expires_at, attempts, used_at, ip, for_testers | tylko skrót kodu; wiersze są też licznikami limitów |
| **Firma** | | |
| `Company`, `LocationGroup` | name | grupa jest opcjonalna |
| `Location` | name, address, group, timezone, schedule_period, availability_deadline_days, handover_without_approval, leave_without_approval, archived_at | |
| `Membership` | user, role (owner, manager, employee), locations, hidden | `hidden` = zespół Grafikomatu ([58](#s58)) |
| `Invitation` | location, phone_e164, first_name, last_name, role, positions, status | jedno oczekujące na parę (lokal, numer) |
| `DataAgreementAcceptance` | version, accepted_by, accepted_by_name, company_name, accepted_at | dowód zawarcia umowy, nie zmienia się ([66](#s66)) |
| **Dostęp** | | |
| `Subscription` | ends_at, source | jedna na firmę |
| `AccessCode`, `CodeRedemption`, `CodeAttempt` | code_hash, prefix, days, max_uses, uses, valid_until, note | kody tworzy superadmin |
| `AccessGrant` | ends_at, previous_ends_at, note, granted_by | dostęp nadany przez zespół ([62](#s62)) |
| **Lokal i ludzie** | | |
| `Position` | location, name, removed_at | usunięte stanowisko zostaje w dawnych grafikach |
| `ShiftType` | location, name, kind (fixed, flexible), start_time, end_time, is_closing | koniec przed początkiem = przez północ |
| `StaffingRule` | location, weekday, shift_type, position, count, experienced, godziny | zwykła obsada tygodnia (główny zestaw zmian) |
| `SpareStaffingRule` | jak wyżej i `staffing_set` 2–5 | zapasowe zestawy zmian ([83](#s83)) |
| `DaySetChoice` | location, date, staffing_set | zestaw zmian wybrany przez kierownika na jedną datę ([83](#s83)) |
| `StaffingException`, `LocationClosure` | location, date, … | wiersz istnieje tylko, gdy dzień różni się od swojego dnia tygodnia ([26](#s26)) |
| `EmployeeProfile` | membership, home_location, extra_locations, positions, experience, max_hours_month, target_hours_month, target_fte, is_active, removed_at | cel to liczba albo procent etatu, nigdy oba ([72](#s72)) |
| `PositionExperience` | employee, position, level | tylko stopień inny niż domyślny |
| **Dyspozycje i prośby** | | |
| `AvailabilityDay` | employee, date, state (cannot, neutral, prefer), dwa przedziały godzin, one_shift, source | `neutral` = „mogę”; `cannot` nigdy nie ma godzin; brak wiersza = „mogę” |
| `AvailabilityPattern` | employee, weekday, state, repeat_until | bez ekranu od 13.11.2026, używają go dane przykładowe |
| `AvailabilitySubmission` | employee, period, submitted_at, by_manager | kto wysłał dyspozycje |
| `TextRequest` | employee, period albo month, text, status, interpretation, reply, question, answer_to, supersedes, lasting, ends_from, pauses, manager_priority | status: new, interpreted, needs_manager, rejected, answered, superseded |
| **Zasady** | | |
| `RuleSetting` | group albo location, rule_code, enabled, is_hard, position, params | ustawienie lokalu zastępuje ustawienie grupy |
| `WeightProfile` | manager_share, level_weights, rank_decay, stability_penalty | tylko w adminie, nigdy na ekranach |
| **Grafik** | | |
| `SchedulePeriod` | location, start, end, status (collecting, draft, published), availability_deadline, availability_requested_at | |
| `GenerationRun` | periods, status, different, flex, solver_status, time_ms, requested_by, error | jedno układanie |
| `ScheduleVersion` | period, number, status (draft, published, superseded), scores, is_complete, from_run, restored_from | publikacja nie kasuje starszych wersji |
| `Shift` | version, date, shift_type, position, start_at, end_at, slot_key, needs_experienced, own_hours | miejsce na jedną osobę; `slot_key` jest stały między wersjami; `own_hours` = godziny wpisane ręcznie, bez `shift_type` = zmiana spoza ustawień lokalu |
| `Assignment` | shift, employee (puste = brak), pinned, manual, forced, borrowed | |
| `AssignmentEvent` | period, slot_key, from_employee, to_employee, reason, at, by | historia opublikowanych zmian |
| **Zmiany i godziny** | | |
| `ShiftOffer`, `ShiftClaim` | assignment, offered_by, status · offer, employee, status, decided_by, auto_approved | |
| `HoursChange` | period, slot_key, employee, planowane i prawdziwe godziny, reason, status, by_manager | ([31](#s31)) |
| `PositionRate`, `PersonalRate` | position (i employee), valid_from, hourly_rate | stawka od dnia ([35](#s35)) |
| `PaySupplement` | location, name, godziny, weekdays, kind, value, positions, valid_from, valid_until | |
| **Asystent** | | |
| `AssistantRuleSet` | location, period, rules, changed_codes, consumed_at | ustalenia z rozmowy na jeden okres ([20a](#s20a)) |
| `ManagerInstruction` | rule_set, employee, data, position, source_text | polecenie o osobie |
| `AssistantCommand` | location, rule_set, screen_period, text, status, plan, attachment, generation_run | wiadomość kierownika i sprawdzony plan |
| `AssistantUsage` | location, user, kind, model, tokeny, cost_usd, failed | koszt jednej wiadomości ([38](#s38)) |
| **Powiadomienia** | | |
| `Notification` | user, kind, payload, read_at | polski tekst powstaje przy odczycie |
| `PushDevice` | user, platform, token, session_key, sandbox | telefon przypięty do sesji |

Usunięcie, które skasowałoby historię, blokuje baza (`RESTRICT`), a aplikacja ukrywa wtedy wiersz ([25](#s25)).

## 3. Generator

Zmienne: `x[e, s] ∈ {0,1}` dla pracownika `e` i miejsca `s` (zmiana × stanowisko × numer miejsca), tylko dla par
dopuszczalnych: właściwe stanowisko, lokal tej osoby, brak „nie mogę”. `u[s]` to miejsce bez obsady.

**Twarde**: miejsce ma jedną osobę albo `u[s] = 1`, zmiany osoby się nie nakładają, przypięcia, zmiany, które minęły albo
się zaczęły, wymóg doświadczonych i zasady „bez wyjątków”.

**Cel w dwóch fazach.** Faza 1 minimalizuje `Σ u[s]`. Faza 2 przy tej liczbie braków minimalizuje karę:

```
kara = manager_share × Σ_z  w_z × naruszenie_z            (zasady i polecenia kierownika)
     + (1 − manager_share) × Σ_p  w_p × naruszenie_p      (prośby pracowników)
     + Σ_z  points_each_z × w_z × liczba naruszeń_z       (tylko „Jedna zmiana dziennie”, sekcja 73)
     + stability_penalty × liczba zmian względem opublikowanej wersji
```

- `manager_share` to 0,8. `w_z` zależy tylko od miejsca na liście: każda kolejna zasada waży 0,75 poprzedniej (`rank_decay`),
  więc „wszystko najważniejsze” jest niemożliwe z definicji.
- `w_p` zależy od poziomu prośby i korekty kierownika, a prośby jednej osoby mieszczą się we wspólnym budżecie.
- Faza 1 ma do 40% limitu czasu, a jej wynik jest podpowiedzią dla fazy 2. Gdy nie zdąży udowodnić, że mniej braków się
  nie da, faza 2 szuka dalej także mniejszej liczby braków. Limit to `SOLVER_TIME_LIMIT_S` (30 s).
- Gdy jakiś dzień ma kilka zestawów zmian, między fazami jest wybór zestawów ([83](#s83)).
- „Ułóż z widełkami” dokłada po fazie braków szukanie innych godzin w dniach z brakiem, w dodatkowym czasie do
  drugiego limitu ([97](#s97)). Zwykłe układanie godzin nie rusza.
- „Ułóż inaczej” dokłada między fazami trzecią, która oddala grafik od wcześniejszych wersji ([36](#s36)).
- Każdy lokal układa się osobno. Zmiany osób w innych lokalach i sąsiednich okresach wchodzą jako `ExternalShift`.

**Ocena** (`scoring.py`) to trzy liczby: braki oraz zasady i prośby w % według `100 × (1 − Σ w_i v_i / Σ w_i)`.

**Walidator ma ostatnie słowo**: wynik solvera, który go nie przejdzie, nie zostaje zapisany.

## 4. API (Django Ninja, prefiks `/api`)

Pełna, zawsze aktualna lista z typami jest w [`frontend/openapi.json`](../frontend/openapi.json); CI pilnuje, żeby zgadzała
się z kodem. Z `DJANGO_DEBUG=1` dokumentacja jest też pod `/api/docs`. Nazwa widoku to nazwa hooka na stronie (`my_schedule` →
`useMySchedule`).

| Router | Co obsługuje |
|---|---|
| `core` | `GET /health` |
| `accounts` | `/auth/request-code`, `/auth/verify-code`, `/auth/logout`, `/me`, usuwanie konta |
| `tenancy` | firmy, grupy, lokale, zaproszenia (pojedyncze i z listy), umowa powierzenia, `GET /manager/overview` |
| `billing` | stan dostępu i wpisanie kodu |
| `support` | panel zespołu: firmy, dostęp, środki na kontach usług |
| `staffing` | stanowiska, zmiany, obsada tygodnia i dnia, dni zamknięcia, pracownicy |
| `availability` | kalendarz i dyspozycje pracownika, prośby, siatka i prośby dla kierownika |
| `rules` | zasady lokalu i grupy, podgląd skutku |
| `scheduling` | okresy, układanie, wersje, edycja, publikacja, `GET /me/schedule` |
| `marketplace` | oddawanie, branie, decyzje, zamiany w opublikowanym grafiku |
| `worktime` | zgłoszenia innych godzin, decyzje i godziny sprzed zmiany |
| `leave` | urlopy: prośba pracownika, decyzja kierownika |
| `pay` | stawki stanowisk i osób, dodatki |
| `deletions` | lista „Usunięte” i przywracanie |
| `reports` | godziny miesiąca i CSV |
| `assistant` | polecenia kierownika, plany, ustalenia, polecenia o osobach |
| `notifications` | powiadomienia i telefony do pushy |

Zasady wspólne: sesja jest wymagana wszędzie poza `health`, `auth/*` i `GET /me`; błąd to zdanie po polsku w `detail`; firma
bez dostępu dostaje 402 na każdą zmianę; obiekt innej firmy daje 404. Admin Django jest pod `/api/admin/`.

## 5. Ekrany

| Adres | Ekran |
|---|---|
| `/`, `/logowanie` | strona główna z logowaniem; zalogowany trafia do swojego ekranu |
| `/grafik-pracy` | opis dla wyszukiwarek, zwykły HTML |
| `/rejestracja`, `/zaproszenia` | „Załóż firmę”, zaproszenia |
| `/grafik`, `/kiedy-moge`, `/powiadomienia` | pracownik: „Mój grafik”, „Kiedy mogę”, „Powiadomienia” |
| `/kierownik` | „Lokale”, a obok „Pracownicy” (`/pracownicy`), „Oddane zmiany” (`/oddane-zmiany`), „Urlopy” (`/urlopy`), „Godziny” (`/godziny`), „Powiadomienia” (`/powiadomienia`), „Usunięte” (`/usuniete`), „Dostęp” (`/dostep`) |
| `/kierownik/lokal/{id}/…` | zakładki lokalu: `dyspozycje`, `grafik`, `asystent` („Ustalenia”), `pracownicy`, `ustawienia`, `zasady` |
| `/kierownik/grupa/{id}/zasady` | zasady grupy lokali |
| `/zespol`, `/zespol/firma/{id}` | panel zespołu Grafikomatu |
| `/prywatnosc`, `/usuwanie-konta`, `/umowa-powierzenia` | strony publiczne |

Rozmowa z asystentem to panel wysuwany z prawej, dostępny na każdym ekranie po zalogowaniu. Aplikacja Flutter używa tych samych
adresów tras, dlatego powiadomienie otwiera to samo na stronie i w telefonie ([49](#s49)).

## 6. Jak powstawał

Prototyp powstał w dziesięciu etapach od 12 do 15.11.2026, każdy jako osobny pull request z testami: szkielet, modele danych,
logowanie, walidator, generator, ekrany pracownika, ekrany kierownika, edycja i publikacja, oddawanie zmian, asystent. Od 1.12.2026
działa na `grafikomat.app`, a w grudniu 2026 aplikacja weszła do App Store i Google Play. Dalsze zmiany są w sekcjach od 15.

Zasada zostaje ta sama: jedna sprawa = jeden wątek = jeden pull request, z testami i zielonym CI.

## 7. Założenia, które obowiązują

1. Dzień bez zaznaczenia znaczy „mogę”. Kto nie wysłał dyspozycji, jest na liście kierownika.
2. Generator daje ludziom zmiany tylko w ich lokalach (główny i dodatkowe). Praca w innym lokalu to wzięcie oddanej zmiany albo
   ręczna decyzja kierownika.
3. Zmiana z dowolnymi godzinami bierze godziny z obsady dnia.
4. Tydzień zaczyna się w poniedziałek. Strefa czasowa należy do lokalu (Europe/Warsaw), długości liczy się w UTC.
5. Zmiana należy do dnia, w którym się zaczyna, także nocna.
6. Kierownik może mieć profil pracownika.
7. Ekrany odświeżają się odpytywaniem, bez websocketów.

## 8. Do sprawdzenia z prawdziwymi lokalami

- Czy pracownicy rozumieją, że „chętnie” z godzinami zamyka inne zmiany tego dnia.
- Jak ułożony grafik wypada obok układanego ręcznie, w tym czy równy podział weekendów ma łapać osoby bez żadnej zmiany.
- Czy powiadomienie o oddanej zmianie do całej firmy nie jest za głośne i czy nazwy stanowisk w lokalach się pokrywają.
- Czy ktoś poza właścicielem musi zakładać lokale i grupy.
- Czy kraje na liście numerów pasują do załóg.

<a id="s9"></a>

## 9. Etap 3: jak to działa i przyjęte założenia

- Logowanie: `apps/accounts/login.py`. Kod 6 cyfr z `secrets`, w bazie skrót HMAC (klucz z `SECRET_KEY`), 5 minut, 5 prób na kod. Limity liczone z tabeli `LoginCode` pod blokadą na numer i na adres IP (`pg_advisory_xact_lock`), więc dwa równoległe żądania nie ominą limitu. Konto powstaje przy pierwszym poprawnym kodzie.
- Wysyłka: `settings.SMS_BACKEND` (ścieżka do klasy z metodą `send`). Domyślnie `ConsoleSmsSender` wypisuje SMS w logu serwera, tylko przy `DJANGO_DEBUG=1`. Na serwerze działa bramka szybkisms.pl (sekcja 53).
- Adres IP klienta: za Caddym z nagłówka `X-Forwarded-For` (`DJANGO_NUM_PROXIES=1` w Docker Compose), bez proxy z połączenia.
- Wszystkie endpointy wymagają sesji (domyślne `auth=django_auth` w `config/api.py`, ze sprawdzaniem CSRF), poza `health`, `auth/*` i `GET /me`. Endpointy logowania sprawdzają CSRF same.
- Endpointy adresowane samym id obiektu (`/locations/{id}/…`, `/invitations/{id}/cancel`) ustalają firmę z obiektu przez `context_for(request, Model, id)`; obca firma dostaje 404.
- Tryb tylko do odczytu: `ctx.require_writable()` w każdym endpoincie zmieniającym dane firmy (402). Stan subskrypcji liczy `apps/billing/services.py::subscription_state`.
- Kody dostępu: admin → Kody dostępu → Dodaj otwiera stronę generowania partii (1–100 kodów); kody widać raz.
- Stare kody logowania usuwa codzienne zadanie okresowe workera (`accounts.delete_old_login_codes`).

Założenia:
1. Ekrany do tego API powstały w etapach 6 i 8.
2. Osoba, która już pracuje w innym lokalu tej samej firmy i przyjmie zaproszenie pracownika do kolejnego, zachowuje lokal główny, a nowy dostaje jako dodatkowy (sekcja 27).
3. Zaproszenie na rolę kierownika przyjęte przez pracownika podnosi rolę do kierownika i zostawia profil pracownika.
4. Odpowiedź na zaproszenie (akceptacja, odrzucenie) działa także wtedy, gdy firma jest w trybie tylko do odczytu; nowych zaproszeń wysłać wtedy nie można.
5. Stan subskrypcji i kody widzi właściciel i kierownik firmy; pracownik widzi tylko, czy firma jest w trybie tylko do odczytu (`GET /me`).
6. Produkcja nie uruchomi się z `ConsoleSmsSender`: kody logowania nigdy nie trafiają do logów serwera z prawdziwymi ludźmi.

<a id="s10"></a>

## 10. Etap 4: silnik (`engine/`) i przyjęte założenia

- `engine/problem.py`: `Problem` i dane wejściowe (`Employee`, `Slot`, `Availability`, `Request`, `RuleConfig`, `WeightProfile`, `ExternalShift`). Niezmienne dataclasses z identyfikatorami jako tekst; `Problem` sprawdza spójność (nieznane osoby, zasady spoza katalogu, slot poza okresem) i rzuca `ProblemError`. Grafik to słownik `slot_id -> employee_id | None`.
- `engine/validator.py`: `validate(problem, schedule) -> ValidationReport` z naruszeniami twardymi (komunikaty po polsku dla kierownika), listą dziur, stopniem naruszenia (0–1) każdej zasady i każdej prośby, liczbą zmian względem opublikowanej wersji i godzinami osób. Nie rzuca wyjątków dla złego grafiku. Kod jest osobny od solvera i sprawdza też ręczne zmiany (sekcja 14).
- `engine/scoring.py`: `score(problem, report, location=None)` daje trzy wartości (dziury, "zasady kierownika" %, "prośby pracowników" %) dla całości albo jednego lokalu; `penalty()` to cel fazy 2 generatora, w punktach: `manager_share × (100 − zasady %) + (1 − manager_share) × (100 − prośby %) + stability_penalty × liczba zmian`.
- Testy silnika (`backend/tests/engine/`) nie potrzebują bazy: `DJANGO_DEBUG=1 uv run pytest tests/engine`.

Założenia:
1. Czas: zmiana należy do dnia, w którym się zaczyna (także nocna). Długości i przerwy liczone w czasie rzeczywistym (UTC), więc nocka 22–06 w noc zmiany czasu trwa 7 h (marzec) albo 9 h (październik). Godzina, której nie ma (02:30 w marcu), przesuwa się na 03:30; godzina podwójna (02:30 w październiku) to jej pierwsze wystąpienie.
2. Granice zasad czasu pracy z katalogu (sekcja 17): dokładnie 11 h odpoczynku wystarcza, 10 h 59 min nie; godziny dnia to zmiany zaczynające się tego dnia; wolne w tygodniu liczy się od poniedziałku 00:00 do poniedziałku 00:00 czasu lokalnego, w tygodniach, w których osoba ma zmianę z tego grafiku.
3. Zmiany stykające się (06–14 i 14–22) nie nachodzą na siebie; to poprawny grafik, chyba że kierownik włączy zasady odpoczynku lub godzin w ciągu dnia.
4. Zmiany spoza okresu (poprzedni okres, inny lokal) przekazuje warstwa Django jako `ExternalShift`; liczą się do nakładania, odpoczynku, 8 h na dobę, dni z rzędu (także tych po okresie) i zmian w tygodniu, nie do godzin miesięcznych. Dni z rzędu i zmiany w tygodniu liczą je naprawdę dopiero od 25.12.2026 (sekcja 61, runda 2): naruszeniem jest każdy ciąg i tydzień z przekroczonym limitem, w którym jest choć jedna zmiana z tego grafiku.
5. Dyspozycyjność: wpis bez godzin dotyczy każdej zmiany zaczynającej się tego dnia. Wpis z godzinami (tylko "mogę" i "chętnie", sekcja 44) dopuszcza zmiany, które mieszczą się w zakresie.
6. Prośby z kalendarza (od 13.11.2026 bez "wolę nie", które przeszło do próśb tekstem jako wolne_dni): dni "chętnie" jednej osoby to jedna pozycja o wadze "mile widziane", liczona jako udział dni pracy przypadających na dni "chętnie" (spośród tylu dni, ile się da). Osoba bez zmian nie łamie "chętnie".
7. Prośby tekstem: unikaj osoby / preferuj osobę = udział zmian prośbodawcy, na których ta druga osoba pracuje w tym samym lokalu w tym samym czasie; typ zmiany = udział zmian innego typu (albo tego typu przy "nie chcę"); limit godzin = nadwyżka / limit; "inne" nie są oceniane. Waga = waga poziomu × korekta kierownika (ważniejsza ×2, mniej ważna ×0,5). Odrzucone prośby nie trafiają do `Problem`.
8. Zasady liczone per lokal: zasady dotyczące osoby (odpoczynek, dni z rzędu, godziny, pora w tygodniu, zmiany w tygodniu) dla osób tego lokalu (`works_in`, sekcja 27), zasady dotyczące zmian (zamknięcia, pora stanowiska) dla slotów tego lokalu. Stopień naruszenia zasady = udział miejsc, w których jest złamana (np. par kolejnych zmian, dni pracy, tygodni osoby), albo dla godzin średnie względne odchylenie.
9. Równy podział weekendów i zamknięć: osobno dla każdego stanowiska, porównujemy osoby z tym stanowiskiem, które mają w okresie choć jedną zmianę; różnica 1 jest w porządku. Zasada "bez wyjątków" = różnica najwyżej 1.
10. Cel i maksimum godzin miesięcznych są proporcjonalne do części miesiąca objętej okresem (tydzień listopada = 7/30 celu). Cel z etatu liczy się z dni roboczych okresu (sekcja 72). Cel godzin "bez wyjątków" dopuszcza odchylenie 10 %.
11. Ocena: zasady "bez wyjątków" nie wchodzą do procentów (to ograniczenia), tak samo zasady bez niczego do zmierzenia (np. równe zamknięcia, gdy nie ma zmian zamykających); `Scores` podaje ich liczbę (`unmeasured_rules`) oraz liczbę próśb "inne" zostawionych kierownikowi (`unscored_requests`), żeby 100 % nie wyglądało na "wszystko sprawdzone". Waga zasady wynika z miejsca wśród zasad miękkich lokalu: 1, `rank_decay`, `rank_decay²`… Brak pozycji w grupie = 100 %.
12. `stability_penalty` w profilu wag oznacza punkty skali 0–100 za każdą zmianę opublikowanego przypisania (domyślnie 5).
13. Pożyczenie osoby do innego lokalu nie jest błędem walidatora (robi je kierownik ręcznie); ograniczenie do lokali osoby dotyczy tylko generatora.

<a id="s11"></a>

## 11. Etap 5: generator i przyjęte założenia

- `engine/solver.py`: `solve(problem, time_limit_s, workers, seed, weights=None, diversity_from=())` buduje model CP-SAT z tego samego `Problem` co walidator. Faza 1 minimalizuje dziury (40 % limitu czasu; na danych demo dowód optimum w ok. 1–2 s), faza 2 przy tej liczbie dziur minimalizuje karę z `engine.scoring.penalty`, z podpowiedzią z fazy 1. Każda zasada z katalogu ma metodę `_rule_<kod>`: dla "bez wyjątków" ograniczenie, dla zwykłej kara.
- Kara w modelu odwzorowuje ocenę walidatora: dokładnie dla próśb tekstem (poza mianownikiem udziału), celu i maksimum godzin, dni z rzędu, osoby odpowiedzialnej na zamknięciu, równego podziału (dzielenie w modelu) i stabilności. Zasady liczone jako udział w zmiennej liczbie miejsc (odpoczynek, ta sama pora w tygodniu, zmiany w tygodniu, stała pora stanowiska) i "chętnie" dzielą przez oszacowanie tej liczby. Kierownik zawsze widzi ocenę z walidatora, nie wartość z modelu.
- Gdy model nie ma rozwiązania: najpierw walidator sprawdza same przypięcia i dni minione (np. przypięta osoba ma "nie mogę"), potem generator po kolei wyłącza zasady "bez wyjątków" i nazywa te, bez których grafik da się ułożyć (najwyżej 2 s na zasadę i łącznie nie dłużej niż limit czasu generowania).
- `apps/scheduling/problem_builder.py` czyta bazę do `Problem`, `apps/scheduling/generation.py` przyjmuje zlecenie (API), wykonuje je (worker) i zapisuje szkic, `apps/scheduling/tasks.py` to zadania kolejki. Endpointy: `GET/POST /locations/{id}/periods`, `POST /periods/generate`, `GET /generation-runs/{id}`.
- Docker Compose ma osobne kontenery `solver` (kolejka `solver`, `SOLVER_CONCURRENCY=1`, max 2), `assistant` (kolejka `assistant`) i `worker` (kolejka `default`). `SOLVER_WORKERS` = liczba wątków CP-SAT na jedno generowanie (domyślnie 8).
- `manage.py generate_schedule --company <id>` albo `--period <id>` układa grafik od razu, bez kolejki (do sprawdzania na danych demo). Dane demo (4 piekarnie, miesiąc, razem 1015 zmian, 76 osób), każda piekarnia osobno po 30 s: razem 19 dziur (minimum, wynika z dyspozycji), zasady kierownika ok. 89–91 %, prośby ok. 88–92 %. Przy `SOLVER_CONCURRENCY=1` cztery lokale układają się po kolei, ok. 2 minut; przy 2 ok. minuty.

Założenia:
1. Sloty powstają z obsady dnia tygodnia, a wyjątek na datę zastępuje ją dla tej pary (zmiana, stanowisko); wyjątek bez godzin zostawia zwykłe godziny. Zmiana "dowolne godziny" bez godzin w obsadzie i w wyjątku zatrzymuje generowanie z komunikatem, co uzupełnić (pominięcie ukryłoby całą nieobsadzoną zmianę, bo nie byłoby nawet dziury; uwaga z przeglądu PR #6).
2. Każdy lokal generujemy osobno: `POST /periods/generate` z kilkoma okresami zakłada osobne zlecenie dla każdego. Lokale mają wtedy własne zasady i profil wag, a okresy mogą mieć różne daty. Silnik umie ułożyć kilka lokali w jednym modelu, ale nic w aplikacji tego nie używa.
3. Kolejność zasad lokalu: zasady grupy i lokalu w jednej liście według pola "miejsce na liście"; przy tym samym miejscu zasada lokalu jest wyżej; ustawienie lokalu dla tej samej zasady zastępuje ustawienie grupy, a wyłączone zasady wypadają. Profil wag: własny profil lokalu, a bez niego profil grupy, a bez obu wartości domyślne.
4. Prośby tekstem: tylko zinterpretowane trafiają do generatora jako swój typ; nowe, niejasne ("do decyzji menedżera") i dotyczące osoby spoza grafiku są typu "inne" (liczone jako "do oceny przez kierownika"); odrzucone pomijamy.
5. Ponowne generowanie, gdy okres ma opublikowaną wersję: dni przed dzisiejszym są zamrożone i biorą zmiany z opublikowanej wersji (także gdy ustawienia obsady się zmieniły). Tak samo dzisiejsze zmiany, które już się zaczęły (24.12.2026): ktoś na nich pracuje, więc "Ułóż od nowa" nie może przepisać ich i ich godzin na kogoś innego. Dalsze zmiany układamy z obecnej obsady z karą za każdą zmianę względem opublikowanej. Przypięcia bierzemy z najnowszej wersji okresu (szkicu albo opublikowanej).
6. Osoba wyłączona (`is_active = false`) albo pożyczona z innego lokalu zachowuje tylko swoje przypięte i minione zmiany; generator nie daje jej nowych. Opublikowane zmiany tych samych osób w innych okresach i lokalach (7 dni wokół okresu) liczą się do odpoczynku, nakładania i dni z rzędu.
7. Wynik zapisujemy jako nową wersję szkicu (numer o 1 większy) dla każdego lokalu; okres "zbieranie dyspozycji" przechodzi w "szkic". Historię przypisań (`AssignmentEvent`) zapisujemy dopiero przy publikacji (etap 8), żeby kolejne szkice jej nie zaśmiecały.
8. Limitu generowań nie ma (usunięty 22.11.2026, sekcja 39). Zlecenia jednej firmy przechodzą po kolei (blokada na wierszu firmy), a drugie zlecenie dla okresu, który już się układa, dostaje 409.
9. Zlecenie, które zostało "w trakcie" ponad 10 minut (albo "w kolejce" ponad 30), zadanie okresowe co 10 minut oznacza jako nieudane, żeby ekran nie czekał w nieskończoność.
10. Warianty: kod przyjmuje inny profil wag i listę wcześniejszych grafików, od których nowy musi się różnić w min. 15 % przypisań; w tej wersji wołamy go raz.

<a id="s12"></a>

## 12. Etap 6: wygląd i ekrany pracownika

- Kierunek wizualny "kartka z zaplecza" zaakceptowany przez Piotra 12.11.2026 (podgląd: https://claude.ai/artifact/1oXFa1qyj6754qT9KLoKrx). Tokeny: `frontend/src/styles/tokens.css` (blok `@theme` Tailwinda z wyłączonymi domyślnymi kolorami, rozmiarami pisma, promieniami i cieniami, więc klasy spoza tokenów nie istnieją); dzisiejsze kolory, rozmiary i części opisuje [107](#s107). Krój Atkinson Hyperlegible Next z paczki `@fontsource-variable` (bez zapytań do Google Fonts). Komponenty w stylu shadcn/ui: `src/components/ui/` (przycisk na `class-variance-authority`, panel na Radix Dialog).
- Ekrany: `/logowanie` (numer, potem kod: sześć pól, wpisanie szóstej cyfry loguje, odliczanie do ponownego wysłania), `/zaproszenia`, `/grafik` ("Mój grafik"), `/kiedy-moge`. Ekrany pracownika mają zakładki na dole na telefonie i u góry na komputerze, kolumna do 560 px. `/` kieruje do zaproszeń albo grafiku, a niezalogowanemu pokazuje stronę główną z logowaniem (od 26.12.2026, sekcja 67). Każdy ekran po zalogowaniu ma "Wyloguj", także zaproszenia i "Załóż firmę" (osoba bez firmy, np. zalogowana innym numerem, musi móc się wylogować; prośba Piotra z 25.11.2026). Pusty stan zaproszeń podaje numer, na który ktoś się zalogował, a "Wróć do grafiku" pokazuje tylko osobie z firmą (bez firmy `/` wraca do zaproszeń). Kilka zaproszeń naraz (kierownik czterech lokali, 28.12.2026): na górze `AllInvitations` z liczbą, listą lokali i "Przyjmij wszystkie" (zaproszenia po kolei, `useAcceptAll`; nieaktualne nie zatrzymuje reszty, brak sieci tak), pod spodem osobne karty. Bez tego na ekranie laptopa mieściły się dwie karty i nic nie mówiło o następnych. Listę czyta `useWaitingInvitations` (co minutę i po powrocie do karty), a `NewInvitations` prowadzi do niej z ekranów pracownika i z panelu kierownika. W aplikacji to samo w `invitations_screen.dart`; odświeża ją powrót do aplikacji (`push_events.dart`).
- "Kiedy mogę": pasek z "pędzlem" przyklejony do dołu ekranu (`BrushPicker`: trzy stany i "Godziny"), zaznaczanie dni stuknięciem albo jednym ruchem po wielu dniach, zapis od razu po każdym ruchu (jeden `PUT` na ruch), godziny jednego dnia (`DayHoursSheet`; otwiera go stuknięcie w dzień, który już ma to, czym się maluje, i lista "Dni z godzinami" pod kalendarzem), "Wyślij kierownikowi", a pod kalendarzem "Twoje prośby". Dzisiejszy kształt ekranu opisuje sekcja 15a.
- Ruch palcem po dniach (Piotr, 28.12.2026; wcześniej palcem tylko stuknięcie, bo malowanie w każdą stronę blokowało przewijanie): o tym, co znaczy ruch, decyduje jego początek. W bok = malowanie, także gdy palec zejdzie potem do innego tygodnia; w górę albo w dół = przewijanie. `AvailabilityCalendar`: `touch-action: pan-y pinch-zoom` oraz `preventDefault` na `touchmove` w trakcie malowania (Safari). Malowane są też dni między dwoma odczytami palca, a pas trzyma się swojego tygodnia, dopóki palec nie wejdzie wyraźnie w następny (kciuk rusza się po łuku). "Godziny" (`painting.ts`, `Brush`): godziny wybiera się raz w `DayHoursSheet` bez daty (bez "Nie mogę" i "Cały dzień"), a pędzel żyje w ekranie, nie w miesiącu. To samo w oknie kierownika (sekcja 68) i w aplikacji (`brush.dart`, `GestureDetector.onHorizontalDrag…`, który o ruch palca rywalizuje z przewijaniem listy).
- Nowe endpointy pracownika (zawsze z `company_id`, na własnym profilu pracownika w tej firmie; bez profilu 404 z wyjaśnieniem): `GET /me/schedule`, `GET/PUT /me/availability`, `POST /me/availability/pattern`, `POST /me/availability/copy-previous`, `POST /me/availability/submit`, `GET/POST /me/requests`, `DELETE /me/requests/{id}`. `MyInvitationOut` podaje też, kto zaprasza.
- `manage.py generate_schedule ... --publish` od razu publikuje wynik, żeby na danych demo "Mój grafik" miał co pokazać.

Założenia:
1. Firma w adresach pracownika to parametr `company_id` (jedna osoba może pracować w kilku firmach); aplikacja zapamiętuje wybraną firmę na urządzeniu, a przy kilku firmach pokazuje wybór w nagłówku.
2. Po terminie, a przed ułożeniem, zmiany dyspozycji są nadal przyjmowane: termin jest informacją, a zamyka dopiero ułożony grafik. Termin = początek okresu minus `availability_deadline_days` lokalu, chyba że kierownik wpisze dzień.
3. `AvailabilityPattern` i kopiowanie z poprzedniego miesiąca są tylko w API, bez ekranu (sekcja 15a).
4. Dzień bez wiersza w bazie i wiersz `neutral` bez godzin znaczą dla generatora to samo: "mogę".
5. "Mój grafik" pokazuje opublikowane zmiany od dziś do roku naprzód (do 25.11.2026: 62 dni, sekcja 44); suma godzin dla bieżącego miesiąca i każdego miesiąca z listy liczy wszystkie opublikowane zmiany tego miesiąca (także te, które minęły). "Z Tobą" to osoby z opublikowanego grafiku tego samego lokalu, których zmiana nakłada się na moją; na ekranie trzy imiona i liczba pozostałych (w liście dni dwa). Od 30.11.2026 `MyShiftOut.coworker_shifts` (`CoworkerOut`: imię i nazwisko, stanowisko, godziny z grafiku, od najwcześniejszego początku; jeden wpis na zmianę) i „Z Tobą” to zwijana linijka (`Disclosure` na stronie, `InlineFold` w aplikacji), która pokazuje wszystkich; `coworkers` (same imiona) zostaje dla starszych aplikacji i asystenta.
6. Godziny dnia (prośba Piotra): zmienia się znaczenie godzin w silniku (`engine.problem.Availability`): "chętnie" i dzień bez zaznaczenia z godzinami = tylko w tych godzinach, poza nimi "nie mogę"; koniec przed początkiem = do rana. Ograniczenie w bazie zmienione z "początek przed końcem" na "początek różny od końca".
7. Kierownik bez profilu pracownika, który wejdzie na ekrany pracownika, widzi komunikat, że nie jest pracownikiem.

<a id="s13"></a>

## 13. Etap 7: ekrany kierownika

- Zasada produktowa (Piotr, 12.11.2026, spec.md, „Zasady projektowe”): grafik powstaje tylko na świadome polecenie kierownika, po terminie dyspozycji albo przy komplecie. W kodzie nic nie układa grafiku samo; zadania okresowe workera to tylko sprzątanie (kody logowania, od 25.12.2026 też zakończone zadania i wygasłe sesje) i oznaczanie zawieszonych generowań jako nieudane.
- Ekrany (`frontend/src/features/manager/`, trasy `/kierownik/...`): "Lokale" (start kierownika: każdy lokal z okresem, terminem, "wpisali X z Y" z kwadracikiem na osobę, listą osób bez dyspozycji, liczbą dni zmienionych po terminie, przyciskiem "Poproś o dyspozycje" / "Przypomnij (N)" i napisem "Można układać grafik", gdy termin minął albo wszyscy wpisali; archiwum lokali), a w lokalu karty "Dyspozycje" (okres i termin, siatka pracownicy × dni z godzinami i znakiem zegara przy zmianach po terminie, prośby tekstem z decyzją kierownika), "Pracownicy" (stanowiska, cel i maksimum godzin, wyłączenie z grafiku, zaproszenia), "Ustawienia lokalu" (dane lokalu, stanowiska, zmiany i godziny, tabela obsady, wyjątki na daty, archiwizacja) i "Zasady" (jedna lista do przeciągania albo strzałkami, przełącznik, "bez wyjątków", parametry, "z grupy" / "zmienione w tym lokalu", podgląd skutku przed zapisem). Zasady grupy: `/kierownik/grupa/{id}/zasady`.
- Nowe pola: `Location.archived_at`, `SchedulePeriod.availability_deadline` (dzień układania = ostatni dzień dyspozycji; puste = `availability_deadline_days` lokalu) i `SchedulePeriod.availability_requested_at`.
- Nowe endpointy: `GET /manager/overview?company_id=`, `POST /groups`, `POST /locations`, `GET/PATCH /locations/{id}` (także `archived`), `GET /locations/{id}/setup`, `POST /locations/{id}/positions`, `PATCH/DELETE /positions/{id}`, `POST /locations/{id}/shift-types`, `PATCH/DELETE /shift-types/{id}`, `PUT /locations/{id}/staffing` (cała tabela tygodnia), `PUT /locations/{id}/staffing-days/{day}` i dni zamknięcia (sekcja 26), `GET /locations/{id}/employees`, `PATCH /employees/{id}`, `PATCH /periods/{id}` (termin), `POST /periods/{id}/ask-availability`, `GET /periods/{id}/availability`, `GET /periods/{id}/requests`, `PATCH /requests/{id}`, `GET/PUT /scopes/{location|group}/{id}/rules`, `POST /scopes/{location|group}/{id}/rules/preview`.

Założenia:
1. "Zmienione po terminie" = dzień dyspozycji zapisany (`AvailabilityDay.updated_at`) od północy dnia po terminie, w strefie lokalu. Pracownik może zmieniać do ułożenia grafiku (decyzja Piotra).
2. "Poproś o dyspozycje" zapisuje powiadomienie w aplikacji (`Notification`, rodzaj `availability_requested`) dla każdego aktywnego pracownika lokalu; "Przypomnij" tylko dla tych, którzy nie wysłali dyspozycji. Działa tylko w okresie "zbieranie dyspozycji".
3. Zasady lokalu: ekran wysyła całą listę po kolei. Zasada ustawiona dokładnie jak w grupie i na tym samym miejscu dalej idzie za grupą (bez wiersza lokalu); inaczej lokal zapisuje własne ustawienie (także gdy zmieniło się tylko miejsce na liście, bo kolejność całej listy jest jedna). Etykieta „zmienione w tym lokalu” obejmuje także zmianę kolejności. Etykiety („z grupy”, „zmienione w tym lokalu”, „tylko w tym lokalu”) widać tylko w lokalu, który należy do grupy: bez grupy wszystkie zasady są jego własne. „Przywróć jak w grupie” odtwarza zarówno wartości, jak i miejsce zasady. Po zapisie lokal znów dziedziczy tę zasadę. Zasady z parametrem stanowiska lub zmiany ("Stała pora dla stanowiska", "Ktoś odpowiedzialny na zamknięciu") ustawia się tylko w lokalu. Nowy lokal bez grupy startuje z włączonymi zasadami dobrej praktyki.
4. Podgląd skutku zasad nie układa grafiku od nowa (solver działa tylko w workerze): sprawdza walidatorem ostatni grafik lokalu (opublikowany, a bez niego najnowszy szkic) z obecnymi i z nowymi zasadami i mówi, ile razy każda zmieniona zasada byłaby złamana, oraz jak zmieni się ocena "zasady kierownika". Bez ułożonego grafiku podgląd mówi, że nie ma na czym sprawdzić. Pełne "co by było" (np. ile próśb przestałoby być spełnionych po ponownym ułożeniu) wymagałoby solvera, więc go nie ma.
5. Formularz obsady i API przechowują liczbę osób, wymaganą liczbę doświadczonych i godziny zmiany z dowolnymi godzinami osobno dla każdego dnia tygodnia, stanowiska i typu zmiany. Przycisk „Cały tydzień jak pon.”, który je kopiował, usunięty (Piotr, 26.12.2026). Gdy dzień wymaga obsady, a godziny nie wynikają ani z komórki, ani z typu zmiany, formularz wskazuje brak. Godziny można uzupełnić przed układaniem grafiku. Usunięcie stanowiska użytego w ułożonym grafiku jest odrzucane (409), można zmienić nazwę; usunięcie zmiany zostawia ułożone grafiki (godziny są w nich skopiowane).
6. Lokal archiwizuje tylko właściciel; archiwalny lokal znika z listy i z generowania (409), historia zostaje. Grupę lokali zakłada i zmienia tylko właściciel.
7. Pracownika "wyłącza z grafiku" kierownik jego lokalu (`is_active = false`); jego dawne zmiany zostają. Kierownika i właściciela tylko właściciel ([84](#s84)).

<a id="s14"></a>

## 14. Etap 8: układanie z ekranu, edycja, publikacja, godziny

- Decyzja Piotra (12.11.2026): firma założona bez kodu dostaje okres próbny (`Subscription.source = "trial"`, `TRIAL_DAYS` w ustawieniach, domyślnie 30). Najpierw 14 dni; 13.11.2026 Piotr zgodził się na 30 po uwadze Prelinta, że 14 dni nie mieści pełnego miesięcznego cyklu. Po nim tryb tylko do odczytu jak po wygaśnięciu kodu; ekran "Dostęp" mówi, ile dni zostało. Baner (`AccessBanner`) od 26.11.2026 tylko w trybie tylko do odczytu albo przy `expiring_soon`: dostęp z kodu 7 dni przed końcem (`SUBSCRIPTION_BANNER_DAYS`), okres próbny 2 dni przed końcem (`TRIAL_BANNER_DAYS`); wcześniej okres próbny był na banerze cały czas. Ten sam znacznik nadaje kolor ostrzeżenia stanowi na ekranie "Dostęp". Otwarty panel pyta o stan ponownie wtedy, gdy spada liczba dni (`access-refresh.ts`, `untilNextChange`: `ends_at` minus `days_left - 1` dni, co najmniej po minucie), więc baner pojawia się bez odświeżania strony.
- Ekrany: "Załóż firmę" (`/rejestracja`: numer, kod SMS, nazwa firmy, imię i nazwisko, opcjonalny kod; link z ekranu logowania), "Dostęp" (`/kierownik/dostep`: stan i wpisanie kodu), baner dostępu w panelu kierownika, "Godziny" (`/kierownik/godziny`: miesiąc, tabela osób z podziałem na lokale, CSV) i karta "Grafik" w lokalu (`/kierownik/lokal/{id}/grafik`). Na "Lokale" przycisk "Ułóż grafik" przy każdym lokalu i "Ułóż dla wszystkich" (każdy lokal osobno), z arkuszem, który ostrzega przed terminem, mówi, ilu osób brakuje i ile nieprzypiętych ręcznych poprawek zniknie; postęp odpytywany co 1,5 s.
- Karta "Grafik": trzy wartości oceny, twarde problemy, siatka dni × zmiany (przypięte, ręczne, pożyczone, bez obsady; znacznik "woli nie" usunięty 13.11.2026, zob. sekcja 15; układ ekranu: [109](#s109)), przeciąganie osoby na inną zmianę z wynikiem sprawdzenia na żywo w trakcie przeciągania (prośba Piotra z 18.11.2026: bez napisu "Sprawdzam…"; gdy kierownik chwyci kafelek, jedno zapytanie liczy wynik dla wszystkich zmian, więc po najechaniu na zmianę wynik jest od razu; zanim ta odpowiedź przyjdzie, zmiana pod kursorem jest sprawdzana osobno, bez opóźnienia), arkusz zmiany z wyjaśnieniem (kto może, ile to kosztuje, kto nie może i dlaczego) i akcjami "Wpisz", "Zostaw bez obsady", "Przypnij", godziny osób, zasady z procentem, niespełnione prośby, wersje, "Opublikuj" i "Popraw grafik".
- Nowe pole `Assignment.manual` (ręczna zmiana). Nowy moduł `engine/explain.py` (bez Django): dla każdej osoby ze stanowiskiem sprawdza walidatorem grafik z tą osobą na zmianie, więc wyjaśnienie zgadza się z walidatorem. `apps/scheduling/editing.py`: sprawdzanie i zapis ręcznych zmian, przypinanie, poprawka opublikowanego grafiku, publikacja. Raport godzin: `apps/reports`.

Założenia:
1. Ręcznie można zmieniać tylko najnowszy szkic okresu (wyjątki: zatwierdzona oddana zmiana z etapu 9, zob. sekcja 18 punkt 4, oraz własne zmiany kierownika w "Oddane zmiany": inna osoba na zmianie i zamiana dwóch osób, zob. sekcja 24; tam kierownik może pominąć zastrzeżenia walidatora i poprawić też dni, które minęły). Opublikowany grafik poprawia się przez "Popraw grafik" (kopia jako nowy szkic), a starsze szkice dostają status "zastąpiony" przy nowym szkicu lub publikacji. Dni, które minęły, też można poprawić w szkicu (niżej); tylko miejsc w obsadzie na takie dni nie da się zmienić (409, sekcja 26).
2. Ręczna zmiana, która dodaje naruszenie twardej reguły, jest odrzucana (409 z powodem), poza wymogiem doświadczonych i celem godzin, które kierownik może złamać (ostrzeżenie zamiast odmowy; sekcja 26, punkt 7, i sekcja 61); miękkie skutki (np. ponad cel godzin) są pokazane jako ostrzeżenie, ale dozwolone. Zmieniona ręcznie zmiana traci przypięcie; "Przypnij" trzeba kliknąć osobno. Zmianę bez obsady można przypiąć jako pustą (od PR #25, patrz sekcja 22).
3. W edytorze można wpisać tylko osoby z lokalu (z danym stanowiskiem); pożyczanie z innych lokali zostaje dla oddawania zmian (sekcja 18).
4. Publikacja jest możliwa z dziurami (kierownik dostaje ostrzeżenie), ale nie z naruszeniem twardej reguły; wyjątki: brak doświadczonych po ręcznej zmianie kierownika (sekcja 26, punkt 7) i cel godzin (sekcja 61). Historia przypisań (`AssignmentEvent`) jest zapisywana przy publikacji, dla każdej zmienionej względem poprzedniej publikacji zmiany, z powodem "ręcznie" albo "ułożone". Publikacja zapisuje powiadomienie `schedule_published` dla pracowników lokalu (sekcja 18).
5. Okres próbny dostaje tylko pierwsza firma danej osoby; kolejne firmy bez kodu są od razu tylko do odczytu.
6. Wyjaśnienie zmiany liczy szybkie sprawdzenie walidatorem dla każdej osoby (ok. 5 ms na osobę). Głębsza analiza ("kto by mógł, gdyby przestawić inne zmiany") wymaga solvera w workerze i zostaje na później.
7. Raport godzin liczy tylko opublikowane zmiany w lokalach, którymi zarządza kierownik, w podanym miesiącu kalendarzowym (zmiana należy do dnia, w którym się zaczyna). CSV: średniki, przecinek dziesiętny, BOM, żeby Excel otworzył polskie znaki. Pod podsumowaniem miesiąca, po pustym wierszu, plik ma tabelę „Godziny każdego dnia” (`reports.api._daily_table`): wiersz na osobę, kolumna na każdy dzień miesiąca („pon 7.12”, żeby Excel nie zrobił z tego daty), sumy osób i dni; dni dodają się do „Razem” (`_rounded_days`: trzy dni po 7 h 20 min to 7,33, 7,34 i 7,33, razem 22,00); dzień bez zmiany jest pusty, a pusty miesiąc nie ma tej tabeli. Widok „Tygodnie” bierze z tych samych dni `weeks` (tygodnie od poniedziałku, przycięte do miesiąca: `_weeks`) i `by_week` każdej osoby, w tej samej kolejności; asystent ich nie dostaje, bo o tydzień pyta datami.

Grafik w pliku Excela (Piotr, 28.12.2026; spec „Edycja i publikacja”, testy `tests/test_schedule_export.py`):
- `GET /versions/{id}/schedule.xlsx` (`schedule_xlsx`) daje dowolną wersję, także szkic, kierownikowi lokalu, również
  w trybie tylko do odczytu. `apps/scheduling/export.py` buduje plik z tego samego `VersionOut`, który pokazuje ekran, więc
  plik i siatka mówią to samo. Kolumny arkusza „Grafik” są jak w `schedule-grid.ts` (typ zmiany i stanowisko, najczęstsze
  godziny w nagłówku, inne godziny przy osobie), a w komórce jest jedna osoba, żeby dało się ją przenieść w Excelu.
- `apps/core/xlsx.py` pisze plik biblioteką standardową (`zipfile` i XML), bez `openpyxl`. Teksty idą do wspólnej listy
  napisów, więc nazwa zaczynająca się od `=` nie jest formułą. Wydruk: A4 poziomo na szerokość strony, nagłówek na każdej,
  a na dole (`Sheet.footer`) firma i lokal, adres strony i numer strony ([106](#s106)).
- `GET /versions/{id}/schedule.csv` (`schedule_csv`, 31.12.2026) to ten sam `VersionOut` jako lista: zmiana w wierszu, data
  RRRR-MM-DD, puste miejsca jako „Bez obsady”. Prawa i nazwa pliku jak przy Excelu.
- Na stronie to adresy do pobrania w menu „Pobierz” nad siatką (`getScheduleXlsxUrl`, `getScheduleCsvUrl`). Aplikacja na
  telefon nie ma ekranu „Grafik”, więc otwiera go na stronie.


Swobodna edycja (decyzje Piotra z 18.11.2026; zmieniają punkty 2 i 4 wyżej):
- Wymuszenie: `PATCH /versions/{id}/assignments` przyjmuje `force: true`. Zmiana, która dodaje twarde naruszenie, bez `force` nadal dostaje 409, a z `force` jest zapisywana z `Assignment.forced = true` i przypięta. `Problem.forced` (slot -> osoba) mówi walidatorowi, żeby naruszenia dotyczące tej osoby na tym slocie (`cannot`, `one_shift`, `experience`, zasada "bez wyjątków") trafiły do `ValidationReport.waived` zamiast `hard`: widać je przy zmianie jako "wpisane mimo przeszkód", ale nie blokują publikacji ani kolejnych poprawek. Stanowisko, przypięcia i dwie zmiany w tym samym czasie (`overlap`) zostają twarde; tę ostatnią kierownik rozwiązuje pytaniem i zdjęciem osoby z tamtej zmiany (sekcja 27). Wyjaśnienie zmiany zwraca przy każdej zablokowanej osobie `can_force`. Wymuszenie kończy się, gdy slot dostaje inną osobę. `POST /versions/{id}/check` zwraca `can_force`. Od 25.12.2026 wymusić można też puste miejsce (nikt nie odpowiada za zamknięcie): `Problem.forced` ma wtedy `None`, a miejsce nie jest przypięte, więc "Ułóż od nowa" może je zapełnić.
- Solver trzyma wymuszone przypisania i minione zmiany w modelu jak każde inne (od 25.12.2026; wcześniej wyjmował je i doklejał do wyniku, przez co inne zasady liczyły się bez nich). Tam, gdzie same decyzje kierownika przekraczają limit, generator nic już nie dokłada, a zasadę dotyczącą całej zmiany albo lokalu trzyma, o ile nie kosztuje to dziury. Dzięki temu "Ułóż od nowa" działa także wtedy, gdy wymuszenie łamie twardą regułę.
- Dni, które minęły, można poprawiać w szkicu. Taka poprawka jest przypinana sama, a przypięcie na minionym dniu wygrywa z zamrożeniem (walidator nie zgłasza wtedy `frozen`), więc ponowne układanie zostawia poprawkę także przed publikacją. Godziny liczą się z opublikowanej wersji, więc poprawkę trzeba opublikować.
- Podświetlanie: `GET /versions/{id}/employees/{employee_id}/fit` zwraca dla każdej zmiany ze stanowiskiem osoby, której ta osoba nie ma: `prefer` / `can` / `cannot` z powodem (tylko kalendarz i nakładanie się zmian, bez pełnej walidacji, żeby odpowiedź była natychmiast). Siatka koloruje kafelki dla osoby wybranej z listy albo przeciąganej (`.avail-prefer`, `.avail-neutral`, `.fit-cannot` + `StateIcon`).

Po przeglądzie Prelinta (PR #10): nad siatką jest pasek "Ręczne poprawki bez przypięcia: N" z przyciskiem "Przypnij poprawki", bo ponowne układanie je usuwa; arkusz publikacji przy poprawce opublikowanego grafiku wymienia osoby, których zmiany się zmieniają (`VersionOut.changed_people`); ekran "Godziny" mówi, że to plan z opublikowanych grafików w lokalach kierownika, a nie ewidencja czasu pracy, i oznacza osobę, która w tym miesiącu pracuje też w lokalach, których kierownik nie prowadzi (suma niepełna; w CSV kolumna "Uwagi"). Ręczna zmiana osoby w edytorze zawsze zdejmuje przypięcie (wyjątek od etapu 9: zatwierdzona oddana zmiana jest przypięta, bo to uzgodnienie trzech osób, a nie poprawka kierownika do przemyślenia). Link "Załóż firmę" zostaje w pustym stanie zaproszeń, bo to jedyna droga do rejestracji dla zalogowanej osoby bez firmy (np. kierownika, który najpierw się zalogował). Do sprawdzenia w pilocie: czy kierownik oczekuje, że ręczne poprawki zostają domyślnie, i czy potrzebuje obejścia „nie mogę” po rozmowie z pracownikiem.

<a id="s15"></a>

## 15. Zmiana z 13.11.2026: w kalendarzu tylko "nie mogę" i "chętnie"

Decyzja Piotra po przeglądzie zrzutów: "wolę nie" i "obojętnie" znikają z kalendarza; takie życzenia pracownik pisze jako prośbę tekstem, a asystent zamienia je na nowy typ `wolne_dni`.

1. Stan `neutral` zostaje w bazie i silniku jako "dzień bez zaznaczenia" ("mogę"): niesie godziny "mogę tylko w tych godzinach" i zostaje po wyczyszczeniu dnia. Dla generatora znaczy to samo co brak wiersza.
2. Na pędzlu są trzy stany: "Nie mogę", "Mogę" i "Chętnie" (sekcja 15a).
3. Migracja `availability.0003` zamienia istniejące dni i wzorce "wolę nie" na dni bez zaznaczenia i usuwa ich godziny (godziny przy "wolę nie" znaczyły "nie w tych godzinach", a przy dniu bez zaznaczenia znaczyłyby "tylko w tych godzinach").
4. Typ prośby `wolne_dni` (`RequestType.DAYS_OFF`): stopień złamania = część podanych dni, w które osoba pracuje; bez dat prośba trafia do kierownika jako "inne". W solverze kara za każdy z tych dni, w który osoba ma zmianę. Od 25.11.2026 (sekcja 44) odczyt „nie mogę” w części dnia generator pomija: zaznacza się go w kalendarzu jako „mogę” w pozostałych godzinach.
5. Bez asystenta (brak klucza) takie życzenia widzi tylko kierownik, a generator ich nie liczy.
6. Siatka kierownika: dzień bez zaznaczenia to "Mogę"; kto nic nie wysłał, ma znacznik przy nazwisku.
7. Po połączeniu z etapem 8: siatka grafiku, wyjaśnienie zmiany i lista niespełnionych próśb nie znają już "wolę nie" (bez znacznika "woli nie" i bez pozycji `prefer_not`); w wyjaśnieniu dzień bez zaznaczenia to "bez zaznaczenia".

<a id="s15a"></a>

## 15a. Poprawki po testach Piotra (13.11.2026): prostsze "Kiedy mogę"

Piotr z kolegą przetestowali wdrożoną aplikację. Zmiany w tej części:

1. Pędzel ma trzy stany: "Nie mogę", "Mogę", "Chętnie". Nie ma gumki "Wyczyść"; "Mogę" to zwykły stan (`neutral`), jasnozielony z cienkim ptaszkiem, "Chętnie" to pełniejsza zieleń z podwójnym ptaszkiem. Dzień bez wiersza w bazie wygląda i czyta się tak samo jak "Mogę".
2. Znikają przyciski "Cofnij" i "Więcej opcji" (powtarzanie co tydzień, kopiowanie z poprzedniego miesiąca). Endpointy `repeat_my_availability` i `copy_previous_availability` zostają w API bez ekranu (dane demo ich używają).
3. Siatka kierownika: legenda ma trzy stany, dzień bez wpisu to "Mogę"; kto nie wysłał dyspozycji, ma jak dotąd znacznik "Nie wysłano" przy nazwisku.
4. Zakładki pracownika: mniejszy podpis i kolumny nie węższe niż tekst, więc "Powiadomienia" mieszczą się na ekranie 320 px.
5. Kierownik czyta powiadomienia w panelu kierownika (`/kierownik/powiadomienia`), a nie na ekranach pracownika.

6. Anulowanie układania grafiku: `POST /generation-runs/{id}/cancel` (kierownik lokalu, firma z dostępem) ustawia `GenerationRun.status = cancelled`. Zadanie w kolejce po prostu nic nie zrobi; liczący solver pyta o anulowanie mniej więcej co sekundę (`engine.solver.solve(should_stop=...)`, wątek pomocniczy wywołuje `stop_search`) i kończy bez wyniku. Wynik, który dotarł już po anulowaniu, nie jest zapisywany. Ekran: przycisk "Anuluj" obok "Układam grafik…" na liście lokali i w zakładce "Grafik".
7. Pędzel ze stanem zdejmuje godziny dnia, który miał inny stan (uwaga Prelinta do PR #20: bez "Cofnij" źle przeciągnięty palec kasuje godziny i trzeba je wpisać jeszcze raz; od 28.12.2026 pędzlem "Godziny" wraca się do nich jednym ruchem).

8. Kierownik jako pracownik (prośba Piotra z 13.11.2026: w kawiarniach kierownik często sam staje na zmianie i każdego zastąpi): w zakładce "Pracownicy" przycisk "Dodaj mnie jako pracownika" (`POST /locations/{id}/employees/me`) zakłada kierownikowi profil pracownika w tym lokalu ze wszystkimi stanowiskami lokalu, bez zaproszenia na własny numer. Profil wyłączony wcześniej włącza się z powrotem. Jedna osoba ma jeden lokal główny; kierownik, który jest już pracownikiem innego lokalu, dodaje się tym przyciskiem jako lokal dodatkowy (od 19.11.2026).

9. "Kiedy mogę" jest zawsze otwarte (prośba Piotra z 13.11.2026: pracownicy mają móc zaznaczać dostępność na przyszłość, także zanim kierownik o nią poprosi; wcześniej ekran był pusty do czasu prośby). Ekran pokazuje kalendarz miesiącami (bieżący i trzy kolejne, strzałki), a nie jeden okres. Nowe endpointy: `GET /me/calendar?start&end` (dni, lista dni zamkniętych, najbliższy okres zbierający dyspozycje, data wysłania) i `PUT /me/calendar` (zapis bez `period_id`). Zamknięte są tylko dni, które minęły, i dni okresu z ułożonym grafikiem (szkic albo opublikowany); zapis najwyżej rok naprzód. `AvailabilityDay` było od początku kluczowane datą, więc kierownik widzi wcześniejsze zaznaczenia w siatce okresu bez zmian po swojej stronie. Gdy kierownik poprosi o dyspozycje, ekran otwiera się na miesiącu tego okresu i pokazuje termin oraz "Wyślij kierownikowi" (od 30.11.2026 siatka miesiąca zaczyna się od tygodnia pierwszego dnia spoza `locked`, `calendar-weeks.firstShownDay`, a gdy wszystko jest zamknięte, od dzisiejszego tygodnia; wcześniejsze tygodnie nie są pokazane); prośbę można napisać do każdego otwartego miesiąca, także zanim kierownik o coś poprosi. Stare `PUT /me/availability` zostaje w API (nieużywane przez ekran).

10. Redakcja tekstów (prośba Piotra z 13-14.11.2026: "bardziej po polsku", "ma być prosto i wiadomo"). Teksty ekranów przepisane według zasad prostego języka (wzorce: gov.pl "Prosty język", standard UM Warszawa, bankowość, polskie aplikacje grafikowe):
    - najważniejsze na początku, krótkie zdania, jedna myśl w zdaniu, bez średników;
    - zwracamy się na "ty", strona czynna, czasowniki zamiast rzeczowników ("Możesz układać grafik", nie "Można układać grafik");
    - przycisk to polecenie, które mówi, co się stanie: "Wyślij kierownikowi", "Weź zmianę", "Zrezygnuj", "Jednak nie oddaję", "Przyjmij zaproszenie", "Sprawdź i zapisz";
    - błąd mówi, co się stało i co zrobić; pusty ekran mówi, co tu będzie i co zrobić;
    - jedno słowo na jedną rzecz. Zostają: "dyspozycje", "kierownik", "lokal", "obsada", "szkic", "przypięte", zakładka "Kiedy mogę". Znikają: "siatka dyspozycji" (teraz "Kto kiedy może"), "daty grafiku" (teraz "okres grafiku", a gdy wiadomo, o którym mowa, "ten okres"), "generator" ("ułożone automatycznie");
    - bez form zależnych od płci tam, gdzie się da;
    - jeden głos (1.01.2027): gdy aplikacja pracuje, pierwsza osoba i wielokropek ("Układam grafik…", "Sprawdzam kod…"); gdy skończy, jedno słowo z kropką i najwyżej jeden fakt z liczbą ("Zapisane."); gdy to coś dla kogoś znaczy, jedno zdanie o skutku ("To nadal Twoja zmiana."). O sobie mówi "ja" albo bezosobowo ("Powiadomienie poszło do 3 osób"), nigdy "my".
    Nowe teksty piszemy według tych samych zasad.

<a id="s16"></a>

## 16. Zmiana z 13.11.2026: stopień doświadczenia pracownika

Decyzja Piotra: kierownik na liście pracowników daje każdej osobie etykietę z jednym z trzech stopni doświadczenia, pracownik jej nie widzi, a generator pilnuje, żeby na zmianie nie było wielu niedoświadczonych.

1. `EmployeeProfile.experience`: 1 = początkujący, 2 = samodzielny (domyślny), 3 = doświadczony. Dopóki kierownik nikogo nie oznaczy, wszyscy są samodzielni i zasada nic nie zmienia.
2. Stopień jest tylko w API kierownika (`GET /locations/{id}/employees`, `PATCH /employees/{id}`). Żaden endpoint pracownika go nie zwraca.
3. Nowa zasada katalogu `experience_mix` ("Początkujący z doświadczonymi"), dobra praktyka (włączona w nowych lokalach): na każdej zmianie (dzień × typ zmiany w lokalu) liczba początkujących nie może przekraczać liczby doświadczonych. Samodzielni się nie liczą. Parametr `position` (puste = wszystkie stanowiska razem) zawęża liczenie do jednego stanowiska, np. kelnerów.
4. Stopień złamania = część zmian, na których początkujących jest więcej niż doświadczonych. Solver: kara za każdą taką zmianę (twarda: ograniczenie "początkujących ≤ doświadczonych").
5. Migracja dopisuje zasadę na koniec listy w istniejących lokalach bez grupy i w grupach, które mają już zasady (najmniejsza waga, łatwo przesunąć albo wyłączyć).
6. Dane przykładowe: w każdym lokalu kilka osób początkujących i kilka doświadczonych.
7. Na później (pomysł Piotra): podpowiedź stopnia z liczby przepracowanych godzin.

<a id="s17"></a>

## 17. Bez typu umowy i Kodeksu pracy (13.11.2026)

Decyzja Piotra po przeglądzie UX: usuwamy typ umowy (zlecenie / umowa o pracę) i wbudowane, zawsze twarde ograniczenia umowy o pracę. Aplikacja w to nie ingeruje; kierownik ustawia wszystko w zasadach.

- `EmployeeProfile.contract` usunięte (migracja `staffing`), znika z API (`EmployeeOut`, `EmployeeIn`), panelu admina, danych demo, ekranu "Pracownicy" i silnika (`Employee.contract`, `Contract`, kody `labor_*`, `check_labor_law`, `_labor_law`).
- Dwie nowe zasady w `engine/rules_catalog.py`, miękkie albo "bez wyjątków" jak każda inna (od 13.11.2026 dobra praktyka, patrz założenie 2):
  - `max_hours_per_day` "Godziny pracy w ciągu dnia", parametr `max_hours` (8): łączny czas zmian zaczynających się danego dnia kalendarzowego (także zmian spoza grafiku) nie przekracza limitu. Stopień złamania = dni ponad limit / dni pracy.
  - `min_weekly_rest` "Wolne w tygodniu", parametr `rest_hours` (35): w każdym tygodniu (pon. 00:00 – pon. 00:00 czasu lokalnego), w którym osoba ma zmianę z grafiku, ma tyle godzin wolnego bez przerwy. Stopień złamania = tygodnie bez takiej przerwy / tygodnie pracy.
- Trzecie ograniczenie z Kodeksu (11 h odpoczynku) już jest w katalogu jako "Odpoczynek między zmianami" (dobra praktyka, domyślnie włączona i miękka); kierownik może ją oznaczyć "bez wyjątków".

Założenia:
1. Zasady dotyczą wszystkich osób lokalu, bo zasady są ustawiane per lokal. Kto chce limitów tylko dla wybranych osób, wydaje polecenie o osobie (sekcja 20).
2. Istniejące dane: kolumna `contract` jest po prostu usuwana. Decyzja Piotra po merge'u (13.11.2026): obie zasady są dobrą praktyką, więc nowe lokale zaczynają z nimi włączonymi (miękkie), a migracja `rules.0004` dopisuje je na koniec listy w istniejących grupach i lokalach bez grupy (jak `experience_mix`). Nie da się ich włączyć tylko tam, gdzie była umowa o pracę, bo tej informacji już nie ma.
3. Nazwy parametrów (`max_hours`, `rest_hours`) różnią się od `hours` z "Odpoczynku między zmianami", bo ekran zasad podpisuje pola po nazwie parametru.

<a id="s18"></a>

## 18. Etap 9: oddawanie zmian, powiadomienia, historia przypisań

- Logika: `apps/marketplace/services.py` (oddanie, "Biorę", wycofanie, zatwierdzenie, odrzucenie, oddania po nowej publikacji), `apps/notifications/services.py` (zapis powiadomień i polskie zdania budowane przy odczycie z rodzaju i danych, więc poprawka tekstu działa też dla starych powiadomień).
- Ekrany: w "Mój grafik" przycisk "Oddaj" przy każdej zmianie (arkusz z wyjaśnieniem, że do decyzji kierownika to nadal moja zmiana, i "Zostaję na tej zmianie"), sekcja "Zmiany do wzięcia" z "Biorę" / "Jednak nie biorę" (od 14.11.2026 "Weź zmianę" / "Zrezygnuj", a "Zostaję na tej zmianie" to "Jednak nie oddaję", patrz 15a pkt 10); trzecia zakładka "Powiadomienia" z licznikiem nowych (`/powiadomienia`); u kierownika "Oddane zmiany" (`/kierownik/oddane-zmiany`) z licznikiem chętnych w nagłówku; w arkuszu zmiany na karcie "Grafik" "Historia tej zmiany". Dzisiejszy układ strony: sekcja 108.
- Licznik i listy odświeżają się co minutę (bez websocketów, jak w założeniu 8 z sekcji 7).

Założenia:
1. Kto dostaje powiadomienie o oddanej zmianie: każda aktywna osoba firmy (z każdego lokalu) poza oddającym, która ma stanowisko o tej samej nazwie (stanowiska są per lokal, więc "Sprzedawca" w Wieliczce i "sprzedawca" w Skawinie to to samo; wielkość liter bez znaczenia) i dla której walidator nie znajduje nowego twardego problemu po wpisaniu jej na tę zmianę w opublikowanym grafiku: "nie mogę", inna zmiana w tym czasie (także w innym lokalu), zasady "bez wyjątków". Od PR #11 dzień bez zaznaczenia znaczy "mogę", więc "zaznaczyły dyspozycyjność" rozumiem jako "nie zaznaczyły nie mogę".
2. Sprawdzenie powtarza się przy "Biorę", na liście kierownika (przy każdym chętnym widać powód, dla którego już nie może) i przy zatwierdzeniu, bo grafik i kalendarz mogą się zmienić. "Zmiany do wzięcia" pokazują tylko oddania, które dana osoba może wziąć teraz.
3. Oddać można tylko własną zmianę z opublikowanego grafiku, która się jeszcze nie zaczęła. Oddanie zaczętej zmiany wygasa samo. Kierownik decyduje o chętnych w lokalach, którymi zarządza (właściciel o wszystkich); powiadomienie "ktoś chce wziąć" dostają właściciele i kierownicy tego lokalu.
4. Zatwierdzenie zmienia przypisanie w opublikowanej wersji w miejscu (bez nowej wersji; nowa wersja na każde oddanie zastąpiłaby albo zdublowała szkic, który kierownik może właśnie poprawiać, a zmianę i tak zapisuje historia przypisań), oznacza je jako ręczne i przypięte (ponowne układanie nie cofnie uzgodnionej zamiany; przypięcie potwierdził Piotr 13.11.2026) i "z innego lokalu", gdy biorący jest spoza lokalu. Jeśli okres ma nowszy szkic i ta osoba nadal jest w nim na tej zmianie, szkic też się zmienia. Historia: `AssignmentEvent` z powodem "oddana zmiana" i osobą, która zatwierdziła. Pozostali chętni dostają odmowę.
5. Osoba pożyczona z innego lokalu "ma" stanowisko lokalu, jeśli ma stanowisko o tej samej nazwie (`problem_builder`), więc grafik z taką osobą przechodzi walidator i daje się opublikować.
6. Nowa publikacja okresu: otwarte oddania idą za zmianą, jeśli oddający nadal na niej jest; w przeciwnym razie wygasają, a oddający i chętni dostają powiadomienie.
7. Otwarcie "Powiadomień" oznacza pokazane jako przeczytane; do następnego odświeżenia zostają oznaczone "Nowe". Oznaczanie działa też w trybie tylko do odczytu (dopisane do wyjątków w spec.md: inaczej licznik nowych nie dałby się wyzerować); oddawanie i branie zmian nie działa.
8. Zamianę dwóch osób (`AssignmentEvent.Reason.SWAP`) robi kierownik w „Oddanych zmianach” (sekcja 24). Pracownicy nie proponują zamian między sobą.
9. Kierownicy lokalu dostają powiadomienie już przy oddaniu zmiany (z liczbą osób, które mogą ją wziąć; przy zerze wprost, że oddający nadal ma tę zmianę), żeby oddanie bez chętnych nie czekało po cichu do dnia zmiany.
10. Gdy zmianę bierze osoba z innego lokalu, kierownicy jej lokalu głównego (jeśli nie prowadzą też lokalu ze zmianą) dostają powiadomienie po zatwierdzeniu. Panel kierownika ma w nagłówku link "Powiadomienia" z licznikiem nowych.

Po przeglądzie Prelinta (PR #13), do sprawdzenia w pilocie: czy powiadomienie do całej firmy (w danych demo jedna zmiana trafiła do 34 osób) nie jest za głośne i czy nie lepiej najpierw lokal główny, a po kilku godzinach reszta; czy nazwy stanowisk w lokalach naprawdę się pokrywają (jeśli nie, potrzebne jawne powiązanie stanowisk); czy potrzebne jest przypomnienie oddającemu i kierownikowi na dzień przed zmianą bez chętnych (dziś tylko powiadomienie przy oddaniu).

<a id="s19"></a>

## 19. Wdrożenie na jeden serwer VPS (13.11.2026)

Decyzja Piotra z 13.11.2026: zamiast wersji demo na GitHub Pages stawiamy pełny serwis na tanim VPS. Instrukcja: `docs/deploy.md`.

- `docker-compose.prod.yml` dokłada do `docker-compose.yml` porty 80 i 443 dla Caddy i zdejmuje port bazy z hosta. Włącza go `COMPOSE_FILE` w `.env` na serwerze (`.env.production.example`), więc lokalne `docker compose up` działa bez zmian.
- `deploy/setup-server.sh` (pierwsze uruchomienie, można powtarzać), `deploy/update.sh` (nowa wersja z `main`), `deploy/auto-update.sh` (cron co 5 minut), `deploy/backup.sh` (codzienny zrzut bazy z crona, 14 dni).
- Sekrety (`DJANGO_SECRET_KEY`, hasło bazy) losuje skrypt na serwerze; adresu serwera, haseł i kluczy nie ma w repozytorium.

Założenia:
1. Logowanie wymaga HTTPS (ciasteczko sesji idzie tylko po szyfrowanym połączeniu). Certyfikat pobiera Caddy. Produkcja działa pod `grafikomat.app` od 1.12.2026 i tylko tego adresu używamy (decyzja Piotra; `docs/deploy.md`, „Produkcja: grafikomat.app”).
2. Produkcja wymaga bramki SMS (sekcja 53): bez `SZYBKISMS_TOKEN` skrypt pierwszego uruchomienia się zatrzymuje.
3. Wdrożenie nowej wersji jest automatyczne (decyzja Piotra z 13.11.2026: „chcę, żeby wszystko szło samo”): serwer co 5 minut sprawdza gałąź `main` i sam uruchamia `deploy/update.sh` (`deploy/auto-update.sh` z crona). Serwer pobiera kod sam, więc w GitHubie nie ma klucza do serwera. Na naszym serwerze wdrożenie zaczyna się tylko między 3:00 a 4:00 (`DEPLOY_WINDOW=3-4`, Piotr, 26.12.2026), a na życzenie o dowolnej porze przez `deploy/update.sh`, który czeka na testy w toku i zaczyna, gdy przejdą (`ci-ready.py --wait`), albo `deploy/update-background.sh`, który robi to samo w tle. Wersja z niezielonymi testami nie wchodzi. Nieudane wdrożenie jest ponawiane raz; po drugiej porażce serwer może wysłać wiadomość na adres z `DEPLOY_ALERT_URL` (opcjonalne, np. ntfy).
4. Kopie bazy leżą na tym samym serwerze, a od 25.12.2026 nocna kopia idzie też zaszyfrowana do Cloudflare R2 (sekcja 63a).
5. `SOLVER_WORKERS=2` na serwerze (2 rdzenie), limit 30 s bez zmian. Pamięć układania ma limit (`SOLVER_MEMORY_LIMIT_MB`, w Dockerze `SOLVER_CONTAINER_MEMORY`), a worker oddaje ją po każdym grafiku (`docs/deploy.md`, „Pamięć”).

<a id="s20"></a>

## 20. Etap 10: asystent (Claude; od 21.11.2026 także OpenRouter, sekcja 30) i przyjęte założenia

Co powstało:

- `apps/assistant/`: `llm.py` (jedyny moduł, który woła model językowy; stan z etapu 10: Anthropic Python SDK, `messages.parse` ze schematem Pydantic, model z `ANTHROPIC_MODEL`, domyślnie `claude-opus-5-5`; od 21.11.2026 domyślnie OpenRouter z `deepseek/deepseek-v4.1-flash`, a Claude tylko przy samym `ANTHROPIC_API_KEY`, sekcja 30), `readings.py` (wspólna struktura "jedno życzenie o jednej osobie": sprawdzanie, daty i dni tygodnia, zdanie po polsku), `services.py` (co wysyłamy, jak sprawdzamy odpowiedź, zapis), `tasks.py` (kolejka `assistant`), `api.py`, modele `ManagerInstruction` i `AssistantCommand`.
- Prośby pracowników: `POST /me/requests` zapisuje prośbę i zleca zadanie `assistant.interpret_text_request` w jednej transakcji. Worker pyta model (wtedy Claude, od 21.11.2026 domyślnie DeepSeek przez OpenRouter) i zapisuje interpretację tylko wtedy, gdy typ, osoba, zmiana i dni dają się sprawdzić na danych lokalu, a pewność jest co najmniej `ASSISTANT_MIN_CONFIDENCE` (0,6). W każdym innym przypadku (także błąd sieci, limit, odmowa) prośba ma status "do decyzji menedżera" bez interpretacji i w generatorze jest typu "inne". `PATCH /me/requests/{id}`: nowa treść (czytana od nowa) albo `understood: false` ("nie o to mi chodziło").
- Polecenia kierownika: `POST /locations/{id}/assistant-commands` (zapis + zadanie `assistant.plan_assistant_command`), `GET /assistant-commands/{id}` (odpytywanie co 1,5 s), `POST /assistant-commands/{id}/apply`, `POST /assistant-commands/{id}/dismiss`, `GET /locations/{id}/instructions`, `PUT /locations/{id}/instructions/order`, `DELETE /instructions/{id}`. Plan jest sprawdzany przez `services.check_plan`: wszystko, czego nie ma w lokalu, wypada z notatką; zdania dla kierownika układa aplikacja; zmiany zasad przechodzą przez ten sam kod co ekran "Zasady" (`save_rules`) i ten sam podgląd skutku.
- Plan dotyczący osoby pokazuje wykonanie na ostatnim grafiku. Domyślne miejsce dopisania jest ustalane przy zatwierdzeniu. Limit tygodniowy jest liczony w tygodniach kalendarzowych. Wyjaśnienie zmiany porównuje aktualny przydział z wykonalną zamianą przy pozostałych przydziałach bez zmian.
- Silnik: `Request.by_manager` i `rank`. Polecenia kierownika o osobach trafiają do `Problem` jako prośby z `by_manager=True`; ich waga to `rule_weight(miejsce)` i liczą się do oceny "zasady kierownika" oraz do części `manager_share` w celu solvera. `WeightProfile.level_weights["employee_budget"]` (12 = jedna "bardzo ważna" + jedna "ważna"): suma wag próśb tekstem jednej osoby jest skalowana w dół do budżetu.
- Ekrany: "Zasady" lokalu zaczynają się od "Powiedz asystentowi, co zmienić" (pole, plan z "Zatwierdź zmiany" / "Odrzuć", lista "Twoje polecenia o osobach" ze strzałkami i "Usuń"); "Kiedy mogę" pokazuje pod prośbą "Tak to zrozumieliśmy: …" z "Nie o to mi chodziło"; "Dyspozycje" kierownika pokazują interpretację; "Grafik" pokazuje osobno niespełnione polecenia kierownika i odsyła do asystenta.
- Testy: atrapa funkcji `llm.read_request` / `llm.plan_command`, a sama ścieżka SDK na sztucznym transporcie HTTP (bez sieci i bez klucza).

Założenia:

1. Jedna wiadomość może mieć pytanie i do 5 preferencji (`MAX_PREFERENCES`). Każda jest osobną prośbą dla generatora (`<pk>`, `<pk>:2`, …). Nadwyżkę albo część nie do sprawdzenia czyta kierownik, a reszta się zapisuje (sekcja 59).
2. Asystent kierownika działa na poziomie lokalu (ludzie należą do lokalu). Zasady grupy ustawia się ręcznie na ekranie zasad grupy. Powiązanie lokali poleceniem ("ułóż te dwa razem") zostaje na później; silnik to umie, ale nie ma jeszcze na to ustawienia.
3. Polecenia o osobach są miękkie (generator nie zostawi przez nie zmiany bez obsady). "Bez wyjątków" mają tylko zasady z katalogu.
4. Polecenia o osobach mają własną kolejność, osobną od listy zasad: polecenie na miejscu k waży tyle, co zasada na miejscu k. Jedna wspólna lista zasad i poleceń to możliwy następny krok.
5. Polecenie z samymi datami, które minęły, zostaje na liście z etykietą "minęło" i nie wpływa na grafik; kierownik je usuwa.
6. Limity: od 20.11.2026 domyślnie wyłączone (0 = bez limitu, decyzja Piotra). Można je włączyć w `.env`: `ASSISTANT_COMMANDS_MONTHLY_LIMIT` (polecenia firmy w miesiącu; wcześniej domyślnie 400, a do 19.11.2026 200), `TEXT_REQUESTS_PER_PERIOD` (prośby jednej osoby na okres; wcześniej 10; liczą się tylko `new`, `interpreted` i `needs_manager`) i `ASSISTANT_MESSAGES_PER_DAY` (wiadomości osoby na dobę; wcześniej 40). Tryb tylko do odczytu blokuje polecenia jak każdą zmianę.
7. Nie włączamy automatycznego przełączania na inny model po odmowie; odmowa lub ucięta odpowiedź to po prostu "do decyzji menedżera" / "asystent nie dał rady".
8. Claude działa tylko przy `DJANGO_DEBUG=1` i bez klucza OpenRouter (`ASSISTANT_ALLOW_ANTHROPIC`). Model i głębokość myślenia: `ANTHROPIC_MODEL`, `ANTHROPIC_EFFORT`.

Uzupełnienie 15.11.2026 (po teście Piotra na serwerze, dwie prośby bez interpretacji):

- Nowy typ prośby i polecenia `chce_pracowac` (`RequestType.WANT_WORK`): daty lub dni tygodnia, `min_days` (w ilu z tych dni; brak = we wszystkich) i `shifts_per_day` (1–3). Stopień złamania = brakujące dni / `min_days`, gdzie dzień liczy się, gdy osoba ma w nim co najmniej `shifts_per_day` zmian. W solverze kara za każdy brakujący dzień. Dwie zmiany jednego dnia da się spełnić tylko wtedy, gdy zasady odpoczynku na to pozwalają; jeśli „Odpoczynek między zmianami” jest „bez wyjątków”, prośba zostanie niespełniona.
- `TextRequest.unread_reason` (`off` / `unsure` / `failed`): kierownik widzi, dlaczego prośba nie ma interpretacji. `POST /requests/{id}/reread` (`reread_request`) daje asystentowi prośbę, która przyszła przy wyłączonym asystencie albo przy błędzie. Migracja oznacza istniejące prośby bez interpretacji jako `off`.
- Lista pomyłek asystenta (pomysł Piotra 15.11.2026): `TextRequest.assistant_answer` i `AssistantCommand.assistant_answer` trzymają nieużytą odpowiedź modelu z powodem (`why`) albo błąd. Superadmin widzi je w panelu administratora, a `manage.py assistant_misses --days N` wypisuje CSV: prośby do decyzji kierownika, wiadomości odrzucone jako niezwiązane z pracą (od 19.11.2026) oraz polecenia, które skończyły się błędem, pytaniem, uwagą albo brakiem zmian. Odpowiedzi na pytania nie są pomyłkami. Plik ma treść pisaną przez ludzi, więc jest tylko dla superadmina.
- Prośbę, która przyszła przy wyłączonym asystencie, kierownik może dać asystentowi, ale pracownik dostaje wtedy powiadomienie `request_to_assistant` (pracował przy informacji, że czyta tylko kierownik).

<a id="s20a"></a>

## 20a. Asystent: rozmowa, ustalenia i odczyt danych (18–22.11.2026)

Spec: „Asystent: co robi, a czego nie”, „Ustalenia asystenta na okres grafiku”, „Okno rozmowy”.

**Ustalenia na okres** (`AssistantRuleSet`, `apps/assistant/agreements.py`)

- Zestaw należy do jednego okresu zbierania dyspozycji, domyślnie ostatniego nieopublikowanego, dla którego poproszono
  o dyspozycje. Ekran okresu może otworzyć rozmowę z innym okresem. Bez takiego okresu ustalenia czekają bez przypisania,
  a „Poproś o dyspozycje” przejmuje je w jednej transakcji.
- Zestaw trzyma tylko zasady zmienione w rozmowie (`rules`, `changed_codes`). Resztę bierze na bieżąco z „Zasad”
  (`rule_items`). Publikacja zapisuje pełną listę i `consumed_at`; poprawki tego okresu dalej jej używają.
- `GET /locations/{id}/agreements/previous` i `POST …/agreements/copy` kopiują wskazane ustalenia z poprzedniego okresu.
  Wybór spoza oferty i opublikowany okres dają 409. `DELETE …/agreed-rules/{code}` przywraca zasadzie ustawienie lokalu.
- Zapisy idą po kolei z publikacją przez blokadę firmy.

**Rozmowa**

- Kierownik widzi 50 ostatnich własnych wiadomości w lokalu, a model dostaje 10 ostatnich zakończonych
  (`context.MAX_CONVERSATION`), z informacją, czy plan został przyjęty. Propozycja wygasa 24 godziny od wysłania
  (`COMMAND_MAX_AGE`), sprawdzane także przy zapisie.
- `TextRequest.supersedes` wskazuje zastąpioną prośbę. Model podaje jej numer z migawki, a worker sprawdza zakres, status
  i `updated_at` i zapisuje oba stany razem. Decyzja kierownika przechodzi na nową prośbę.
- `answered` i `superseded` nigdy nie trafiają do generatora. `PATCH /me/requests/{id}` z `understood: false` przekazuje
  wiadomość kierownikowi (`needs_manager`, `unread_reason="rejected"`), bez punktacji.
- `assistant.fail_stale_messages` (co 10 minut) zamyka wiadomości, które czekają ponad 15 minut.

**Odczyt danych** (`apps/assistant/tools.py`)

- Narzędzie to istniejący endpoint `GET /api/…`, wywołany w workerze jako osoba, która napisała wiadomość. Uprawnienia sprawdza
  sam endpoint, więc asystent widzi to, co ona. Firmę i lokal wpisuje serwer.
- Argumenty każdego wywołania sprawdza serwer (`tools.argument_error`). Narzędzia nie mają `strict`, bo API dopuszcza
  ograniczoną liczbę parametrów z `null` we wszystkich schematach zapytania, a zużywa je schemat odpowiedzi.
- Z wyników znikają telefony, numery kont i pola techniczne. Daty mają dzień tygodnia, a godziny są w czasie lokalu, żeby model
  nic nie przeliczał.
- Kolumna `assistant_answer` zapisuje też wywołane narzędzia. Każda odpowiedź zostawia jedną linię w logu workera.

**Ekrany**

- `components/ui/drawer.tsx` to panel niemodalny z prawej. Kierownik: `AssistantDrawerProvider` w `routes/kierownik.tsx`,
  `useAssistantDrawer().openChat(…)`, lokal z ekranu przez `useChatLocation`. Pracownik: `EmployeeChatProvider`
  w `routes/_pracownik.tsx`, miesiąc z „Kiedy mogę” przez `useScreenChatScope`.
- `AssistantFab.tsx` to przycisk w rogu, a na telefonie ostatnia zakładka dolnego paska.
- `AssistantRulesTable` („Ustalenia”) i `RequestsSection` („Twoje prośby”) to okienka z przyjętymi wynikami, osobno od rozmowy.

Limity pisania są domyślnie wyłączone (0): `ASSISTANT_COMMANDS_MONTHLY_LIMIT`, `TEXT_REQUESTS_PER_PERIOD`,
`ASSISTANT_MESSAGES_PER_DAY`. Liczba większa od zera w `.env` włącza limit.

<a id="s21"></a>

## 21. Stopień per stanowisko i doświadczeni w obsadzie (13.11.2026)

Decyzja Piotra po przeglądzie konkurencji (raport: https://claude.ai/artifact/PyE6iDjvz9cUqPWGqXnL8c). Poziomy doświadczenia per stanowisko i wymóg poziomu na miejscu w obsadzie ma HotSchedules; Kadromierz każe rozbijać stanowisko na "młodszy" i "starszy".

1. `PositionExperience` (employee, position, level): tylko wyjątki od `EmployeeProfile.experience`. Wiersz równy stopniowi domyślnemu nie jest zapisywany; odznaczenie stanowiska usuwa jego wyjątek. Istniejące dane nie wymagają migracji danych.
2. `StaffingRule.experienced` i `StaffingException.experienced` (domyślnie 0, nie więcej niż `count`): ile osób z obsady ma być doświadczonych. Wyjątek na datę ma własną wartość; formularz wyjątku zostawiony pusty przyjmuje liczbę ze zwykłej obsady tego dnia (nie więcej niż liczba osób), żeby wymóg nie znikał po cichu. Wolne miejsce z powodu wymogu jest nazwane w wyjaśnieniu zmiany ("obsada wymaga tu doświadczonej osoby").
3. Silnik: `Employee.experience_by_position` i `Employee.level(position)`; `Slot.needs_experienced` na pierwszych N miejscach grupy (lokal × dzień × typ zmiany × stanowisko). Wymóg liczony na grupę, nie na miejsce: liczba mniej doświadczonych osób w grupie nie może przekroczyć liczby miejsc bez wymogu. Dzięki temu nie ma znaczenia, na którym miejscu grupy stoi doświadczona osoba, a niepełna obsada nie jest błędem, dopóki zostaje miejsce dla doświadczonej.
4. Walidator: twarde naruszenie `experience` (nie zasada katalogu, bo wynika z obsady). Twarde dla generatora i oddawania zmian; kierownik może je złamać ręcznie i opublikować grafik z ostrzeżeniem (`editing.MANAGER_MAY_BREAK`, sekcja 26, punkt 7; od 25.12.2026 tak samo cel godzin). Solver: to samo jako ograniczenie; nigdy nie daje sprzeczności, bo miejsce może zostać luką. Przypięcie, które samo łamie wymóg, zmniejsza go przy ponownym układaniu (od 19.11.2026, sekcja 26, punkt 7; wcześniej było zgłaszane jak inne konflikty przypięć). Dni, które minęły, zachowują opublikowane zmiany; od 19.11.2026 zapisana zmiana pamięta wymóg (`Shift.needs_experienced`).
5. `experience_mix` i wyjaśnienia liczą stopień na stanowisku danej zmiany. Osoba pożyczona z innego lokalu ma stopień ze stanowiska o tej samej nazwie.
6. API: `EmployeeOut.position_experience` (stopień na każdym stanowisku osoby) i `EmployeeIn.position_experience`; komórki obsady i wyjątki mają pole `experienced`. Pracownik nadal nie widzi żadnego stopnia.
7. Ekrany: w arkuszu pracownika z co najmniej dwoma stanowiskami "Inny stopień na którymś stanowisku"; w obsadzie pole "w tym doświadczonych" przy komórce i przy wyjątku.
8. Poza zakresem: opiekun dla nowej osoby, podpowiedź awansu z godzin, etykiety uprawnień z datą ważności.
9. Ostrzeżenie przed układaniem (decyzja Piotra z 15.11.2026): `apps/staffing/shortage.py` liczy dla okresu, na których stanowiskach największy wymóg "w tym doświadczonych" na jednej zmianie (zwykła obsada dni tygodnia z okresu i wyjątki na daty) przekracza liczbę aktywnych osób lokalu z tym stanowiskiem i stopniem "doświadczony" na nim. Wynik jest w `PeriodOut.experienced_short` i `PeriodSummaryOut.experienced_short` (stanowisko, ile potrzeba, ile jest, pierwszy dzień i zmiana z tym wymogiem). Arkusz "Ułóż grafik" pokazuje to jako ostrzeżenie i nie blokuje układania. Założenia: liczymy tylko pewny brak (jedna zmiana, bez sumowania zmian jednego dnia, bez dyspozycji i urlopów), więc brak ostrzeżenia nie gwarantuje pełnej obsady; osoby z innych lokali nie są wliczane, bo generator sam ich nie pożycza.

<a id="s22"></a>

## 22. Poprawki po audycie świeżym okiem (15.11.2026)

Trzech testerów bez znajomości wymagań (pracownik na telefonie, kierownik kilku lokali, tester błędów i bezpieczeństwa)
zgłosiło 32 uwagi; Piotr zatwierdził wszystkie. Raport: `/mnt/project-files/audyt/audyt-swiezym-okiem.md`.
Poprawki w czterech PR-ach (czwarty: dyspozycje w dwóch przedziałach dnia). Pierwszy (błędy i bezpieczeństwo) przyjmuje te założenia:

- „Mój grafik” pokazuje dni do końca opublikowanego okresu lokalu głównego (`published_until`), więc wolny ostatni dzień
  też widać.
- Okres grafiku zaczyna się najwcześniej rok temu i kończy najpóźniej za dwa lata; termin dyspozycji najwyżej 120 dni
  przed początkiem; wyjątek w obsadzie najwyżej dwa lata od dziś. Chroni przed literówką w roku (0001, 9999), która psuła
  obliczenia dat.
- Błąd serwera (odpowiedź bez `detail`, 5xx) nie każe sprawdzać internetu; 401 w trakcie pracy przenosi do logowania.
- Ekran kodu SMS przetrwa odświeżenie strony (numer i czasy w `sessionStorage` karty, do wygaśnięcia kodu).
- Publikacja blokuje najpierw firmę, potem okres, jak układanie grafiku (bez zakleszczeń).
- Wszystkie pliki CSV pisze `apps/core/csv_file.py` (od 28.12.2026 także koszty i pomyłki asystenta): średniki, przecinek
  dziesiętny, BOM, a teksty zaczynające się od `= + - @` dostają apostrof (Excel nie wykona formuły).
- Kody dostępu: sprawdzenie limitu i zapis próby pod blokadą per osoba i per IP (równoległe próby nie omijają limitu).
- Rejestracja: jeden adres IP może w godzinę wysłać kody najwyżej na 5 nowych numerów (`REGISTER_NUMBERS_PER_IP_PER_HOUR`); komunikat podpowiada inną sieć (wspólne wifi).
- `/api/docs` i `/api/openapi.json` tylko przy `DJANGO_DEBUG=1`; logowanie do admina: najwyżej 10 nieudanych prób na adres
  na godzinę (`ADMIN_LOGIN_FAILURES_PER_IP_PER_HOUR`, licznik w pamięci procesu).

Drugi PR (ekrany pracownika, punkty 12–17):

- „Kiedy mogę”: na niskim ekranie (do 800 px wysokości) pasek wyboru stanu jest niższy, a położony telefon
  (do 500 px) nie ma przyklejonych pasków, bo zabierały cały kalendarz. Zostaje tam tylko zdanie o braku internetu (108).
- Okno godzin dłuższe niż 12 h przez północ (np. 20:00–16:00) wymaga potwierdzenia i ma przycisk „Zamień”;
  zmiana w ustawieniach lokalu dłuższa niż 12 h wymaga zaznaczenia „Tak, ta zmiana trwa … godz.”.
- Kto może wziąć oddaną zmianę, liczymy jak dotąd (stanowisko o tej samej nazwie w firmie + walidator). Audyt pokazał,
  że koledzy z lokalu częściej odpadają, bo mają już opublikowany grafik (np. zmiana w tym samym czasie, piąty dzień
  z rzędu), a osoby z lokali bez grafiku wyglądają na wolne. Dlatego oddający widzi teraz, ile osób jest z jego lokalu,
  a ile z innych, i dostaje powiadomienie `offer_claimed`, gdy ktoś się zgłosi.
- Ekran kodu: stary błąd znika po pierwszej nowej cyfrze, wpisany kod zostaje; zamiast bladego wyłączonego przycisku
  jest licznik „Nowy kod możesz dostać za …”. „Weź zmianę” i „Usuń prośbę” pytają jeszcze raz.
- Hipotezy do sprawdzenia w pilotażu (uwagi Prelinta do PR #24): czy osoby z innych lokali chcą powiadomień o oddanych
  zmianach (jeśli nie: najpierw własny lokal, potem firma); czy próg 12 h dla ostrzeżenia o długim oknie pasuje
  wszystkim (to tylko pytanie o zamienione godziny, nie limit; lokal z dłuższymi zmianami potwierdza je raz).

Trzeci PR (ekrany kierownika, punkty 18–32):

- Osobiste maksimum godzin (`personal_max_hours`) ma parametr `tolerance_pct` (domyślnie 10, od 0 do 50), jest domyślnie
  „bez wyjątków” i należy do zasad dobrej praktyki (nowy lokal dostaje ją włączoną). Migracja `rules.0005` robi ją twardą
  z zapasem 10% tam, gdzie już była, i dopisuje na końcu listy tam, gdzie jej nie było. Zwykła (miękka) wersja liczy
  karę dopiero ponad maksimum z zapasem. Zasada robi się twarda także w działających lokalach (decyzja Piotra
  15.11.2026); na dziś to tylko dane demo, a przed pilotażem trzeba uprzedzić kierowników, że osoby z maksimum mogą
  zostawić więcej pustych zmian i że zasadę da się zmienić na zwykłą w „Zasady”.
- Dni zamknięcia (`staffing.LocationClosure`: lokal, data, powód): generator nie tworzy w nie żadnych miejsc, ważniejsze
  niż wyjątek w obsadzie. Dni, które minęły, zostają jak w opublikowanym grafiku. Gdy szkic ma jeszcze kogoś w dzień zamknięcia
  (`ClosureOut.in_draft`), lista mówi, że trzeba ułożyć grafik od nowa.
- Pustą zmianę można przypiąć („Zostaw pustą na stałe”): `Problem.pinned` przyjmuje `None`, solver trzyma ją pustą,
  walidator zgłasza wpisanie kogoś mimo przypięcia. Ręczne wpisanie osoby zdejmuje przypięcie jak dotąd.
- Zmiana, której nikt nie może wziąć, nie dostaje przycisku „Wpisz mimo to”: wpisanie łamiące zasady bez wyjątków
  i tak byłoby odrzucone, a grafiku z takim błędem nie da się opublikować. Okienko mówi, co można zrobić zamiast tego
  (wyjątek w obsadzie, zasada zwykła zamiast „bez wyjątków”, stanowisko komuś jeszcze, zostawić pustą).
- „Po terminie” liczy się od późniejszej z dwóch chwil: początku dnia po terminie albo chwili ustawienia terminu
  (`SchedulePeriod.deadline_set_at`; puste w starszych okresach). Termin wpisany wstecz nie robi więc z wszystkich spóźnialskich.
- Imię i nazwisko pracownika poprawia kierownik w „Zmień”, tylko gdy konto tej osoby nie należy do innej firmy. Numeru
  nie: to login, więc zgodnie ze spec zmienia go superadmin (sesje wygasają, zaproszenia trzeba wysłać ponownie).
- Lista pracowników podaje `draft_shifts` (zmiany od dziś w nieopublikowanym szkicu); wyłączenie osoby z takimi
  zmianami pokazuje ostrzeżenie.
- Karta lokalu bez stanowisk, zmian, obsady, pracowników (`setup_missing`) lub okresu grafiku pokazuje pięć kroków
  ([111](#s111)). Gdy firma ma jedną
  grupę, nowy lokal domyślnie do niej trafia, a pole mówi, że lokal w grupie używa jej zasad.
- Menu kierownika: „Lokale” i „Pracownicy” (wszyscy z lokali kierownika, z wyszukiwarką; zmiany w lokalu osoby);
  „Mój grafik” tylko dla kierownika, który sam pracuje na zmianach (`works_shifts` w `/me`). Na telefonie menu to jeden
  przewijany wiersz.
- Wynik grafiku zaczyna się jednym zdaniem, które mówi o faktach („Wszystkie zmiany obsadzone…”), bez oceny „dobry”; link „Napisz polecenie asystentowi” zmienia się na „Zmień zasady
  lokalu”, gdy asystent jest wyłączony. Po 2 minutach układania ekran mówi „Trwa dłużej niż zwykle”.
- „Godziny” na pustym miesiącu proponują ostatni miesiąc z godzinami (`latest_month`). Teksty: „mogą pracować”,
  formy bez „(a)”, „Ułożyć grafik dla lokalu …?”, przykłady stanowisk nie tylko z piekarni.
- Hipotezy do sprawdzenia w pilotażu (uwagi Prelinta do PR #25): czy kierownicy kilku lokali chcą wpisywać dni
  zamknięcia raz dla całej grupy (dziś każdy lokal osobno) i czy w nagłej sytuacji proszą o jednorazowy wyjątek od
  zasady „bez wyjątków” zamiast zmiany zasady dla całego lokalu.

Czwarty PR (prośba Piotra z 15.11.2026: dyspozycja w dwóch przedziałach dnia z „lub/albo”):

- `AvailabilityDay` ma drugi przedział (`from_time_2`, `to_time_2`, oba albo żaden, tylko gdy jest pierwszy) i `one_shift`.
  „Lub” (`one_shift=False`): zmiana pasuje, gdy mieści się w którymkolwiek przedziale, można dostać dwie. „Albo”
  (`one_shift=True`): dodatkowo najwyżej jedna zmiana zaczynająca się tego dnia, licząc zmiany z innych lokali
  (twarde: walidator `Code.ONE_SHIFT`, solver `sum ≤ 1`). Przy „nie mogę” oba przedziały są zakazane, „albo” nic nie znaczy.
- „Albo” bez drugiego przedziału nie jest zapisywane. Zapis dnia bez drugiego przedziału go czyści.
- Powtarzanie co tydzień (`/me/availability/pattern`, na razie bez ekranu) ustawia sam stan bez godzin, jak dotąd;
  wzorce z godzinami i dwoma przedziałami to następny krok, jeśli pilotaż pokaże taką potrzebę. Kopiowanie
  z poprzedniego miesiąca przenosi oba przedziały.
- Tabela dyspozycji kierownika pisze „6–10/16–22”, a przy „albo” dodatkowo słowo „albo” w komórce i w legendzie.
- Hipotezy do sprawdzenia w pilotażu (uwagi Prelinta do PR #27): czy pracownicy rozumieją różnicę „lub” / „albo”
  i jak często „albo” zostawia zmiany bez obsady.
- Dzień zamknięcia mówi też, gdy opublikowany grafik ma kogoś w ten dzień (`ClosureOut.in_published`), i przypomina,
  że ułożenie od nowa zostawia tylko przypięte zmiany.

Po teście Piotra 15.11.2026 (osobny PR):

- Prośbę tekstem można napisać zawsze. Bez okresu należy do miesiąca na ekranie (`TextRequest.month`, `period` puste;
  w bazie zawsze dokładnie jedno z nich). Liczy się w każdym okresie lokalu głównego osoby, który obejmuje ten miesiąc
  (`TextRequest.for_periods`): kierownik widzi ją na liście próśb okresu, a generator bierze tylko dni z okresu.
  Asystent czyta ją z datami całego miesiąca. Można ją zmienić albo usunąć do końca tego miesiąca.
  Pracownik widzi ją też w okresie, który obejmuje ten miesiąc. Do pilotażu (uwaga Prelinta do #28): czy kierownik
  potrzebuje znaku, że prośba miesięczna zmieniła się po ułożeniu szkicu.
- Caddy: `index.html` z `Cache-Control: no-cache`, pliki z `/assets` (z hashem w nazwie) na rok. Otwarta karta, która po
  wdrożeniu nie znajdzie starego pliku ekranu, przeładowuje się sama (`vite:preloadError`). Przyczyna: Piotr po wdrożeniu
  #27 widział jeszcze starą wersję okienka dnia.
- Polecenia kierownika dla asystenta nie są przypięte do okresu (tak było od etapu 10), ale asystent dostawał tylko
  najbliższy okres i prompt kazał mu trzymać daty w okresie. Teraz kontekst wymienia okresy od dzisiaj i mówi wprost,
  że polecenie może dotyczyć dowolnego przyszłego dnia, także miesiąca bez okresu; generator weźmie je, gdy kierownik
  założy ten okres (zgłoszenie Piotra 17.11.2026). Plan mówi wtedy kierownikowi, że polecenie zadziała po założeniu
  okresu na te dni; polecenie tylko o dniach ponad rok naprzód jest pomijane z uwagą (jak w kalendarzu dyspozycji).

<a id="s23"></a>

## 23. Przejęcie oddanej zmiany bez zatwierdzania (15.11.2026)

Prośba Piotra: zasada lokalu, przy której "Weź zmianę" od razu przenosi oddaną zmianę, bez kierownika.

- Ustawienie `Location.handover_without_approval` (domyślnie wyłączone), zmieniane przez `PATCH /api/locations/{id}`;
  przełącznik "Przejęcie oddanej zmiany bez zatwierdzania" na dole ekranu "Zasady" lokalu, zapisywany od razu.
  To nie jest zasada z `engine/rules_catalog.py`: katalog opisuje ocenę grafiku przez walidator i solver, a to
  ustawienie zmienia tylko tok oddawania zmian. Dlatego nie ma go w grupie lokali (każdy lokal osobno) ani w podglądzie
  "Co się zmieni?".
- Przy włączonym ustawieniu `claim_offer` sprawdza osobę tak samo jak dotąd (walidator, bez nowych twardych problemów)
  i od razu wykonuje to samo co zatwierdzenie (`_hand_over`): przeniesienie w opublikowanym grafiku i w najnowszym
  szkicu, przypięcie, `AssignmentEvent` z powodem "oddana zmiana", gdzie "kto" to sam biorący, nowe wyniki grafiku.
  `ShiftClaim.auto_approved` zaznacza takie przejęcie (na liście "Oddane zmiany": "Wzięta bez zatwierdzania").
- Powiadomienia: biorący `claim_taken`, oddający `offer_taken_auto`, kierownicy lokalu `handover_done`, kierownicy
  lokalu głównego osoby z innego lokalu `borrowed` (z dopiskiem, że bez zatwierdzania).
- Założenie: jeśli ktoś czekał już na decyzję kierownika, zanim ustawienie włączono, kolejne "Weź zmianę" przy tym
  oddaniu też czeka na kierownika (pierwszy chętny nie traci miejsca). Nowe oddania działają już bez zatwierdzania.
- Teksty dla pracownika zależą od ustawienia lokalu zmiany (`at_once`, `handover_at_once`): "Pierwsza osoba, która ją
  weźmie, dostaje ją od razu", "Tak, biorę", "Zmiana jest Twoja".
- Po przeglądzie Prelinta (PR #29): gdy ustawienie jest włączone, a w lokalu nadal czekają zgłoszenia sprzed włączenia,
  pod przełącznikiem widać, ile oddanych zmian czeka na decyzję w "Oddane zmiany" (żeby nie utknęły). Do decyzji Piotra:
  czy osoba z innego lokalu też bierze od razu (dziś tak, a jej kierownik dostaje powiadomienie). Do sprawdzenia
  w pilocie: czy kierownicy chcą tego ustawienia dla całej grupy lokali i czy "kto pierwszy, ten lepszy" jest
  sprawiedliwe (np. osoba blisko limitu godzin).

<a id="s24"></a>

## 24. Ręczne zarządzanie oddawaniem i zamianami przez kierownika (18.11.2026)

Prośba Piotra: oddawanie zmian jest ważne, a kierownik może chcieć zrobić to ręcznie.

- Logika: `apps/marketplace/services.py`, sekcja "the manager's own changes": `manager_reassign` (inna osoba na
  opublikowanej zmianie, także pustej), `manager_swap` (dwie osoby zamieniają się zmianami, historia z powodem
  "zamiana"), `offer_shift(by_manager=...)` (kierownik szuka chętnych w imieniu pracownika), `manager_close_offer`
  (koniec oddawania, zmiana zostaje u oddającego; status oddania "rejected").
- Endpointy: `GET /locations/{id}/handover-shifts` (opublikowane zmiany lokalu: 14 dni wstecz, 62 dni naprzód),
  `GET /assignments/{id}/handover-candidates`, `POST /assignments/{id}/reassign`, `POST /shift-swaps/check`,
  `POST /shift-swaps`, `POST /assignments/{id}/offer`, `POST /offers/{id}/close`. Wszystkie tylko dla kierownika lokalu.
- Ekran: w "Oddane zmiany" przy aktywnym oddaniu "Wybierz osobę sam" i "Zakończ oddawanie"; pod listą sekcja
  "Zmień obsadę sam" (lokal, dzień, zmiana, potem arkusz z osobami, "Zamień z inną zmianą" i "Poszukaj chętnych").

Decyzje i założenia:

1. Kierownik może pominąć zastrzeżenia walidatora (`force`). Na liście osób najpierw są ci, którzy mogą przyjść
   (chętni z "Weź zmianę" na początku), potem osoby z zastrzeżeniami i przyciskiem "Wpisz mimo to". Osoby, które
   nie pracują w lokalu zmiany, są w zwiniętej sekcji "Z innych lokali" pod listą, w tej samej kolejności (prośba
   Piotra z 20.11.2026); jej nagłówek mówi, ile osób jest w środku, ile z nich chce wziąć zmianę i ile może przyjść
   bez zastrzeżeń (uwaga Prelinta do #50: osoby z lokalu z zastrzeżeniami stoją teraz nad osobami z innych lokali,
   które mogą przyjść, więc nagłówek mówi, czy warto otworzyć). Gdy z lokalu zmiany nie ma kogo wpisać, sekcja jest
   od razu otwarta.
2. Zmiana zgodna z zasadami jest przypięta (jak zatwierdzone oddanie). Zmiana wbrew zasadom nie jest przypinana,
   bo przypięcie łamiące twardą zasadę uniemożliwia ponowne ułożenie okresu (solver zgłasza sprzeczność).
   Dostaje za to znacznik `forced`, jak zmiana wymuszona w edytorze (24.12.2026): bez niego poprawiony grafik nie
   dawał się potem opublikować.
3. Na liście są osoby z tym stanowiskiem z całej firmy oraz wszyscy z lokalu zmiany (brak stanowiska to zastrzeżenie).
4. Zmiany, które już się zaczęły albo minęły, też można poprawić (ale nie wystawić do wzięcia). Powiadomienie ma
   wtedy treść "Kierownik poprawił grafik".
5. Zamiana dotyczy dwóch zmian z tego samego opublikowanego grafiku (lokal i okres). Zamiana między okresami albo
   lokalami: dwa razy "Wpisz".
6. Gdy kierownik wpisze kogoś na oddawaną zmianę, oddanie kończy się jako zatwierdzone, a pozostali chętni dostają
   odmowę. Po zamianie aktywne oddanie tej zmiany wygasa.
7. Zmiana przechodzi w opublikowanej wersji w miejscu i w najnowszym szkicu, jeśli ma tam tę samą osobę (jak przy
   zatwierdzonym oddaniu). Historia: powód "ręczna zmiana" albo "zamiana", z kierownikiem jako autorem.
8. Zamiany proponowane przez pracowników (pracownik prosi konkretną osobę) nadal na później.

<a id="s25"></a>

## 25. Usuwanie ludzi, stanowisk, grup, lokali, okresów i powiadomień (18.11.2026)

Prośba Piotra: w aplikacji nie było jak usunąć osoby z lokalu ani powiadomienia. Przegląd pokazał też, że stanowiska
użytego w grafiku nie dało się usunąć nigdy (409), a grup, lokali i okresów w ogóle. Zasada z sekcji o historii zostaje:
zapisane grafiki i godziny nie giną, więc tam, gdzie baza blokuje usunięcie (`RESTRICT`), rzecz jest ukrywana.

- `EmployeeProfile.removed_at` i `Position.removed_at` (migracja `staffing.0007`). Usunięta osoba ma zawsze
  `is_active = false` (ograniczenie w bazie), więc wszystkie miejsca, które biorą aktywnych, pomijają ją same.
  Nazwa stanowiska jest unikalna tylko wśród nieusuniętych.
- `DELETE /employees/{id}` (`apps/staffing/removal.py`): bez przypisań usuwa profil, a przy roli pracownika także
  członkostwo i powiadomienia; z przypisaniami cofa otwarte oddania i zgłoszenia, usuwa polecenia kierownika o tej
  osobie i jej stanowiska, ustawia `removed_at`. `tenant_context` i `GET /me` nie wpuszczają usuniętego pracownika
  (404). Nowe zaproszenie przywraca profil w lokalu, który zaprasza.
- `DELETE /positions/{id}`: gdy stanowisko jest w jakiejś zmianie, ustawia `removed_at`, usuwa obsadę, wyjątki
  i powiązania z ludźmi. Zasada lokalu, która go używa, nadal blokuje (409), jak wcześniej.
- `DELETE /groups/{id}` (właściciel): przed usunięciem kopiuje zasady i profil wag grupy do lokali, które nie mają
  własnych, więc połączona lista zasad lokalu się nie zmienia.
- `DELETE /locations/{id}` (właściciel): 409, gdy lokal ma okres grafiku albo pracowników.
- `DELETE /periods/{id}`: 409, gdy okres ma opublikowaną wersję (także resztę po „Usuń grafik”, sekcja 33) albo trwa
  układanie; inaczej usuwa szkice i okres.
- `DELETE /me/notifications/{id}` i `DELETE /me/notifications?company_id=`: tylko własne, bez `require_writable`.
- Ekrany: "Usuń z lokalu" w formularzu pracownika, krzyżyk i "Usuń wszystkie" w powiadomieniach, "Usuń grupę" na
  liście lokali, "Usuń lokal" w ustawieniach, "Usuń ten okres" w dyspozycjach, pytanie przed usunięciem stanowiska
  (`components/ui/confirm.tsx`).

Założenia: przyszłe zmiany usuniętej osoby stają się wolne ([84](#s84)); przy wyłączeniu z grafiku zostają i kierownik
przenosi je ręcznie albo układa grafik od nowa. Zmiany, które ta osoba już przepracowała, są faktem
(poprawka po przeglądzie z 24.12.2026): brak stanowiska, „nie mogę” albo zasada włączona później nie zatrzymują przez nie
ani publikacji poprawki (`editing.to_fix`: zmiany, które już się zaczęły), ani układania reszty okresu
(`engine.validator.is_past`: dni przed dzisiejszym). Dwie zmiany w tym samym czasie nadal trzeba poprawić. Działało już wcześniej i zostało bez zmian: usuwanie
zmian (typów zmian), dni zamknięcia, wyjątków w obsadzie, poleceń kierownika i próśb pracownika.

<a id="s26"></a>

## 26. Obsada wybranego dnia w kalendarzu i miejsca w edycji grafiku (18.11.2026)

Prośba Piotra: lista wyjątków (dzień, zmiana, stanowisko, każdy wpis osobno) była mało czytelna. Zamiast niej:

- Ustawienia lokalu mają kalendarz "Obsada w wybrane dni": miesiąc, w każdym dniu liczba potrzebnych osób, ikona przy
  dniu z inną obsadą niż zwykle i przy dniu zamknięcia. Wybranie dnia otwiera jego obsadę: dla każdej zmiany
  i stanowiska liczba osób (minus, plus), a po rozwinięciu doświadczeni i inne godziny. Tam też "Wróć do zwykłej
  obsady" i "Zamknij lokal w ten dzień" / "Otwórz lokal w ten dzień" (te same dni zamknięcia co na liście niżej).
- Dane zostają w `StaffingException` (bez migracji). Wiersz istnieje tylko wtedy, gdy data różni się od dnia
  tygodnia: `apps/staffing/day_staffing.py` usuwa go, gdy liczby i godziny są takie jak zwykle.
- `PUT /locations/{id}/staffing-days/{data}` zapisuje cały dzień naraz (`cells`, `note`); para pominięta wraca do
  zwykłej obsady. Zastępuje `POST /locations/{id}/staffing-exceptions` i `DELETE /staffing-exceptions/{id}`.
- Edycja grafiku (najnowszy szkic): `POST /versions/{id}/seats` dodaje puste miejsce na zmianie i stanowisku danego
  dnia, `DELETE /versions/{id}/shifts/{shift_id}` usuwa miejsce razem z osobą. Oba zapisują tę samą liczbę jako
  obsadę tej daty, więc "Ułóż od nowa" jej nie cofa. Przyciski są w karcie zmiany ("Ile osób na tej zmianie"),
  a w pustej komórce siatki jest "+".

Założenia:
1. Numery miejsc zostają 1…n, jak przy układaniu: gdy znika miejsce o niższym numerze, osoba z ostatniego miejsca
   (z przypięciem) przechodzi na jego numer.
2. Dni, które minęły, dni zamknięcia i opublikowane wersje: bez zmian miejsc (409). Osobę na minionym dniu można zmienić (sekcja 14).
3. Nowe miejsce bierze godziny innych miejsc tej zmiany w tym dniu, a gdy ich nie ma: godziny z obsady daty, dnia
   tygodnia albo typu zmiany. Zmiana "dowolne godziny" bez godzin: 409 z prośbą o ustawienie ich w kalendarzu.
3a. Usunięcie miejsca przechodzi przez walidator jak każda ręczna zmiana: gdy grafik złamałby przez to twardą
   regułę, której wcześniej nie łamał, jest odrzucane (409 z powodem). Po przeglądzie Prelinta (PR #39).
4. Miejsce usunięte z poprawki opublikowanego grafiku trafia do historii (`AssignmentEvent`, "ręcznie", do nikogo),
   a osoba jest na liście osób, którym zmienia się grafik (`changed_people`).
5. Kolumnę, której w grafiku jeszcze nie ma (zmiana i stanowisko bez żadnego miejsca w okresie), dodaje się
   w kalendarzu obsady i przez "Ułóż od nowa". Zmianę w innych godzinach albo na minionym dniu dodaje się bez
   ustawień lokalu (sekcja 75). Na telefonie pustych komórek siatki nie pokazujemy.
6. Zmiana obsady w kalendarzu nie rusza gotowych szkiców; działa od następnego ułożenia grafiku (jak dotąd).
   Po przeglądzie Prelinta (PR #39): arkusz dnia mówi to wprost, gdy data jest w okresie z ułożonym grafikiem
   (`LocationSetupOut.arranged`), także przy "Zamknij lokal w ten dzień".
7. Doświadczeni (decyzja Piotra z 19.11.2026: "kierownik może to łamać, ma władzę absolutną"). Zapisana zmiana
   pamięta, czy jej miejsce jest dla doświadczonej osoby (`Shift.needs_experienced`, migracja `scheduling.0009`
   uzupełnia je z obsady dla szkiców i opublikowanych grafików od dziś), więc walidator sprawdza wymóg także
   w zapisanym grafiku. Generator zawsze go spełnia. Ręczna zmiana, usunięcie miejsca i publikacja go nie blokują:
   `editing.MANAGER_MAY_BREAK` przenosi takie naruszenia do ostrzeżeń (`CheckOut.warnings`,
   `VersionOut.accepted_problems`, notka nad siatką), a `hard_problems` zawiera tylko to, co blokuje publikację.
   Przypięta zmiana kierownika zmniejsza wymóg przy "Ułóż od nowa" (`_keep_pinned_beginners`), zamiast przerywać
   układanie. Oddawanie zmian między pracownikami nadal wymaga doświadczonej osoby, bo tam o przejęciu decyduje
   pracownik (albo zasada lokalu bez zatwierdzania), a władza łamania wymogu należy tylko do kierownika.

<a id="s27"></a>

## 27. Praca w kilku lokalach (19.11.2026)

Pytanie Piotra 18.11.2026: czy pracownik z jednym numerem może pracować w kilku lokalach firmy i czy jego dyspozycje oraz
zmiany są wtedy liczone między lokalami. Dotąd nie mógł (zaproszenie kończyło się odmową, generator układał tylko w lokalu
głównym). Piotr wybrał pełną pracę w kilku lokalach, jak w Kadromierzu i 7shifts: lokal główny plus lokale dodatkowe,
wspólna dyspozycyjność.

- `EmployeeProfile.extra_locations` (wiele do wielu, `related_name="extra_employees"`): lokale dodatkowe. `home_location`
  zostaje lokalem głównym (cel godzin, okresy z prośbami bez okresu, raporty). `EmployeeProfile.works_in(...)` i
  `works_in_q(...)` mówią, kto pracuje w lokalu; każde miejsce, które dotąd filtrowało po `home_location` dla listy ludzi
  lokalu, używa ich.
- Zaproszenie pracownika na numer osoby, która już pracuje w firmie, jest dozwolone, gdy lokal nie jest jej lokalem; przy
  akceptacji lokal trafia do `extra_locations`. "Dodaj mnie jako pracownika" w innym lokalu robi to samo i daje wszystkie
  stanowiska tego lokalu.
- Lista pracowników lokalu pokazuje też osoby z lokalem dodatkowym (`home_location_name`, `is_home = false`), z
  ich stanowiskami tylko z tego lokalu. `PATCH /employees/{id}` z `location_id` zmienia stanowiska i stopnie tylko w tym
  lokalu. Stopień domyślny, godziny (cel, maksimum) i wyłączenie z grafiku są wspólne, więc zmienia je tylko kierownik
  lokalu głównego (uwaga Prelinta do #45: zmiana w lokalu dodatkowym zmieniałaby grafik lokalu głównego bez wiedzy jego
  kierownika); formularz w lokalu dodatkowym ich nie pokazuje.
- Dyspozycje są zapisane na osobę i dzień, więc są wspólne. Pracownik widzi okresy i prośby o dyspozycje ze wszystkich
  swoich lokali, a ekran "Kiedy mogę" mówi, że dyspozycje są wspólne dla jego lokali (`MyCalendarOut.location_names`).
  "Wyślij kierownikowi" zaznacza dany okres i te okresy jego innych lokali, które zbierają dyspozycje i
  mieszczą się w dniach tego okresu (jeden kalendarz, więc jedno wysłanie). Dzień okresu z ułożonym grafikiem (szkic
  albo opublikowany) w którymkolwiek lokalu osoby jest zamknięty dla wszystkich jej lokali (15a pkt 9), także gdy inny
  lokal jeszcze zbiera te dni: zmiana różniłaby się po cichu od tego, czego użył tamten grafik (uwaga Prelinta do #45).
- Silnik: `Employee.extra_locations`, `Employee.works_in(location)`. Solver daje osobie tylko zmiany jej lokali; zasady
  lokalu obejmują wszystkie osoby, które w nim pracują, poza celem godzin (tylko lokal główny, żeby lokal dodatkowy,
  ułożony pierwszy, nie zabrał całego celu). Miesięczne maksimum i cel liczą też zmiany z innych lokali w dniach okresu
  (`ExternalShift`): granica w tym lokalu to `max(0, granica − godziny gdzie indziej)`, w walidatorze i solverze tak samo.
  `Request.location` mówi, do którego lokalu należy prośba (ocena lokalu liczy tylko jego prośby).
- Zmiany z innych lokali (`ExternalShift`) przy generowaniu: opublikowane wersje innych okresów oraz ich najnowszy szkic,
  jeśli jest nowszy od opublikowanej, żeby dwa lokale ułożone jeden po drugim nie dały tej samej osobie tych samych
  godzin. Walidator przy edycji i publikacji liczy tylko opublikowane zmiany innych lokali (dwie zmiany naraz to twardy
  błąd).
- Kolizja przy ręcznej zmianie (decyzja Piotra z 18.11.2026: "jak koliduje, pytanie, czy na pewno chcesz zmienić, i wtedy
  usuwa tamtą starą zmianę"): `editing.find_clashes` szuka innych zmian tej osoby w tym samym czasie: w tej wersji
  ("here"), w najnowszym szkicu ("draft") i w opublikowanym grafiku ("published") innych okresów firmy.
  `POST /versions/{id}/check` zwraca je w `clashes` (tekst, lokal, `can_remove`, `reason`) z `problems_if_removed` i
  `ok_if_removed`; ekran pyta "Na pewno chcesz to zmienić?" (przeciąganie i panel zmiany; zablokowana osoba z samą
  kolizją dostaje "Przenieś tutaj"). `PATCH .../assignments` z `remove_clashes: true` w jednej transakcji zdejmuje osobę
  z tamtych zmian (zostają puste) i zapisuje zmianę. Szkic innego lokalu zmienia się zwykłą ręczną zmianą. Opublikowany
  grafik innego lokalu zmienia się w miejscu, jak przy zatwierdzonym oddaniu (`take_off_published`): pusta zmiana także
  w nowszym szkicu tego okresu, wpis w historii przypisań (powód "ręczna"), koniec otwartego oddania tej zmiany,
  powiadomienia `shift_removed` (osoba) i `shift_emptied` (kierownicy tamtego lokalu poza tym, kto zmienia). Nie wolno
  zdjąć osoby ze zmiany lokalu, którego kierownik nie prowadzi (właściciel prowadzi wszystkie), ani z opublikowanej
  zmiany, która już się zaczęła: wtedy `can_remove = false` z powodem, a zapis jest odrzucany.
  Razem z "Wpisz mimo to" (PR #44): sama kolizja nie daje się wymusić (`force` jej nie obejmuje), tylko zdjąć. Gdy po
  zdjęciu zostają problemy, które kierownik może pominąć ("nie mogę", zasada "bez wyjątków"), `check` zwraca
  `can_force_if_removed`, a ekran pyta raz i wysyła razem `remove_clashes` i `force`. Odpowiedź dla całego
  przeciągania (`GET .../shifts/{id}/drops`, PR #41) czyta zmiany innych lokali raz i szuka kolizji tylko dla
  upuszczeń, które dają komuś dwie zmiany naraz, więc podgląd od razu mówi "Upuść, a zapytam, czy ją stamtąd zdjąć".
- Usuwanie (PR #40) przy kilku lokalach: `DELETE /employees/{id}?location_id=` (domyślnie lokal główny). Gdy osoba
  pracuje też w innym lokalu, `removal.leave_location` zdejmuje tylko ten lokal, jej stanowiska tam i polecenia
  kierownika o niej w tym lokalu; usunięcie z lokalu głównego robi lokalem głównym jeden z dodatkowych (pierwszy
  alfabetycznie). Usunięcie z jedynego lokalu działa jak wcześniej (sekcja 25). `EmployeeOut.other_location_names`
  podaje pozostałe lokale osoby, więc pytanie przed usunięciem mówi, gdzie osoba zostanie.
- Między różnymi firmami nic się nie łączy: to osobni pracodawcy i ich dane są rozdzielone.
- Założenia: lokal ułożony pierwszy "ma pierwszeństwo" do osoby (kolejność układania decyduje, jak w Kadromierzu).
- Do sprawdzenia w pilotażu (uwagi Prelinta do #45): czy kierownicy akceptują, że szkic jednego lokalu zabiera osobę
  z puli drugiego (czy lokal główny ma mieć pierwszeństwo); czy pracownik rozumie, że jeden kalendarz i jedno „Wyślij kierownikowi”
  służą wszystkim jego lokalom (dziś obejmuje okresy innych lokali mieszczące się w tych samych dniach, nie
  odwrotnie); czy kierownicy potrzebują jednodniowego pożyczenia osoby spoza listy bez zaproszenia; czy lista
  niespełnionych próśb ma pokazywać, z którego lokalu jest prośba miesięczna.

<a id="s28"></a>

## 28. Zwijane miejsca (20.11.2026)

Prośby Piotra z 20.11.2026: "niech »Niespełnione prośby« i »Jak grafik trzyma się zasad« będzie zwijane też" oraz
"jak coś jest zwijane, to niech będzie jakiś znacznik, i najechanie na to niech daje jakiś efekt".

1. Każde zwijane miejsce w aplikacji to `components/ui/disclosure.tsx` (`Disclosure`): strzałka przed napisem, która
   obraca się w dół po rozwinięciu, i jasnoniebieskie tło pod kursorem (jak przy przyciskach "quiet"). `boxed` rysuje
   ramkę (cała sekcja ekranu); bez niej zwijany napis stoi w tekście. Zwijane miejsca w zwijanych miejscach mają
   własne strzałki. `Section collapsible` korzysta z niego i ma `status`: kilka słów na końcu nagłówka, żeby kierownik
   bez rozwijania wiedział, czy warto zajrzeć. Nowe zwijane miejsca używają `Disclosure`, nie gołego `<details>`.
2. Karta "Grafik": "Jak grafik trzyma się zasad" i "Niespełnione prośby" są zwinięte na start. Przy zasadach status
   "N złamanych" i "N spełnionych częściowo" (kolor "woli nie"; częściowo = procent poniżej 100 bez policzonego
   złamania, np. cel godzin 95 %), a gdy nic takiego nie ma: "spełnione" tylko wtedy, gdy każda zasada ma
   100 %, inaczej "żadna nie jest złamana" (zasady z "nic do oceny" nie są spełnione). Przy prośbach "N próśb" (kolor)
   i "N do Twojej oceny" dla próśb, których nie da się sprawdzić (są w środku, pod "Do Twojej oceny"); "wszystkie
   spełnione" tylko wtedy, gdy nie ma ani jednych, ani drugich. Po uwadze Prelinta (#51) liczba niespełnionych próśb
   stoi w kolorze w statusie, nie w nawiasie w tytule. Liczba pochodzi z API (`VersionOut.unmet_request_count`, przed
   ucięciem listy do 30 próśb pracowników); polecenia kierownika są na liście zawsze w całości. Tak samo liczy zdanie
   nad wynikami (`verdict`), które też nie nazywa zasady spełnionej częściowo "spełnioną" (uwagi Codexa do #51).
   Do sprawdzenia w pilotażu: czy kierownicy otwierają zasady przed publikacją; jeśli nie, zasady mogą startować
   otwarte, gdy coś jest złamane (dziś prawie każdy grafik ma jakąś złamaną zasadę miękką, więc byłyby otwarte zawsze). Wiersz zasady rozwija się tylko wtedy, gdy ma przykłady
   złamań (wtedy ma strzałkę). Polecenia kierownika, których nie udało się spełnić, zostają widoczne nad zwiniętymi
   sekcjami. Zdanie "Chcesz coś zmienić…" pod nimi usunięto 22.11.2026 (zakładka "Zasady" jest obok).
3. "Mój grafik" pracownika (prośba Piotra z 22.11.2026: "Weź zmianę" zajmowało za dużo miejsca): "Zmiany do wzięcia"
   to `Section collapsible`, zwinięta na start, na tym samym miejscu nad najbliższą zmianą. Status: liczba zmian
   ("2 zmiany") i, gdy osoba zgłosiła się do którejś, "czeka na kierownika: N". Napis "Zmiana jest Twoja." po
   przejęciu bez zatwierdzania stoi nad sekcją, poza zwijanym miejscem. Gdy nie ma nic do wzięcia, sekcji nie ma.

<a id="s29"></a>

## 29. Lepsze rozumienie próśb i robocik, który czyta (20.11.2026)

Po teście Piotra z 20.11: prośba Natalii „Nie stawiajcie mnie z Zuzanną na zamknięciu, obie jesteśmy nowe na kasie”
była opisana jako ogólne „nie chce pracować z Zuzanną”, a prośby Romana „Mogę brać nocki, ale nie więcej niż trzy
w tygodniu” asystent nie umiał zapisać.

- `unikaj_osoby` i `preferuj_osobe` (prośby i polecenia kierownika) mają opcjonalne `shift_type`: liczą się wtedy tylko
  zmiany tego rodzaju (`Request.counts_slot`), w walidatorze i w solverze. Opis: „Natalia i Zuzanna: nie razem na
  zmianie „Popołudniowa””. Kontekst asystenta dopisuje „zamyka lokal” przy zmianach z `is_closing`, więc „zamknięcie”
  wskazuje właściwą zmianę.
- Nowy typ `limit_zmian` (`RequestType.SHIFTS_LIMIT`): `max_shifts` (0–93), opcjonalne `shift_type` i `hours_period`
  (`day` / `week` / `period`, te same okna co `limit_godzin`: `Request.windows`). W oknie liczą się zmiany tej osoby
  w tym lokalu i, bez `shift_type`, jej zmiany w innych lokalach (`Request.shift_windows`). Stopień złamania w oknie:
  przy limicie 0 – 1, gdy jest jakakolwiek zmiana; w pozostałych przypadkach `min(1, nadwyżka / limit)`; wynik
  to średnia okien. Solver: kara za nadwyżkę w każdym oknie, w tej samej skali.
- W schemacie odpowiedzi `hours_period` jest wymagane i nie przyjmuje null (dla innych typów `period`), żeby liczba
  parametrów typu „albo” została w limicie API (test z #48).
- Dane testowe (`seed_test_data`): Natalia ma „nie razem na zmianie „Popołudniowa””, Roman „najwyżej 3 zmiany
  „Nocna” w każdym tygodniu”.
- Gdy asystent czyta wiadomość (prośba `new`, polecenie w kolejce), czat pokazuje małego robota z książką
  (`ReadingRobot` w `components/assistant/Chat.tsx`, własny rysunek SVG): oczy przesuwają się wzdłuż wiersza, głowa
  lekko kiwa (animacja CSS w `tokens.css`, bez emoji; przy `prefers-reduced-motion` stoi w miejscu).
  Obok robota zawsze jest „Myślę…” (Piotr, 22.11.2026; wcześniej „Przygotowuję odpowiedź…”, „Czytamy Twoją
  wiadomość…” i „Wysyłam wiadomość…”), w okienku „Twoje prośby” „Asystent myśli…”.

<a id="s30"></a>

## 30. Asystent przez OpenRouter (21.11.2026)

Decyzja Piotra (spec.md, „Asystent przez OpenRouter”): skończył się limit Claude API, asystent ma działać przez
OpenRouter z DeepSeek V4.1 Flash. Identyfikator sprawdzony 21.11.2026 w `GET https://openrouter.ai/api/v1/models`:
`deepseek/deepseek-v4.1-flash` (obok jest migawka `deepseek/deepseek-v4.1-flash-1017`).

- Zależność: pakiet `openai` (oficjalny klient API zgodnego z OpenAI chat completions, którego używa OpenRouter;
  te same biblioteki pod spodem co `anthropic`, czyli jeden nowy pakiet), adres `https://openrouter.ai/api/v1`.
- `llm.backend()`: `openrouter`, gdy jest `OPENROUTER_API_KEY`, inaczej `anthropic`, gdy jest `ANTHROPIC_API_KEY`,
  inaczej asystent jest wyłączony (`is_enabled()`). Prompty, narzędzia (`tools.Toolbox`), modele odpowiedzi Pydantic,
  pamięć wiadomości (`context.py`) i sprawdzanie odpowiedzi w `services.py` są wspólne; różni się tylko pętla rozmowy
  (`_converse_openrouter`, `_converse_anthropic`).
- Odpowiedź strukturalna na OpenRouter to wywołanie narzędzia `final_answer`, którego parametry to schemat modelu
  odpowiedzi (`answer_schema`: z `model_json_schema()`, odwołania wstawione, każdy obiekt zamknięty i z wszystkimi polami
  wymaganymi). Nowe pole w `EmployeeReply` / `CommandPlan` trafia więc do modelu bez zmian w `llm.py`. Każda runda
  ma `tool_choice=required` (odczyt albo odpowiedź), po 6 rundach już tylko `final_answer`. `response_format` z
  `json_schema` obok narzędzi nie działa: dostawcy wymuszają wtedy JSON w każdej rundzie i model nie może wywołać
  narzędzia (sprawdzone na żywo 21.11.2026: DeepSeek zaplanował odczyt `my_schedule`, a oddał pustą odpowiedź).
- Argumenty narzędzi nie są wymuszane schematem, więc odpowiedź sprawdza Pydantic: błąd wraca do modelu jako wynik
  narzędzia („Błąd: odpowiedź nie pasuje do schematu (…)”) i model poprawia się w następnej rundzie; null w miejscu
  listy znaczy pustą listę. Dostawca, który zignoruje `tool_choice` i odpisze tekstem, dostaje prośbę o
  `final_answer` (JSON w tekście też jest przyjmowany).
- Rozumowanie modelu (`reasoning_details`) wraca do niego razem z wynikami narzędzi, jak każe OpenRouter dla modeli
  myślących. Głębokość myślenia: `OPENROUTER_EFFORT` → `reasoning.effort` (`none`, `minimal`, `low`, `medium`,
  `high`, `xhigh`; domyślnie `low`, pusta wartość = domyślny poziom modelu).
- Dostawcy: `provider.require_parameters=true` (tylko ci, którzy obsługują wszystkie wysłane parametry, w tym
  narzędzia) i `provider.data_collection=deny` (bez zapisywania i uczenia się na zapytaniach).
- Log workera, jedna linia na odpowiedź: czas, liczba wywołań, narzędzia, tokeny wyjścia, poziom myślenia, model,
  dostawcy i koszt w dolarach z `usage.cost`, np. `assistant EmployeeReply: 2.1 s, 2 calls, tools my_schedule,
  242 output tokens, effort low, deepseek/deepseek-v4.1-flash via Alibaba,InferenceNet, $0.00084`.
- Błędy: brak środków na koncie OpenRouter (402), limit (429), błąd dostawcy w odpowiedzi 200, ucięta odpowiedź
  (`finish_reason=length`) dają `AssistantError`, czyli tę samą ścieżkę co dotąd (prośba do kierownika, polecenie
  „asystent nie dał rady”, ślad w `assistant_misses`).
- Próba na żywo 21.11.2026 na danych `seed_demo` (klucz Piotra tylko w zmiennej środowiskowej, nigdzie nie zapisany):
  pytania pracownika i kierownika z odczytami API, prośby (`wolne_dni` z `cannot`, `limit_zmian` z `shift_type`,
  `unikaj_osoby`), polecenie z niejednoznacznym imieniem (asystent dopytał) i wiadomość niezwiązana z pracą. Odpowiedzi
  przychodziły po 1–5 s (raz 10 s, z jedną poprawką odpowiedzi), koszt ok. 0,0005–0,003 USD za wiadomość.
- Powtórka całego testu Piotra z 20.11 (52 wiadomości) na `seed_test_data`, po uwagach Prelinta do #55: wynik w
  projekcie, `testy-asystenta/deepseek-powtorka-2026-11-21.md`. Zachowanie jak u Claude, dane zgodne z bazą (sprawdzone
  godziny, zmiany i prośby), mediana 4,8 s, najdłużej 34 s przy 6 rundach odczytów. Gdy OpenRouter zawiedzie, nie ma
  automatycznego przejścia na Claude (spec.md).
- Testy: `tests/test_assistant_openrouter.py` na sztucznym transporcie HTTP klienta `openai` (bez sieci i bez klucza).
  `tests/conftest.py` czyści oba klucze w każdym teście, `with_key` ustawia klucz OpenRouter.

<a id="s31"></a>

## 31. Nadgodziny i krótsza zmiana (20.11.2026)

Zakres produktu: spec.md, „Nadgodziny i krótsza zmiana”.

> Od 1.01.2027 ([98](#s98)) godziny zmienia się w samym opublikowanym grafiku. Nieaktualne są niżej: godziny nakładane
> obok grafiku (`worked_hours` jako drugi zestaw, `WorkedOut`), `hours_conflicts`, `person_got_shift` i `overlap`.

- Nowa aplikacja `apps/worktime`. Model `HoursChange` (firma, lokal, okres, `slot_key`, pracownik, `date`, godziny z
  grafiku w chwili zapisu `planned_start_at`/`planned_end_at`, godziny naprawdę `start_at`/`end_at`, `reason`,
  `status` pending/approved/rejected/cancelled/replaced/expired, `by_manager`, `requested_by`, `decided_by`, `decided_at`,
  `source_request` = wiadomość czatu, z której przyszło zgłoszenie). Klucz (okres, `slot_key`, osoba) jest stały
  między wersjami, tak jak w `AssignmentEvent`, więc poprawka grafiku niczego nie kopiuje. Na klucz najwyżej jedno
  zgłoszenie `pending` i jedno `approved` (indeksy częściowe); nowe zatwierdzone godziny zmieniają poprzednie na
  `replaced`.
- Opublikowany grafik się nie zmienia: `Shift.start_at/end_at` to dalej plan, który czytają generator, walidator i
  oceny. Zatwierdzone godziny nakłada `worktime.services.worked_hours(assignments)`: raport godzin (+ kolumny
  `longer`/`shorter` i dwie kolumny CSV), „Mój grafik” (`worked_*` przy zmianie, sumy miesięcy, nowa lista `recent`
  zmian z 14 dni), siatka wersji (`VersionShiftOut.worked`, `hours_report`, `assignment_id`) i „Zmień obsadę”
  (`ManagerShiftOut.worked`, `hours_report`). Schematy: `WorkedOut` (godziny, które się liczą) i `WaitingHoursOut`
  (czekające zgłoszenie; nie `HoursReportOut`, bo tak nazywa się raport godzin). Liczy się tylko zmiana, którą ta osoba ma teraz w opublikowanym grafiku.
- Godziny w API to „HH:MM” w czasie lokalu: początek to najbliższy dzień z tą godziną wokół początku z grafiku
  (−1/0/+1 dzień), koniec to pierwsza taka godzina po początku. Odmowy 400/409 z polskim zdaniem: te same godziny
  co teraz, ponad 24 h, nachodzi na inną opublikowaną zmianę tej osoby (w każdym lokalu firmy, z jej zatwierdzonymi
  godzinami), szkic zamiast grafiku opublikowanego, pracownik: zmiana sprzed ponad 14 dni albo nie jego.
- Endpointy: `POST /me/hours-changes` (`report_my_hours`: assignment_id, start_time, end_time, reason, opcjonalnie
  request_id wiadomości czatu), `POST /hours-changes/{id}/cancel` (`cancel_my_hours_change`),
  `GET /manager/hours-changes?company_id=` (`manager_hours_changes`: czekające we wszystkich moich lokalach i
  rozstrzygnięte z 14 dni, `waiting` do licznika w menu), `POST /hours-changes/{id}/approve` i `/reject`,
  `POST /assignments/{assignment_id}/hours` (`set_shift_hours`: kierownik sam; godziny jak w grafiku wracają do
  planu). Kierownik musi prowadzić lokal zmiany (403), firma tylko do odczytu daje 402, obca firma 404.
- Powiadomienia: `hours_reported` (kierownicy lokalu, link „Godziny”), `hours_approved`, `hours_rejected`,
  `hours_set`, `hours_lost` (pracownik, link „Mój grafik”). Osoba traci opublikowaną zmianę: `editing.publish` woła
  `worktime.services.refresh_after_publish(version)`, a zmiany w miejscu (`marketplace._transfer`: oddanie,
  `manager_reassign`, `manager_swap`; `editing.take_off_published`) wołają `person_left_shift`. Czekające
  zgłoszenie i zatwierdzone godziny dostają status `expired` na stałe (nie wracają ze zmianą, więc nic nie liczy się
  dwa razy), a osoba dostaje `hours_lost` (`approved` w payloadzie). Zatwierdzone godziny, na które nachodzi zmiana
  dana osobie później, też wygasają (`overlap` w payloadzie): po publikacji poprawki i po zmianie w miejscu
  (`person_got_shift`); `marketplace.check_assignment` i `swap_problems` dopisują wtedy wcześniej problem z
  `worktime.hours_conflicts` (kierownik może wymusić).
- Recenzja Piotra (21.11): `SetHoursIn.employee_id` (wymagane; inna osoba na zmianie pod blokadą wiersza = 409);
  przywrócenie planu przechodzi kontrolę kolizji; plan asystenta zapisuje przy każdej zmianie godzin `seen`
  (godziny, które się liczą, i id czekającego zgłoszenia), a `set_hours(..., seen=)` daje 409, gdy coś się zmieniło;
  `resolve` zwraca UTC (limit 24 h liczy prawdziwy czas przy zmianie czasu); sumy (raport, CSV, „Mój grafik”) dodają
  sekundy i zaokrąglają raz (`Worked.seconds`); `/me/schedule` liczy też miesiące z `recent`;
  `GET /locations/{id}/handover-shifts?month=RRRR-MM` (cały miesiąc, `apps.core.months.month_range`) dla wyboru
  miesiąca w „Zmień godziny sam”; „Wychodzę teraz” czyta zegar w chwili kliknięcia, w czasie lokalu (przesunięcie z
  `start_at`); zmiana, która skończyła się przy otwartym ekranie, od razu trafia do „Minionych zmian”.
- „Nadgodziny” to godziny ponad grafik, nie nadgodziny z Kodeksu pracy: zdanie pod tabelą ekranu „Godziny” (tylko
  gdy są kolumny nadgodzin) i kolumna CSV „Nadgodziny (ponad grafik)”.
- Asystent pracownika: `EmployeeReply.hours_changes` (0–3: data, od, do, powód; same napisy, bez typów „albo”;
  pusty początek albo koniec, także null od modelu, znaczy „bez zmian”, czyli godzinę, która liczy się teraz).
  Kontekst ma linię „Teraz: GG:MM (czas lokalu)” do „wychodzę teraz”.
  Serwer znajduje opublikowaną zmianę osoby tego dnia (przy dwóch – tę, która nachodzi na podane godziny) i
  sprawdza ją tak jak endpoint; propozycja trafia do `TextRequest.hours_reports`, a czego nie da się zgłosić,
  dopisuje zdanie do odpowiedzi. `MyRequestOut.hours_reports` ma `sent_status` (stan zgłoszenia utworzonego z tej
  wiadomości); czat pokazuje przycisk „Wyślij kierownikowi”, który woła `POST /me/hours-changes` z `request_id`.
  Wiadomość tylko o godzinach kończy się statusem `answered` i nie jest prośbą do generatora. Narzędzie
  `my_schedule` ma też `recent` i godziny naprawdę.
- Asystent kierownika: `CommandPlan.hours_changes` (osoba, data, od, do, powód) i `hours_decisions` (numer
  zgłoszenia z listy „Zgłoszenia innych godzin czekające na decyzję” w kontekście, approve; `pending_hours` liczy je
  raz na polecenie). `check_plan` sprawdza akcje tak jak endpointy i zapisuje opisy aplikacji („Zatwierdzę
  zgłoszenie: Anna Nowak, pt. 20.11, 06:00–15:00 zamiast 06:00–14:00 (nadgodziny: +1 h)”, „Zmienię godziny: Ewa Nowak, …”, „Przywrócę godziny z grafiku: …”; zawsze pełne imię i nazwisko);
  te same godziny co teraz trafiają do „To już jest ustawione”, błędna część blokuje cały plan. `apply_command`
  wykonuje je przez `worktime.services` (najpierw decyzje, potem zmiany) w tej samej transakcji: gdy coś się
  zmieniło od przygotowania planu, nic się nie zapisuje (409 „… Nic z tego planu się nie zapisało.”). Plan, który
  zmienia tylko godziny, nie wymaga otwartego zestawu ustaleń, więc działa też po publikacji okresu
  (`AssistantCommandOut.has_hours`, `hours_only`). Nowe narzędzie `manager_hours_changes`. Na OpenRouter schematy
  odpowiedzi powstają z modeli (`answer_schema`), na Claude zostają w limicie API (test).
- UI pracownika: „Zgłoś inne godziny” (`features/schedule/HoursSheet.tsx`, rachunek godzin w `hours.ts`), status
  zgłoszenia przy zmianie, zwijana sekcja „Minione zmiany”. UI kierownika: ekran „Godziny” ma „Zgłoszone godziny”
  (Zatwierdź / Odrzuć), kolumnę zmian godzin i „Zmień godziny sam” (`features/manager/WorkedHours.tsx`), licznik
  czekających w menu; karta zmiany opublikowanego grafiku ma „Godziny pracy” z „Zmień godziny”, a siatka ikonę
  zegara przy innych godzinach (szara) i czekającym zgłoszeniu (pomarańczowa). Czat pracownika pokazuje
  przygotowane zgłoszenia (`features/availability/HoursProposals.tsx`) z „Wyślij kierownikowi” i stanem po wysłaniu.
- Założenia: okno 14 dni wstecz dla pracownika (jak „Zmień obsadę”); zgłoszenie przyszłej zmiany jest dozwolone
  (np. wiadomo, że trzeba wyjść wcześniej), ale zmienia tylko liczenie godzin, nie plan; nadgodziny to po prostu
  godziny ponad grafik (bez Kodeksu pracy, jak w sekcji 17).
- Poprawki po teście na produkcji (21.11, `testy-asystenta/nadgodziny-produkcja-2026-11-21.md`): instrukcje modelu
  zabraniają numerów zgłoszeń w odpowiedzi (kierownik ich nie widzi) i słów „godziny nadliczbowe”, podają nazwy
  „zgłoszenie nadgodzin” / „zgłoszenie wcześniejszego wyjścia”, każą pisać kierownikowi w czasie przyszłym przed
  „Zatwierdź zmiany”, a przy osobie bez zmiany tego dnia odsyłają do „Popraw grafik” albo „Zmień obsadę sam”
  („Zmień godziny sam” działa tylko na zmianach z grafiku). Notka `HOURS_NOTE` („zapiszę od razu po
  zatwierdzeniu…”) znika z polecenia, gdy kierownik je zatwierdzi albo odrzuci (`api._notes`).
- Powtórka testu po wdrożeniu (21.11): „Celina wyszła dziś o 12” dostało „To już jest ustawione”, choć godziny
  wróciły do planu poza czatem. Model wziął stan z historii. Nagłówek historii kierownika
  (`context.command_history`) i wspólne zasady mówią teraz, że historia to stan z chwili tamtych wiadomości, a
  kierownik ma zawsze dostać `hours_changes`, gdy podaje godziny: to, czy nic się nie zmienia, ocenia serwer
  (`check_set`, „To już jest ustawione”).

<a id="s32"></a>

## 32. Mniej napisów (22.11.2026)

Decyzja Piotra: bez stałych podpowiedzi, które powtarzają to, co widać na ekranie. Usunięte: notka "Asystent może się
pomylić…" w obu czatach; w "Grafiku" zdanie przy opublikowanej wersji, instrukcja przeciągania przy szkicu, ramka
"Chcesz coś zmienić…" i "Grafik układasz sam, kiedy chcesz."; w oknie publikowania zdanie o powiadomieniach tylko w
aplikacji; drugie zdania podtytułów "Oddane zmiany" i "Godziny w miesiącu"; "Dalsze dni pokażemy…" w "Moim grafiku";
"Po wpisaniu szóstej cyfry…" przy logowaniu; odsyłacz do powodów w arkuszu zmiany bez kandydatów. W "Zasadach" pod
nagłówkiem zostaje "Im wyżej, tym ważniejsza zasada." i notka o Kodeksie pracy, reszta jest pod przyciskiem "i".

<a id="s33"></a>

## 33. Usuwanie grafiku: szkic i opublikowany

Prośby Piotra z 22.11.2026 (szkic) i 28.12.2026 (opublikowany grafik i ułożenie nowego). Zasada: kosz usuwa jedną
rzecz, wersję na ekranie, nigdy kilka naraz.

- `DELETE /versions/{id}` (`delete_schedule_version`, logika w `editing.delete_version`): kierownik lokalu,
  `require_writable`. Opublikowaną wersję usuwa tylko `?published=true`, czyli gdy ekran pokazywał ją jako opublikowaną.
  Inny stan niż na ekranie to 409, więc „Usuń szkic” w starej karcie nie skasuje grafiku, który ktoś w tym czasie
  opublikował. Bieżący szkic i opublikowany grafik dają 409 także w trakcie układania tego okresu.
- **Starsza wersja** z historii (także kiedyś opublikowana) znika, a bieżący grafik zostaje bez zmian.
- **Co jest bieżące potem** (`editing._settle`): najnowsza zostająca wersja. Zastąpiona (`superseded`) wraca do `draft`
  z pustym `published_at`, także gdy była kiedyś opublikowana, bo nikt jej już nie widzi i sama się nie publikuje.
  Bez szkicu i bez opublikowanego grafiku okres wraca do `collecting` (pracownicy znów zmieniają dyspozycje).
- **Opublikowany grafik** (`editing._withdraw`, `what_goes`):
  - Nikt jeszcze nie pracował: znika cała wersja. Zaczęta zmiana bez osoby niczego nie trzyma.
  - Ktoś już pracował: wersja zostaje `published` tylko ze zmianami, które się zaczęły, bo z niej liczą się godziny
    i wypłata, a generator zamraża je jak zawsze (`Problem.started`). Okres przestaje być `published`
    (`collecting` albo `draft`). **Opublikowana wersja w nieopublikowanym okresie znaczy więc „usunięty, zostały
    zaczęte zmiany”**: takiego okresu nie liczą „Wolne” w „Mój grafik”, podgląd skutków zasad ani panel zespołu.
  - Zaczęły się wszystkie zmiany: 409, a usuwania nie ma na ekranie. `VersionOut.deletes` mówi ekranowi, co zniknie
    (`everything`, `not_started`, `nothing`).
  - Zapisuje `AssignmentEvent` (osoba → nikt, `manual`) za każdą usuniętą zmianę z osobą. Oddania i zgłoszenia idą
    kaskadą; oddanie, wzięcie albo decyzja wysłane w tej samej chwili dostają 409 (`marketplace.services._still_there`).
    Inne godziny usuniętych zmian wygasają (`worktime.services.shifts_deleted`, `hours_lost`), a zaczętych zostają.
  - `schedule_deleted` dostają wszyscy, którzy widzieli grafik (osoby ze zmianą i pracownicy lokalu), oraz chętni na
    oddane zmiany z innych lokali. Otwiera „Mój grafik”.
  - Ustalenia z rozmowy z asystentem, zużyte przy publikacji, wracają (`agreements.reopen`) i liczą się do nowego
    grafiku. Jego publikacja mówi „Jest nowy grafik”, nie „poprawiony”.
- Ekran: w „Więcej” na karcie grafiku „Usuń szkic”, „Usuń grafik” albo „Usuń wersję”.
  `ConfirmSheet` mówi, co zniknie, co zobaczą pracownicy i która wersja zostaje. Po usunięciu grafiku z zaczętymi
  zmianami „Grafik” pokazuje je jako „Usunięty”, bez ocen i zasad, z przyciskiem „Ułóż ponownie”.
- `DELETE /periods/{id}` (sekcja 25) działa też po usunięciu opublikowanego grafiku, o ile nikt w nim nie pracował.

Założenia: usunięcie nie cofa tego, co poprawki zrobiły poza samym grafikiem: obsada dnia z „Dodaj miejsce” / „Usuń
miejsce” (to ustawienie lokalu) i zdjęcie osoby z opublikowanego grafiku innego lokalu po potwierdzonym konflikcie
zostają.

<a id="s34"></a>

## 34. Asystent pracownika dopytuje (22.11.2026)

Prośba Piotra (spec.md, „Asystent pracownika dopytuje”): zamiast od razu oddawać kierownikowi niepewną prośbę,
asystent dopytuje pracownika (od 22.11.2026 najwyżej trzy razy z rzędu, decyzja Piotra; wcześniej raz).

- `llm.EmployeeReply.question` (jedno pytanie albo null) i `answers_question` (numer czekającego pytania z
  kontekstu, na które odpowiada ta wiadomość, albo null). Oba mają wartości domyślne, więc działają tak samo na OpenRouter (argumenty `final_answer`) i na
  Claude (`output_config.format`).
- `TextRequest.question`: pytanie przy wiadomości, która ma status `answered` (nic z niej nie trafia do generatora,
  kierownika ani limitu próśb). `TextRequest.answer_to`: wiadomość, na której pytanie odpowiada ta.
- `services.waiting_questions(row)`: czekające pytania to pytania bez odpowiedzi przy wiadomościach tej osoby z tej
  samej rozmowy (okres albo miesiąc), które asystent pamięta (`context.MAX_CONVERSATION` = 10). Kontekst dostaje je
  z numerami, wiadomością i pytaniem (`context.open_questions`); `conversation` pokazuje też pytania z historii.
  Numer spoza listy znaczy „nowa wiadomość”.
- `_checked_reply`: pytanie modelu (albo pytanie aplikacji o imię kilku osób, `_namesake_question`) daje `answered`
  z pytaniem i bez interpretacji, nawet gdy model podał też preferencje. Odpowiedź (`answers_question` przy otwartym
  pytaniu) dostaje `answer_to` i przechodzi zwykłe sprawdzenie. Odpowiedź może dostać kolejne pytanie (znów
  `answered` z pytaniem i `answer_to`): `services.exchange(row)` idzie po `answer_to` i daje wiadomości z pytaniami
  tej prośby, a `MAX_QUESTIONS = 3` ogranicza je do trzech z rzędu. Czwarte pytanie zamiast odczytu daje
  `needs_manager` / `unsure` z powodem „za dużo pytań” (wcześniej „drugie pytanie” już przy drugim).
  `context.open_questions` podaje przy czekającym pytaniu wcześniejsze wiadomości i pytania (`earlier`) oraz
  `questions_in_a_row`. API: `MyRequestOut.exchange` i `ManagerRequestOut.exchange` (wszystkie wcześniejsze
  wiadomości z pytaniami, od najstarszej; `asked` zostaje = ostatnia z nich). Karta kierownika: „Wcześniej: …”, potem
  „Potem: …” przy kolejnych. `assistant_misses` łączy całą wymianę.
- Pytania aplikacji (dopisane 22.11.2026, gdy wiadomość nie odpowiada na pytanie): `_unknown_name_question` przy
  `unikaj_osoby` / `preferuj_osobe` bez osoby albo z osobą spoza listy (podobne imiona = te same dwie pierwsze
  litery, najwyżej 4) i przy zmianie spoza listy (lista zmian lokalu); `CONFIRM_QUESTION` („Czy dobrze rozumiem:
  <opis>? …”), gdy któraś preferencja ma pewność poniżej `ASSISTANT_MIN_CONFIDENCE` (`_checked_preference` zwraca
  wtedy dane i powód). `assistant_answer.why` mówi, czemu aplikacja zapytała („osoba lub zmiana”, „pewność 0.40”).
  W odpowiedzi na pytanie pyta tak samo, dopóki pytań z rzędu jest mniej niż `MAX_QUESTIONS`. Wyjątek:
  `services.confirmed(answered, text)` = odpowiedź na „Czy dobrze rozumiem…” to samo „tak” (słowa z `YES_WORDS`, w tym
  któreś z `YES_STARTERS`); wtedy `_checked_preferences(sure=True)` pomija wątpliwość i zapisuje odczyt.
- API: `MyRequestOut.question` (tylko przy `answered`), `ManagerRequestOut.asked` (`text`, `question` wiadomości,
  na którą odpowiada prośba). Nowa treść prośby („Popraw”) czyści pytanie. `assistant_misses` pokazuje odpowiedź
  razem z pierwszą wiadomością i pytaniem.
- Czat pracownika: pytanie pogrubione pod odpowiedzią, etykieta „Asystent dopytuje” (na stronie już bez niej, sekcja 108), pod najnowszym „Odpowiedz niżej.
  Do tego czasu niczego nie zapisuję.”, pole pisania „Odpowiedz asystentowi…”. `MyRequestOut.waiting` (pytanie bez
  odpowiedzi) i `can_answer` (po niej mniej niż 10 wiadomości tej rozmowy): okienko „Twoje prośby” wypisuje takie
  wiadomości osobno („Nie jest zapisana. Asystent pyta: …”) z „Odpowiedz” przy `can_answer`, inaczej „Napisz ją od
  nowa”, i „Niech przeczyta kierownik”. Karta prośby u kierownika: „Wcześniej: „…” Asystent
  zapytał: „…””.

Założenia: pytanie czeka, dopóki asystent je pamięta (10 wiadomości; decyzja Piotra z 22.11.2026, wcześniej tylko
na następną wiadomość). Potem pierwsza wiadomość zostaje niezapisana, ale „Twoje prośby” pokazują ją jako czekającą
(można ją napisać od nowa albo przekazać kierownikowi). Zgłoszenia innych godzin z
wiadomości z pytaniem pokazują się jak dotąd, bo i tak wysyła je dopiero pracownik.

<a id="s35"></a>

## 35. Wypłata przy godzinach (22.11.2026)

Prośby Piotra (spec.md, „Oczekiwana wypłata”): przy godzinach pracownik widzi wypłatę, a kierownik sumy do wypłaty;
stawka zmienia się „od dnia”; stawka zależy od stanowiska, pory dnia i doświadczenia na stanowisku; bez słowa
„szacunek”, bo to dokładne wyliczenie.

Research (22.11.2026, strony pomocy):
- Kadromierz: domyślna stawka godzinowa stanowiska i indywidualna stawka pracownika na stanowisku („jeśli … pracownicy
  … posiadają np. inny staż pracy”); historia stawek w kontraktach z datą rozpoczęcia, poprzedni kontrakt kończy się
  sam. Strony o stanowiskach, profilu i kontraktach nie opisują dodatków za porę dnia.
- 7shifts: stawka na rolę u pracownika, zmiana z datą obowiązywania (z góry albo do 30 dni wstecz); rozliczone wypłaty
  się nie zmieniają. Deputy: rekordy płacy z datą początku, koszt liczony według dnia zmiany, awans za staż to nowy
  rekord od dnia (ręcznie); reguła za godziny poza zwykłymi liczy tylko część zmiany w oknie. Planday: dodatki w kwocie
  albo procencie za porę dnia, dni tygodnia i święta, z okresem obowiązywania, dla grup pracowników; dodatek za staż
  jako kwota miesięczna. Sling: stawka stanowiska, indywidualna stawka osoby na stanowisku wygrywa.
- Wniosek: stawki od dnia na stanowisku i na osobie na stanowisku (jak Kadromierz), dodatki za porę dnia i dni
  tygodnia w złotych albo procentach, z datami (jak Planday i Deputy), staż przez własną stawkę od dnia (nikt z nich
  nie podnosi stawki sam; stopień doświadczenia w Grafikomacie nie ma daty, więc nie zmienia stawki).

Model: aplikacja `apps/pay` (migracja `pay.0001`; staffing bez pól stawek).
- `PositionRate` (stanowisko, `valid_from`, `hourly_rate`) i `PersonalRate` (osoba, stanowisko, `valid_from`,
  `hourly_rate`): kroki stawki. `valid_from` = null to „od początku” (pierwsza stawka), jeden krok na dzień
  (`nulls_distinct=False`). Krok bez kwoty znaczy od tego dnia „bez stawki” (stanowisko) albo „stawka stanowiska”
  (osoba). Stawka zmiany: ostatni krok osoby na stanowisku zmiany z `valid_from` ≤ `Shift.date`, gdy ma kwotę, inaczej
  ostatni taki krok stanowiska, inaczej brak.
- `PaySupplement` (lokal, nazwa, `start_time`–`end_time`: koniec ≤ początek = przez północ, równe = cała doba,
  `weekdays` jako maska bitów 0 = poniedziałek, `kind` `amount` zł/h albo `percent` stawki zmiany, `value`,
  `positions` puste = wszystkie, `valid_from`/`valid_until` null = bez granicy). Dodatek liczy sekundy części zmiany
  (z `worked_hours`) w oknach dnia w strefie lokalu; dzień tygodnia to dzień początku okna, ważność według dnia zmiany.
  Dodatki się sumują i dotyczą tylko godzin ze stawką.
- Liczenie: `apps/pay/services.py`: `PayRules(assignments)` czyta stawki i dodatki raz (potrzebuje
  `shift__location`), `rate(assignment)` i `supplement(assignment, start_at, end_at, rate)`; `Pay` dodaje kwoty w `Decimal` i zaokrągla
  do grosza raz na końcu (ROUND_HALF_UP), osobno sumę i „w tym dodatki”. Godziny bez stawki idą osobno
  (`unpriced_hours`), nigdy jako 0 zł. Suma raportu to suma zaokrąglonych kwot osób.
- API (tylko kierownik lokalu; zapis także `require_writable`): `GET /locations/{id}/pay-settings` (stanowiska z
  krokami i dodatki), `POST /positions/{id}/rates` i `DELETE /position-rates/{id}`, `GET /locations/{id}/personal-rates`,
  `POST /employees/{id}/rates` (stanowisko osoby w tym lokalu, inaczej 400) i `DELETE /personal-rates/{id}`,
  `POST /locations/{id}/supplements`, `PATCH /supplements/{id}` (zmiana kwoty, godzin, dni albo stanowisk od dnia
  `change_from`: dodatek do dnia przed zostaje, od tego dnia jest nowy; sama nazwa zmienia się w miejscu) i
  `DELETE /supplements/{id}?end_from=` (kończy dodatek dzień wcześniej; dodatek zaczęty od tego dnia albo później
  znika). Zapis kroku z tym samym dniem go zastępuje. Kwoty to liczby (złote), stawka spoza 0,01–10 000 zł, dodatek
  spoza 0,01–10 000 zł albo 1–1000% daje 400 z polskim zdaniem. `MonthHoursOut`, `EmployeeHoursOut` i `HoursReportOut`
  mają `pay`, `supplements_pay` i `unpriced_hours`; CSV ma „Wypłata brutto, zł”, „W tym dodatki, zł” i „Godziny bez
  stawki” przed „Uwagi”. `pay` = null, gdy żadna godzina nie miała stawki.
- Własne stawki nie znikają, gdy osoba traci stanowisko albo odchodzi: dawne zmiany liczą się dalej. Stanowisko
  usunięte całkiem (bez zmian w grafikach) zabiera kroki kaskadą.
- UI (od 25.11.2026 stawki w panelu „Stanowiska i stawki”, a dodatki w „Dodatki do stawek” zaraz pod nim, sekcja 42):
  ustawienia lokalu, sekcja „Stawki i dodatki”: przy każdym stanowisku stawka dziś i zaplanowana zmiana, „Zmień
  stawkę” z polem „Od dnia” (domyślnie dziś; pierwsza stawka stanowiska bez daty, własna stawka osoby zawsze z datą),
  lista kroków w zwijanej części z „Usuń” (krok sprzed bieżącego miesiąca pyta najpierw, a dzień w minionym miesiącu
  pokazuje „To zmieni wypłatę za minione miesiące.”, też przy dodatkach); dodatki z formularzem (nazwa, od–do albo cała
  doba, dni, zł/h albo %, stanowiska) i „Zakończ od dnia”. Formularz pracownika: zwijane „Stawki” z tym samym edytorem
  kroków dla każdego zaznaczonego stanowiska. „Mój grafik”: „Wypłata brutto” i „w tym dodatki” w ramce miesiąca.
  „Godziny”: kolumna „Wypłata brutto”, suma w stopce, w trwającym miesiącu zdanie, że kwota obejmuje zmiany, które
  dopiero będą, a przy osobie z innymi lokalami „bez innych lokali” pod kwotą. Kwoty `lib/money.ts` (`Intl.NumberFormat`
  pl-PL, PLN).
- Asystent: od 23.11.2026 (Piotr: asystent ma liczyć zarobki, RODO później) kwoty trafiają do modelu, sekcja 41.
- Dane przykładowe (`seed_demo`) mają stawki stanowisk i dodatek nocny w piekarniach; firmy testowe
  (`seed_test_data`) nie, żeby było widać stan bez stawek.

Założenia: kwota jest brutto, bez podatku, składek i premii (aplikacja nie zna umowy, sekcja 17), bo stawkę za godzinę
zwykle podaje się brutto. Pracownik widzi wypłatę za cały miesiąc z opublikowanych zmian, także przyszłych, bo o to
chodzi w „oczekiwanej” wypłacie. Dodatku za święto nie ma, bo aplikacja nie zna kalendarza świąt. Każdy kierownik
lokalu widzi i ustawia stawki tego lokalu.
Do sprawdzenia w pilotażu (uwagi Prelinta do #66): czy pracownicy czytają kwotę za cały miesiąc jako pewną wypłatę,
choć część zmian jest jeszcze przed nimi; czy właściciele chcą, żeby stawki widział tylko właściciel, a nie każdy
kierownik lokalu (jeśli odpowiedzi będą różne, najpierw przełącznik w lokalu); czy kierownicy chcą zamknąć minione
miesiące zamiast samego ostrzeżenia; czy zmiana stopnia doświadczenia ma proponować nową stawkę; czy dodatek za święto
jest potrzebny od razu.

<a id="s36"></a>

## 36. Inny grafik na prośbę kierownika (22.11.2026)

Prośba Piotra (spec.md, „Inny grafik na prośbę kierownika”): gdy ułożony grafik nie pasuje kierownikowi, da się
ułożyć nowy, wyraźnie inny, także według jego prośby w czacie. Wcześniej „Ułóż od nowa” przy tych samych ustawieniach
dawało prawie ten sam grafik (kara stabilności liczy się tylko względem opublikowanej wersji).

- Silnik: `solve(..., diversity_from=[...], min_difference=...)` nie dodaje już twardego ograniczenia w całym modelu.
  Dla każdego wcześniejszego grafiku `_Builder._diversity` liczy, ile jego osobozmian nowy grafik zatrzymuje ponad
  dozwolone `(1 − min_difference)` (zmienna `shortfall`). `solve` ma wtedy fazę między dziurami a karą: przy
  `holes ≤ best` minimalizuje sumę `shortfall` (najwyżej `DIFFERENCE_SHARE` = 20 % limitu czasu, z podpowiedzią z
  fazy 1), potem utrwala ją ograniczeniem i minimalizuje karę jak zawsze. Nigdy więcej dziur i nigdy sprzeczność.
  Osobozmiana = osoba na zmianie danego dnia i stanowiska, bez numeru miejsca (`_shift_of`), więc zamiana dwóch osób
  miejscami nie jest różnicą. Nie liczą się miejsca przypięte, minione dni ani osoba przypięta na innym miejscu tej
  samej zmiany (`_compared`). `changed_shifts(problem, previous, schedule)` zwraca (zmienione, porównane) tą samą
  miarą.
- `GenerationRun.different` (migracja 0011). `POST /periods/generate` przyjmuje `different: true`;
  `GenerationRunOut.different`. `run_generation` przy `different` czyta wszystkie wersje okresu (najnowsze
  `COMPARED_VERSIONS` = 100, jednym zapytaniem, `_earlier_versions`), woła solver z `min_difference=DIFFERENT_SHARE`
  (0,3) i dopisuje do `scores.notes` nowego szkicu zdanie z `_difference_notes`: różnica względem najnowszej, potem
  „Od starszych wersji też różni się co najmniej co trzecią zmianą.” albo wersja, od której różni się najmniej; gdy
  próg nie został osiągnięty, także „Bardziej się nie dało…”; gdy `manager_rules` albo `employee_requests` wyszły
  niżej niż w najnowszej wersji, „Słabiej niż w wersji N: …”.
- Powrót do starszego szkicu: `editing.restore_version(version, user)` kopiuje wersję (zmiany, osoby, przypięcia,
  ręczne poprawki, uwagi) jako nowy szkic o kolejnym numerze z `ScheduleVersion.restored_from` = numer źródła
  (migracja 0012), poprzedni szkic staje się historią, ocena liczy się od nowa. 409, gdy wersja była opublikowana,
  jest najnowsza, powstała przed ostatnią publikacją albo okres się układa. `POST /versions/{id}/restore`
  (`restore_version`, 201 `VersionSummaryOut`); `VersionOut.restorable`, `VersionSummaryOut.restored_from`. Ekran:
  „Wróć do tej wersji” przy starszej wersji, lista „Wersje” pisze „jak wersja 5”. Wspólne kopiowanie z
  `start_draft` w `_copy_version`.
- Ekran „Grafik”: „Ułóż inaczej” w menu „Ułóż ponownie” albo „Więcej” (`useArrangeWays`, [109](#s109)), gdy okres ma
  wersję. Arkusz „Ułożyć inny grafik?” mówi o co trzeciej zmianie, ostrzega o ręcznych poprawkach jak zwykle, mówi o
  koszu i ma „Napisz asystentowi, co ma być inaczej” (`openChat` z okresem i tekstem „Ułóż inny grafik, żeby ”).
- Asystent: `llm.CommandPlan.arrange` (`no` / `again` / `different`, domyślnie `no`), opis w `COMMAND_SYSTEM`
  (punkt 4) i w przewodniku kierownika. `services._checked_arrange` w `check_plan`: tylko okres ustaleń, który ma
  wersję, lokal nie w archiwum, bez trwającego układania; inaczej uwaga i cały plan zablokowany (od 24.12.2026 okres
  bez wersji nie blokuje reszty planu, sekcja 59). Plan dostaje
  `arrange = {period_id, different}`, ostatni punkt „Po zatwierdzeniu ułożę nowy grafik na okres …, wyraźnie inny
  niż obecny.” / „… ułożę grafik na okres … od nowa.” i uwagę o przypięciach, ręcznych poprawkach i koszu.
  `has_changes` liczy `arranges(plan)`. `apply_command` po ustaleniach i godzinach woła `_apply_arrange` →
  `request_generation` w tej samej transakcji; błąd (trwające układanie 409, okres opublikowany) cofa
  cały plan z dopiskiem „Nic z tego planu się nie zapisało.”. `AssistantCommand.generation_run` (migracja assistant
  0004); `AssistantCommandOut.arranges`, `changes_agreements`, `run_id`. Czat po zatwierdzeniu pokazuje
  `RunProgress` (postęp, „Anuluj”, „Zobacz szkic”).

Piotr (22.11.2026): 30 % zostaje; „Ułóż inaczej” ma dawać ciągle nowe grafiki (kierownik klika do skutku), więc
porównanie obejmuje wszystkie wersje zamiast trzech, a wszystkie szkice zostają i da się do nich wrócić.
Założenia: pierwszy grafik okresu
asystent układa od 29.12.2026 z tymi samymi ostrzeżeniami co przycisk ([80](#s80)). Okres
opublikowany zamyka ustalenia, więc z czatu da się układać tylko przed publikacją; przycisk „Ułóż inaczej” działa
też przy poprawkach opublikowanego grafiku (tak jak „Ułóż od nowa”), a odmowa czatu go wskazuje
(`ARRANGE_PUBLISHED`), arkusz nie pokazuje wtedy „Napisz asystentowi”. Linia planu nie podaje numeru wersji, bo do
zatwierdzenia mogła powstać nowsza; numer podaje uwaga w nowym szkicu.

Limit ułożeń (Piotr, 22.11.2026: „Bez limitu ułożeń”): najpierw domyślnie wyłączony, tego samego dnia usunięty
z kodu (sekcja 39).

<a id="s37"></a>

## 37. Prośby na stałe (22.11.2026)

Prośba Piotra (spec.md, „Prośby na stałe”): prośba pracownika może obowiązywać we wszystkich kolejnych okresach.

- `TextRequest.lasting`: prośba liczy się w swoim okresie (miesiącu) i w każdym okresie, który zaczyna się
  później, w lokalach, w których osoba pracuje. `TextRequest.ends_from`: pierwszy dzień okresu (miesiąca), od którego
  zakończona prośba się nie liczy; okres się liczy, gdy jego początek jest wcześniej. `ended_by`: kto zakończył
  (pracownik albo kierownik). `ends_from` tylko przy `lasting` (ograniczenie w bazie).
- `TextRequest.lasting_from(day)`: prośby na stałe (zrozumiane albo zostawione kierownikowi) napisane na okres lub
  miesiąc zaczynający się najpóźniej `day` i niezakończone przed nim; `ended=True` daje zakończone dokładnie od `day`
  (zostają na liście tego okresu jako zakończone). `for_periods` dokłada je dla osób, które pracują w lokalu okresu.
  `is_own(periods | month)` odróżnia prośbę napisaną na ten okres od przeniesionej z wcześniejszego.
- Generator (`problem_builder.requests`): prośba na stałe ma `location=None` (dotyczy osoby, jak prośba na miesiąc).
  W przeniesionej liczą się tylko części z `lasting` (każda część interpretacji ma ten klucz; konkretne daty nigdy
  nie są na stałe, a dni spoza okresu i tak odpadają).
- Asystent: `llm.Preference.lasting` (domyślnie false, więc działa tak samo przez OpenRouter i Claude); prompt mówi,
  że życzenie ogólne bez dat jest na stałe, a z datami, „w tym miesiącu” albo z chwilowym powodem tylko na ten okres;
  przy „na razie” bez końca asystent pyta. `_checked_preference` zapisuje `lasting` przy części (false przy datach),
  wiadomość jest na stałe, gdy którakolwiek część jest. `context.prior_requests` dokłada prośby na stałe
  z wcześniejszych miesięcy, a `request_history` oznacza je `from_earlier_month`; korekta takiej prośby
  (`replaces_request`) nie zastępuje jej, tylko kończy od okresu nowej wiadomości (`ends_from`, `ended_by` =
  pracownik; prośba tylko na ten okres robi przerwę, sekcja 63) i łączy przez `supersedes`. Nowa treść czytana od nowa ustawia `lasting` z odczytu; odpowiedź
  i odrzucenie nie są na stałe.
- API pracownika: `MyRequestOut.lasting`, `can_last` (zapisana i nie tylko o konkretnych dniach), `carried_from`
  (pierwszy dzień okresu/miesiąca, na który ją napisano, gdy jest z wcześniejszego), `ends_from`, `ended_by`
  (`employee`/`manager`), `ended` (zakończona dokładnie od okresu na ekranie). `GET /me/requests` dla okresu albo
  miesiąca zwraca też przeniesione i zakończone tam prośby. `PATCH /me/requests/{id}` z `lasting` (tylko w otwartym
  okresie prośby, 409 przy samych datach) zaczyna od nowa: czyści zakończenie. `POST /me/requests/{id}/end`
  (`company_id`, `period_id` albo `month`, `ended`): okres musi zbierać dyspozycje, a miesiąc nie może minąć;
  „Przywróć” tylko własne zakończenie dokładnie od tego okresu.
- API kierownika: `ManagerRequestOut.lasting`, `carried_from`, `ended`, `ended_by`; lista okresu ma też prośby
  zakończone od niego. `POST /periods/{id}/requests/{rid}/end` (`ended`): tylko prośba na stałe z wcześniejszego
  okresu; zakończenie wysyła pracownikowi powiadomienie `request_ended`, a przywrócić można tylko zakończenie
  kierownika.
- Ekrany: w „Twoich prośbach” pod zapisaną prośbą przyciski „Tylko w grudniu” (albo dni okresu) i „Na stałe”
  (też pod odczytem w czacie, który mówi „także w kolejnych miesiącach”); przeniesione prośby w osobnej liście:
  „Na stałe od grudnia.” z „Zakończ” → „Zakończyć od stycznia?” → „Tak, zakończ”; zakończone: „Zakończona: nie
  obowiązuje od stycznia.” z „Przywróć” albo „Zakończył ją kierownik.”. Czat miesiąca nie pokazuje przeniesionych
  próśb. Karta prośby u kierownika: znacznik „Na stałe” / „Na stałe od grudnia”, „Zakończ od tego okresu” obok
  „Odrzuć prośbę”; zakończona: przerywana ramka, „Zakończona”, kto zakończył i „Przywróć prośbę”.

Założenia: domyślnie na stałe jest każda prośba bez dat, bo pracownik rzadko dopisuje „zawsze”, a wybór widać
i zmienia się jednym stuknięciem. Kierownik nie może zakończyć prośby w okresie, na który ją napisano (tam ją
odrzuca); odrzucenie i ważność są wspólne dla wszystkich okresów prośby. Zakończenie zawsze od początku okresu
(miesiąca) na ekranie. Prośby napisane przed zmianą zostają tylko na swój okres.

<a id="s38"></a>

## 38. Koszty asystenta (22.11.2026)

Prośba Piotra (spec.md, „Koszty asystenta”): ile kosztuje OpenRouter na konto i na lokal, a u kierownika osobno
rozmowy z asystentem i układanie grafiku.

- Model językowy wołają tylko `llm.read_request` (wiadomość pracownika, `TextRequest`) i `llm.plan_command` (wiadomość
  kierownika, `AssistantCommand`). Generator (`apps/scheduling/generation.py`, CP-SAT) nie woła żadnego API, więc jego
  „koszt” to liczba uruchomień i czas solvera z `GenerationRun` (`time_ms`, `requested_by`, lokal albo grupa).
- `llm.Usage`: backend, model, dostawcy, liczba zapytań (rund), tokeny wejścia i wyjścia, koszt w USD (`Decimal`;
  na OpenRouter suma `usage.cost` z każdej rundy, przy Claude `None`, bo API nie podaje ceny), czas i `failed`.
  `_converse` zbiera ją dla jednej odpowiedzi i dodaje do tej, którą podał `with llm.tracking(usage)` (zmienna
  kontekstu), także gdy odpowiedź kończy się `AssistantError`: rundy przed błędem też kosztowały. Linia w logu
  workera zostaje bez zmian.
- `AssistantUsage` (migracja assistant 0005, firma jak każdy model firmy): `kind` (`employee`/`manager`), `location`
  i `user` (`SET_NULL`, żeby koszt został po usunięciu), `message_id` (id `TextRequest` albo `AssistantCommand` bez
  klucza obcego, z tego samego powodu), `backend`, `model`, `providers`, `calls`, `input_tokens`, `output_tokens`,
  `cost_usd` (null = bez ceny), `failed`, `duration_ms`, `created_at`. Zapis tylko wtedy, gdy przyszła choć jedna
  odpowiedź API (bez niej nic nie kosztowało; testy z podmienionym `llm.read_request` nie dodają zapisów).
- `services.interpret_request` i `services.run_command` obejmują wywołanie modelu `llm.tracking` i zapisują koszt
  (`costs.record`) przed zapisem wyniku, więc także gdy wiadomość w międzyczasie zmieniono („skipped”). Błąd zapisu
  kosztu tylko trafia do logu i nie psuje odpowiedzi. Lokal wiadomości pracownika to `TextRequest.location` (lokal
  okresu albo główny lokal osoby), kierownika `AssistantCommand.location`.
- `apps/assistant/costs.py`: `summary(month, by)` z `by` = `company`, `location` albo `person` (osoba w firmie, czyli
  użytkownik). Kolumny: wiadomości pracownika i ich koszt, wiadomości kierownika i ich koszt, razem, nieudane, bez
  ceny, tokeny, liczba układań i minuty solvera. Miesiąc liczy się w czasie polskim (`TIME_ZONE`) po `created_at`.
  Układanie grupy lokali liczy się raz w firmie i u osoby, w każdym lokalu grupy (lokale okresów uruchomienia), a jego
  czas dzieli się po równo między te lokale. Liczą się uruchomienia, które wystartowały (`started_at`).
- Admin Django: lista „Koszty asystenta” tylko do odczytu (filtry: rodzaj, nieudane, backend, firma, data) i strona
  „Zestawienie miesiąca” (`admin:assistant_assistantusage_summary`, wybór miesiąca, trzy tabele: firmy, lokale,
  osoby, i pobranie CSV każdej). `manage.py assistant_costs --month 2026-11 --by person` daje ten sam CSV.
- Nic z tego nie trafia do API aplikacji ani do narzędzi asystenta: koszty widzi tylko superadmin.

Założenia: „konto” to osoba z loginem w danej firmie (sumę firmy daje `--by company`). Koszt w dolarach, bo tak liczy
OpenRouter; przeliczenie na złote zostaje Piotrowi. Czas solvera nie jest przeliczany na pieniądze, bo serwer kosztuje
tyle samo bez względu na liczbę układań.

<a id="s39"></a>

## 39. Bez limitu ułożeń (22.11.2026)

Prośba Piotra: „w ogóle usuń ten limit na tworzenie grafików” (po napisie „Ułożenia grafiku w tym miesiącu: 4. Bez
limitu.” na ekranie „Dostęp”).

- Usunięte: ustawienie `GENERATION_MONTHLY_LIMIT` (`settings.py`, `docker-compose.yml`, `.env.example`,
  `.env.production.example`), sprawdzanie w `request_generation` (429) i oddawanie użycia przy błędzie i anulowaniu,
  model `GenerationUsage` z adminem (migracja billing 0003 usuwa tabelę), `generations_used` i `generations_limit`
  w `SubscriptionOut`, napis na ekranie „Dostęp” i linia „Zostało ułożeń…” w arkuszu układania (arkusz nie czyta już
  `useSubscription`), 429 z `generate_schedule` i `apply_assistant_command`.
- Blokada na wierszu firmy w `request_generation` zostaje: dzięki niej dwa równoczesne zlecenia tego samego okresu
  nie przejdą obok sprawdzenia „już się układa” (409).
- Zestawienie kosztów (sekcja 38) liczy układania z `GenerationRun`, więc się nie zmienia.

Założenia: tabela `GenerationUsage` miała tylko liczniki ułożeń; ta sama informacja (z czasem solvera) jest w
`GenerationRun`, więc usuwamy ją razem z danymi. Linia `GENERATION_MONTHLY_LIMIT=0` w `.env` serwera po wdrożeniu nic
nie robi i można ją skasować.

<a id="s40"></a>

## 40. Zapraszanie wielu osób naraz i plik dla asystenta (23.11.2026)

Prośba Piotra (spec.md, „Zapraszanie wielu osób naraz”): zaprosić wielu pracowników naraz, a asystent ma przyjąć plik
(PDF, CSV) i wrzucić osoby do aplikacji.

- `apps/tenancy/people_list.py` (bez modelu językowego, nic nie zapisuje): `file_lines(name, data)` czyta plik w
  pamięci: CSV/TXT/TSV (UTF-8, inaczej Windows-1250 jak z polskiego Excela; separator: tabulator, średnik, pionowa
  kreska albo przecinek, ten, który ma większość wierszy), XLSX (pierwszy arkusz, biblioteka standardowa: `zipfile`
  i ElementTree, bez formuł; część XML ponad 20 MB po rozpakowaniu albo z DTD jest odrzucana, a arkusz czytany jest
  wiersz po wierszu, bo plik na 38 kB potrafił zająć 840 MB pamięci) i PDF z tekstem
  (`pypdf`, do 30 stron, z limitem pracy na stronę i 8 s na plik; skan bez tekstu i PDF z hasłem dostają zdanie dla
  kierownika). Stary `.xls`, `.docx` i inne
  dostają 400 z prośbą o CSV, XLSX albo PDF. Limit 2 MB, 40 000 znaków, 400 wierszy.
  `find_people(rows, positions, locations)`: wiersz nagłówków (pierwszy bez numeru, z co najmniej dwiema znanymi
  nazwami kolumn albo z „Telefon”) mówi, gdzie są imię, nazwisko, „imię i nazwisko” (albo „nazwisko i imię”), telefon,
  stanowiska i lokal; wtedy osoba bez numeru zostaje (do uzupełnienia). Bez nagłówka osobą jest tylko wiersz z numerem
  (pierwszy, który jest poprawnym numerem: polskim albo z kierunkowym, inaczej pierwszy ciąg 7–15 cyfr); z reszty wiersza wypadają nazwy lokali
  (pełne albo słowo, które ma tylko jeden lokal), stanowisk, e-maile i numer porządkowy, a pierwsze słowo to imię.
  `PhoneMask` zamienia numery na `[TEL1]`… (daty zostają) i oddaje numer po znaczniku; `without_numbers` daje
  „[numer]” w historii rozmowy.
- `Invitation.positions` (M2M do `staffing.Position`, migracja tenancy 0005). `accept_invitation` dodaje osobie
  stanowiska zaproszenia z tego lokalu, które nie są usunięte. `InvitationIn.position_ids`, `InvitationOut.position_ids`.
- `apps/tenancy/invitations.py`: `invitation_problem` (już pracuje, już zarządza, oczekujące zaproszenie; wcześniej
  w `create_invitation`), `check_people(ctx, default, people)` (lokale, którymi kierownik zarządza, numer, kierownika
  tylko właściciel, powtórka na liście; stanowiska spoza lokalu wypadają) i `invite_people` (jedna transakcja; kto nie
  przejdzie, wraca z powodem). `short_problem` skraca powody do listy w zdaniu.
- API: `POST /api/locations/{id}/invitations/read` (multipart: `file` albo `text`; 200 `PeopleListOut` z osobami
  i ich `problem`, nic nie zapisuje, 400 gdy nikogo nie ma) i `POST /api/locations/{id}/invitations/many`
  (`{"people": [...]}`, do 300 osób, pracownicy; 200 `InvitedPeopleOut`: `invited` i `skipped` z powodem). Oba tylko
  dla kierownika lokalu z adresu; `many` z `require_writable`.
- Asystent: `POST /api/locations/{id}/assistant-commands/file` (multipart `file`, `text`, `period_id`; pusty tekst =
  „Zaproś osoby z tego pliku.”) czyta plik w żądaniu i zapisuje `AssistantCommand.attachment` = `{"name", "text"}`
  (migracja assistant 0006). `run_command` ukrywa numery w tekście wiadomości i pliku (`PhoneMask`), woła
  `llm.plan_command(..., file_text, file_name)` (plik w `<plik>`, `MAX_TOKENS_WITH_FILE` = 20 000) i od razu zostawia
  w `attachment` tylko nazwę (także przy błędzie, „asystent wyłączony” i przeterminowaniu). Kontekst ma linię „Lokale
  tego kierownika (do zaproszeń)”. `CommandPlan.invitations` (`PersonToInvite`: imię, nazwisko, znacznik numeru,
  stanowiska, lokal, `manager`); prompt punkt 5. `check_plan` → `_checked_invites` (`inviter` =
  `manager_context(command)`, `phones` = maska): znacznik spoza tekstu, lokal spoza listy kierownika, brak numeru i
  powody z `check_people` dają notatkę „Nie zaproszę: …” zamiast blokady całego planu; nieznane stanowiska notatkę;
  najwyżej `MAX_INVITES` = 100 osób. Rola kierownika tylko ze znacznikiem z wiadomości: znacznik, który jest tylko
  w pliku (`PhoneMask.only_in_file`; ten sam numer zapisany inaczej ma jeden znacznik), daje zaproszenie pracownika
  i notatkę „Z pliku zapraszam tylko pracowników…” (Prelint na #77: „kierownik” w pliku nie może ukryć kierownika
  w długiej liście). Plan `invites` (lokal, numer E.164, imię, nazwisko, stanowiska, rola), linie
  „Zaproszę: Anna Kowalska, 512 345 678, Kasa.” (z „(lokal …)”, gdy któraś osoba idzie do innego lokalu) i
  `INVITES_NOTE` (znika po decyzji). `apply_command` → `_apply_invites` (`invite_people` z uprawnieniami
  zatwierdzającego; kto w międzyczasie dostał zaproszenie albo zaczął pracować, jest pominięty z notatką).
- `AssistantCommandOut`: `file_name`, `has_invites`, `outside_agreements` (tylko godziny i zaproszenia: publikacja
  okresu nie zamyka planu; `can_apply` używa tego zamiast `hours_only`). Historia dla modelu (`command_history`) ma
  tekst i linie bez numerów i nazwę pliku.
- Frontend: `features/manager/InviteMany.tsx` (przycisk „Zaproś kilka osób” w nagłówku „Zaproś do lokalu”, arkusz:
  wklej albo wybierz plik → lista z „Popraw” i „Usuń z listy” → „Zaproś N osób”; podpowiedź „Otwórz asystenta”).
  Czat kierownika: spinacz w `ChatComposer` (`attachButton`, `attachment`, `hasAttachment`), plik nad polem z „Usuń
  plik”, nazwa pliku w dymku, czekanie do 3 minut przy pliku, po zatwierdzeniu „Zaproszenia czekają w „Pracownicy””.
  `mockApi` w testach zapisuje treść `FormData` jako pola.

Założenia: biblioteka `pypdf` (czysty Python) to jedyna nowa zależność, bo PDF-a nie da się przeczytać biblioteką
standardową; XLSX czytamy bez `openpyxl`. Plik nie jest zapisywany (przy limicie 2 MB Django trzyma go w pamięci). Zapraszanie kierowników
z ekranu „Zaproś kilka osób” pominięte (zostaje pojedyncze zaproszenie i asystent). Pliki ze skanem (bez tekstu) nie
są czytane (OCR poza prototypem).

<a id="s41"></a>

## 41. Uwagi z testu pracownika na telefonie (23.11.2026)

Spec: „Mój grafik”, „Kiedy mogę”, „Rodzaje próśb”.

- Grafik w przygotowaniu: `MyScheduleOut.preparing` (lokal, od, do) to okresy moich lokali w statusie `draft`
  (ułożone, nigdy nieopublikowane) w zasięgu „Mojego grafiku”; `MyCalendarOut.unpublished` to dni z `locked` w takich
  okresach (bez dni z moją opublikowaną zmianą). „Mój grafik” pokazuje zdanie pod „Grafik jest opublikowany do…”,
  „Kiedy mogę” rozróżnia dni układane od opublikowanych. Blokada dni się nie zmienia.
- Czat pracownika: bez stopki „Czyta to…” przy włączonym asystencie; „O prośbach i Twoich danych” mówi, że kierownik
  i jego asystent AI widzą dyspozycje, zapisane prośby (z pytaniami asystenta, które do nich prowadziły) i to, co
  pracownik przekaże kierownikowi; resztę rozmowy nie (`period_requests` pomija `answered`, `superseded` i `out_of_scope`). Szkic to „w przygotowaniu”, bez
  „kierownik układa”, bo szkic może czekać na publikację kilka dni.
- Kwoty dla asystenta: idą do modelu z odczytami (`sent_fields.SENT`, [90](#s90)). `MyShiftOut.hourly_rate`
  (stawka osoby w dniu zmiany) i `MyShiftOut.pay` (brutto za zmianę z dodatkami) liczy `PayRules` jak miesiąc; ekran
  ich nie pokazuje. Nowe narzędzia kierownika: `pay_settings` i `personal_rates` (istniejące GET, uprawnienia
  kierownika lokalu); `hours_report` oddaje już `pay`.
- Prośba o stanowisko: typ `stanowisko` w `readings` (`positions` = id stanowiska o tej nazwie wśród stanowisk osoby,
  po jednym na lokal, `position_name`, `avoid`), w odpowiedzi modelu `position` i `avoid_position` (zwykłe pola
  z wartością domyślną, bo schemat odpowiedzi ma limit 16 pól z unią). W silniku `RequestType.POSITION` z
  `Request.positions`: walidator liczy odsetek zmian osoby w dniach prośby na złym stanowisku (jak `shift_type`),
  solver daje karę za każdą taką zmianę. Kontekst pracownika ma „Twoje stanowiska” (nazwy bez powtórzeń). Aplikacja
  sama pyta: o które stanowisko (nieznane przy kilku) albo, przy jednym stanowisku i „nie na nim”, czy chodzi
  o wolne; „tylko na nim” przy jednym stanowisku nic nie zapisuje i mówi to; stanowisko spoza stanowisk osoby idzie
  do kierownika z jasnym zdaniem. Polecenie kierownika sprawdza, czy osoba ma to stanowisko w lokalu (także przy
  zatwierdzeniu i kopiowaniu ustaleń, `agreements.positions_held`).
- Święta: `apps/core/holidays.py` liczy dni ustawowo wolne w Polsce na dowolny rok (Wielkanoc algorytmem, Wigilia od
  2025). Linia z nimi jest w kontekście pracownika (lata dzisiaj i okresu wiadomości) i kierownika (lata dzisiaj,
  za trzy miesiące i okresów lokalu). Zasada tematów w `COMMON_RULES`: `app` dla wszystkiego, co dotyczy pracy i jej
  organizacji, także świąt i podstaw prawa pracy (krótko, jako informacja ogólna), `unrelated` tylko dla spraw wyraźnie
  niezwiązanych; w razie wątpliwości `app`. Stała odmowa wymienia też wypłaty, święta i zasady pracy.

Założenia: pracownik widzi przez asystenta swoją stawkę za godzinę (to jego własna stawka, wynika też z wypłaty za
miesiąc). Ekran „Mój grafik” jej nie pokazuje, żeby nie dokładać napisów. Stanu danych na serwerze nie sprawdzono
(bez logowania na konto); przyczynę z grudniem odtworzono z kodu: tylko szkic okresu daje taki obraz.

Do zrobienia przed szerszym pilotażem (uwagi przeglądu PR #76; Piotr odłożył RODO na koniec):

- Informacja o danych: przy pierwszej wiadomości do asystenta raz, poza zwijaną sekcją, że czyta ją zewnętrzna usługa
  AI; pracownicy muszą wiedzieć, że ich stawki i wypłaty trafiają do niej także przez czat kierownika.
- Prośba o stanowisko przestaje działać, gdy kierownik odbierze osobie to stanowisko; lista próśb kierownika
  i pracownika powinna to pokazać.

<a id="s42"></a>

## 42. Numer konta i stawki przy stanowiskach (25.11.2026)

Spec: „Twoje dane”, „Oczekiwana wypłata”.

- Model: `User.bank_account` (tekst do 100 znaków albo pusty, migracja `accounts.0002`). Numer jest na koncie, nie na
  `EmployeeProfile`, bo należy do osoby tak jak imię (jeden w każdej firmie). To zwykły tekst, bo ludzie mają konta
  w różnych bankach (Revolut, bank ukraiński; Piotr 25.11.2026): `accounts.models.normalize_bank_account` tylko
  zamienia ciągi spacji na jedną i pilnuje długości (polskie zdanie w `ValidationError`); `bank_account_text` grupuje
  same cyfry po cztery („61 1090 1014 …”), żeby arkusz nie zrobił z nich liczby, a inny tekst zostawia;
  `bank_account_ending` to cztery ostatnie znaki bez spacji. Admin Django pokazuje pole w „Dane osobowe”.
- API: `MeOut.bank_account`; `PATCH /me` zmienia tylko wysłane pola (imię, nazwisko, `bank_account`, "" usuwa numer).
  `EmployeeOut.bank_account` i `EmployeeIn.bank_account` z tą samą zasadą co imię (`_changed_account`: 409, gdy osoba ma
  członkostwo w innej firmie, `EmployeeOut.other_company`). Numer wchodzi do `revision`, więc formularz
  otwarty przed zmianą numeru dostaje 409 zamiast go cofnąć. Zmiana cudzego numeru przez kierownika zapisuje
  powiadomienie `bank_account_set` z `ending` (cztery ostatnie znaki, nigdy cały numer; puste = usunięty).
  `EmployeeHoursOut.bank_account` i kolumna CSV „Numer konta” przed „Uwagi” (same cyfry ze spacjami, więc arkusz
  trzyma tekst, a nie 6,11E+25).
- Kto zmienia imię i numer, rozstrzyga tylko `staffing/personal_data.py` (`PersonalData`): sama osoba, kierownik jej
  lokalu głównego (`home_location`), właściciel i zespół Grafikomatu; dane kierownika i właściciela tylko dwaj ostatni
  i sama osoba. Inaczej 403 ze zdaniem, kto może. Czekające zaproszenie do lokalu nie daje tego jego kierownikowi, dopóki
  osoba ma własne konto. Numer widzi każdy kierownik osoby. `EmployeeOut.can_change_account` mówi formularzowi z góry, że
  imię, nazwisko i numer są wyszarzone; powód dobiera `whyAccountLocked` w `EmployeesScreen`.
- Asystent: `bank_account` jest w `sent_fields.KEPT_BACK`, więc żaden odczyt go nie niesie; przewodniki mówią, gdzie wpisać
  numer, i że asystent go nie zna.
- UI pracownika: `features/auth/MyData.tsx`, przycisk „Twoje dane” obok tytułu ekranu (na stronie jest w nim też „Wyloguj”, 108)
  otwiera `Sheet` z imieniem, nazwiskiem i „Numer konta do wypłaty” (podpis tylko „Nieobowiązkowy”; kto widzi numer,
  mówi polityka prywatności, Piotr 30.11.2026); numer wysyła się tylko, gdy się zmienił
  (spacje się nie liczą). Kierownik: pole „Numer konta do wypłaty” w formularzu osoby (`EmployeesScreen`).
- Ustawienia lokalu: `PositionsSection` nazywa się „Stanowiska i stawki”; wiersz to nazwa, liczba osób,
  `PayRates.RateNow` (stawka dziś i zaplanowane zmiany) i jeden przycisk „Zmień”, który otwiera `Sheet` z
  `PayRates.PositionForm`: nazwa (`PATCH /positions/{id}` tylko gdy się zmieniła), stawka i „Od dnia”
  (`POST /positions/{id}/rates` tylko gdy kwota różni się od kroku obowiązującego tego dnia; puste pole przy
  istniejącej stawce ostrzega przed zapisem, że od tego dnia godziny będą bez wypłaty), `RateHistory` („Zmiany
  stawki” z „Usuń”, przy minionych miesiącach z pytaniem) i „Usuń to stanowisko” z potwierdzeniem w oknie, jak w
  `ShiftTypeForm`. `RateSteps` zostaje dla własnych stawek osoby (`OwnRates`); dodatki są w `SupplementsSection` („Dodatki do stawek”, zwijane,
  w nagłówku „dodatki: N” albo „bez dodatków”) zaraz pod stanowiskami, w tej samej kolumnie. Sekcja „Stawki i dodatki”
  na dole strony zniknęła.

Założenia: numer bez sprawdzania (decyzja Piotra), więc literówki aplikacja nie złapie; osoba widzi swój numer
w „Twoje dane”, a kierownik przy przelewie. Numer wpisuje też kierownik, bo starsi pracownicy często dają dane
kierownikowi; powiadomienie chroni przed cichą zmianą. Inni pracownicy i asystent numeru nie widzą.
Hipotezy na pilotaż (uwagi z przeglądu PR #78): czy ktoś pracuje w dwóch firmach i chce w nich różnych kont (wtedy
numer przenieść do profilu w firmie); czy kierownicy naprawdę wpisują numery za innych (jeśli nie, zostawić to tylko
osobie, bo powiadomienie w aplikacji można przeoczyć); komu kierownik daje plik CSV z numerami kont.

<a id="s43"></a>

## 43. Numery telefonów z innych krajów (25.11.2026)

Spec: „Logowanie i zaproszenia”. Piotr: „daj możliwość też innych kodów krajowych numerów telefonów”.

- Backend: `accounts.models.normalize_phone` czyta numer z regionem PL (bez kierunkowego = polski) i przyjmuje każdy
  poprawny numer z kierunkowym („+380 50 123 4567”, „00380…”, też z krajowym zerem po kierunkowym, które
  phonenumbers sam usuwa). Polski: jak wcześniej każdy poprawny. Zagraniczny: tylko komórka (`SMS_NUMBER_TYPES`), bo
  kod idzie SMS-em, a numery premium nie wchodzą do budżetu SMS. Sprawdzają to zaproszenia (pojedyncze, lista,
  asystent); `mobile=False` pomija to sprawdzenie dla konta (`User.clean`, `create_user`), admina Django (superadmin
  wpuści prawdziwą komórkę, którą dane phonenumbers nazywają inaczej; uwaga Prelint) i logowania, które i tak wysyła
  kod tylko na numer z kontem albo zaproszeniem. Komunikaty: `NOT_A_PHONE`, `WRONG_PHONE` (mówi, że
  zagraniczny zaczyna się od + i kierunkowego), `WRONG_FOREIGN_PHONE`, `NOT_MOBILE`. Pole `phone_e164` (16 znaków)
  mieści każdy numer E.164, więc bez migracji. `phone_for_text` pisze numer dla ludzi („512 345 678”, „+380 50 123
  4567”); używa go `assistant.services.pretty_phone` w liniach planu zaproszeń.
- Logowanie (`accounts/login.py`): kod dostaje każdy numer z kontem albo oczekującym zaproszeniem. Rejestracja firmy
  numerem bez konta i zaproszenia tylko dla +48 (`FOREIGN_REGISTRATION`, 400; odmowa liczy się w limicie na adres
  IP jak każda inna).
- Lista osób (`people_list`): `PhoneMask` porównuje numery po E.164 (`_number_key`), więc „+380 600 100 200” i
  „600 100 200” dostają różne znaczniki; wcześniej liczyło się 9 ostatnich cyfr. Numer bez „+”/„00” jest polski, więc
  np. PESEL nadal nie udaje numeru, chyba że kierownik wybierze nad listą inny kraj (`region` w
  `invitations/read` i `invitations/many`, sprawdzany przez `accounts.models.is_phone_region`; `find_people`,
  `check_people`, `invite_people` i `normalize_phone(region=…)` czytają wtedy numery bez kierunkowego jako z tego
  kraju). Powód (Prelint, poprawka po PR #80): Excel gubi zero na początku, więc ukraińskie 050 123 4567 przychodzi
  jako 501234567 i bez wyboru kraju przeszłoby po cichu jako polski numer. Asystent czyta pliki jak dotąd (Polska),
  ale gdy w planie są numery innego kraju obok numerów bez kierunkowego, dodaje uwagę `MIXED_COUNTRIES_NOTE` (sprawdź
  je albo użyj „Zaproś kilka osób” z wyborem kraju). Podgląd listy mówi „Numery bez kierunkowego czytam jako: …”, gdy
  kraj nie jest Polską albo gdy na polskiej liście są numery innego kraju.
- Zaproszenie (`invitations.invitable_phone`, pojedyncze i z listy): zagraniczny numer musi być komórką, chyba że ma
  już konto. Superadmin dodaje w adminie prawdziwą komórkę, którą dane phonenumbers nazywają inaczej, a wtedy
  kierownik ją zaprasza i osoba trafia do lokalu.
- Ekran: `features/auth/PhoneInput.tsx` (kraj przed numerem, od 26.12.2026 nasza lista `Select`, sekcja 65) na „Zaloguj się”, „Załóż firmę” i w „Zaproś do
  lokalu”. `features/auth/phone.ts`: `PHONE_COUNTRIES` (Polska, Ukraina, potem alfabetycznie), `phoneToSend` (numer
  z „+” lub „00” idzie w całości, inaczej kierunkowy wybranego kraju z przodu), `phoneProblem` (9 cyfr dla Polski,
  cały numer dla innych; resztę sprawdza serwer), `prettyPhone` dzieli kierunkowy od reszty dla każdego kraju (lista
  kierunkowych ITU). „Zaproś kilka osób” ma nad listą „Numery bez kierunkowego są z kraju” (domyślnie Polska); podgląd
  mówi, jak czyta numery, gdy kraj jest inny, a poprawiony numer wysyła się z tym samym krajem.
  Edycja osoby: numer zmienia nadal tylko administrator (admin Django korzysta z tego samego `normalize_phone`).

Założenia: domyślny kraj zawsze Polska (bez zgadywania z języka przeglądarki); po wysłaniu zaproszenia formularz wraca
do Polski, bo polski numer wpisany przy wybranej Ukrainie mógłby przejść jako ukraiński („+380 501…”; uwaga Prelint).
Właściciel tylko z numerem zagranicznym: administrator dodaje jego numer w adminie Django (konto bez firmy), a wtedy
„Załóż firmę” wysyła mu kod; komunikat odmowy to mówi. SMS-y za granicę mają dzienne limity
(`INVITED_CODES_ABROAD_PER_DAY`, sekcja 61; `TESTERS_CODES_ABROAD_PER_DAY`, sekcja 56).
Do obserwacji: czy kraje na liście pasują do załóg; czy listy kadrowe mieszają numery polskie i zagraniczne bez
kierunkowego (wybór kraju dotyczy całej listy, resztę poprawia się z „+”); czy ktoś z prawdziwą komórką dostaje „podaj
numer komórki” (wtedy superadmin dodaje go w adminie, a kierownik zaprasza).

<a id="s44"></a>

## 44. Poprawki po raporcie z testów (25.11.2026)

Spec: „Kiedy mogę”, „Prośby pracownika”.

- „Nie mogę” zawsze na cały dzień (Piotr, 25.11.2026): `engine.problem.Availability` odrzuca „cannot” z godzinami
  (`ProblemError`), `availability_for` czyta godziny tylko przy „mogę” / „chętnie”. `availability.api._hours_in` daje
  400 („„Nie mogę” zaznaczysz tylko na cały dzień…”), ograniczenia `availability_day_cannot_whole_day` i
  `availability_pattern_cannot_whole_day` w bazie. Migracja `availability.0014` zamienia zapisane „nie mogę” z jednym
  przedziałem na `neutral` w pozostałych godzinach (`rest_of_day`: 9–11 → 0:00–9:00 i 11:00–0:00, „od 18” → do
  18:00, „do 10” → od 10:00, nocne 22–6 → 6:00–22:00), z dwoma przedziałami na całodniowe „nie mogę”; wzorcom usuwa
  godziny. Okno dnia (`DayHoursSheet`) przy „Nie mogę” nie pokazuje godzin, tylko zdanie o „Mogę”. W opisach dnia
  koniec 0:00 to północ, nie „do rana” (`marks.overnight`), a przedział od / do północy to „do 9:00” / „od 11:00”
  (`marks.windowWords`, też w siatce kierownika).
- Godziny w `wolne_dni`: w odpowiedzi modelu `Preference.from_time` / `to_time` (HH:MM, godziny, w których osoba
  NIE może; zwykłe pola z wartością domyślną jak `position`); `readings.clean` przyjmuje je tylko dla `wolne_dni`
  (puste, „0:00” na początku i „24:00” / „0:00” na końcu = od początku albo do końca dnia, ten sam początek i koniec
  odrzuca odczyt). `services._checked_preference` zostawia je tylko przy `cannot` w dni tego okresu: z datami albo
  z dniami tygodnia, gdy prośba nie jest na stałe (od 26.11.2026: w powtórce testów obok „w piątki wolę salę” model
  podał wtorki jako dni tygodnia i cała wiadomość szła do kierownika bez odpowiedzi; to samo daje teraz przycisk
  „nie mogę” przy „w grudniu we wtorki nie mogę”). Daty podane obok tych samych dni tygodnia („w piątki” i 4.12,
  11.12…) odpadają, bo nic nie dodają. Inaczej („wolę nie od 9 do 11”, każdy wtorek na stałe) odczyt nie przechodzi
  i prośbę czyta kierownik. `readings.calendar_only` = taki
  odczyt: `problem_builder` go pomija (generator go nie liczy), `readings.complement` daje pozostałe godziny dnia,
  `describe`: „we wtorki „Mogę” tylko do 9:00 i od 11:00 (nie może 9:00–11:00)”.
- Przycisk w czacie: `MyRequestOut.cannot_marks` zastąpiło `unmarked_days` (lista `CannotMarkOut`: dni, `from_time`,
  `to_time`, `windows` z `readings.complement`, `prefer_days`, `whole_day`). `_Calendar.to_mark`: dzień bez „nie mogę”
  (i bez własnych godzin, gdy prośba ma godziny) jest do zaznaczenia, dzień z całodniowym „nie mogę” przy prośbie z
  godzinami jest `whole_day`, dzień z własnymi godzinami zostaje (od 26.11.2026 nieaktualne: zamiast `to_mark` jest
  `_Calendar.offer`, które przycina własne godziny, a `unmarked_days` wróciło przejściowo; sekcja 45). Ekran zapisuje
  tym samym `PUT /me/calendar`: bez godzin „nie mogę”, z godzinami „mogę” (dni z `prefer_days` „chętnie”) w `windows`;
  przycisk „Zapisz w kalendarzu” stoi pod zdaniem, co zaznaczy ([108](#s108)). Uwaga o „Chętnie” nie pojawia się przy
  prośbie z godzinami, bo „Chętnie” zostaje.
- Stanowisko: `Preference.rather` → `readings` `rather` (tylko przy `avoid=false`), opis „chętniej stanowisko …
  (inne też mogą być)”. Silnik bez zmian: kara jak przy „tylko”, mniejsza przez poziom `mile_widziane`.
- Plan kierownika ze zmianą zasad ma uwagę aplikacji `services.RULES_GO_TO_AGREEMENTS` (+ `SOFT_RULES_NOTE`, gdy
  zmieniona zasada jest włączona bez „bez wyjątków”). Prompt kierownika: gdzie trafia plan, że zasada z wyjątkami nie
  jest obietnicą, kto płaci za oddaną zmianę przed i po zatwierdzeniu. `COMMON_RULES`: zdanie o nadgodzinach już nie
  mówi „aplikacja liczy tylko różnicę”, dokładne liczenie nakładania się godzin, forma bez płci, braki danych w
  pierwszej odpowiedzi. `EMPLOYEE_GUIDE`: dwa znaczenia godzin w oknie dnia, strzałki miesięcy (trzy miesiące
  naprzód), prośba na późniejszy miesiąc od razu w tamtym miesiącu.
- `MyShiftOut.supplements` (`ShiftSupplementOut`: nazwa, godziny dodatku, `hours`, `amount`) z
  `PayRules.supplement_parts` (z tych części `supplement` liczy sumę jak dotąd). Ekran tego nie pokazuje.
- Powiadomienia: `NotificationOut.month` dla `availability_requested` (miesiąc początku okresu, nie wcześniejszy niż
  dziś); ekran linkuje do `/kiedy-moge?miesiac=…` (`validateSearch`), `AvailabilityScreen` przyjmuje `month` w zasięgu
  kalendarza. Gdy okres nie zbiera już dyspozycji, `my_notifications` dopisuje do treści `closed` (`arranging` albo
  `published`): inny tekst, link „none” albo „schedule”. `MY_SCHEDULE_DAYS` = 366. Odmiana „jednej osobie, która
  może” w `notification_text` i `GiveAwaySheet`.
- Kierownik: `periods.useChosenPeriod(locationId)` (mapa w pamięci karty) w „Dyspozycjach” i „Grafiku”. `ScheduleScreen`
  bierze nazwę lokalu z `useLocationDetail` (już w pamięci z układu lokalu).
- Zapytania: `shouldRetry` w `lib/api-error.ts` (502/503/504 i brak połączenia do 4 razy, inny 5xx raz, 4xx nigdy).

Założenia: przycisk „Zapisz w kalendarzu” pojawia się także przy dniach, które pracownik sam
zablokował na cały dzień; to tylko propozycja, kalendarz zmienia się dopiero po naciśnięciu, a zdanie przy przycisku
mówi, że cały dzień wolny może zostać. Nocna zmiana, która zaczyna się przed północą i kończy rano, nie mieści się w
„od 11:00” (do północy), więc „nie mogę 9–11” (po migracji i po przycisku) blokuje też nocki zaczynające się tego
dnia; kto je robi, wydłuża przedział w oknie dnia do rana (11:00–6:00). Wybrane świadomie: okno do 9:00 następnego
dnia byłoby dokładniejsze, ale w kalendarzu czytałoby się jako „11–9”, a prośbę „do 10” i tak dałoby się zapisać
tylko w przybliżeniu. Odpowiedzi modelu nie da się sprawdzić bez klucza w testach: zachowanie asystenta zmieniły prompt i uwagi
aplikacji; zapis godzin, przyciski i silnik mają testy. Przyczyny 503 nie ustalono w logach serwera; restart przy
automatycznym wdrożeniu (co 5 minut z `main`) to najbardziej prawdopodobne wyjaśnienie.

<a id="s45"></a>

## 45. Poprawki po raporcie testów PR #82 (26.11.2026)

Spec: „Kiedy mogę”, „Prośby pracownika”.

- Jedna propozycja na dzień: `availability.api._calendar_facts` zbiera godziny „nie mogę” wszystkich części prośby
  dla każdej daty (całodniowe „nie mogę” wygrywa) i dopiero potem pyta `_Calendar.offer(day, hours)`. To liczy
  `readings.windows_left(cannot, own)`: od dnia (albo od własnych godzin dnia) odejmuje zablokowane przedziały
  (nocne 22–6 jako dwa kawałki), zostawia `MAX_WINDOWS` (2) najdłuższe w kolejności i oddaje też odcięte. Dni
  z tym samym wynikiem łączą się w jeden `CannotMarkOut`. Nowe pola: `hours` (wszystkie godziny „nie mogę”;
  `from_time` / `to_time` to pierwszy przedział, dla starszych ekranów), `dropped` (odcięte przedziały), `own`
  (własne godziny dnia przed zmianą), `one_shift_days` (dni z „albo”, które zostają „albo”). `offer` daje `None`
  dla dnia zablokowanego, dnia z całodniowym „nie mogę” przy prośbie na cały dzień, dnia, w którym nic się nie
  zmienia, i dnia z całodniowym „nie mogę”, w którym nic nie zostaje.
- Na stałe: `TextRequest.part_can_last(part)` = bez dat (do 27.11.2026 także nie `readings.calendar_only`; od
  sekcji 50 godziny „nie mogę” w dni tygodnia mogą być na stałe). Z niego `can_last` i `set_lasting`.
  `PATCH /me/requests/{id}` z `lasting: true` daje 409 z `_cannot_last`. `MyRequestOut.parts` (`RequestPartOut`:
  `summary`, `calendar_only`, `can_last`) mówi ekranowi, co dostaje generator i co jest tylko w tym okresie.
- `MyRequestOut.unmarked_days` wraca przejściowo (do 2027): tylko dni propozycji na cały dzień, które starszy ekran
  umie zapisać; ekran go nie czyta.
- Ekran: `RequestsSection.generatorWords` (zdanie o generatorze z `parts`), linijka „Tylko w …:” przy prośbie mieszanej,
  zdanie o konflikcie z własnymi godzinami i o odciętych przedziałach przy przycisku; zapis „albo” dla dni
  z `one_shift_days`. `DayHoursSheet.timesWith` dopisuje zapisaną godzinę do listy.
- „Mój grafik”: `MyScheduleOut.published` (`DaysOut`: połączone zakresy opublikowanych okresów do horyzontu;
  `published_until` = koniec ostatniego). `rows.buildRows(…, published)` daje wiersz `unpublished` (od–do) dla dni
  poza tymi zakresami, a „Wolne” tylko w nich.
- Powiadomienie: `AvailabilityScreen` przy `month` dalej niż trzy miesiące (do `LINK_MONTHS_AHEAD` = 12) najpierw pyta
  `GET /me/calendar` o ten miesiąc. Gdy jest tam otwarty okres pracownika, zasięg strzałek sięga końca tego okresu
  i ekran otwiera ten miesiąc; bez okresu wybiera miesiąc jak dotąd.

Założenia: z trzech przedziałów zostają dwa najdłuższe (przy równych wcześniejszy), bo to zostawia najwięcej godzin
pracy; pracownik może to zmienić w oknie dnia. Dzień z własnymi godzinami, które prośba w ogóle nie zmienia (np.
„mogę 14–22” i „nie mogę 9–11”), nie dostaje propozycji. Dzień „albo” zostaje „albo” tylko, gdy po zmianie nadal ma
dwa przedziały.

<a id="s46"></a>

## 46. Sesja aplikacji i push po stronie serwera (26.11.2026)

Spec: „Aplikacje na iPhone'a i Androida”. Pierwsza aplikacja była w Capacitorze; zastąpił ją Flutter (sekcja 49), a część
serwerowa została bez zmian. Budowanie i sklepy: [mobile.md](mobile.md).

- **Sesja** (`apps/core/native.py`, `NativeAppMiddleware`): aplikacja wysyła nagłówek `X-Grafikomat-Client: ios|android` i klucz
  sesji Django w `X-Grafikomat-Session`. Middleware zdejmuje z takiego żądania ciasteczka sesji i CSRF, wkłada klucz
  z nagłówka jako ciasteczko sesji i wyłącza sprawdzanie CSRF (bez ciasteczek nie ma czego podrobić). Nowy klucz
  (logowanie) albo pusty (wylogowanie, koniec sesji) wraca w nagłówku odpowiedzi. CORS tylko dla `NATIVE_APP_ORIGINS`,
  bez `Allow-Credentials`. Dzień używania przesuwa koniec sesji (sekcja 57).
- **Telefony** (`apps/notifications/push.py`, `PushDevice`): `POST /me/push-devices` rejestruje telefon dla bieżącej sesji,
  a `auth.logout` wywołuje `push.forget_session`. `services.notify` w tej samej transakcji dodaje zadanie
  `notifications.send_push`, gdy ktoś z adresatów ma telefon.
- **Wysyłka** (`push.deliver`, worker) pomija powiadomienia przeczytane, starsze niż `PUSH_MAX_AGE_S` i z firmy, do której
  adresat nie ma już dostępu (`_has_access`). Sprawdza też sesję telefonu; nieważna usuwa telefon. Termin
  (`Message.expires_at`) dostają też usługi: APNs jako `apns-expiration`, FCM jako `ttl`, sprawdzany tuż przed każdym
  żądaniem, bo FCM czyta `ttl: 0s` jako „dostarcz teraz”.
- **Usługi**: APNs przez HTTP/2 (`httpx2`) z tokenem ES256 z klucza .p8 (`pyjwt`), przy `BadDeviceToken` druga próba
  w drugim środowisku. FCM HTTP v1 z tokenem OAuth konta usługi. Token nieznany usłudze usuwa telefon. Innych błędów nie
  ponawiamy, bo to dubluje push, a powiadomienie i tak jest w aplikacji. Usługa, która nie odpowiada na 3 telefony
  z rzędu, w tym zadaniu nie jest już pytana (`GIVE_UP_AFTER`).
- **Tytuł, tekst i trasa**: `services.push_title` (osobny dla każdego rodzaju, `TITLES`, [106](#s106)), `services.push_text`
  (tekst powiadomienia bez końcówki numeru konta) i `services.push_path`:
  `/grafik?dzien=<data>`, `/grafik?oferta=<id>`, `/kierownik/oddane-zmiany?oferta=<id>`,
  `/kierownik/lokal/<id>/grafik?okres=<id>`, `/kierownik/lokal/<id>/dyspozycje`, `/kiedy-moge?miesiac=…`,
  `/kierownik/godziny`. Strona czyta te same parametry (`src/lib/focus.ts`).
- **„Wyloguj”** kończy się dopiero po odpowiedzi serwera (albo 401), na stronie i w aplikacji. Przy błędzie sesja zostaje, a
  ekran daje „Wyloguj jeszcze raz” (`SignOutFailed`).
- **Konfiguracja**: `NATIVE_APP_ORIGINS`, `PUSH_APNS_KEY_FILE` / `_KEY_ID` / `_TEAM_ID` / `_TOPIC` / `_SANDBOX`,
  `PUSH_FCM_CREDENTIALS_FILE`. Pliki kluczy leżą w `./secrets` (poza repozytorium), a worker widzi je
  w `/run/secrets/grafikomat`.

<a id="s47"></a>

## 47. Prośba o liczbę godzin do wyrobienia (26.11.2026)

Po teście Piotra z 26.11: „w pierwszym tygodniu chce 30 godzin wyrobić a w drugim 10 i najlepiej pod koniec tyg”
asystent zrozumiał, ale nie miał typu na liczbę godzin, którą ktoś chce wyrobić (były tylko limity „najwyżej”),
więc prośba poszła do kierownika jako tekst i generator jej nie użył. Piotr: „kontynuuj” (zbudować taki typ).

- Nowy typ odczytu `cel_godzin` (prośby i polecenia kierownika; `RequestType.HOURS_TARGET`): `target_hours`
  (więcej niż 0; najwyżej 24 dziennie, 168 w tygodniu, 744 w okresie), `hours_period` (`day` / `week` / `period`,
  te same okna co `limit_godzin`), daty lub dni tygodnia (które dni się liczą) i opcjonalne `prefer_weekdays`
  (0 = poniedziałek; „najlepiej pod koniec tygodnia” = czwartek–niedziela). Inna liczba godzin w innym tygodniu to
  osobne części jednej wiadomości (`more`). Opis: „Około 30 godz. w tygodniu 1.02–7.02, najlepiej od czwartku do
  niedzieli”; „w każdym tygodniu”, gdy dni nie mieszczą się w jednym tygodniu albo ich nie ma.
- Cel, nie limit: liczy się odstępstwo w obie strony, jak przy zasadzie „Cel godzin” (`target_hours`). Stopień
  złamania w oknie: `min(1, |minuty − cel| / cel)`; z dniami „najlepiej” 80% tego plus 20% minut na innych dniach
  (`min(1, minuty poza tymi dniami / cel)`, `validator.PREFERRED_DAYS_SHARE`); wynik to średnia okien. Najpierw
  godzin ma być tyle, ile trzeba, potem w te dni, które osoba woli. Solver liczy w minutach tę samą miarę.
- Tydzień przecięty przez początek albo koniec okresu (`Request.target_windows`): liczą się tylko dni okresu,
  a cel jest proporcjonalnie mniejszy (5 z 7 dni = 5/7 celu). Zmiany w innych lokalach liczą się w te dni.
  Każdy okres pilnuje swojej części tygodnia, także gdy sąsiedni okres nie ma grafiku.
- Kierownik może dać takie polecenie o osobie („Kasia ma mieć około 20 godzin w tygodniu, najlepiej w weekendy”);
  stały „Cel godzin w miesiącu” osoby zostaje w „Pracownicy”.
- „Co najmniej” (po uwadze z przeglądu PR, 26.11): gdy osoba wyraźnie pisze „co najmniej”, „minimum”,
  „przynajmniej”, „nie mniej niż”, odczyt ma `at_least: true` i liczą się tylko brakujące godziny
  (`min(1, max(0, cel − minuty) / cel)`), więcej godzin nie łamie prośby. Opis: „co najmniej 30 godz.”.
- Samo „chcę wyrobić 30 godzin” (bez „około” i bez „co najmniej”): asystent pracownika pyta „Chodzi o około 30
  godz., czy o co najmniej tyle (więcej godzin Ci nie przeszkadza)?” (decyzja Piotra z 26.11.2026). Model ma
  `hours_meaning` (`about` / `at_least` / `unsaid`); przy `unsaid` pyta sama aplikacja, gdy model nie zapytał
  (`services._hours_meaning_question`, jak przy stanowisku), a po trzecim pytaniu zapisuje „około”. Polecenie
  kierownika bez „co najmniej” to „około”, bo kierownik widzi opis przed „Zatwierdź zmiany”. „Chcę więcej godzin”
  bez liczby daje pytanie, ile.
- Schemat odpowiedzi: `target_hours` (liczba, 0 = brak), `prefer_weekdays` (lista), `hours_meaning` (pracownik)
  i `at_least` (kierownik) bez null, jak `position`, żeby liczba parametrów typu „albo” została w limicie API (test
  z #48); null od modelu na OpenRouterze zamienia się na 0, [], `unsaid` i false.
- Dane testowe (`seed_test_data`): Celina w Rynku ma „około 30 godz.” w pierwszym pełnym tygodniu okresu i „około
  10 godz.” w następnym, najlepiej od czwartku do niedzieli. Demo: „Chętnie wezmę więcej godzin, około 40
  w tygodniu” jest teraz `cel_godzin` (wcześniej błędnie `limit_godzin` bez liczby).

Założenia: „około 30” to też odstępstwo przy większej liczbie godzin; kto chce najwyżej, ma `limit_godzin`, a obie
prośby mogą być naraz. Dni „najlepiej” to dni tygodnia, nie konkretne daty.

Sprawdzone na danych testowych (Rynek, okres z prośbą Celiny, 26.11.2026): pierwszy tydzień 32 h (cel 30), drugi
40 h (cel 10). Sama prośba z zasadami lokalu daje 32 h i 8 h. W całym Rynku prośba jest jedną z wielu miękkich
rzeczy: ocena aplikacji (`scoring.penalty`) grafiku z 40 h w drugim tygodniu to 14,03, a grafiku, w którym Celina
ma wtedy tylko czwartek, 14,10, więc wygrywają ustawienia kierownika (80% wagi), m.in. polecenie „Celinę stawiaj
z Anną” i zamknięcia z kierownikiem zmiany. Solver nagradza każdą wspólną zmianę przy `preferuj_osobe` (walidator
liczy udział wspólnych zmian), ale kara za każdą zmianę bez tej osoby zamiast nagrody dała gorszy grafik (14,03 →
15,73: zamknięcia bez kierownika zmiany), więc zostaje jak jest.

<a id="s48"></a>

## 48. Wyłączanie powiadomień na telefonie (27.11.2026)

Spec: „Aplikacje na iPhone'a i Androida”. Piotr: „dodaj do aplikacji na telefon opcje wyłączenia powiadomień w telefonie”.

- Serwer: `DELETE /me/push-devices` (`unregister_push_device`) wywołuje `push.forget_session` dla bieżącej sesji, czyli odpina
  ten telefon (jak „Wyloguj”, ale sesja trwa). Włączenie z powrotem to zwykłe `POST /me/push-devices`.
- Na telefon, nie na konto: inne telefony tej osoby dalej dostają push. Wybór jest zapisany pod kluczem osoby
  (`grafikomat.push-off.<id>`), więc nowe logowanie nie rejestruje telefonu znowu, a inna osoba na wspólnym telefonie ma
  swój wybór. Przeinstalowanie aplikacji zaczyna od włączonych.
- Aplikacja (`PushService.setPush`): wyłączenie najpierw mówi serwerowi, potem zapisuje wybór; błąd sieci zostawia włączone
  i pokazuje „Nie udało się wyłączyć.”. Włączenie pyta system o zgodę tylko wtedy, gdy jeszcze nie pytał. Gdy zgodę
  odebrano w systemie, przełącznik jest nieaktywny, a po powrocie z ustawień telefon rejestruje się sam.
- Strona przełącznika nie ma, bo nie dostaje pushy.

<a id="s49"></a>

## 49. Natywna aplikacja we Flutterze (27.11.2026)

Spec: „Aplikacje na iPhone'a i Androida”, decyzja z 27.11.2026. Piotr: „chcę żeby to była natywna aplikacja na iOS
i Android”, potem wybór Flutter i zakresu (pracownik + szybkie sprawy kierownika). Budowanie: [mobile.md](mobile.md).

Powstała w siedmiu etapach (szkielet i logowanie, „Mój grafik”, „Kiedy mogę”, prośby i asystent, powiadomienia, kierownik,
wydanie w sklepach) i zastąpiła wcześniejszą aplikację w Capacitorze, której kodu już nie ma.

Technika:

- Flutter 3.50 (Dart 3.14). Material jest w pakiecie `material_ui` (`package:material_ui/material_ui.dart`), bo
  `package:flutter/material.dart` jest przestarzały od 3.50. Stan: Riverpod 3 (bez generowania kodu), trasy:
  go_router z tymi samymi ścieżkami co strona (`/logowanie`, `/zaproszenia`, `/twoje-dane`, `/grafik`,
  `/kiedy-moge`, `/powiadomienia`, `/kierownik/...`), więc `services.push_path` działa bez zmian. Zakładki
  pracownika: `StatefulShellRoute.indexedStack` (każda pamięta swój stan).
- Klient API: `swagger_parser` z `frontend/openapi.json` do `mobile/lib/api/generated` (Dio, modele bez
  `build_runner`, `unknown_enum_values: preserve`, więc stara wersja aplikacji przeżyje nową wartość wyliczenia
  z serwera). Nie edytujemy go ręcznie; CI sprawdza, czy jest aktualny (`dart run swagger_parser --check`).
- Sesja (`apps/core/native.py`, sekcja 46): nagłówek `X-Grafikomat-Client` (`ios`, `android`)
  i klucz w `X-Grafikomat-Session`; `lib/api/client.dart` (`SessionInterceptor`) jest jedynym miejscem, które o tym
  wie. Klucz i wybrana firma w `flutter_secure_storage` (Keychain, Android Keystore). 401 przy wysłanym kluczu =
  sesja wygasła: klucz znika, logowanie mówi „Sesja wygasła. Zaloguj się jeszcze raz. To, co już zapisane,
  zostało.”. Ponawianie jak na stronie (`lib/api/errors.dart`, `retryDelay`: brak odpowiedzi i 502/503/504 do 4
  razy, inne 5xx raz).
- Adres serwera wpisany przy budowaniu: `--dart-define-from-file=config/local.json` (klucz `API_ORIGIN`, plik poza
  repozytorium, wzór `config/example.json`). Wersja do sklepu bez adresu `https://` pokazuje błąd zamiast ekranów.
- Wygląd: `lib/ui/theme.dart` przenosi tokeny z `frontend/src/styles/tokens.css` (kolory, 44/48 px, promienie,
  16 px tekstu) i krój strony (niżej). Słowa i komunikaty jak na stronie, z tymi samymi zasadami prostego języka.
- Bez wspólnego kodu ze stroną: logika (numer telefonu, numer konta) przeniesiona do Darta z tymi samymi
  przypadkami w testach (`test/shared/`).
- Testy: `flutter test` z `FakeServer` (`test/helpers.dart`), który odpowiada na żądania Dio jak serwer i zapisuje,
  co aplikacja wysłała. `web/` służy tylko do podglądu ekranów w przeglądarce (zrzuty bez telefonu).

Założenia etapu 1: zakładanie firmy tylko na stronie (bez linku w aplikacji, żeby nie wyglądało jak zakup poza
App Store; osoba bez firmy i bez zaproszeń czyta „Prowadzisz lokal? Firmę założysz na stronie Grafikomatu.”); osoba, która już pracuje w firmie i ma zaproszenie, może wrócić do grafiku bez decyzji („Wróć do
grafiku”, w aplikacji nie ma paska adresu).

Założenia etapu 2 („Mój grafik”, `lib/features/schedule/`):

- Ekran i słowa jak `MyScheduleScreen` na stronie. Logika z `rows.ts`, `hours.ts`, dat i złotówek przeniesiona do
  Darta z tymi samymi przypadkami (`test/schedule/schedule_logic_test.dart`), testy ekranu przeniesione z
  `MyScheduleScreen.test.tsx`.
- Godziny w „Zgłoś inne godziny” wpisuje się na klawiaturze z cyframi, a dwukropek dopisuje się sam („1530” →
  „15:30”, „600” → „6:00”); ikona zegara obok otwiera systemowy wybór godziny (24 h). „Wychodzę teraz” bierze
  godzinę z zegara lokalu (z `start_time` i `start_at` zmiany), w jakiejkolwiek strefie jest telefon.
- Ekran odświeża się przeciągnięciem w dół, po powrocie do aplikacji i sam o początku i końcu najbliższej zmiany
  („Trwa Twoja zmiana”, przejście do „Minionych zmian”). Czas w testach daje `clockProvider` (`pumpApp(clock:)`).
- `/grafik?dzien=` i `?oferta=` (dotknięte powiadomienie, etap 5) otwierają wiersz tego dnia albo obrysowują zmianę
  do wzięcia i przewijają do niej; zwinięte „Zmiany do wzięcia” same się wtedy rozwijają.
- Bez zmian dzień ma przycisk „Zaznacz, kiedy możesz pracować” zamiast linku w zdaniu (większe pole do dotknięcia).
  Arkusze („Oddać tę zmianę?”, „Zgłoś inne godziny”) wysuwają się od dołu nad paskiem zakładek.
- Zwijana sekcja to `lib/ui/fold.dart` (jak `<Section collapsible>`: obracana strzałka, kilka słów stanu w
  nagłówku), arkusz to `lib/ui/sheet.dart`.

Założenia etapu 3 („Kiedy mogę”, `lib/features/availability/`):

- Ekran, słowa i zasady jak `AvailabilityScreen` na stronie (miesiące, termin, szare dni, kilka lokali, „Godziny”, „Dni
  z godzinami”, „Wyślij kierownikowi”), rozpisane w [112](#s112); `marks.ts` przeniesiony z tymi samymi przypadkami w
  testach, testy ekranu, kalendarza i arkusza godzin z `AvailabilityScreen.test.tsx`, `AvailabilityCalendar.test.tsx` i
  `DayHoursSheet.test.tsx`. `/kiedy-moge?miesiac=` otwiera miesiąc z powiadomienia jak na stronie.
- Stuknięcie zaznacza jeden dzień, palec ruszający w bok wszystkie dni po drodze, a w górę albo w dół przewija ekran
  (sekcja 12, jak na stronie). Pasek stanów z „Godzinami” stoi na dole nad zakładkami jak `sticky` na stronie; na
  niskim ekranie (poniżej 800 px) jest niższy, a linię podpowiedzi ma tylko z wybranymi godzinami.
- Godziny wybiera się z listy co pół godziny, jak na stronie, razem z zapisaną godziną pomiędzy. Zapisane godziny
  bez początku albo końca („do 15:00”) otwierają się od albo do północy (od 25.12.2026 na stronie tak samo).
- Każde stuknięcie zapisuje się samo, po kolei (późniejszy wybór dnia nie wyprzedzi wcześniejszego). Aplikacja nie
  sprawdza sieci telefonu jak strona („Brak internetu…”): po ponowieniach klienta nieudany zapis zostaje na ekranie
  z „Nie zapisano” i „Zapisz jeszcze raz”. Przeciągnięcie w dół odświeża kalendarz tylko, gdy wszystko jest zapisane;
  inaczej mówi dlaczego („Jeszcze zapisuję…” albo „Masz niezapisane zmiany…” z „Zapisz jeszcze raz”). Strzałki
  miesięcy czekają, gdy zapis trwa; po nieudanym zapisie pytają („Zmiany się nie zapisały”: „Zapisz jeszcze raz” albo
  „Zmień miesiąc bez zapisu”, żeby zapis, którego serwer nie przyjmie, nie zamknął ekranu na jednym miesiącu). Nieudane
  zaznaczenia są tylko w pamięci aplikacji: po jej zamknięciu przepadają (do sprawdzenia w pilotażu).
- W zdaniach o szarych dniach nie ma linku do „Mojego grafiku”, bo ta zakładka jest zawsze na dole ekranu.

Założenia etapu 4 („Twoje prośby” i asystent, `lib/features/requests/`):

- Słowa, stany i zasady jak `RequestsSection` i `EmployeeChat` na stronie; testy przeniesione z
  `RequestsSection.test.tsx` i `EmployeeChat.test.tsx` (`test/requests/requests_test.dart`).
- Rozmowa to osobny ekran nad zakładkami (przejście telefonu: na iPhonie wsuwa się z prawej i cofa przesunięciem od
  krawędzi), a nie wysuwany panel jak na stronie. Otwiera ją czwarta zakładka „Asystent” (albo „Prośby”, gdy
  asystent jest wyłączony; bez niej, gdy firma nie ma dostępu) i przyciski „Twoich próśb”. Na „Kiedy mogę” rozmowa
  dotyczy miesiąca na ekranie, także zamkniętego (wtedy do czytania, jak z „Pokaż rozmowę”; review Piotra, 28.11.2026;
  strona otwiera wtedy najbliższy otwarty okres), gdzie indziej okresu, o który prosi kierownik, albo tego miesiąca.
- Najnowsza wiadomość jest na dole i rozmowa otwiera się przy niej. Drobny druk („O prośbach i Twoich danych”) otwiera
  się w arkuszu, w krótkich częściach z nagłówkami, przyciskiem pod polem. Nie rozwija się pod polem, bo zabierałby
  rozmowę przy otwartej klawiaturze.
- Gdy firma ma wstrzymany dostęp, nie ma zakładki rozmowy, ale „Pokaż rozmowę” w „Twoich prośbach” otwiera ją do
  czytania; pod nią jest zdanie o wstrzymanym dostępie zamiast „Prośby na ten okres są już zamknięte”, a przygotowane
  zgłoszenia innych godzin nie mają wtedy „Wyślij kierownikowi”.
- Niewysłana wiadomość zostaje po wyjściu z rozmowy (osobno dla każdej firmy i miesiąca, do wylogowania). Enter robi
  nową linię, wysyła przycisk. Wiadomość wysłana tuż przed zamknięciem rozmowy znika z pola, gdy serwer ją przyjmie.
- „Zapisz w kalendarzu” zapisuje kalendarz jak stuknięcie; „Kiedy mogę” wczytuje go od nowa po zapisie, także gdy
  rozmowa została zamknięta, zanim serwer odpowiedział. Dni, które jeszcze się zapisują albo się nie zapisały, zostają
  przy tym takie, jak wybrał pracownik. Prośba „nie mogę” na stałe z wcześniejszego miesiąca (sekcja 50) ma w „Twoich
  prośbach” ten sam przycisk dla dni miesiąca na ekranie.
- Lista próśb pyta serwer co 2 sekundy, dopóki asystent czyta świeżą wiadomość (najdłużej minutę), jak strona.
- Zakładki mają podpisy 12 px, żeby cztery mieściły się w jednej linii na telefonie 390 px („Powiadomienia”). Przy
  większym tekście w telefonie podpisy rosną (Material najwyżej 1,3 raza), ale tylko tak, żeby najdłuższy nadal mieścił
  się w zakładce i nie łamał się w środku słowa (`tabLabelScaler`).

Założenia etapu 5 (powiadomienia, push i kod z SMS-a; `lib/features/notifications/`, `lib/native/`):

- „Powiadomienia” jak `NotificationsScreen` na stronie (te same słowa, „Nowe”, „Usuń powiadomienie”, „Usuń
  wszystkie”, stany pusty i błędu); testy przeniesione z `NotificationsScreen.test.tsx`, `PhonePushSwitch.test.tsx`,
  `push-register.test.ts`, `push.test.ts` i `sms-code.test.ts` (`test/notifications/`, `test/native/`). Dzwonek na
  zakładce ma liczbę nowych (kolor akcentu, „9+”). Lista pyta serwer co minutę, po pushu przy otwartej aplikacji i po
  powrocie do aplikacji. Serwer dostaje „przeczytane” dopiero, gdy zakładka jest na ekranie, a aplikacja otwarta.
- Push bez wtyczek Fluttera: własny kanał `pl.grafikomat.app/phone` (`lib/native/phone.dart`) do kodu Kotlin
  (`MainActivity.kt`, `PushMessagingService.kt`) i Swift (`AppDelegate.swift`, `SceneDelegate.swift`). iPhone bierze
  token APNs wprost (bez Firebase); Android używa Firebase Cloud Messaging
  (`google-services.json` tylko na komputerze, który buduje; bez niego aplikacja działa bez pushy). Firebase nie
  łączy się sam (`firebase_messaging_auto_init_enabled=false`): token powstaje dopiero po zalogowaniu i zgodzie.
- Zasady: pytanie o zgodę raz, po zalogowaniu; rejestracja dla sesji i tokenu liczy się dopiero po
  odpowiedzi serwera; ponowienie po 30 s, potem coraz rzadziej (najwyżej co 15 min); „Wyloguj” odpina telefon;
  „Na tym telefonie” jest zapamiętane dla osoby na tym telefonie (`grafikomat.push-off.<id>` w bezpiecznym
  schowku). Gdy telefon blokuje powiadomienia, pod wyłączonym przełącznikiem jest przycisk „Otwórz ustawienia
  telefonu” (strona go nie ma, bo nie umie otworzyć ustawień).
- Push przy otwartej aplikacji też pokazuje się jako powiadomienie (na obu telefonach), a ekrany wczytują dane od
  nowa. Dotknięcie otwiera trasę z `push_path` w firmie powiadomienia (jeśli osoba nadal w niej jest) i zamyka to,
  co było otwarte nad zakładkami (rozmowę, arkusz). Dotknięcie, które uruchomiło aplikację, czeka, aż aplikacja
  zacznie słuchać; to samo dotknięcie przekazane dwa razy otwiera się raz.
- Kod z SMS-a na Androidzie: SMS User Consent (czekanie zaczyna się przed
  „request-code”, także przy „Wyślij kod jeszcze raz”). iPhone podpowiada kod nad klawiaturą sam.
- Kod Kotlin sprawdza CI, budując aplikację na Androida (zadanie `mobile-android`, `flutter build apk --debug`, bez
  pliku Firebase; z plikiem sprawdzone ręcznie). Kod Swift buduje się tylko na Macu (Xcode),
  więc CI go nie sprawdza ([mobile.md](mobile.md)).

Założenia etapu 6 (kierownik z telefonu, `lib/features/manager/`):

- Kierownik (właściciel albo kierownik w wybranej firmie) ma własne zakładki pod `/kierownik`: „Oddane zmiany”,
  „Urlopy” ([86](#s86)), „Godziny”, „Powiadomienia” i „Asystent” (rozmowa nad zakładkami; bez niej, gdy firma nie ma dostępu). Po
  zalogowaniu aplikacja otwiera „Oddane zmiany”; bez zapamiętanego wyboru firmy bierze pierwszą, którą osoba
  prowadzi. Liczby na zakładkach: ile czeka na decyzję i ile jest nowych powiadomień (kolor akcentu, „9+”). Listy
  pytają serwer co minutę, po pushu przy otwartej aplikacji i po powrocie do aplikacji.
- Kierownik, który też pracuje na zmianach (`works_shifts`), ma u góry „Mój grafik” (zakładki pracownika), a ekrany
  pracownika mają wtedy przycisk „Przejdź do panelu kierownika” (jak menu strony). Pracownik nie otwiera tras
  `/kierownik` (wraca do „Mojego grafiku”).
- „Oddane zmiany” i „Godziny” jak `OffersScreen` i `HoursScreen` na stronie, te same słowa i zasady (testy przeniesione
  z `OffersScreen.test.tsx` i `HoursScreen.test.tsx`): decyzje o chętnych i zgłoszonych godzinach, „Wybierz osobę sam”
  (także wbrew zasadom: „Wpisz mimo to”), „Zakończ oddawanie”, „Zmień obsadę sam” (inna osoba albo zamiana dwóch osób w
  opublikowanym grafiku, także po fakcie), „Zmień godziny sam” (miesiąc po miesiącu). Godziny miesiąca to wiersze osób
  na jednej kartce zamiast tabeli. Wybór osoby, zamiana i godziny otwierają się w arkuszu od dołu. Pliku CSV do wypłat
  aplikacja nie zapisuje: przycisk otwiera „Godziny” na stronie.
- Asystent kierownika jak `AssistantPanel` i `AssistantDrawer` (testy z `Assistant.test.tsx` i
  `AssistantDrawer.test.tsx`): osobny ekran nad zakładkami jak u pracownika. Przy kilku lokalach najpierw „O którym
  lokalu rozmawiamy?”, potem lista „Lokal” nad rozmową ([95](#s95)); ostatni lokal i niewysłana wiadomość każdego
  lokalu zostają do wylogowania. Aplikacja nie wysyła plików (listę osób do zaproszenia wysyła się ze strony), ale pokazuje je w
  historii. Zdania po zatwierdzeniu mówią, że ustalenia, zaproszenia i szkic grafiku są na stronie; po ułożeniu
  grafiku jest „Zobacz szkic na stronie”.
- Reszta panelu (grafik, dyspozycje, lokale, ludzie, zasady, stawki, zaproszenia) zostaje na stronie. Trasa
  kierownika, której aplikacja nie ma (dotknięty push z `/kierownik/lokal/<id>/dyspozycje` albo
  `/kierownik/lokal/<id>/grafik?okres=`), otwiera ekran „Na stronie” (`/kierownik/na-stronie?adres=`): nazwa ekranu
  i lokalu oraz „Otwórz na stronie”, który otwiera ten sam adres strony w przeglądarce telefonu, z linią „Zaloguj się
  tam tym samym numerem telefonu.” (przeglądarka nie dzieli logowania z aplikacją). Przeglądarkę otwiera nowa metoda
  kanału `openWebsite` (tylko `http` i `https`; bez wtyczki `url_launcher`); gdy żadna nie przyjmie adresu, aplikacja
  podaje adres do wpisania. Otwiera tylko ścieżki panelu (`/kierownik…`), nigdy „Dostęp” (kody; wytyczna Apple
  3.1.1), a inny adres zamienia na początek panelu. W „Twoich danych” kierownik ma „Otwórz panel na stronie”.
- Przy wstrzymanym dostępie zakładki kierownika mówią tylko „Grafiki możesz teraz tylko oglądać.” i nie mają
  przycisków decyzji (bez słowa o kodach, jak w etapie 1).
- Linki powiadomień kierownika prowadzą do jego zakładek. Dotknięty push z nieznaną trasą spoza panelu otwiera
  „Powiadomienia” kierownika albo pracownika.

Założenia etapu 7 (do sklepów):

- Ikony i ekrany startowe ze znaku `Wordmark.tsx` na kolorze papieru (`mobile/tool/app_icons.mjs`, jak
  `frontend/scripts/app-icons.mjs`): Android zwykła, okrągła i adaptacyjna (warstwa ze znakiem na `grafikomat_paper`),
  znak na ekranie startowym do Androida 11, kolor papieru na ekranie startowym Androida 12+, iOS jedna ikona 1024 px
  bez kanału alfa i znak na `LaunchScreen.storyboard`. Aplikacja ma tylko jasny wygląd, więc ekran startowy też
  (wzór Fluttera miał czarny przy ciemnym motywie telefonu).
- Podpis Androida: `mobile/android/key.properties` (git-ignored) albo zmienne
  `GRAFIKOMAT_KEYSTORE_*`/`GRAFIKOMAT_KEY_*`; bez nich `release` podpisuje się kluczem debug. Wersja `release` bez
  `google-services.json` przerywa budowanie (uwaga z przeglądu PR #95: bez niego nie byłoby pushy), chyba że
  `GRAFIKOMAT_WITHOUT_PUSH=1`. Podpis iOS robi Xcode (Team i „Automatically manage signing”).
- Wersja jest w `pubspec.yaml` (`x.y.z+numer`). Numer kompilacji rośnie z każdym wysłaniem, bo sklep nie przyjmie drugi
  raz tego samego.
- iPad (Piotr, 29.11.2026, po scaleniu etapu 7, które wyszło jako „tylko iPhone”): `TARGETED_DEVICE_FAMILY = "1,2"`,
  wszystkie cztery orientacje iPada w `Info.plist` (bez tego iPad nie pozwala na podzielony ekran). Treść każdego
  ekranu ma najwyżej szerokość kolumny strony (`column` = 560 px, `--column`, razem z marginesami 16 px): listy i
  czaty przewijają się na całym ekranie, a `columnPadding` / `sideGutter` z `lib/ui/theme.dart` dają im boczne
  marginesy. Górny pasek zostaje na całą szerokość, ale tytuł stoi nad kolumną (`titleSpacing`,
  `columnTitleSpacing`); arkusze od dołu mają swoje 640 px z Materiala. Ten sam układ dostaje telefon na boku i
  tablet z Androidem. Zrzuty do App Store: iPad 13" (2064×2752) z prawdziwego iPada albo symulatora.
- Poprawki z testów na Macu (29.11.2026): od szerokości 600 px (tablet, telefon na boku) zakładki są paskiem przy lewej
  krawędzi (`lib/ui/app_tabs.dart`, `AppTabs`: `NavigationRail` 96 px, etykiety w dwóch wierszach, a treść dostaje
  resztę szerokości jako swój ekran, więc kolumna centruje się obok paska). Niski ekran (`isLowScreen`, poniżej 500 px
  wysokości) ma pasek tytułu 44 px z nazwą firmy w tym samym wierszu. W „Kiedy mogę” panel stanów (`AvailabilityBar`,
  miejsce wybiera `BarPlace`) jest na dole na telefonie w pionie, w liście nad kalendarzem na niskim ekranie, a obok
  kolumny (`TabScreen.side`, 300 px), gdy jest na to miejsce (`hasRoomBeside`, tablet w poziomie). Etykiety dolnego
  paska mają po 8 px od krawędzi i mogą zmaleć do 85%, zanim słowo by się złamało. Dolny pasek jest nasz (`BottomTabs`),
  a nie `NavigationBar` z Materiala, bo tamten dzieli miejsce po równo i przy pięciu zakładkach kierownika łamałby
  „Powiadomienia”; tu zakładka ma tyle miejsca, ile potrzebuje jej napis (`bottomTabLayout`). Pole czatu ma wysokość
  wiersza stałą (`forceStrutHeight`), żeby na iPhonie nie było wyższe od przycisku obok. Przełącznik push: włączony
  tylko przy zgodzie systemu, a gdy telefon nie odpowiedział (`PushSwitch.unanswered`, np. iPad zaraz po otwarciu),
  ekran pyta jeszcze 4 razy (po 1, 2, 4 i 8 s) zamiast chować przełącznik; na tablecie (krótszy bok od 600 px) „Na tym
  urządzeniu”.
- Krój (Piotr, 30.11.2026): Atkinson Hyperlegible Next jak na stronie, w `mobile/assets/fonts` jako statyczne grubości
  400, 600 i 800 (700 tylko dla „Pogrubionego tekstu” z ustawień telefonu) wycięte z wersji zmiennej z google/fonts
  (`fonttools varLib.instancer`), licencja OFL w `OFL.txt` i na liście licencji aplikacji (`main.dart`). Każdy styl
  motywu ma `fontFamily: appFont`, bo styl bez rodziny wraca do czcionki telefonu. Ramka pola numeru jest szara jak pola
  kodu SMS (też na stronie), a „Kiedy mogę” bez prośby kierownika nie ma ramki z wyjaśnieniem; z prośbą jest jedno
  zdanie z terminem.
- `ios/Runner/PrivacyInfo.xcprivacy` wymienia zbierane dane; kod aplikacji nie używa API,
  które wymagają podania powodu (Flutter i `flutter_secure_storage` mają własne opisy).
- Przed pilotażem (z przeglądów etapów 3 i 4): po minucie „Myślę…” czat pracownika mówi „Odpowiedź zajmuje więcej
  czasu niż zwykle.” i daje „Sprawdź odpowiedź”, jak czat kierownika (aplikacja i strona). Dni kalendarza, które się
  nie zapisały, aplikacja wysyła sama po powrocie do niej; po zamknięciu aplikacji przepadają (telefon nie pozwala
  zapytać przy zamykaniu, jak robi to strona), ale status „Nie zapisano” widać od razu. „Zapisuję…” trwa bez sieci najwyżej 15 s (`connectTimeout`), przy zawieszonym
  połączeniu 60 s (`receiveTimeout`); zapisu nie ponawiamy bez pytania. Napisy na dolnym pasku zostają jak są: rosną z
  tekstem telefonu, dopóki mieści się „Powiadomienia”, a przytrzymanie zakładki pokazuje jej nazwę w pełnym rozmiarze
  (jak pasek kart w iOS).
- Usuwanie konta w aplikacji, zgoda na asystenta, link do polityki i konto recenzenta: sekcje 52, 53 i 54.

<a id="s50"></a>

## 50. Więcej rodzajów próśb pracownika (27.11.2026)

Piotr (27.11.2026): lista 20 próśb, których asystent nie umiał zamienić na nic, co generator liczy, i „obsłuż te
typy” (spec.md, „Rodzaje próśb”). Te same typy mają polecenia kierownika o osobie.

Nowe typy odczytu (`readings.TYPES`) i ich `RequestType` (solver: miękka kara, walidator: stopień złamania 0–1;
`own` = zmiany osoby w dniach prośby):

| odczyt | RequestType | pola | stopień złamania |
|---|---|---|---|
| `pora_dnia` | `TIME_OF_DAY` | `from_time`, `to_time` („HH:MM”, jedna może być pusta), `avoid` | część `own`, które nie mieszczą się w godzinach (`avoid=false`: początek nie wcześniej niż `from_time`, koniec nie później niż `to_time`; noc, gdy koniec ≤ początek) albo na nie nachodzą (`avoid=true`, okno tego, poprzedniego i następnego dnia) |
| `dni_z_rzedu` | `DAYS_IN_ROW` | `max_in_row` (1–13), opcjonalnie `shift_type` albo `closing` | część dni `own` (z tą zmianą), w które ciąg dni pracy przekracza limit; zmiany spoza problemu liczą się bez `shift_type`/`closing` |
| `wolne_z_rzedu` | `DAYS_OFF_IN_ROW` | `free_in_row` (1–6), `hours_period` `week`/`period` | część okien (tygodni) bez ciągu tylu wolnych dni wewnątrz okresu (wolny = bez zmiany tu i poza problemem) |
| `po_zmianie` | `REST_AFTER` | `shift_type` albo `closing`, opcjonalnie `next_shift_type`, `days_after` (1–3) | część zmian tej pory, po których w kolejnych `days_after` dniach jest zmiana (tej drugiej pory albo dowolna; dowolna także poza problemem) |
| `lokal` | `LOCATION` | `locations` (id), `location_name`, `avoid`, `rather` | część `own` w lokalu (`avoid`) albo poza nim |
| `wolne_weekendy` | `FREE_WEEKENDS` | `free_weekends` (≥1), `of_weekends` (0 = w okresie, 2–5 = w każdych tylu kolejnych) | okres: brakujące wolne weekendy / potrzebne; co K: część okien K kolejnych weekendów z za małą liczbą wolnych; weekend = sobota i niedziela (data początku zmiany), weekend sprzed okresu liczy się ze zmianami spoza problemu |
| `stala_pora` | `SAME_SHIFT_TYPE` | dni | część tygodni z `own`, w których są różne pory (`shift_type`) |
| `dlugosc_zmiany` | `SHIFT_LENGTH` | `min_shift_hours` (0,5–24) | część `own` krótszych niż tyle godzin |
| `nie_sam` | `NOT_ALONE` | opcjonalnie `shift_type`, `closing`, dni | część `own`, przy których w tym lokalu nikt inny nie ma zmiany nachodzącej w czasie |

Rozszerzenia istniejących typów:

- `chce_pracowac` i `wolne_dni` mają `hours_period` (`week`/`period`): `min_days` liczy się w każdym tygodniu
  (`Request.count_windows`: dni prośby w oknie i w okresie, w tygodniu przeciętym potrzeba proporcjonalnie mniej,
  zaokrąglona; okno z potrzebą 0 odpada). Stopień: średnia okien `max(0, potrzeba − dobre dni) / potrzeba`.
- `wolne_dni` ma `min_days` („albo 24, albo 31” = 1): wolny dzień = bez zmiany tu i poza problemem. Bez `min_days`
  jak dotąd (część dni prośby, w które osoba pracuje). Z `min_days` nie ma `cannot` (kalendarz nie zaznaczy „jeden
  z dni”).
- `unikaj_osoby` / `preferuj_osobe` z `same_day`: dni, nie zmiany, w każdym lokalu problemu i poza nim (`unikaj`:
  część moich dni pracy, w które ta osoba też pracuje; `preferuj`: część dni, w które pracuje tylko jedno z nas,
  wśród dni, w które pracuje ktoś z nas). Bez `shift_type`.
- `closing` (`Request.closing`): `counts_slot` liczy tylko zmiany, które zamykają lokal („zamknięcia”, gdy jest kilka
  takich zmian albo nazwa nie mówi, że to zamknięcie).

Solver (`_text_request`): jak dotąd waga prośby przez szacunek zmian osoby (`estimate`) za każdą złą zmianę albo
dzień; dla okien (`wolne_z_rzedu`, `wolne_weekendy`, okna `min_days`) waga przez liczbę okien. `nie_sam`: dla każdej
możliwej zmiany osoby `alone ≥ x − Σ (obsadzone zmiany nachodzące − ja na nich)`. Walidator liczy dokładne udziały.

„Nie więcej niż inni” nie jest typem (Piotr, 27.11.2026, po przeglądzie Prelinta: „bez sensu prośba”, a równy
podział zmian i tak ustawia kierownik zasadami `fair_closings` / `fair_weekends`): asystent pracownika ustawia
`leave_to_manager=true` i mówi, że przekazuje to kierownikowi; asystent kierownika traktuje takie polecenie jako
zasadę z katalogu, nie polecenie o osobie.

Asystent: w schemacie odpowiedzi (pracownik i kierownik) osiem nowych pól bez null, z wartościami domyślnymi
(limit API: najwyżej 24 opcjonalne i 16 „albo” w schemacie pracownika): `count` (`dni_z_rzedu`: najwyżej dni,
`wolne_z_rzedu`: wolnych dni z rzędu, `po_zmianie`: dni wolnego po zmianie, `wolne_weekendy`: wolnych weekendów),
`out_of` (`wolne_weekendy`: w każdych tylu weekendach), `next_shift_type`, `location`, `avoid` (`pora_dnia`,
`lokal`), `same_day`, `closing`, `shift_hours` (`dlugosc_zmiany`). `from_time`/`to_time` służą też `pora_dnia`.
W kontekście pracownika z kilkoma lokalami jest „Twoje lokale”; nazwa spoza listy daje pytanie aplikacji (jak przy
zmianie). `next_shift_type` sprawdzany jak `shift_type`.

„Nie mogę” na stałe (spec, ostatni punkt): `_checked_preference` zostawia `cannot` także przy `lasting` (dni
tygodnia bez dat); `TextRequest.part_can_last` przepuszcza godziny „nie mogę” z dniami tygodnia (bez dat).
Generator dalej pomija godziny (`readings.calendar_only`), a całe dni liczy jak `wolne_dni`. `GET /me/requests`
liczy `cannot_marks` także dla prośby przeniesionej z wcześniejszego miesiąca, dla dni okresu (miesiąca) na ekranie,
a „Twoje prośby” pokazują przy niej przycisk zaznaczenia w kalendarzu. „Poproś o dyspozycje”
(`ask_for_availability`) daje osobom z taką prośbą, której dni w tym okresie kalendarz jeszcze nie pokazuje
(`availability.api.lasting_cannot_left`), to samo powiadomienie z `lasting_cannot: true`, a `notification_text`
dopisuje przypomnienie o przycisku (po przeglądzie Prelinta, 27.11.2026).

Założenia: wszystko to miękkie życzenia (twarde jest tylko „nie mogę” w kalendarzu i zasady „bez wyjątków”);
tydzień to poniedziałek–niedziela, weekend to sobota i niedziela; `nie_sam` nie dokłada drugiej osoby (obsadę ustawia kierownik). Zmiany spoza
problemu są czytane 7 dni przed okresem (`EXTERNAL_MARGIN`), więc przy „co trzeci weekend” i rzadszych weekendy
sprzed tego marginesu liczą się jako wolne (pierwsze okno może być łagodniejsze); „co drugi weekend” ma pełne dane.
Polecenie kierownika `wolne_dni` nie ma godzin (godziny „nie mogę” zaznacza pracownik w swoim kalendarzu).

<a id="s51"></a>

## 51. Asystent w dużych lokalach (28.11.2026)

Test z 26–28.11.2026 (hotel 150 osób, restauracja 90, bistro 50; raport `testy-asystenta/duze-lokale-2026-11-28.md`
w plikach projektu): odpowiedzi pracowników dobre, a kierownik w 12 z 18 pytań dostał wynik narzędzia przycięty do
40 000 znaków i odpowiadał z wycinka (jeden dzień grafiku: 25 z 51 zmian, raport godzin: tylko imiona na „A”), albo
obchodził cięcie dziesiątkami zapytań. Piotr (28.11.2026) zatwierdził wszystkie poprawki i zdecydował, że asystent
zawsze posługuje się pełnym imieniem i nazwiskiem.

Wyniki narzędzi (`apps/assistant/tools.py`):

- `MAX_RESULT_CHARS` 120 000 (ok. 45 tys. tokenów; model przyjmuje milion, runda drożeje o ok. 0,002 $).
- Zwięźlej (`clean`): bez pól `false` (prompt: brak pola tak/nie = nie), bez `<x>_id` obok `<x>_name` (zostają
  `version_id`, `period_id`, `shift_id`, które model podaje narzędziom), bez `assignment_id`. W grafiku bez `id`
  osób i bez `wish: neutral`. Zmiana grafiku ma ok. 200 znaków zamiast 530: tydzień hotelu (332 zmiany i 150 osób)
  mieści się w całości.
- Nazwy stanowisk zamiast id (`Toolbox._prepared`): `positions` przy osobach w grafiku, w `location_employees`
  i w `hours_report` (z bazy, stanowiska osoby we wszystkich lokalach firmy). Raport godzin od największej liczby
  godzin, więc „kto ma najwięcej” nie zależy od cięcia.
- Nowe zawężenia `position` i `shift_type` (`Narrow.position`, `Narrow.shift_type`): grafik, zmiany do oddania,
  opublikowane zmiany, a stanowisko także dyspozycje, pracownicy i godziny. Nazwę porównuje się bez wielkości liter
  i z polską odmianą („kucharze”, „pokojowe”, „nocne”; wspólny początek bez ostatniej litery). Nazwa, której nie ma
  w wyniku, to błąd narzędzia z listą nazw, nie pusta lista.
- Listy poboczne (`Follow`): po zawężeniu grafiku datami, stanowiskiem albo zmianą `employees` i `unmet_requests`
  mają tylko osoby z pokazanych zmian, a `listed_shifts` mówi, ile z nich ma każda osoba („kto miał najwięcej
  nocek” bez liczenia). Przy samym `person` lista osób zawęża się jak dotąd imieniem.
- Dyspozycje: przy osobie `cannot_days` i `prefer_days` (po zawężeniu datami: w tych dniach).
- Zmiany bez obsady: w grafiku mają `unstaffed` (puste `employee_name` znika w `clean`) i wszystkie są też
  w `unstaffed_shifts` (data, godziny, zmiana, stanowisko, `id` do `explain_shift`), którego cięcie listy zmian nie
  rusza. Bez tego powtórka testu nie znalazła jedynej dziury miesiąca.
- Cięcie (`fit`): największa lista (według długości tekstu) traci pozycje od końca, aż wynik się zmieści, a notka
  mówi „pokazano N z M pozycji (lista)” i radzi tylko zawężenia, których jeszcze nie użyto; bez nich każe
  powiedzieć, że to część danych.

Model (`llm.py`): gdy odpowiedź utnie limit tokenów (`finish_reason` `length`, u Claude `max_tokens`), model dostaje
jedną rundę na krótką odpowiedź (`SHORT_ANSWER_NOTE`, tylko `final_answer`) zamiast błędu. `MAX_TOKENS` zostaje
8000. Litery pisma wschodnioazjatyckiego w odpowiedzi, których nie ma w niczym, co model dostał (wiadomość, kontekst,
odczyty), odsyłają ją raz do modelu (`llm._other_script`, `OTHER_SCRIPT`); napisane ponownie znikają z tekstu
(`_in_one_script`). W próbie 1.01.2027 w polskim zdaniu stanęło „a到他 jeszcze nie wszyscy”.

Osoby (`readings.labels`): etykieta to „Imię Nazwisko”, samo imię przy braku nazwiska, numer „(2)” tylko przy takim
samym imieniu i nazwisku. `readings.find_person` przyjmuje etykietę albo nazwę, która pasuje do jednej osoby (każde
słowo to słowo etykiety albo jego pierwsza litera: „Anna”, „Kowalska”, „Anna K.”); kilka pasujących osób to pytanie
(`readings.candidates`). Pytanie aplikacji o imienników wymienia do 10 osób (`MAX_NAMESAKES`), przy większej liczbie
prosi o imię i nazwisko; nieznane imię („Tomek”) daje listę osób o podobnym początku imienia.

Polecenia kierownika: decyzje o zgłoszeniach godzin mają własny limit `MAX_HOURS_DECISIONS` = 50 (reszta zmian
w poleceniu nadal `MAX_ACTIONS` = 12), a kontekst wymienia do 50 czekających zgłoszeń. Od 5 decyzji plan zaczyna
się linią z sumą („Razem: zatwierdzę 14 zgłoszeń (nadgodziny +14 h) i odrzucę 2 zgłoszenia.”), żeby długiej listy,
która zmienia wypłaty, nie zatwierdzać bez czytania (Prelint na #96). Numery zgłoszeń dotyczą tylko lokalu czatu,
a narzędzie „Godziny” pokazuje całą firmę: prompt każe zgłoszenia innych lokali odesłać do ich czatu, a numer spoza
listy daje jedną uwagę z nazwą lokalu (powtórka: „zatwierdź wszystkie” wzięło też 5 zgłoszeń restauracji).

Powtórka testu na żywo po poprawkach (28.11.2026, raport `testy-asystenta/duze-lokale-po-poprawkach-2026-11-28.md`):
koszt 30 wiadomości z 0,36 $ do 0,17 $, u kierownika mediana 8 s zamiast 24 s, bez błędów, cięcie tylko
przy całym miesiącu grafiku bez zawężenia (1 z 18 pytań zamiast 12).

Pytanie modelu (`services.model_question`): od pierwszego „<” to resztka zepsutego wywołania i odpada. U pracownika
pytanie musi mieć znak zapytania albo co najmniej trzy słowa (samo „Tomek” nie jest pytaniem); inaczej aplikacja
zadaje swoje pytanie (imiennicy, nieznana osoba, …) albo ogólne `UNCLEAR_QUESTION`, a odpowiedź modelu, która szła
z tym pytaniem, odpada.

<a id="s52"></a>

## 52. Usuwanie konta (26.11.2026)

Spec: „Usuwanie konta”. Wymaga go Apple (wytyczna 5.1.1(v)) i Google Play.

- `apps/accounts/deletion.py`: `check(user)` mówi, które firmy trzeba komuś przekazać (osoba jest jedynym właścicielem,
  a w firmie są inni ludzie; kandydaci = aktywni kierownicy tej firmy) i czy zmiany zostaną w historii
  (`keeps_history`). `delete_account(user, new_owners)` w jednej transakcji: przekazuje firmy (brak kierownika = 409,
  brak wyboru albo zły wybór = 400), usuwa prośby, dyspozycje i wzory dyspozycji osoby, ukrywa jej profile przez
  `staffing.removal.remove_employee` (oddania wycofane, zaplanowane zmiany zostają), usuwa powiadomienia, telefony
  push i kody logowania oraz zaproszenia na jej numer (także przyjęte: mają numer i nazwisko). Po kodach zostaje na
  dobę sam adres IP z godziną, żeby zakładanie i usuwanie konta w kółko nie omijało limitu SMS-ów. Bez żadnej zmiany
  w zapisanym grafiku konto znika całe; inaczej zostaje bez danych: „Osoba usunięta”, pusty numer konta, numer telefonu `~<id>` (numer wolny od razu,
  sesje wygasają, bo hash sesji zawiera numer), `is_active=False`, `deleted_at`. Konto administratora: 409.
- API: `GET /me/account-deletion` (`account_deletion`), `POST /me/delete-account` (`delete_account`, 204 i
  wylogowanie; w aplikacji middleware oddaje pusty klucz sesji).
- Ekran: „Twoje dane” → „Usuń konto” (`features/auth/DeleteAccount.tsx`): co zniknie, czy zmiany zostaną jako
  „Osoba usunięta”, wybór kierownika dla każdej firmy, „Usuń konto na zawsze” / „Nie usuwaj”. Po usunięciu wyłącza
  push, czyści pamięć zapytań i otwiera logowanie. „Twoje dane” są teraz także w menu kierownika i na ekranie
  zaproszeń (każdy zalogowany może usunąć konto).
- Aplikacja Flutter (to ona trafi do sklepów): „Twoje dane” → „Usuń konto” otwiera `/twoje-dane/usun-konto`
  (`mobile/lib/features/auth/delete_account_screen.dart`) z tym samym tekstem i wyborem kierownika; po usunięciu
  `forgetSessionHere` (jak po wylogowaniu: klucz znika, push wyłączony, logowanie).

Założenia: kierownik firmy po usunięciu konta przestaje nią zarządzać, a jego profil pracownika (gdy miał zmiany)
zostaje ukryty jak u pracownika. Firma, w której nikt poza osobą nie został, zostaje bez ludzi (jak dziś po usunięciu
wszystkich), z danymi do wygaśnięcia dostępu. Wiadomości asystenta kierownika (`AssistantCommand`) należą do lokalu
i zostają; koszty asystenta (`AssistantUsage`) zostają bez osoby, gdy konto znika.

<a id="s53"></a>

## 53. Test zamknięty w Google Play i bramka SMS (28.11.2026)

Zakres: spec.md, „Konto recenzenta i lokal testerów”. Instrukcja dla Piotra: docs/mobile.md, „Lokal testerów”.
Test zamknięty się skończył: od 24.12.2026 `TESTERS_LOCATION_ID` na serwerze jest puste, a kod zostaje na następny raz.

1. **Bramka SMS.** `apps.accounts.sms.SzybkiSmsSender`: REST API szybkisms.pl 1.3, `POST /rest/messages/sms` z tokenem
   `SZYBKISMS_TOKEN` (Bearer), ciało `{"recipients": "+48…", "message": …, "unicode": false}` (bez polskich znaków kod
   mieści się w jednym SMS-ie) i `sender` z `SZYBKISMS_SENDER`, gdy ustawiony. `SZYBKISMS_SANDBOX` = system testowy
   bramki (`/rest-sandbox`). Odpowiedź 200 z `status_code` QUEUED to sukces; REJECTED albo inny kod HTTP podnosi
   `SmsNotSent` (bez treści wiadomości, bo jest w niej kod), a `login._send_code` usuwa zapisany kod
   i odpowiada 503. Klient `httpx2` (już w zależnościach), limit czasu 10 s. Błąd `accounts.E002` przy
   bramce bez tokenu.
2. **Lokal testerów.** `apps/tenancy/testers.py`. `TESTERS_LOCATION_ID` (puste = wyłączone; zły albo zarchiwizowany
   lokal też wyłącza), `TESTERS_MANAGERS` (3), `TESTERS_EMPLOYEES` (15).
   - `login.may_receive_code` zwraca teraz powód (konto, zaproszenie, rejestracja, tester) zamiast `bool`. Nowy numer
     +48 bez konta i zaproszenia, z `purpose="login"`, dostaje kod, gdy jest wolne miejsce; kod ma
     `LoginCode.for_testers` (migracja accounts 0003). Bez miejsca: 404 z `TESTERS_FULL`.
   - `verify_login_code`: nowe konto z kodu `for_testers` w tej samej transakcji przechodzi przez `testers.join`:
     blokada doradcza na lokal (dwa logowania naraz po kolei), losowanie roli (`secrets.randbelow` z liczby wolnych
     miejsc, więc 3 + 15 miejsc kończy się jako 3 + 15 osób w losowej kolejności), zaproszenie od nikogo
     (`invited_by` puste) przyjęte od razu przez `invitations.accept_invitation`. Gdy miejsca zajęto między kodem
     a logowaniem: 400 z `TESTERS_FULL` i konto nie powstaje (punkt zapisu wokół `create_user`). Numer, który w
     międzyczasie dostał zaproszenie, nie dołącza (widzi zaproszenie).
   - `testers.places` liczy kierowników lokalu (członkostwa `manager` z tym lokalem) i
     pracowników (profile członkostw `employee`, `works_in_q`, nieusunięte). Kierownik, który dodał siebie do grafiku,
     nie zajmuje miejsca pracownika. Ostrzeżenie `accounts.W003`, dopóki test jest włączony.
   - Polecenie `tester_location [--name …] [--days N]`: tworzy pustą firmę z jednym lokalem o tej nazwie (zasady
     dobrej praktyki przez `apps.rules.defaults.add_good_practice_rules`, wydzielone z `create_location`; dostęp
     `Subscription` na 90 dni) albo, gdy test jest włączony, pokazuje zajęte miejsca; drugi raz z tą samą nazwą przed
     ustawieniem `.env` znajduje ten sam lokal.
3. **Konto recenzenta.** `REVIEW_LOGIN_PHONE` + `REVIEW_LOGIN_CODE` (6 cyfr; oba albo żaden, inaczej wyłączone
   i ostrzeżenie `accounts.W004`). `_issue_code` zapisuje skrót stałego kodu i nie wysyła SMS-a; ważność, 5 prób,
   jednorazowość i limity jak dla każdego kodu (od 3.12.2026 bez jednorazowości i limitów numeru, sekcja 56). Konto musi istnieć, bo nowy numer nie dostaje kodu inaczej niż przez
   test. Tworzy je `review_account` (`apps/core/review_data.py`) w osobnej firmie przykładowej (stały id
   `7e570000-…-0000000000e0`, dostęp na rok), nie w lokalu testerów: przegląd Prelinta zauważył, że kierownik lokalu
   testerów widziałby imiona i numery prawdziwych ludzi, a stały kod leży w formularzach sklepów. Firma: jeden lokal
   (sprzedawcy i piekarze, trzy zmiany, stawki, zasady dobrej praktyki), 10 wymyślonych osób z numerami spoza sieci
   komórkowych (`+48 59 000 00 xx`, nikt nie dostanie ich SMS-a), recenzentka jako kierownik z profilem pracownika,
   okres bieżący ułożony solverem w poleceniu (jak `seed_test_data`) i opublikowany; gdy solver w swoim czasie
   (zajęty serwer, krótki limit w testach) da recenzentce mniej niż 4 zmiany od dziś, przed publikacją dostaje
   miejsca sprzedawcy, jedno dziennie, przez zwykłą zmianę kierownika (`review_data.reviewer_shifts`,
   `editing.apply_changes`, odmawia przy złamaniu twardej zasady; 1.12.2026), następny okres zbiera
   dyspozycje (recenzentka jeszcze nie odpowiedziała), jedna oddana zmiana z chętnym czeka na kierownika, druga bez
   chętnych. `--reset` usuwa firmę, jej ludzi i konto recenzenta (także „Osobę usuniętą”, gdy recenzent usunął konto)
   i buduje od nowa; numer recenzenta albo przykładowy, który pracuje w innej firmie, zatrzymuje polecenie.
   SMS przez bramkę idzie bez polskich znaków (`sms.plain`), bo przy `unicode: false` „ż” mogłoby zginąć.
4. **Założenia.** Kierownicy testerów mają rolę `manager`, nie `owner` (nie zapraszają kierowników ani nie zakładają
   lokali). Firma testerów nie ma właściciela; dostęp przedłuża `tester_location --days`. Bez zmian w API ani
   w aplikacjach: ekran logowania pokazuje `detail` z 404/400 jak dotąd.

<a id="s54"></a>

## 54. Wydanie w sklepach (30.11.2026)

Zakres: spec.md, „Wydanie w sklepach”. Instrukcja dla Piotra: docs/mobile.md, „Prywatność” i „Publikacja”.

1. **Strony prawne (frontend).** `src/features/legal/`: `LegalPage` (kolumna do czytania ze znakiem i datą),
   `PrivacyPolicy` (`/prywatnosc`), `AccountDeletionInfo` (`/usuwanie-konta`), `operator.ts` (administrator i data
   polityki, jedno miejsce do zmiany). Trasy `src/routes/prywatnosc.tsx` i `usuwanie-konta.tsx` nie leżą pod
   `_pracownik` ani `kierownik`, więc działają bez logowania; Caddy podaje je przez `try_files` jak każdą ścieżkę SPA. Linki z
   `LoginScreen` i `MyData`. Test `legal.test.tsx`.
2. **Zgoda na asystenta (Flutter).** `lib/features/requests/ai_consent.dart`: `aiConsentProvider` (rodzina po id
   osoby) czyta i zapisuje `grafikomat.ai-consent.<id>` w `Prefs` (bezpieczny schowek; wartość = chwila zgody w UTC),
   `AiConsentGate` stoi przed `RequestsChat` w `EmployeeChatPage` (gdy `assistantReads`) i przed
   `ManagerAssistantChat` w `ManagerChatPage` (gdy `assistantEnabled` lokalu; zanim to przyjdzie, liczy się jako
   włączony). „Nie teraz” zamyka stronę czatu. Wycofanie w `MyDataScreen` (sekcja widoczna tylko po zgodzie).
   Serwer się nie zmienia: bez zgody aplikacja po prostu nie wysyła wiadomości. Testy: `pumpApp(aiConsent:)`
   (domyślnie zgoda dana, żeby stare testy czatu działały), `requests_test.dart`, `manager_chat_test.dart`,
   `auth_screens_test.dart`.
3. **Link do polityki (Flutter).** `lib/features/auth/privacy_link.dart` (`PrivacyLink`): `apiOrigin` +
   `/prywatnosc` przez `PhoneBridge.openWebsite`; bez przeglądarki podaje adres do wpisania. Na ekranie logowania, w
   „Twoje dane” i pod zgodą.
4. **Karta sklepu.** `mobile/store/listing.md` (teksty między znacznikami `<!-- pole -->`),
   `mobile/tool/store_lengths.py` sprawdza limity znaków, `mobile/tool/store_graphic.mjs` rysuje grafikę promocyjną
   Google Play 1024×500 (JPEG, bez kanału alfa) z nazwy i podtytułu karty, kroju aplikacji i znaku Wordmark.
5. **Założenia.** Zgoda tylko w aplikacji na telefon (wymóg Apple), nie na stronie. Adres wsparcia App Store to
   sekcja kontaktowa polityki (`/prywatnosc#kto`), bez osobnej strony pomocy. Na start sklepy tylko w Polsce.

<a id="s55"></a>

## 55. Znak i tytuł w karcie przeglądarki (1.12.2026)

Zakres: spec.md, „UX i wygląd” (Piotr: karta przeglądarki pokazywała globus zamiast znaku).

1. **Pliki.** `frontend/public/` (Vite kopiuje go do `dist/` bez zmian, Caddy podaje przez `file_server`):
   `favicon.svg` i `favicon.ico` (16 i 32 px, PNG w środku) do karty, `apple-touch-icon.png` (180 px, bez
   przezroczystości) na ekran iPhone'a, `icon-192.png` / `icon-512.png` i `icon-maskable-512.png` (ta sama warstwa
   co ikona adaptacyjna aplikacji na Androidzie) w `manifest.webmanifest`. `index.html` linkuje je i ustawia
   `theme-color` na kolor papieru.
2. **Rysunek.** `scripts/app-icons.mjs` (`npm run app:icons`) rysuje je razem z ikonami aplikacji. Do karty idzie
   `TAB_MARK`: znak z `Wordmark.tsx` przeniesiony na siatkę 16 px (ramka 1 px, nagłówek 5 px, linie kratki na pełnych
   pikselach), bo znak 28-jednostkowy wypada między pikselami i rozmywa się w 16 i 32 px. Duże ikony to zwykły znak
   na kolorze papieru, jak ikona aplikacji.
3. **Założenia.** Manifest ma `"display": "browser"`: skrót z ekranu telefonu otwiera stronę w przeglądarce jak
   dotąd, bez trybu osobnej aplikacji (od tego są aplikacje ze sklepów). Folder `mobile/web/` (szablon Fluttera na
   stronę) zostaje bez zmian, bo aplikacji Fluttera nie budujemy na stronę.
4. **Tytuł.** `<title>` w `index.html` to samo „Grafikomat”. Ekran z własną nazwą dopisuje ją na początku przez
   `usePageTitle(nazwa, ile nowych)` (`src/lib/page-title.ts`), bo wąska karta ucina koniec: „(2) Mój grafik | Grafikomat”.
   Woła się go raz na ekran, w układzie albo w samym ekranie: ekrany pracownika w układzie `_pracownik` ([108](#s108)),
   ekrany kierownika i zespołu w plikach tras ([110](#s110)), strony prawne w `LegalPage`. Bez nazwy nic nie robi, a po
   wyjściu z ekranu wraca samo „Grafikomat”.

<a id="s56"></a>

## 56. Testerzy z zagranicy i wspólne konto demo (3.12.2026)

Zakres: spec.md, „Konto recenzenta i lokal testerów”. Powód: serwis TestMyApps (14 testerów, głównie z Indii,
3–19.12.2026) zgłosił, że indyjskie numery dają błąd („Nie znamy tego numeru”, 404: nowy numer spoza Polski nie
dostawał kodu), i poprosił o jedno wspólne konto. Konto recenzenta już było, ale przy kilkunastu osobach naraz
odpowiadało 429 (60 s między kodami, 5 kodów na godzinę na numer), a kod po jednym logowaniu był zużyty.

1. **Numery z innych krajów w teście** (wybór Piotra na karcie, 3.12.2026). `login.may_receive_code`: przy
   `purpose="login"` i wolnym miejscu nowy numer spoza +48 dostaje `JOINING_TESTERS`, jeśli jest komórką
   (`normalize_phone(..., mobile=True)`, te same typy co zaproszenia). Inny numer z zagranicy, gdy test trwa, słyszy
   `NOT_MOBILE` (400). `_too_many_abroad`: kody `for_testers` na numery spoza +48 z ostatnich 24 h, z blokadą
   doradczą, najwyżej `TESTERS_CODES_ABROAD_PER_DAY` (40; 0 = bez limitu), potem 429 z `TESTERS_ABROAD_FULL`. Limit na
   nowe numery z jednego adresu IP (`REGISTER_NUMBERS_PER_IP_PER_HOUR`) liczy teraz powody `REGISTERING` i
   `JOINING_TESTERS` (to samo co wcześniej „nowy numer”). Rejestracja firmy dalej tylko z +48. Bez testu nowy numer
   z zagranicy dostaje `FOREIGN_UNKNOWN` (bez „Załóż firmę”).
2. **Wspólne konto demo.** Dla `review_phone()`: `_issue_code` zapisuje kod bez sprawdzania limitu numeru i odstępu
   60 s (limit na IP zostaje, przed nim nic się nie zmienia), `verify_login_code` przyjmuje stały kod także na
   wyzwaniu, które ktoś już użył (ważność 5 minut i 5 prób na wyzwanie zostają; przy wyczerpanych próbach nowa prośba
   o kod daje świeże wyzwanie od razu).
3. **Usunięte konto demo.** Nowy powód `REVIEWER`: numer recenzenta bez konta dostaje kod tylko, gdy firma
   przykładowa istnieje, i nigdy nie dostaje `JOINING_TESTERS` ani `REGISTERING` (wcześniej po „Usuń konto” polski
   numer recenzenta przy włączonym teście dołączał do lokalu testerów, a jego kod jest publiczny). Przy logowaniu
   `review_data.rejoin` zakłada konto Alicji Nowickiej od nowa: kierownik lokalu przykładowego z profilem sprzedawcy,
   i przenosi na nią przypisania usuniętych kont firmy przykładowej (`user.deleted_at` niepuste) od dziś. Bez
   aktywnego lokalu w firmie przykładowej: 404 i konto nie powstaje.
4. **Założenia.** Bez zmian w API i aplikacjach (ekran logowania pokazuje `detail` jak dotąd; w aplikacji tester
   wybiera kraj „Indie” albo wpisuje numer z +91). Czy SMS dojdzie do Indii, zależy od bramki szybkisms.pl i
   operatorów (w Indiach SMS-y od nadawców bez rejestracji DLT bywają odrzucane); nieodebrany SMS to odpowiedź 503
   albo brak SMS-a, a testerzy mają konto demo. `review_account` podaje w tekście dla sklepów przycisk „Wyślij kod SMS”.

<a id="s57"></a>

## 57. Sesja przedłużana używaniem także na stronie (14.12.2026)

Zakres: spec.md, „Logowanie i zaproszenia” (Piotr: „wyłącz automatyczne wylogowywanie”).

1. **Middleware.** `apps/core/sessions.py`, `KeepSessionAliveMiddleware` (po `AuthenticationMiddleware`):
   pierwsze uwierzytelnione żądanie dnia, ze strony albo z aplikacji, zapisuje dzień w sesji (`grafikomat_used_on`).
   `SessionMiddleware` zapisuje wtedy sesję z końcem za `SESSION_COOKIE_AGE` (60 dni) i wysyła przeglądarce ciasteczko
   z nową datą; aplikacje dostają ten sam klucz, więc nagłówek się nie zmienia. Jeden zapis dziennie na sesję zamiast
   `SESSION_SAVE_EVERY_REQUEST` przy każdym żądaniu. Logika przeszła z `NativeAppMiddleware.process_view`; stary klucz
   `grafikomat_app_used_on` zostaje w starych sesjach aplikacji bez znaczenia.
2. **Założenia.** „Wyłącz wylogowywanie” = sesja trwa, dopóki ktoś używa Grafikomatu, a kończy się po 60 dniach
   przerwy (jak w aplikacjach). Sesji bez końca nie ma, bo porzucone ciasteczko na cudzym komputerze działałoby
   zawsze. Panel admina Django używa tej samej sesji, więc też się przedłuża. Sesje zalogowane przed wdrożeniem
   przedłużą się przy pierwszym wejściu po nim.

<a id="s58"></a>

## 58. Konto zespołu Grafikomatu (14.12.2026)

Zakres: spec.md, „Konto i panel zespołu Grafikomatu”. Powód: przy wdrożeniu zespół chce ustawić firmę,
zanim ludzie lokalu zaczną z niej korzystać.

1. **Dane.** `User.is_support` (accounts 0005, ustawia tylko superadmin w adminie, filtr na liście kont) i
   `Membership.hidden` (tenancy 0006, widać w adminie). `Invitation.role` może być teraz także `owner`.
2. **Dostęp.** `tenant_context`: konto z `is_support` bez członkostwa w firmie dostaje przy pierwszym zapytaniu
   ukryte członkostwo właściciela (`context.support_membership`, `get_or_create`). Ukryte członkostwo otwiera firmę
   tylko, dopóki konto ma `is_support` (`context.has_access`, też dla push). Dzięki temu wszystko, co może właściciel,
   działa bez osobnych uprawnień, a `TenantContext.is_support` mówi, że to zespół.
3. **`GET /me`.** `MeOut.support` i `MyCompanyOut.support`. Konto zespołu dostaje wszystkie firmy (rola `owner`,
   `support: true`) obok tych, w których naprawdę pracuje (z ich rolą). Ukryte członkostwa nie są nigdy pokazywane
   jako zwykłe, także po odebraniu flagi.
4. **Ukrycie.** Listy ludzi idą z `EmployeeProfile`, więc zespołu na nich nie ma. Dodatkowo: `location_manager_ids`
   pomija ukryte członkostwa (bez powiadomień), `deletion.check` ich nie liczy (ani jako drugi właściciel, ani jako
   kandydat do przejęcia; konto zespołu usuwa się bez przekazywania firm), `invitation_problem` je pomija,
   `POST /locations/{id}/employees/me` daje 403. `User.shown_name` = „Zespół Grafikomatu” dla zespołu: autor wersji
   grafiku, historia zmian, decyzje o godzinach, zapraszający.
5. **Zakładanie i przekazanie firmy.** `create_company` zakłada zespołowi ukryte członkostwo; `start_trial` daje okres
   próbny każdej firmie zespołu. Zaproszenie z rolą `owner` wysyła tylko zespół (inni: 403). `accept_invitation`:
   właściciel zostaje właścicielem (kierownik traci listę lokali, bo zarządza wszystkimi), ukryte członkostwo
   przyjmującego zespołu staje się zwykłym z rolą z zaproszenia.
6. **Strona.** Panel kierownika: link „Załóż firmę” w nagłówku dla zespołu (od sekcji 62 „Panel zespołu”), pasek „Jesteś tu jako zespół Grafikomatu,
   niewidoczny dla ludzi tej firmy.”, wybór „Jako właściciela firmy” przy zapraszaniu (wyklucza „Jako kierownika”),
   „(właściciel)” na liście zaproszeń, bez „Dodaj mnie jako pracownika”. Ekran zaproszeń: rola „właściciel firmy”
   (też w aplikacji Flutter).

Założenia: zespół widzi od razu wszystkie firmy (Piotr: „wszystkimi lokalami na raz”), bez zgody każdej firmy.
Bez osobnego dziennika wejść: kto z zespołu co zmienił, widać w tych samych polach co dziś (`by`, `created_by`,
`decided_by`, `invited_by`). Asystent kierownika działa dla zespołu jak dla właściciela, a jego koszt liczy się przy
koncie zespołu. Lista firm to zwykły wybór firmy w nagłówku panelu (przy kilkudziesięciu firmach wystarczy).

<a id="s59"></a>

## 59. Przegląd asystenta (24.12.2026)

Zakres: spec.md, „Asystent”. Tylko backend, bez zmian w API i bez migracji.

1. **Sprawdzanie odpowiedzi** (`tools.check_answer`, `verified_answer`). Każdy odczyt zostawia `ReadEvidence` (kwoty,
   godziny, daty, osoby z ich liczbami). Odpowiedź z samych słów jest sprawdzana tak: kwota musi być w danych, w
   raporcie godzin przy właściwej osobie; suma i różnica podanych liczb też jest w porządku. Najpierw `Toolbox.review`
   odsyła ją raz do modelu z powodem, dopiero potem aplikacja pokazuje raport (`UNSURE_FIGURES`) albo, gdy kwoty nie
   ma skąd wziąć, `NO_VERIFIED_DATA`. Inne liczby i godziny tylko odsyłają do modelu, nigdy nie zastępują odpowiedzi.
   Pytania ogólne nie wymagają odczytu. Odpowiedź wysłana razem z odczytami czeka na ich wyniki.
   Kwota w nazwie odczytanej rzeczy (dodatek „Noc 6 zł”) nie jest twierdzeniem o pieniądzach, gdy odpowiedź cytuje tę
   nazwę dosłownie (`ReadEvidence.names`); ta sama kwota podana poza nazwą dalej wymaga danych. Gdy obok stoi kwota
   potwierdzona w danych, wystarczy też nazwa skrócona albo w innych znakach i zdanie o samej nazwie
   (`_amounts_of_names`: „6 zł za godzinę, w nazwie ma dopisek o 99 zł”). Kwota znana tylko z nazwy wraca do modelu z
   własnym powodem (`IN_A_NAME`). Godziny dodatku liczą się jako odczytane, więc „8 godzin, do 48 zł za noc” przechodzi.
   Gdy i druga odpowiedź o dodatkach albo stawkach nie zgadza się z `pay_settings`, zamiast odmowy kierownik dostaje
   ich listę od aplikacji (`pay_lists`, `_own_list`), a pytanie o zarobek dalej kończy się odmową.
   Liczby próśb liczy aplikacja (`counts.py`): `period_requests` oddaje je gotowe (`counts`: wszystkie, odczytane,
   czekające na przeczytanie). Odpowiedź z inną liczbą albo z listą, na której kogoś brakuje, wraca do modelu raz z
   prawdziwymi liczbami i nazwiskami. Gdy liczba dalej jest zła, a także od razu w odpowiedzi nad planem, zdanie z nią
   zastępuje zdanie aplikacji (`right_requests`: „Wszystkich próśb jest 5 (odczytane: 3, czekają na przeczytanie:
   2):”), o ile model czytał jeden okres i nie chodzi o jedną osobę. Liczba osób mniejsza niż lista pod nią wraca raz
   (`counts.miscounted`; liczby jednego zdania się sumują, więc „3 prośby odczytane i 2 czekające” nad pięcioma
   pozycjami jest w porządku).
   Nazwa przycisku „Popraw grafik” przechodzi tylko wtedy, gdy ten przycisk jest na ekranie (`draft_button.py`): przy
   szkicu nad grafikiem, o którym mowa, model dostaje odpowiedź raz z powrotem, a potem znika samo polecenie
   naciśnięcia go, a gdy tak się nie da, całe zdanie, i aplikacja dopisuje, że szkic już jest i którym przyciskiem
   go zmienić, jeśli usunięte zdanie taki nazywało („Usuń miejsce”, `IN_A_DRAFT`). Liczbę i rzeczownik uzgadnia na
   końcu `services.right_words` („są 5 prośby” → „jest 5 próśb”). Gdy odpowiedź z
   „Historii zmian” nazywa zasadę „bez wyjątków”, a najnowszy odczytany wpis tej zasady tego nie mówi
   (`_strict_by_mistake`), model dostaje ją raz z powrotem (`NOT_STRICT`): to, czy zasada ma wyjątki, różni się
   między lokalami.
   `ReadEvidence` zbiera kilka odczytów naraz: w raporcie godzin osobno dla miesiąca (`ReportFigures`: osoby, sumy,
   lokale, stanowiska, dni). Zdania dzieli `_pieces`; zdanie bez imienia należy do osób z poprzedniego.
2. **Ponawianie** (`llm.may_retry`, `RETRY_DELAYS`): połączenie, 408, 429, 5xx, błąd dostawcy w odpowiedzi 200 i nie-JSON;
   nigdy 401, 402 i 404. Każda płatna próba liczy się w kosztach.
3. **Numery** (`people_list.number_spans`, `privacy.redact_text`): data, zakres dat i godziny to nie telefon; liczba bez
   cudzysłowu w wyniku narzędzia (JSON) nie jest nigdy ukrywana; PESEL i inne długie numery to „[numer]”.
4. **Prośby pracownika** (`services._checked_preferences`):
   - `published_days`: dni, których grafik wyszedł we wszystkich lokalach osoby. Prośba tylko o nie →
     `needs_manager`, `PUBLISHED_REPLY` i powiadomienie `request_for_manager`; część wiadomości → `partial`, notatka
     i powiadomienie; na stałe → notatka, że zadziała później.
   - Dni spoza okresu są odcinane z notatką (`OTHER_MONTH_NOTE`, `PAST_NOTE`), nadwyżka ponad `MAX_PREFERENCES` też.
   - `_join_days`: dzień tygodnia i jego daty naraz = dzień tygodnia, gdy wymieniono wszystkie, a same daty, gdy część.
   - Czat okresu obejmuje wiadomości z jego miesięcy sprzed prośby o dyspozycje (`context.chat_q`, `same_chat`):
     historia, pytania czekające i korekty.
   - `_confirmed_reading`: samo „tak” zapisuje odczyt trzymany w `assistant_answer` pytania.
   - `without_promises`: gdy nic się nie zapisało, z odpowiedzi modelu znikają zdania „Zapisałem…”, „Przekażę…”
     i „Kierownik weźmie to pod uwagę”, razem ze zdaniem, które bez nich wisi w powietrzu. Gdy nic nie zostaje i nie ma
     notatki, stoi `NOT_UNDERSTOOD_REPLY`.
   - Prośba o zmianę napisana w lokalu głównym liczy się w drugim lokalu przez zmianę o tej samej nazwie, a gdy jej
     tam nie ma, nie liczy się wcale (`problem_builder._local_shifts`).
5. **Odczyt** (`readings.clean`): pole innego typu z wartością „nic” (0, 1 zmiana dziennie, zbędna flaga) nie odrzuca już
   całości; „nie to stanowisko” zapisane flagą innego typu zostaje „nie”; „nie chcę zamykać” przy kilku zamykających
   zmianach to `limit_zmian` 0 z `closing`. Podsumowanie limitu na cały okres w dni tygodnia mówi „łącznie w okresie
   grafiku”.
6. **Plan kierownika** (`services.check_plan`): `MAX_ACTIONS` 30; `_instruction_key` wykrywa powtórzone polecenie;
   `_places_of_removed` daje poprawionemu miejsce starego (chyba że kierownik pisze „na koniec”); przesunięte zasady
   wracają na listę od góry, więc każda kończy na miejscu z planu; `_what_is_unknown`, `_never_staffed`.
   `agreements.takes_agreements`: okres ma własne ustalenia także wtedy, gdy ma szkic bez prośby o dyspozycje.
   `copyable` nie proponuje poleceń z datami spoza nowego okresu.
7. **Nazwy w narzędziach** (`tools.chosen_names`, `chosen_people`): najpierw ta sama nazwa („Piekarz”, nie „Pomocnik
   piekarza”; „I zmiana”, nie „II zmiana”), potem te same słowa w innej formie, na końcu podobne. Osoba w dowolnej
   kolejności i odmianie. Gdy nikogo takiego nie ma w wyniku, model dostaje o tym zdanie zamiast samej pustej listy.
8. **Po testach na prawdziwym modelu** (24.12.2026):
   - `hours_report` ma `date_from`/`date_to` (dowolny zakres) i sumy `by_location`, `by_position`, `by_day`,
     `by_person` z `reports.api.parts_between` (te same zaokrąglenia co raport; to wynik narzędzia, nie endpoint).
     Zawężenie do stanowiska liczy tylko zmiany na nim. Nadgodziny nazywają się w wyniku `nadgodziny` i
     `krócej_niż_grafik`.
   - `readings.weekdays_as_written`: dzień tygodnia odczytu musi paść w wiadomości albo w odpowiedzi; jeden pomylony
     dzień aplikacja poprawia sama, inaczej pyta. `tools.right_weekdays` usuwa z odpowiedzi dzień tygodnia, który nie
     pasuje do daty obok (listy i zakresy dni zostawia).
   - `readings.weekdays_in_ranges` (prośby pracownika i polecenia kierownika): dni tygodnia obok zakresu, który jest
     całym miesiącem albo mieści wszystkie takie dni okresu, znaczą „te dni w tym zakresie”. „Anna w lutym bez niedziel”
     to niedziele lutego, a nie niedziele i cały luty. Krótszy zakres obok dni tygodnia dalej się z nimi sumuje.
   - `services._month_as_written`: polecenie o osobie z jednym nazwanym miesiącem („ranne zmiany w lutym”) i bez dni
     dostaje dni tego miesiąca, od dzisiaj, chyba że ustalenia są właśnie na niego. Przy ustaleniach na inny okres plan
     mówi, że te dni są spoza niego, zamiast zmieniać tamten grafik. Gdy okres ustaleń nie ma jeszcze wersji, skutek
     liczy się na najnowszym grafiku lokalu, więc uwaga `COUNTS_IN` nazywa okres polecenia. W wiadomości z kilku zdań
     miesiąc dotyczy osoby nazwanej w tym samym zdaniu, a przy poleceniu ułożenia grafiku jest miesiącem tego grafiku.
   - `services._one_month_only`: „w lutym…” bez „na stałe”, „zawsze” i podobnych (`LASTING_WORDS`) nie jest na stałe.
   - `chce_pracowac` ze zmianą i bez dni staje się `typ_zmiany` z `rather` (chętniej ta zmiana).
   - `_kept_from_the_manager`: gdy odpowiedź mówi, że nie przekazuje wiadomości kierownikowi (`NOT_PASSED_ON`), nic
     się nie zapisuje i nie ma pytania, bo z prośbą kierownik zobaczyłby całą treść.
   - `OFFERS`, `PUBLISHED_OFFER_REPLY`: chęć pracy w opublikowane dni kieruje do „Zmian do wzięcia”. Dni z innego
     opublikowanego miesiąca idą do kierownika z powiadomieniem jak dni z tego okresu.
   - `check_plan`: osoba z `is_active=False` jest pomijana z `SWITCHED_OFF_NOTE` (plan, który przy tym usuwa inne
     ustalenia, jest zablokowany). `_never_arranged`: okres bez wersji grafiku nie blokuje reszty planu, a uwaga
     `FIRST_ARRANGE` wskazuje przycisk (dotąd punkt „Asystent” sekcji o „Ułóż inaczej” blokował cały plan).
   - `validator`: osoba na dwóch miejscach jednej zmiany „zajmuje już miejsce na tej samej zmianie” zamiast „ma dwie
     zmiany w tym samym czasie: X i X”.

Znane ograniczenia (dwa pierwsze zniknęły w sekcji 63): sprawdzanie liczb nie pilnuje, czy suma podana przy lokalu jest sumą tego lokalu;
„28 lutego albo 1 marca” (dwa okresy) idzie do kierownika.

Założenia: prośba o dni z opublikowanym grafikiem powiadamia kierowników, bo do „Dyspozycji” zamkniętego okresu nikt
już nie zagląda.

<a id="s60"></a>

## 60. Przygotowanie do produkcji: poprawki po testach (24.12.2026)

Prośba Piotra: „przygotuj wszystko na produkcje i odpal subagentów żeby wszystko testowali”. Aplikacja na Androida jest
od tego dnia publiczna w Google Play. Testy objęły stronę pracownika, kierownika i bezpieczeństwo.
Błędy, które blokowały publikowanie grafiku, i czytanie plików XLSX opisuje sekcja o przeglądzie całego kodu.

1. **Dane, których API nie przyjmie, dostają zdanie, a nie błąd 500**: znak NUL w tekście (`config.api.CleanTextParser`),
   JSON ponad 2,5 MB (413), miesiąc oddalony o ponad 5 lat w `GET /me/requests`. Te same godziny
   początku i końca w „Zmień godziny sam” to pomyłka, nie doba.
2. **Strona.** „Kiedy mogę”: gdy zaznaczenia się nie zapisały, wyjście z ekranu albo zmiana miesiąca pyta, co zrobić (jak
   w aplikacji). „Weź zmianę” po odmowie odświeża listę i mówi dlaczego (też w aplikacji). Przeciąganie w grafiku
   trafia w zmianę pod kursorem (`pointerWithin`). Link otwarty bez zalogowania (np. z powiadomienia) otwiera po
   zalogowaniu ten sam ekran: `/logowanie?powrot=…`, tylko adresy aplikacji (`features/auth/return-path.ts`).
3. **Serwer.** Caddy: HSTS, CSP i zakaz osadzania strony (Zod bez `new Function`, `jitless` w `main.tsx`), zapytania do API najwyżej 5 MB. Logi kontenerów najwyżej 50 MB
   każdy. Po wdrożeniu znika pamięć podręczna obrazów nieużywana od tygodnia. Nieudana kopia bazy wysyła wiadomość na
   `DEPLOY_ALERT_URL`. `DEPLOY_WINDOW=3-4` (opcjonalnie) wpuszcza nowe wersje tylko w nocy. Przy wdrożeniu startuje
   najpierw samo API, stare Caddy pokazuje stronę, a zapytania czekają do 60 s na nowe API: w próbie na kopii serwera
   338 zapytań bez błędu, najdłuższe 13 s (wcześniej strona znikała na 35 s).
4. **Druga tura testów (nowa firma od zera, aplikacja na telefon).** Usunięcie konta z przyszłymi zmianami w
   opublikowanym grafiku powiadamia kierowników lokalu (`account_deleted`, bez nazwiska), a przejęcie firmy nowego
   właściciela (`company_taken_over`). „Kiedy mogę” osoby z dwóch lokali otwiera okres, którego termin jeszcze trwa, gdy
   oba zaczynają się tego samego dnia. „Zrezygnuj” ze zgłoszenia już rozpatrzonego odświeża listę. Zaproszenie
   kierownika i właściciela mówi o układaniu grafiku. W firmie tylko do odczytu „Nowy okres grafiku” jest nieaktywny, a
   komunikat prowadzi do „Dostęp”.

<a id="s61"></a>

## 61. Przegląd kodu (24.12.2026)

Zakres: spec.md, „Generator”, „Edycja i publikacja”, „Słaba sieć i praca kilku osób naraz”. Bez migracji i bez zmian w API. (Sekcja 60: przygotowanie produkcji.)

1. **Kolejność blokad**, wszędzie ta sama: firma → okres (kilka: według id) → oddana zmiana i zgłoszenie albo
   przypisanie → osoba. Zaczyna ją `editing.lock_period` (edycja, przypięcie, miejsca, publikacja, usuwanie grafiku,
   zapis wyniku układania), a w oddawaniu zmian i w godzinach `_lock_period` (sam okres). Dane, od których zależy
   decyzja, czytamy dopiero po blokadzie. Blokady firmy, okresu i osoby są `no_key=True` (`FOR NO KEY UPDATE`), więc nie
   czekają na nie wiersze, które tylko na nie wskazują. Testy z dwoma wątkami: `tests/test_schedule_races.py`
   (`at_once` w `conftest.py`).
2. **Zmiany, które się zaczęły.** `Problem.started` zamraża dzisiejsze opublikowane zmiany, które się zaczęły;
   `editing.to_fix` (publikacja) i `validator.is_past` (układanie) pomijają problemy dotyczące tylko minionych zmian,
   oprócz dwóch zmian naraz. Kierownik, który poprawia zmianę po jej rozpoczęciu, przypina ją (`apply_changes`).
3. **Wymuszenia.** `validator.FORCEABLE`: co edytor pozwala wymusić; `validator.WAIVABLE`: co walidator uznaje za
   zdecydowane przez kierownika, czyli także stanowisko (wymusza je tylko zmiana na opublikowanym grafiku,
   `manager_reassign` i `manager_swap`, i zapisuje `Assignment.forced`).
4. **Puste przypięcia** (`problem_builder._drop_empty_pins`): przypięcie na przyszły dzień osoby, której nie ma w lokalu
   albo która nie ma stanowiska, nie trafia do układania; notatka w szkicu.
5. **Duży lokal** (60 osób, 620 zmian): podgląd przeciągania 18 s → 1,8 s (walidator pisze zdania dopiero, gdy są
   potrzebne, a tygodnie i weekendy liczy raz; `editing._around` czyta inne grafiki raz), listy oddanych zmian czytają
   każdy grafik raz (`marketplace.services.check_offers`).

Założenia: imiona osób, które usunęły konto, zostają w starych powiadomieniach kierowników (to historia tego, co się
stało). Dwie zmiany w tym samym czasie, na które kierownik sam się zgodził, trzeba rozdzielić przed następną publikacją.

### Runda 2 (25.12.2026): silnik, panel kierownika, strona pracownika

Też bez migracji i bez zmian w API.

1. **Czy zmiana dodaje problem** (`engine/explain.py`: `added_violations`, `new_waived_violations`). Dotąd porównywaliśmy
   zdania, więc „ma 40 h” po zabraniu zmiany komuś, kto miał 48 h, było nowym problemem: odmowa, a przy zdejmowaniu nie
   ma kogo wymusić. Teraz naruszenie ma rozmiar (`Violation.excess`) i liczy się tylko nowe albo większe. `gained` to
   miejsca, które kogoś dostają: wcześniejsza zgoda kierownika na tę osobę nie obejmuje jej nowej zmiany.
2. **Fakty.** `Violation.counted`: zmiany, z których wynika przekroczony limit. Gdy wszystkie już się zaczęły, naruszenie
   nie zatrzymuje ani układania, ani publikacji (`editing.to_fix`).
3. **Generator** sprawdzony z pełnym przeglądem wszystkich obsad na małych losowych problemach (ponad 13 000) i losowymi
   ciągami ręcznych zmian (ok. 25 000 bez ślepego zaułka). Znane różnice względem walidatora: „równy podział” jako zwykła
   zasada przy stanowisku z jedną osobą waży trochę mniej.
4. **Usunięcie miejsca** liczy się jak każda zmiana (`added_violations`): odmowa tylko wtedy, gdy przybywa problemów.
5. **Zapis i odczyt na stronie** (`api/query-defaults.ts`). Zmiana idzie do serwera od razu także bez sieci (TanStack
   Query wstrzymywałby ją po cichu i wysłał kiedyś później); wyjątkiem jest kalendarz „Kiedy mogę”, który czeka na sieć
   i to mówi. Po 404 albo 409 ekran czyta wszystko od nowa (`reloadWhenOutdated`). Ekran znika pod błędem tylko wtedy, gdy
   nie ma nic do pokazania (`failedToRead`).
6. **„Kiedy mogę”**: nieudany zapis próbuje sam jak odczyt (`shouldRetry`); po 2 s czekania („Zmiany jeszcze się nie
   zapisały”) wyjście pyta. Dni, które kierownik w międzyczasie zamknął (409), aplikacja odkłada i wysyła resztę. To samo
   w aplikacji na telefon.
7. **Pliki ekranów**: zakładki pracownika wczytują się z góry (`preload="render"`), więc działają też bez internetu. Plik,
   którego już nie ma (nowa wersja strony), wczytuje stronę raz od nowa; bez internetu strona zostaje (`ScreenError`).
8. **Karty przeglądarki** (`lib/other-tabs.ts`): identyfikator zalogowanej osoby w `localStorage` mówi innym kartom, że
   zalogował się ktoś inny albo nikt; wtedy wczytują się od nowa.
9. **Siatka grafiku**: przeciąganie palcem po przytrzymaniu 0,3 s, następne dopiero, gdy poprzednie jest zapisane.
   Czytniki ekranu słyszą polskie zdania (`lib/drag-words.ts`).
10. **Usunięte stanowisko** zostaje przy osobach w grafikach, w których na nim pracują (`_VersionReader.employees`),
    i w dodatkach do stawek.
11. **Noc zmiany czasu**: „teraz” liczymy w czasie lokalu także w powtórzonej godzinie (strona i aplikacja).

### Runda 3 (25.12.2026): logowanie, aplikacja na telefon, drobniejsze zgłoszenia

Bez migracji i bez zmian w API. Punkty 5–8 dotyczą aplikacji, więc przychodzą z następną wersją w sklepach.

1. **Limity kodów** (`apps/accounts/login.py`). Odmowa po limicie też zostawia wiersz, więc liczy się do limitu adresu;
   numer, który już pytał, nie zajmuje drugiego miejsca wśród nowych numerów adresu. „Usuń konto” kasuje numer i kod,
   ale adres i czas próśb zostają na dobę (`deletion.py`), bo to z nich liczą się limity.
   `INVITED_CODES_ABROAD_PER_DAY` (100): kody na numery spoza +48, które nie mają konta; osoba z kontem nigdy na ten
   limit nie trafi. `docker-compose.yml` przekazuje go i `TESTERS_CODES_ABROAD_PER_DAY` do kontenerów (dotąd nie).
2. **Konto demo** (`login.is_shared_demo`, `login._has_public_code`): stały kod działa tylko dla konta firmy
   przykładowej; to konto nie zakłada firm i nie przyjmuje zaproszeń (409). `review_account --reset` najpierw sprawdza
   numery, potem usuwa, i nie rusza kont innych ludzi, którzy tylko byli w firmie przykładowej.
3. **Kolejność nazwisk** (`apps/core/names.py`: `polish_order`, `by_surname`): każda lista osób z API.
4. **Cel godzin** w nowych lokalach (`rules/defaults.py`: wszystkie zasady z `default_enabled`). Generator nie daje wagi
   celowi, którego nikt nie ma, tak jak ocena. Istniejących lokali nie zmieniamy: nie wiadomo, gdzie kierownik wyłączył
   zasadę świadomie, więc mówi o tym formularz osoby (`EmployeeForm`, `targetIgnored`).
5. **Kto jest zalogowany** (`session/session.dart`): `Me.put` przyjmuje to, co serwer właśnie odpowiedział, zamiast
   czytać jeszcze raz; `Me` sam słucha `sessionEndedProvider` (koniec sesji w innym zapytaniu). Kod, który ma się
   wykonać po zamknięciu ekranu, bierze `ProviderContainer` przed zapytaniem (`signOut`, `refreshSchedule`).
6. **Okna** (`ui/sheet.dart`, `closeSheet`): po odpowiedzi zamyka się tylko okno, które jest na wierzchu.
7. **Czytanie do skutku**: `api/polling.dart` (`readUntilDone`: czat, „Układam grafik…”), `ReadRetries` w
   `api/errors.dart` (próby liczone na adres i przerwę w sieci), `outdatedProvider` (404 i 409 po zmianie czytają
   wszystko od nowa), powrót do aplikacji czyta od nowa także `GET /api/me`.
8. **„Kiedy mogę”** trzyma miesiąc, w którym ktoś zaznacza; dotknięcie powiadomienia otwiera jego ekran za każdym razem
   (`openLink`). Czytnik ekranu: wybór kraju działa, pole numeru ma nazwę, strzałki miesiąca czytane raz.
9. **Logi**: `httpx` i `httpx2` od `WARNING`, bo adres zapytania do Apple kończy się tokenem telefonu.

Druga część rundy (testy zasad, awarii, dużego lokalu, małych telefonów, admina i powiadomień):

10. **Wynik układania zapisuje się tylko na tych samych decyzjach** (`generation._decided`): opublikowany grafik oraz
    przypięcia i zmiany wymuszone najnowszej wersji są czytane przed zbudowaniem zadania i jeszcze raz pod blokadą
    okresów. Gdy ktoś w tym czasie oddał zmianę albo opublikował poprawkę, układanie kończy się błędem
    `CHANGED_MEANWHILE` („ułóż jeszcze raz”), a nie szkicem, który po cichu cofa tamtą decyzję.
11. **SMS z kodem wychodzi po zapisaniu kodu i zwolnieniu blokad** (`login._send_code`); nieudana wysyłka usuwa wiersz,
    więc nadal nie zużywa limitów. Przedtem trzecia osoba na jednym Wi-Fi czekała 30 s na bramkę, która milczy.
    API ma po 4 wątki na proces (`WEB_THREADS`): bez nich dwa takie czekania zatrzymywały stronę wszystkim (zmierzone:
    `/api/health` 9,6–19,8 s, z wątkami 0,0 s). gunicorn z wątkami nie przerywa żądania po 30 s, więc nic w API nie może
    czekać bez własnego limitu czasu. `solver` i `assistant` dostają 45 s na zatrzymanie, więc wdrożenie nie przerywa
    układania ani odpowiedzi (sprawdzone na `solver`: po SIGTERM kończy bieżące zadanie i dopiero wtedy wychodzi).
12. **Podgląd przeciągania** (`editing.check_drops`) liczy najwyżej `DROPS_BUDGET_S` (1,5 s), najbliższe dni najpierw;
    o brakujące miejsce ekran pyta przy najechaniu. W miesiącu 60 osób jedno złapanie osoby zajmowało proces na 10–12 s.
13. **Stała liczba zapytań na listach**: okresy lokalu (`scheduling.api._periods_out`: 39 → 14 zapytań), oddane zmiany
    (`marketplace.services`: ok. 100 → 39). Nowa lista z danymi z kilku tabel ma je czytać razem, nie w pętli.
14. **Szeroki grafik** (`ScheduleGrid`): kolumna ma najmniejszą szerokość (`COLUMN_WIDTH_REM`), a siatka przewija się w
    swoim oknie, z przyklejonymi dniami i nagłówkiem. „Dyspozycje” i „Godziny” stoją na `TableSheet` ([110](#s110)).
15. **Odmowa, gdy ktoś był pierwszy**: `useLostChange` (edycja szkicu, który ktoś właśnie opublikował albo usunął) i
    `useRefusal` + `GoneRefusal` (lista, z której znika wiersz razem ze swoim błędem: oddane zmiany, zgłoszone godziny,
    zaproszenia, także „Anuluj zaproszenie”, które dotąd przy każdym błędzie milczało); w aplikacji `ui/refusal.dart`.
    Odmowa 402 (dostęp firmy właśnie się skończył) też czyta wszystko od nowa, więc od razu widać pasek i wyłączone
    przyciski.
16. **Zasada „bez wyjątków” złamana za zgodą kierownika** nie jest już opisana jako spełniona (`verdict.ts`,
    `RulesList`); zdania o zasadach mają polskie końcówki (`validator._shifts_text`).
17. **Push** (`push.deliver`): po 3 telefonach z rzędu bez odpowiedzi usługi (`GIVE_UP_AFTER`) zadanie zostawia resztę jej
    telefonów (limit czasu to 10 s na telefon, więc 300 osób blokowało workera na 50 minut). Klucz jednej usługi,
    którego nie da się odczytać, nie zatrzymuje drugiej.
18. **Panel administratora**: „Dodaj” bez lokalu albo okresu pyta o brakujące pole zamiast błędu 500
    (`tenancy/base._fill_company`), listy nie przyjmują wierszy innej firmy (`tenancy.admin_base.CompanyOwnedForm`),
    numer zaproszenia zapisuje się tak jak numer konta, limit użyć kodu nie zejdzie poniżej już zużytych, a usunięcie
    firmy z rokiem grafików pokazuje liczby zamiast wypisywać każdy wiersz (`CompanyAdmin.get_deleted_objects`).
19. **Dostęp** kończy się o godzinie, w której się zaczął, więc ekran „Dostęp” podaje też godzinę.
20. **Aplikacja na małym telefonie i przy dużym tekście**: `ui/beside_button.dart` (`BesideButton`, `FieldPair`,
    `widthForText`: to, co się nie mieści obok siebie, stoi jedno pod drugim), `ui/bar_line.dart` (tytuły paska),
    `ChatColumn` (pole i „Wyślij” zawsze nad klawiaturą). Czytnik ekranu czyta wiersz jako całość: najpierw osoba, potem
    jej godziny; data „poniedziałek 28 grudnia”, a nie „28”, „pon”.
21. **Nieudany ponowny odczyt w panelu kierownika.** Każdy ekran pyta o `failedToRead(query)`, nie o `query.isError`
    (TanStack Query zostawia dane, ale ustawia `isError`), więc wdrożenie albo zerwane połączenie nie zdejmuje już
    ekranu razem z niezapisaną kolejnością zasad, obsadą czy otwartym oknem. Że dane mogą być stare, mówi
    `components/StaleNotice.tsx` w układach `/kierownik` i `/zespol`: karta nad dolnym paskiem, bo pasek u góry
    przesuwałby ekran pod palcem. Szukanie osób i firm porównuje `lib/search.ts` (`searchable`: bez polskich znaków).
22. **Nocne porządki** (`apps/core/tasks.py`): worker usuwa zadania zakończone ponad 30 dni temu
    (`KEEP_FINISHED_JOBS_DAYS`) i sesje, które wygasły. Dotąd obie tabele tylko rosły: same zadania uruchamiane co 10
    minut to 100 tysięcy wierszy rocznie, a każdy trafia też do codziennej kopii bazy.

### Dokończenie (25.12.2026): to, co przegląd najpierw tylko opisał

1. **Limit kodów z jednego adresu** (`login._too_many_from`) nie liczy kodów, którymi ktoś się zalogował. Dotąd 21. osoba z
   załogi na jednym Wi-Fi (albo za wspólnym adresem sieci komórkowej) czekała godzinę. Sprawdzanie cudzych numerów i kody,
   których nikt nie użył, liczą się jak dotąd. Liczą się też konto usunięte zaraz po logowaniu (jego wiersze tracą kod) i
   numer konta demo (jego kod jest publiczny). Wszystkich próśb razem, także z logowaniem, może być najwyżej 5 razy tyle
   (`CREW_ALLOWANCE`, 100 na godzinę): bez tego ktoś, kto czyta kody wynajętych numerów, wysyłałby SMS-y bez końca.
2. **Lokal wyjęty z grupy** (`PATCH /locations/{id}` z `group_id: null`, `tenancy.api._leave_group`) dostaje zasady i wagi
   grupy jako własne, tak jak przy usuwaniu grupy. Przy wejściu do grupy (`_join_group`) zasady ustawione tak samo i na tym
   samym miejscu, a także takie same wagi, znów idą za grupą, więc wyjęcie przez pomyłkę da się cofnąć.
3. **Publikacja poprawki** (`editing.stops_publishing`): problem, który ma już opublikowany grafik i który kierownik może
   pominąć (`FORCEABLE`), jest ostrzeżeniem (`accepted_problems`). Blokują: to, co poprawka dodaje albo pogarsza
   (`explain.added_violations` względem opublikowanego grafiku; zmiana tej samej osoby w innych godzinach jest nowa),
   osoba, która odeszła albo zmieniła stanowisko, i dwie zmiany naraz. Pierwsza publikacja działa jak dotąd.
4. **Zaproszenie do drugiej firmy**: po przyjęciu strona i aplikacja przełączają się na tę firmę (`onJoined`). Kto został w
   niej pracownikiem, trafia do „Mojego grafiku”, także gdy gdzie indziej jest kierownikiem.
   Poprawka z 26.12.2026: po następnym logowaniu taka osoba lądowała w panelu kierownika, którego lista „Firma” miała tylko
   firmy przez nią zarządzane, więc nic nie prowadziło do firmy, w której pracuje. Teraz lista ma wszystkie firmy
   (`routes/kierownik.tsx`; firma bez panelu otwiera `/grafik`), a strona startowa patrzy na firmę wybraną ostatnio na tym
   urządzeniu (`useSession().chosen`, `routes/index.tsx`), tak jak aplikacja na telefon. Firma, której panel jest otwarty,
   staje się wybraną, więc „Mój grafik” z panelu otwiera tę samą. W drugą stronę lista w ekranach pracownika
   (`routes/_pracownik.tsx`) otwiera panel firmy, w której ktoś jest tylko kierownikiem; wcześniej pokazywała mu błąd „Nie
   jesteś pracownikiem w tej firmie”.
5. **Konta usunięte przed poprawką z rundy 1**: migracja `tenancy.0007` usuwa przyjęte i odrzucone zaproszenia z numerem, którego nie
   ma żadne konto (numer i nazwisko osoby, która poprosiła o usunięcie danych). Żaden ekran ich nie pokazuje, ale lista
   zaproszeń lokalu (`location_invitations`, czyta ją też asystent kierownika) dalej je oddawała.

<a id="s62"></a>

## 62. Panel zespołu (25.12.2026)

Zakres: spec.md, „Konto i panel zespołu Grafikomatu”. Rozwija konto zespołu z sekcji 58.

1. **Backend.** Nowa aplikacja `apps/support` (bez modeli). `api.py`: `support_companies`, `support_company`,
   `set_company_access`; konto bez `User.is_support` dostaje 403. `overview.py` czyta wszystkie firmy naraz (kilka
   zapytań na całą listę, test sprawdza, że nie rośnie z liczbą firm), więc nie idzie przez `tenant_context` i nie
   zakłada ukrytych członkostw. `next_step`: `add_location` → `set_up_locations` → `invite_owner` (brak widocznego
   właściciela i czekającego zaproszenia z rolą `owner`) → `first_schedule` (żadna wersja grafiku czynnego lokalu nie
   jest `published`) → `null` („Działa”). Pierwsze są firmy założone ostatnio (`all_companies`, `-created_at`).
2. **Gotowość lokalu.** `apps/staffing/setup.py` (`missing_steps`, `STEPS`) liczy brakujące kroki wielu lokali naraz;
   `manager_overview` używa tego samego (bez zapytań na każdy lokal).
3. **Dostęp.** `Subscription.Source.TEAM`, model `billing.AccessGrant` (billing 0004: koniec, poprzedni koniec,
   notatka, kto, kiedy; w adminie tylko do odczytu), `billing.services.set_access` (blokada wiersza firmy jak w
   `redeem_code`; koniec = 23:59:59 wybranego dnia w Polsce, od dziś do `MAX_ACCESS_DAYS`) i `state_of` (stan z już
   przeczytanego wiersza). Bez `require_writable`, bo to sposób na wygasły dostęp.
4. **Strona.** `/zespol` (`routes/zespol.tsx`, tylko dla `MeOut.support`, inni wracają na `/`) i `features/team/`:
   `CompaniesScreen`, `CompanySetupScreen`, `TeamContext.openCompany` (wybiera firmę jak lista w nagłówku panelu
   kierownika i przechodzi na jej ekran). `/` prowadzi zespół do `/zespol`; po „Załóż firmę” zespół trafia do
   wdrożenia nowej firmy. W nagłówku panelu kierownika „Panel zespołu” zamiast „Załóż firmę”.
5. **Aplikacja Flutter.** Tylko nowy wygenerowany klient (`swagger_parser`), bez ekranów.

Założenia: dostęp bez kodu ustawia każde konto zespołu (jak zaproszenie właściciela), bo zespół to ludzie Piotra.
Lokal bez własnego kierownika jest w porządku, gdy firma ma właściciela („Prowadzi właściciel”). Panel nie ma asystenta
(nie dotyczy jednej firmy), a koszty asystenta zostają tylko w adminie.

<a id="s63"></a>

## 63. Cztery decyzje po przeglądzie asystenta (25.12.2026)

Zakres: spec.md, „Asystent” (druga lista). Migracja `availability` 0017; bez zmian w API.

1. **Zasady okresu** (`agreements.rule_items`). `AssistantRuleSet.rules` liczy się przed publikacją tylko dla
   `changed_codes`: każda taka zasada wchodzi na swoje miejsce z zapisanej listy między bieżące zasady lokalu
   (`base_items`). Same polecenia o osobach niczego nie kopiują (`rules` zostaje puste). `consume` przy publikacji zapisuje
   całą listę, więc „Ułóż inaczej” i poprawki opublikowanego okresu liczą te same zasady. Otwarte okresy sprzed zmiany
   też biorą teraz resztę z „Zasad”.
2. **Wiadomość do Piotra** (`apps/core/alerts.py`, wołane z `llm._tell_operator`): POST z tekstem na `DEPLOY_ALERT_URL`
   (nagłówek `Title`, jak `deploy/auto-update.sh`), przy 401, 402, 404 i 403 z `limit_source`. Bez wiadomości: 402
   z `openrouter_in_flight_budget` (mija samo) i 403 bez `limit_source` (jedna wiadomość zatrzymana przez moderację).
   Ten sam kłopot najwyżej raz na 6 godzin na proces, a gdy adres nie odpowiada, próba co 10 minut; błąd wysyłki
   trafia tylko do logu, bez adresu. Pusty adres = tylko log. Testy łapią wiadomości fixturą `alerts`.
3. **Liczba na wybrany tydzień** (`engine.problem.with_exceptions`, wołane w `problem_builder.requests`): `limit_zmian`,
   `limit_godzin` i `cel_godzin` tej samej osoby, od tej samej strony (pracownik albo kierownik w tym lokalu), o tym
   samym (zmiana, zamknięcia). Wersja na mniej dni trafia do `Request.excepted` ogólnej, a `Request.windows` pomija dni
   i tygodnie, których wszystkie dni w okresie tam są. Solver i walidator czytają te same okna. Limit dzienny ma wyjątek
   tylko od dziennego, limit na cały okres nie ma wyjątków. Obie liczby mogą być w jednej prośbie albo w dwóch;
   w jednej `readings.weeks_with_own_number` dopisuje zdanie, w których dniach liczy się osobna.
4. **Przerwa w prośbie na stałe** (`TextRequest.pauses`): prośba tylko na swój okres, która poprawia prośbę na stałe
   z wcześniejszego miesiąca, wskazuje ją zamiast ustawiać `ends_from`. `lasting_from` pomija prośbę, na którą wskazuje
   zapisana i nieodrzucona prośba tego okresu (miesiąca), więc usunięcie wyjątku przywraca ją bez dodatkowego kroku, a na
   listach tego miesiąca jest tylko wyjątek. Wyjątek przełączony na „Na stałe” zajmuje jej miejsce od swojego miesiąca.
   Korekta wyjątku przejmuje `pauses`; korekta prośby na stałe w jej miesiącu przepina na siebie jej wyjątki.
   `EmployeeReply.only_pauses`: sama przerwa bez nowego życzenia, zapisana jako odczyt typu `przerwa`
   (`TextRequest.PAUSE`), którego generator nie ocenia i który nie może być na stałe.

Założenia: osobna liczba na tydzień wygrywa też wtedy, gdy ogólną napisano później; wyjątek napisany na miesiąc nie robi
przerwy w okresie, który zaczyna się przed tym miesiącem (jak dotąd zakończenie). „Zakończ” w „Twoich prośbach” nadal
kończy prośbę na dobre.

<a id="s63a"></a>

## 63a. Kopia bazy poza serwerem (25.12.2026)

Decyzja Piotra: Cloudflare R2 (do 10 GB za darmo), bucket w jurysdykcji UE. Zakres: spec.md, „Kopia bazy poza serwerem”;
ustawienie i odtwarzanie: `docs/deploy.md`, sekcja 4.

1. `deploy/backup.sh` po zapisaniu zrzutu szyfruje go kluczem publicznym (`age`, pakiet Debiana) i wysyła do R2 samym
   `curl --aws-sigv4`, bez biblioteki S3. Sumę `Content-MD5` sprawdza R2. Klucz idzie do curl przez standardowe
   wejście, więc nie widać go na liście procesów. Do pięciu ponowień.
2. Bez ustawień `BACKUP_*` skrypt działa jak dotąd. Gdy są niepełne albo wysyłka się nie uda: kopia na serwerze zostaje, kod
   wyjścia 1 i wiadomość na `DEPLOY_ALERT_URL`. `deploy/update.sh` nie wysyła (`GRAFIKOMAT_OFFSITE=0`), żeby wdrożenie nie
   czekało na Cloudflare i nie zależało od niego.
3. R2 nie ma klucza tylko do dodawania plików (Backblaze B2, pierwszy wybór, ma). Kasowaniu i nadpisywaniu zapobiega Bucket
   lock na 12 dni, a usuwa reguła bucketu po 13 dniach (Cloudflare wykonuje ją w ciągu doby), razem najwyżej 14 dni.
4. Kopie na serwerze też znikają, zanim skończą 14 dni (`-mtime +12`; wcześniej znikały dzień lub dwa później), bo
   tyle podaje polityka prywatności.
5. Polityka prywatności wymienia Cloudflare. Testy: `backend/tests/test_offsite_backup.py` (udawane R2 samo liczy podpis).

<a id="s64"></a>

## 64. Przyciski odróżnione od tekstu (25.12.2026)

Zakres: spec.md, „Przyciski odróżnione od tekstu”. Analiza (trzy przeglądy: aplikacja, strona w szerokości telefonu,
badania) znalazła ~70 miejsc w aplikacji i ~200 przycisków na stronie, z czego najwięcej kłopotu robiły: przyciski
z samych słów (`TextButton`, wariant `quiet`), zwijane nagłówki wyglądające jak tytuły, niebieskie napisy, których nie
da się stuknąć, notki podobne do przycisków i ramki kontrolek o kontraście 1,4:1.

1. **Kolory.** `control` to ramki kontrolek (co najmniej 3:1 z każdym tłem), `accentEdge` dolna krawędź głównego przycisku.
   `line` zostaje tylko dla kart i podziałów. Strona: `frontend/src/styles/tokens.css` (`--color-control #6F7886`,
   `--color-accent-edge`; liczby w [107](#s107)). Aplikacja: te same wartości w `mobile/lib/ui/theme.dart`
   (`AppColors`), a do tego `cannotEdge` pod wypełnionym czerwonym przyciskiem, którego strona nie ma.
2. **Aplikacja Flutter.** `RaisedBorder` (`ui/theme.dart`) rysuje pudełko na krawędzi `buttonEdge` (3 px), które przy
   wciśnięciu schodzi w dół (`sunk`); `raisedShape()` daje je każdemu przyciskowi motywu (wyłączony przycisk jest
   płaski). `TextButton` ma białe tło i ramkę `control` 2 px, bez podkreślenia; podkreślony jest tylko
   `AppButtons.link()`. Też `AppButtons.dangerFilled()`, `dangerOutlined()` i `icon()` (ikona w ramce). `RaisedBox`
   (`ui/raised.dart`) to samo pudełko dla dowolnej treści: nagłówki `Fold` i `InlineFold` ze strzałką po prawej i
   kafelki wyboru (`state_look.dart`). `NoteBox` (`ui/status.dart`) to notka z paskiem z lewej i ikoną (`Notice`,
   „Zgłoszone…”, okres dyspozycji). „Twoje dane”, „Zmień” i „Usuń” mają słowo obok ikony (kierownik z grafikiem ma
   w pasku samą ikonę w ramce, bo nie zmieściłby tytułu). Karta powiadomienia otwiera link stuknięciem w całość.
3. **Strona.** `buttonVariants` i `buttonLook` w `components/ui/button-look.ts`: każdy wariant ma cień-krawędź
   (`shadow-edge`, `shadow-edge-accent`, `shadow-edge-main`, `shadow-edge-cannot`) i `active:translate-y-[3px]`;
   `quiet` ma ramkę `control` zamiast podkreślenia. Klasa `.choice` (tokens.css) robi to samo z kafelkami wyboru
   i z otwartą zakładką lokalu (`LocationLayout`): wybrany zostaje wciśnięty, na `accent-soft`, gdy ma `aria-pressed`,
   `aria-current="page"` albo zaznaczone pole w środku. `Disclosure` w ramce `control` jak przycisk; `Note`
   (`components/ui/status.tsx`) jak `NoteBox`; `Tag` (`components/ui/tag.tsx`) bez ramki, kreska zakreślacza;
   „Zamknij” w `Sheet` i `Drawer` jako cichy przycisk ze słowem.
4. **Niebieski tylko do stukania.** Pasek „Najbliższa zmiana” jest czarny, liczby, stany i „Nowe” są czarne albo
   w kolorze stanu.
5. **Testy.** `mobile/test/ui/raised_test.dart` (każdy rodzaj przycisku wypukły, wciśnięty i wyłączony płaski; cichy
   z ramką bez podkreślenia, link odwrotnie; kontrast `control` ≥ 3:1, `line` poniżej), `layout_test.dart` (pasek
   pracownika z całym tytułem i „Twoje dane” na 320/360 px przy tekście 1,0/1,3/2,0),
   `frontend/src/components/ui/button.test.tsx`.
6. **Po review (25.12.2026).** Aplikacja: `raisedLabel()` trzyma napis na płycie przycisku (dwie linie wchodziły na
   ramkę); „Twoje dane” zmienia się w ikonę w ramce, gdy przy słowach tytuł musiałby zmaleć o ponad 15%
   (`_wordsFit` w `employee_shell.dart`); przyciski obok siebie mają 8 px odstępu. Strona: `SMALL_BUTTON`
   (`button-look.ts`) dla nagłówków, menu kierownika i zespołu, skrótów na karcie lokalu i „Spróbuj ponownie” w zdaniu,
   które były jeszcze podkreślonymi słowami; wciśnięty przycisk trzyma kliknięcie z górnej krawędzi
   (`active:before:*`); przycisk karty powiadomienia nie schodzi w dół, bo jego obszar przestawał obejmować kartę i
   stuknięcie w tekst ginęło.
7. **Krawędź, której nie było widać (ocena wyglądu, 25.12.2026).** W aplikacji `OutlinedButton` i `TextButton` („Oddaj”,
   „Zmień”, „Usuń wszystkie”) były płaskie: przycisk z `foregroundBuilder` (`raisedLabel()`) Material przycina do
   obrysu kształtu, a `RaisedBorder.getOuterPath` nie obejmował krawędzi. Teraz obejmuje (wyłączony przycisk nadal
   tylko płytę). `raised_test.dart` sprawdza to na narysowanym obrazie każdego rodzaju przycisku, nie tylko w stylu.
8. **Przyciski pomocnicze (1.01.2027).** Strona: `HELPER_BUTTON` (`button-look.ts`) i `<Disclosure helper>`: wysokość
   `--touch-helper` (34 px, z myszą 28 px), ramka 1 px, krawędź `shadow-edge-helper` 2 px, napis 14 px. Niewidoczny
   margines `after:` dokłada po 5 px u góry i u dołu, więc palec ma 44 px; rzędy takich przycisków mają odstęp
   `gap-y-2.5`. Aplikacja: `AppButtons.helper()` (36 px, `helperEdge`, obszar dotyku 48 px z motywu, więc `Wrap` bez
   `runSpacing`) i `InlineFold(helper: true)`. Używają ich przykłady w czacie kierownika, „Jak działa asystent”,
   „O prośbach i Twoich danych”, „Porównanie z chwili przygotowania propozycji”, a na stronie też „Pozostałe zasady
   lokalu w tym okresie”, „Historia tej zmiany”, „Zmiany stawki”, „Zakończone dodatki”, „Doświadczeni i inne godziny”
   i „Historia dostępu”.

Założenia: poprawione są aplikacja i strona (nie wiadomo, z czego korzysta tata Piotra), oba tym samym językiem.
Wypukła krawędź jak w GOV.UK zamiast cienia (cień ginie na słabym ekranie). Główny przycisk zostaje niebieski z białym
napisem, a wszystkie inne niebieskie tła (pasek „Najbliższa zmiana”) zmieniają się na czarne.

<a id="s65"></a>

## 65. Poprawki po ocenie wyglądu (25.12.2026)

Zakres: spec.md, „Panel i lokale”, „UX i wygląd”. Sześć zmian, każda w osobnym PR; pierwsza (krawędź przycisków w aplikacji)
jest w sekcji 64, punkt 7.

1. **Menu kierownika** (`features/manager/ManagerMenu.tsx`). `ManagerTabs` to jedna `<nav>`: od `md` jeden rząd zakładek pod
   nagłówkiem z „Więcej” na końcu ([110](#s110)), na telefonie pasek na dole (`fixed`, przy telefonie położonym poziomo u góry strony, jak u pracownika).
   Pasek rysuje `TabBar` (`components/ui/tab-bar.tsx`, wspólny z ekranami pracownika, [107](#s107)), a zakładkę
   `panel-tab.ts` (wspólne z `AssistantTab`). „Lokale” ma `aria-current="true"` na ekranach
   lokalu i grupy, a `page` tylko na samej liście. `ManagerAccount` (komputer) i `ManagerMenuButton` (telefon, okno
   „Menu”) otwierają „Twoje dane” przez `MyDataSheet`. Okrągły przycisk asystenta jest dopiero od `md`.
   Paski trzymające się dołu ekranu (zapis zasad, przeciąganie w grafiku) używają `ABOVE_BOTTOM_BAR`
   (`components/ui/bottom-bar.ts`), żeby stać nad zakładkami. Testy: `ManagerMenu.test.tsx` (cały panel pod adresem).
2. **„Lokale”** (`OverviewScreen.tsx`). `NextStep` wybiera przycisk po etapie lokalu (`overview-stage.ts`, [110](#s110);
   szkic ma pierwszeństwo, więc poprawka opublikowanego grafiku też prowadzi do publikacji). Wypełniony jest najwyżej jeden
   przycisk na karcie (`AskAvailabilityButton` ma `secondary`, gdy obok jest „Ułóż grafik”). Usuwanie grupy przeniesione
   do `DeleteGroup.tsx` na `/kierownik/grupa/{id}/zasady`. Testy: „has one main button for a location”,
   `DeleteGroup.test.tsx`.
3. **Grafik** (`ScheduleScreen.tsx`, cały ekran: [109](#s109)). Jedna karta u góry zamiast kilku, więc osoby widać bez
   przewijania. Poniżej `lg` siatka pokazuje jeden dzień (`max-lg:hidden` na pozostałych, więc przeciąganie i zapytania
   są te same), a `DayStrip` (logika w `day-strip.ts`) wybiera który. Na tablecie zmiany dnia są w dwóch kolumnach.
   Testy: `day-strip.test.ts`, „shows one day on a phone”.
4. **Obsada** (`StaffingTable.tsx`, wydzielone z `SettingsScreen.tsx`). Jedna siatka CSS dla wszystkich wierszy (`ROW`);
   poniżej `lg` nazwa stanowiska stoi nad siedmioma polami, które mieszczą się obok siebie od 320 px. W danych
   przykładowych jest 63 pól zamiast 126, a ustawienia lokalu na telefonie mają ok. 4 000 px zamiast 10 400.
   Zapis (`PUT /locations/{id}/staffing`) i zachowywanie wpisanych, a niezapisanych liczb bez zmian. Przycisk zapisu
   stoi w `SaveBar` ([111](#s111)).
5. **„Mój grafik”.** Na stronie `Coworkers brief`, w aplikacji `_Coworkers(brief: true)` z `InlineFold(brief: true)`
   (ramka tak szeroka jak słowa): `coworkersCount` zamiast `coworkersText`, który zawsze podaje trzy nazwiska. W
   aplikacji lista osób jest teraz pod przyciskiem „Oddaj”, jak na stronie, więc ma całą szerokość karty, a czytnik
   ekranu czyta „Oddaj” przed „Z Tobą”.
6. **Lista „Firma” (26.12.2026).** `components/ui/select.tsx` (`Select`, shadcn/ui na `@radix-ui/react-select`) zamiast
   `<select>` w `routes/kierownik.tsx` i `routes/_pracownik.tsx`: przycisk to `SMALL_BUTTON`, lista ma nasze kolory
   (`shadow-menu`). `@radix-ui/react-dialog` podniesiony do 1.3.7, żeby oba miały jedną kopię
   wspólnych części. `Wordmark compact` chowa na telefonie słowo „Grafikomat”, gdy obok jest lista firm. W testach
   listę otwiera `openSelect` / `chooseOption` (`src/test/select.ts`).
7. **Wszystkie listy i dni (26.12.2026).** Na stronie nie ma już `<select>` ani widocznego `<input type="date">`.
   - `Select` ma dwa wyglądy (`look`, klasy w `components/ui/opener-look.ts`): `button` w nagłówkach i `field` w
     formularzach; `SelectField` to `Select` z etykietą i podpowiedzią. Radix nie przyjmuje opcji o wartości `""`, więc
     `Select` zamienia ją w środku na `-` („Bez grupy”, „Wszystkie stanowiska”).
   - `components/ui/date-picker.tsx`: `DatePicker` (na `@radix-ui/react-popover`, wzór shadcn/ui, bez biblioteki
     kalendarza) i `DateField` z etykietą. `days` ogranicza wybór do podanych dni (dni ze zmianami), `marks` dodaje
     liczbę przy dniu (`DayStrip`). Miesiąc ma zawsze sześć rzędów, żeby strzałki nie uciekały spod palca; gdy ani nad
     polem, ani pod nim nie ma miejsca na cały miesiąc, kalendarz zakrywa pole. Ukryty `<input type="date">` zostaje
     tylko po to, żeby przeglądarka sprawdzała `required`, `min` i `max` tak jak dotąd.
   - Pola `type="time"` zostają: godzinę się wpisuje. Zegar w polu rysują tokeny ([111](#s111)). Ekran logowania pobiera przez listę krajów ok. 42 kB więcej (gzip).
   - Testy: `chooseDate` / `openCalendar` (`src/test/date.ts`), `date-picker.test.tsx`, `select.test.tsx`.

<a id="s66"></a>

## 66. Umowa powierzenia danych (25.12.2026)

Zakres: spec.md, „Umowa powierzenia danych”. Migracja `tenancy` 0008; nowe pola w API są dodatkowe, więc wydane
aplikacje działają bez zmian.

1. **Treść** (`frontend/src/features/legal/`). `DataAgreement.tsx` to strona `/umowa-powierzenia`: nasze ustalenia i
   załączniki I–IV. `standard-clauses.ts` to klauzule z załącznika do decyzji 2021/915 (Dz.U. L 199 z 7.6.2021, tekst
   polski z publications.europa.eu) z wybranymi opcjami: RODO, a w 7.7 lit. a) ogólna zgoda z terminem 14 dni; klauzula 5
   (fakultatywna) nie jest używana, numeracja zostaje. Klauzul się nie poprawia, także stylu (klauzula 2).
2. **Wersja** to data ISO: `DATA_AGREEMENT_VERSION` w `features/legal/operator.ts` i `CURRENT_VERSION` w
   `apps/tenancy/data_agreement.py`; test w `tests/test_data_agreement.py` pilnuje, że są równe. Test
   `DataAgreement.test.tsx` liczy skrót całego tekstu strony: zmiana choćby słowa wymaga nowej wersji i nowego skrótu
   w tym samym commicie. Poprzednie teksty są w historii gita.
3. **Dane.** `tenancy.DataAgreementAcceptance`: `version`, `accepted_by` (SET_NULL), `accepted_by_name`,
   `company_name`, `accepted_at`; jedna na firmę i wersję. W adminie tylko do odczytu i usunięcia. Bez numeru
   telefonu i adresu IP: numer jest przy koncie, a po jego usunięciu do dowodu wystarczy imię i nazwisko.
4. **API** (`apps/tenancy/api.py`). `POST /companies` przyjmuje `agreement_version`: bez niej 400, z inną wersją 409, i nic
   nie powstaje (także kod dostępu się nie zużywa). Konto zespołu jej nie podaje i nie zostawia zapisu.
   `GET/POST /companies/{id}/data-agreement`: tylko właściciel (inni 403, inne firmy 404); POST od zespołu 403; bez
   `require_writable`, bo to nie jest zmiana danych firmy, a umowa jest potrzebna także przy danych tylko do odczytu.
   Drugi POST tej samej wersji zwraca pierwszy zapis. `MyCompanyOut.agreement_needed` jest `true` tylko dla
   właściciela (nie zespołu) firmy bez zapisu bieżącej wersji.
5. **Strona.** `RegisterCompanyScreen` (`CheckField` z linkiem), `features/manager/CompanyAgreement.tsx`:
   prośba w układzie `/kierownik` i sekcja w „Dostęp” (`AccessScreen`).
6. **Asystent.** `OPENROUTER_PROVIDER["ignore"] = ["google-vertex"]`: przy `zdr: true` OpenRouter domyślnie dopuszcza też
   punkty z „Safety Retention” (dokumentacja „Zero Data Retention”, sprawdzone 25.12.2026; dla naszego modelu jeden
   punkt na 139). To samo dla całego konta: „ZDR only” w ustawieniach prywatności OpenRouter.

Bez NIP-u firmy (decyzja Piotra z 25.12.2026; RODO go nie wymaga). Kto zawarł umowę, mówi nazwa firmy, imię i nazwisko
właściciela oraz numer telefonu jego konta. Założenie: klient, który chce umowę na papierze albo własny wzór, dostaje ją
poza aplikacją.

**Kto jest stroną po naszej stronie** (Piotr, 26.12.2026: nie ma działalności, prowadzi Grafikomat z kolegą, spółkę założy
przed pierwszymi opłatami). Stroną jest Piotr jako osoba fizyczna; art. 4 pkt 8 RODO na to pozwala. Kolega nie jest stroną:
dostęp do danych ma tylko z pisemnym upoważnieniem Piotra i zobowiązaniem do poufności (art. 28 ust. 3 lit. b i art. 29
RODO), a umowa to obiecuje, więc upoważnienie musi być podpisane, zanim ktoś taki dostanie konto albo dostęp do serwera.
Przejście na spółkę to nowa wersja umowy z nową stroną (`OPERATOR`), którą właściciele akceptują jak każdą inną. Nie robimy
cesji z góry, bo zgoda na przejęcie długu wymaga pisma (art. 522 k.c.). Do akceptacji spółka działa jako podmiot
podprzetwarzający Piotra: 14 dni wcześniej trafia do załącznika IV i podpisuje z Piotrem umowę na tych samych klauzulach.

<a id="s67"></a>

## 67. Strona główna z logowaniem i wyszukiwarki (26.12.2026)

Zakres: spec.md, „Strona główna z logowaniem”.

1. **Strona główna**: `features/home/HomePage.tsx`, formularz dostaje od `LoginScreen` (cel „login”, krok numeru). `/`
   pokazuje ją samo, bez przejścia na `/logowanie`, więc wyszukiwarki i linki mają jeden adres; `onApiError` w `main.tsx`
   przy 401 zostawia `/` w spokoju. `useSession` przy ponownym pytaniu trzyma „niezalogowany”, żeby formularz nie znikał. Krok kodu i „Załóż firmę” są dalej osobnymi ekranami.
   E-mail i telefon w stopce są w `features/legal/operator.ts`; `/grafik-pracy` ma je wpisane w HTML, a zgodność sprawdza
   `src/index-html.test.ts`.
2. **Zrzuty** w `features/home/images/` (WebP, 2x) są z aplikacji na danych `seed_demo`: grafik kierownika w widoku
   „Ludzie i godziny” (1240×800 px z okna o szerokości 1440 px), jego wycinek na telefon (480×500 px: dzień i dwie pierwsze osoby)
   i trzy ekrany telefonu tej samej wielkości (390×560 px). Zapisane bez strat w 160 kolorach: litery są ostre, a pliki
   mniejsze niż ze stratami. Po zmianie wyglądu tych ekranów trzeba je zrobić od nowa.
3. **`/grafik-pracy`**: `frontend/grafik-pracy.html`, drugie wejście Vite (`build.rollupOptions.input`), sam HTML z klasami
   Tailwinda i `src/public-page.css`. Caddy szuka `{path}.html`, zanim odda aplikację. Wybrane zamiast renderowania
   aplikacji na serwerze: nic nowego w stosie, a treść jest w źródle strony.
4. **Dla wyszukiwarek**: opis, `og:*` i dane `WebSite` w `index.html`, `<title>`, opis, `og:*` i `SoftwareApplication`
   w `grafik-pracy.html`. Dłuższy tytuł strony głównej jest tylko w `og:title`, bo `<title>` widać w karcie (sekcja 55).
   Obrazek podglądu linku opisuje sekcja [113](#s113). `public/robots.txt`, `public/sitemap.xml`, `data-nosnippet` na formularzu. `robots.txt` nie blokuje `/api`, bo bez
   odpowiedzi `GET /me` strona główna się nie pokaże. Długości i zgodność tekstów sprawdza `src/index-html.test.ts`.

<a id="s68"></a>

## 68. Kierownik zmienia dyspozycje (27.12.2026)

Zakres: spec.md, „Kierownik zmienia dyspozycje pracowników”.

1. **Dane** (availability 0018): `AvailabilityDay.source = "manager"` (dzień wpisany przez kierownika; gdy pracownik zapisze
   go potem sam, wraca `manual`) i `AvailabilitySubmission.by_manager` (komplet podany przez kierownika).
2. **`GET/PUT /periods/{period_id}/availability/{employee_id}`** w `apps/availability/api.py`: `person_availability` daje dni
   osoby, `locked`, `arranged` (dni z grafikiem ułożonym w lokalach tego kierownika) i kto podał komplet;
   `save_person_availability` przyjmuje `days` (tylko zmienione) i `complete` (`null` = bez zmian). Okres wyznacza lokal,
   uprawnienia (jak w siatce: kierownik lokalu, zespół jest ukrytym właścicielem) i komplet, ale nie dni: od 28.12.2026
   `GET` bierze `start` i `end` (bez nich dni okresu), a `PUT` dowolne dni od dzisiaj do roku naprzód. Osoba musi pracować
   w tym lokalu. Zapis blokuje samą osobę, więc dwa zapisy naraz się nie rozjadą. Wszystko albo nic: 409 z polskim
   zdaniem dla dni, które minęły, i dni ułożonych w lokalu, którego kierownik nie prowadzi.
3. **Komplet**: `complete: true` zapisuje `AvailabilitySubmission` tego okresu i okresów zbierających dyspozycje w tych
   samych dniach w innych lokalach tego kierownika; `false` usuwa tylko wpisy z `by_manager`. `late_days` pomija dni
   z `source = "manager"`.
4. **Powiadomienie** `availability_set`: jedno na zapis i tylko, gdy coś się naprawdę zmieniło; do pięciu dni z nazwy,
   dalej liczba. Otwiera „Kiedy mogę” na miesiącu pierwszego dnia.
5. **Strona**: okno `features/manager/PersonAvailabilitySheet.tsx`. Kalendarz, godziny i malowanie dni są wspólne z ekranem
   pracownika (`features/availability/painting.ts`, `BrushPicker.tsx`, `DaysWithHours.tsx`, `DayHoursSheet` z `about="person"`).
   Otwiera je nazwisko osoby albo jej dzień. Okno czyta od razu wszystkie dostępne miesiące, więc strzałki
   (`MonthPager`, wspólny z „Kiedy mogę”) nic nie wczytują, a zmiany z kilku miesięcy idą jednym zapisem. Odpowiedź zapisu
   wchodzi do siatki od razu (`setQueryData`), zanim reszta się odświeży.
6. **Aplikacja Flutter**: „Kierownik wpisał Twoje dyspozycje…” w „Kiedy mogę” i „Zobacz „Kiedy mogę”” przy powiadomieniu.
   Kierownik zmienia dyspozycje na stronie (tak jak cały ekran „Dyspozycje”) albo przez asystenta (sekcja 74). Starsza aplikacja pokazuje „Wysłane do
   kierownika” i „Zaznacz, kiedy możesz”; działa tak samo.

Założenia: bez osobnego przełącznika i bez zgody pracownika na zmianę; wygrywa ostatni zapis; kierownik jednego lokalu
osoby z kilku lokali zmienia jej dni we wszystkich, bo dyspozycje są jedne na osobę.

<a id="s69"></a>

## 69. Zaproszony pracownik od razu w lokalu (27.12.2026)

Zakres: spec.md, „Pracownicy”.

1. **Zwykły profil, zastępcze konto.** `create_invitation` dla pracownika od razu tworzy `Membership` i `EmployeeProfile`
   (ten sam wiersz, który zostanie po przyjęciu), więc dyspozycje, generator, edytor, stawki i raporty nie wymagały
   zmian. Członkostwo wskazuje zastępczy wiersz `User` z `invited_phone` = numer, `phone_e164` = `~…`, nieaktywny (pilnuje
   tego więzy `user_invited_cannot_log_in`). Prawdziwe konto z tym numerem podpinamy dopiero przy przyjęciu, więc
   `tenant_context` nikogo wcześniej nie wpuści, a firma nie widzi danych cudzego konta. Odrzucone: `Membership.user` puste
   (kilkadziesiąt miejsc czyta `membership.user`) i podpięcie prawdziwego konta z flagą (każde zapytanie o dostęp
   musiałoby o niej pamiętać).
2. **Przyjęcie** (`invitations._join`): członkostwo przechodzi na konto, zastępczy wiersz znika. Dane z niego uzupełniają
   tylko puste pola konta (`_take_over`). Działa też, gdy najpierw przyjęto zaproszenie na kierownika. Zaproszenie bez
   profilu (admin, `testers.join`) tworzy go przy przyjęciu, jak dawniej (`_work_in`).
3. **Koniec zaproszenia.** Odrzucenie i anulowanie kończą się tym samym `removal.remove_from_location` co „Usuń z lokalu”,
   a to z kolei anuluje czekające zaproszenie. Gdy znika członkostwo, sygnał `forget_invited_person` usuwa zastępczy
   wiersz (numer i nazwisko osoby, która nigdy nie dołączyła); zostaje tylko dla zmian w zapisanych grafikach.
   Powiadomienie `invitation_declined` dla kierowników lokalu.
4. **Numer** (`EmployeeIn.phone`, `change_invited_phone`): tylko gdy `number_can_change`, inaczej 409; formularz wie to z
   `EmployeeOut.can_change_phone`. Warunek to `invited_phone` i członkostwo nie starsze niż zastępczy wiersz: starsze
   znaczy, że osoba już tu pracowała i ma historię, więc numer zostaje jej, także dla właściciela. Na nowy numer
   przechodzą tylko zaproszenia w rolach, które ten kierownik może wysłać (`may_decide`: pracownik – kierownik lokalu,
   kierownik – właściciel, właściciel – zespół Grafikomatu); pozostałe zostają przy swoim numerze. Ta sama funkcja
   decyduje, kto anuluje zaproszenie (`cancel_invitation`, inaczej 403), a ekran nie pokazuje wtedy przycisku.
5. **Kolejność blokad**: konto (przy przyjęciu) → firma (`removal.lock_company`) → osoba (`lock_person`) → zaproszenie.
   Zapraszanie, odpowiadanie, anulowanie, usuwanie i zmiana numeru biorą firmę, więc dwa wiersze na jeden numer nie
   powstaną.
6. **API**: `EmployeeOut.invited` (nie może się jeszcze zalogować do firmy), `EmployeeOut.invitation_id` (czekające
   zaproszenie do tego lokalu, także osoby z innego lokalu), `VersionOut.not_joined`. `notify` pomija osoby z
   `invited_phone` i zwraca liczbę zapisanych powiadomień.
7. **Migracja** `staffing.0009` robi profile czekającym zaproszeniom sprzed zmiany. Pomija numery osób, które już są w
   firmie: ich zaproszenie do kolejnego lokalu działa po dawnemu, przy przyjęciu.
8. Usunięcie konta (`accounts/deletion.py`) zapomina też zastępcze wiersze z tym numerem w innych firmach.

Testy: `tests/test_invited_people.py`, `tests/test_personal_data.py`, `EmployeesScreen.test.tsx`.

<a id="s70"></a>

## 70. Asystent po teście 10 osób (27.12.2026)

Spec: „Asystent”. Testy: `tests/test_assistant_ten_testers.py` (każdy błąd z testu ma tam swój test).

1. **Dni z wiadomości.** `wolne_dni` ma `min_days` także przy dniach tygodnia. W polu `dates` model może podać zakres
   `RRRR-MM-DD..RRRR-MM-DD` (`readings.with_ranges`), a `readings.range_as_written` poprawia zakres, z którego model
   zapisał tylko końce. `wolne_weekendy` z `weekdays` [6] albo [7] to tylko ten dzień (`Request.weekend_day`).
2. **Prośby okresu na ekranie miesiąca.** `TextRequest.for_month(month)` (lista i czat miesiąca), `MyRequestOut.closed`
   (okres ułożony: `PATCH` i `DELETE` dają 409), `MyAvailabilityOut.request_month` = `services.chat_month`.
3. **Okres na ekranie kierownika.** `CommandIn.screen_period_id` → `AssistantCommand.screen_period` → linia „Na ekranie
   kierownika” w kontekście. Na stronie `useChatPeriod` w „Grafik” i „Dyspozycje”; `period_id` (dokąd idą ustalenia) jest
   z ekranu tylko, gdy okres je przyjmuje (jak `agreements.takes_agreements`) i jeszcze trwa. Aplikacja na telefon nie ma
   tych ekranów.
4. **Ułożony szkic.** Kontekst pracownika mówi, które dni są ułożone, a nieopublikowane, i kiedy lokal jest zamknięty.
5. **Wyjątki od próśb na stałe.** `_is_exception` → `TextRequest.pauses` także w tym samym czacie; `for_periods` pomija
   prośbę z przerwą, a `my_requests` pokazuje ją z dopiskiem „ma przerwę” (`paused_in`). Same daty (`_only_single_days`)
   zostawiają prośbę w mocy: nowa ma ją w `supersedes` bez `pauses`, a `problem_builder._without_days` odejmuje te dni.
   `_other_month`, `_until_month` i `_more_months` czytają miesiące wymienione w wiadomości.
6. **Sumy.** `tools._add_sums` dodaje do `my_schedule` `sums` (razem, `by_week`, `weekends`, `by_position`,
   `free_weekends`), a `with_me_at_start` / `with_me_at_end` mówią, kto otwiera i zamyka. Godziny z serwera (UTC) model
   dostaje w czasie lokalu. Kwoty w odpowiedzi sprawdza `_check_money` (docs/plan.md 59), także iloczyny z pytania.
7. **Pytanie do kierownika.** Gdy model zostawia wiadomość kierownikowi, a jest ona pytaniem bez adresata
   (`_only_asks`), aplikacja pyta `ASK_TO_PASS_ON`; odpowiedź czyta sama (`_passes_on`), bez zgadywania modelu.
8. **Przewodniki** w `llm.py`: nazwy przycisków z testu pilnuje `TestGuides` (muszą być i w przewodniku, i na ekranach).
9. **Kandydaci.** `Candidate.notes` ma też „Gorzej spełniona prośba: …” (`engine/explain._worse_wishes`).
10. **Zgłoszenie przyszłej zmiany** otwiera się w „Mój grafik”, gdy czeka (strona i aplikacja).

Zachowanie modelu sprawdza się tylko na serwerze (w testach jest zastępnik): po wdrożeniu powtarzamy rozmowy, które
wyszły źle.

<a id="s71"></a>

## 71. Środki na kontach usług (28.12.2026)

Spec: „Konto i panel zespołu Grafikomatu”, punkt „Środki na kontach”. Testy: `tests/test_support_balances.py`,
`ServiceBalances.test.tsx`.

1. **Backend.** `apps/support/balances.py`, `GET /support/balances` (`support_balances`, konto bez `is_support`: 403).
   Czyta na żywo, bez zapisu w bazie: szybkisms.pl `GET /account` (`credit`, `currency`) tokenem od wysyłania SMS-ów,
   OpenRouter `GET /credits` (`total_credits` − `total_usage`). To nie są zapytania do modelu, więc idą w żądaniu, a nie
   przez `llm.py` i worker. Czas na odpowiedź: 5 s.
2. **Klucz do salda OpenRouter.** Na produkcji OpenRouter odmówił salda kluczowi asystenta (28.12.2026). Dlatego jest
   osobny `OPENROUTER_BALANCE_KEY`: klucz zarządzający „Custom” z jednym uprawnieniem „Billing: Read Only” (czyta saldo,
   nie wydaje pieniędzy i nie zmienia konta; docs/deploy.md). Gdy jest pusty, próbujemy `OPENROUTER_API_KEY`.
3. **Stany** każdej usługi osobno: `ok`, `off` (brak klucza), `refused` (401/403), `failed` (brak odpowiedzi albo
   nieczytelna). Powód jest w logu serwera, bez klucza. Nazwa i login konta z odpowiedzi nie wychodzą poza moduł.
4. **Strona.** `features/team/ServiceBalances.tsx` w nagłówku `routes/zespol.tsx`: dwie małe liczby bez przycisków,
   osobne zapytanie, więc wolna usługa nie wstrzymuje listy firm. Po powrocie do karty (np. po doładowaniu) pyta jeszcze
   raz, najwyżej raz na minutę.
5. **Aplikacja Flutter.** Tylko nowy wygenerowany klient.

Koszty asystenta w rozbiciu na firmy zostają tylko w adminie (sekcja 38).

<a id="s72"></a>

## 72. Cel godzin z etatu (28.12.2026)

Spec: „Pracownicy”, punkt „Cel godzin w miesiącu”. Testy: `tests/test_working_time.py`, `test_generation.py`,
`test_manager_api.py`, `test_schedule_editing.py`, `EmployeesScreen.test.tsx`.

1. **Reguła.** Art. 130 Kodeksu pracy: 40 godzin na każdy pełny tydzień okresu, po 8 za pozostałe dni od poniedziałku do
   piątku, minus 8 za każde święto w innym dniu niż niedziela (także w sobotę). To zawsze 8 godzin za dzień od
   poniedziałku do piątku, więc części miesiąca sumują się do miesiąca. Niepełny etat to ta sama część tych godzin; wynik
   jest zawsze wielokrotnością 8, więc 3/4 i 1/2 to pełne godziny. Święta: `core/holidays.py` (14 dni, z Wigilią).
   Sprawdzone 28.12.2026 z
   [tabelą na 2027 r.](https://kadry.infor.pl/wiadomosci/7707315,czas-pracy-2027-dni-pracy-godziny-pracy-swieta-okresy-rozliczeniowe-niedziele-handlowe.html);
   ta tabela jest w teście.
2. **Dane.** `EmployeeProfile.target_fte` (100, 75, 50 albo puste; staffing 0010) zamiast `target_hours_month`; więzy
   bazy pilnują, że nie ma obu. Godzin nie zapisujemy: `core/working_time.py` liczy pełny etat dla dowolnych dni,
   `staffing/targets.py` cel osoby. `PATCH /employees/{id}` z jednym rodzajem celu czyści drugi, z oboma naraz daje 400.
3. **Silnik** nie zna świąt. Dostaje `Employee.target_hours_by_month`: godziny na dni okresu w każdym miesiącu. Cel
   i maksimum okresu podają `Problem.target_hours` i `Problem.max_hours`; biorą je solver, walidator i wyjaśnienia.
   Zwykła liczba nadal rozkłada się po równo na dni miesiąca, a etat na dni robocze: tydzień bez świąt to 40 godzin,
   tydzień z jednym świętem 32.
4. **Maksimum osoby** jest ważniejsze: cel z etatu to najwyżej maksimum na te same dni, bo wyższego nie dałoby się
   osiągnąć. Dlatego przy etacie nie ma błędu „cel większy niż maksimum”.
5. **`GET /job-hours`**: pełny etat, 3/4 i 1/2 w tym i w 11 następnych miesiącach. Bierze je podpowiedź pod wyborem
   (`features/manager/TargetFields.tsx`) i asystent kierownika, żeby nikt nie liczył tego drugi raz.
6. **Błąd poprawiony przy okazji.** „Cel / maks.” pod grafikiem i w karcie zmiany pokazywały liczby na cały miesiąc obok
   godzin z okresu, więc przy grafiku na tydzień albo na przełomie miesięcy nic nie mówiły, a czerwone „ponad maksimum”
   zapalało się źle. Teraz `target_hours` i `max_hours` w `VersionOut` i `CandidateOut` są na dni grafiku.
7. **Święto w sobotę na początku miesiąca** (1 maja 2027 w tygodniu 26.04–2.05): majowa część tygodnia nie ma dnia
   roboczego, więc wolne za to święto odejmuje się od kwietniowej (`targets.job_hours_by_month`). Cel tego tygodnia to 32
   godziny, tak samo jak godziny etatu z całego okresu. Części miesięcy zawsze sumują się do `job_hours`.

Założenia: bez 1/4 etatu; pracownik nie widzi swojego celu, jak dotąd; aplikacja na telefon nie ma ekranu „Pracownicy”.

<a id="s73"></a>

## 73. Jedna zmiana dziennie (28.12.2026)

Spec: „Reguły i zasady”, „Jedna osoba na cały dzień”. Testy: `tests/engine/test_one_shift_a_day.py`,
`tests/test_one_shift_a_day.py`.

Dlaczego sama kolejność zasad nie wystarczała: kara każdej zasady to *udział* miejsc, w których jest złamana (sekcja 10,
punkt 8). Jedna podwójna zmiana na kilkaset kosztowała ok. 0,1 punktu, a jeden krok w „równym podziale” od 1 do 7
punktów, więc generator wyrównywał weekendy czyimś całym dniem w pracy.

1. **Zasada katalogu** `one_shift_a_day`, miękka, dobra praktyka, pierwsza na liście. Naruszenie to para kolejnych zmian
   osoby, które zaczynają się tego samego dnia albo dzieli je mniej niż 4 godziny (`validator.STRAIGHT_AFTER`: rano zaraz
   po nocce). Trzy zmiany jednego dnia to dwa naruszenia. Liczą się też zmiany w innych lokalach.
2. **Punkty za każde naruszenie**: `RuleDefinition.points_each` (tu 25) razy waga miejsca na liście, ponad zwykły udział
   (`scoring.points_for_breaches`, część `penalty()`). Procenty na ekranie liczą się jak dotąd, z samego udziału. Niższe
   miejsce na liście osłabia zasadę, wyłączenie ją wyłącza, „bez wyjątków” robi z niej ograniczenie.
3. **Obsada przed tą zasadą.** Kara działa dopiero w fazie 2, przy najmniejszej możliwej liczbie braków, więc pustych miejsc
   przez nią nie przybywa.
4. **Życzenie dwóch zmian** (`chce_pracowac` z `shifts_per_day` ≥ 2) wyłącza te dni osoby z zasady
   (`Problem.wanted_shifts`). Przy „bez wyjątków” liczy się tylko polecenie kierownika.
5. **Podpowiedzi osób** (`engine/explain.py`): kto miałby tego dnia drugą zmianę, jest na liście za innymi.
6. **Lokale, które już działają**: migracja `rules.0007` wstawia zasadę na pierwsze miejsce w każdej grupie i w każdym
   lokalu bez grupy, reszta kolejności się nie zmienia. Okres opublikowany z „Ustaleniami” sprzed tej zasady bierze ją
   z bieżącej listy lokalu (`agreements.rule_items`).

Pomiar na danych demo i testowych (6 piekarni, miesiąc, zmiany 6–13 i 13–21, 10 s na lokal; braki bez zmian w każdym lokalu):

| Lokal | Bez obsady przed i po | Podwójne przed | Podwójne po | Najmniej możliwe przy tej obsadzie |
|---|---|---|---|---|
| Niepołomice | 6 | 8 | 6 | 6 |
| Rynek | 3 | 11 | 1 | 1 |
| Wieliczka | 1 | 21 | 6 | 6 |
| Dworcowa | 4 | 5 | 4 | 4 |
| Skawina | 1 | 18 | 11 | 11 |
| Zielonki | 0 | 8 | 0 | 0 |
| Razem | 15 | 71 | 28 | 28 |

Przy tak krótkim czasie wynik jednego lokalu waha się między uruchomieniami o kilka zmian. Z własnymi zasadami tych lokali:
62 przed i ok. 30 po, braki też bez zmian.

Błędy znalezione przy okazji:

- **Grupa bez zasad.** `POST /groups` tworzył grupę bez żadnych zasad, a lokal założony w grupie nie ma własnych, więc
  generator nie pilnował tam niczego: ani odpoczynku, ani celu godzin (w pomiarze 310 podwójnych zmian zamiast 71). Nowa grupa
  dostaje teraz zasady „na start” (`rules/defaults.py`), a `rules.0007` daje je grupom i lokalom bez grupy, które nie mają
  żadnego wiersza. Lokal, który do grupy dołącza, zachowuje swoje ustawienia, także wyłączone
  (`tenancy/api._keep_switched_off`).
- **Zasady bez niczego do zmierzenia** (np. równe zamknięcia bez zmian zamykających) zabierały w solverze wagę zasadom pod
  nimi, choć ocena ich nie liczy. Teraz solver pomija je tak samo (`solver._idle_rules`).
- **Puste miejsce, które dało się obsadzić.** Gdy faza 1 nie zdążyła udowodnić, że mniej braków się nie da (zajęty serwer,
  duży lokal), faza 2 nie szukała już lepszej obsady. Teraz szuka jej do końca czasu: każdy brak kosztuje wtedy
  `solver.HOLE_POINTS`, więcej niż cokolwiek innego.

<a id="s74"></a>

## 74. Asystent zmienia dyspozycje za kierownika (28.12.2026)

Spec: „Kierownik zmienia dyspozycje pracowników” i „Asystent kierownika”. Testy: `tests/test_assistant_availability.py`,
`Assistant.test.tsx`, `manager_chat_test.dart`.

1. **Odpowiedź modelu.** `CommandPlan.availability_changes`: osoba, stan (`cannot` / `neutral` / `prefer`), dni (daty
   i zakresy), dni tygodnia, godziny, `one_shift` i `complete`. Pola są w schemacie wymagane, bo limit pól opcjonalnych
   jest prawie zużyty, a braki uzupełnia `AvailabilityChange._fill`. Punkt 6 polecenia dla modelu odróżnia dyspozycje („nie może”)
   od polecenia o osobie („daj jej wolne”).
2. **Sprawdzenie** (`apps/assistant/calendars.py`, `check`, w workerze). Dni liczy aplikacja: dni tygodnia zawężają zakresy,
   miesiąc bez dat bierze z treści (`_months`, z pominięciem imion „Maja” i nazwisk „Kwiecień”), a gdy i jego nie ma,
   z okresu na ekranie. Ze zmian o tym samym dniu wygrywa ta, która dotyczy mniejszej liczby dni. „Nie może” w godzinach
   wycina `readings.windows_left`, ale dnia, który jest już „nie mogę”, nie otwiera. „Chętnie” przy samym „może tylko”
   wraca na „mogę” (`ONLY_CAN`, `GLADLY`). Dni, które minęły, dalsze niż rok i ułożone przez innego kierownika są pominięte
   z dopiskiem. Nieznana osoba, niezrozumiałe dni albo godziny blokują cały plan.
   Gdy kierownik napisał w poprzedniej wiadomości, że ktoś zachorował albo nie przyjdzie, a teraz wybiera tylko
   zastępstwo („To wpisz Martę”), aplikacja sama dodaje do planu „nie mogę” zastępowanej osoby w dniu tej zmiany
   (`absent_before`). Nie robi tego, gdy model zmienia dni tej osoby albo wiadomość mówiła o innym dniu.
3. **Plan** ma `availability`: osoba, dni do zapisania (tylko te, które się zmienią), `seen` (co było w nich przy
   przygotowaniu) i okres, dla którego zapisać komplet. Kierownik widzi linie „Zmienię dyspozycje: …”; ponad 7 równych dni
   tygodnia to jedno zdanie, także gdy brakuje w nich do 3 dni (`days_words`: „w środy od … do … (51 dni, bez śr. 20.01)”).
4. **Zapis** (`calendars.apply`, na końcu transakcji `apply_command`) idzie przez `availability.api.change_person_days`,
   tę samą funkcję co okno z dniami osoby: te same prawa, blokada osoby, zamknięte dni, `source = "manager"` i jedno
   powiadomienie. Dzień, który zmienił się od `seen` na coś innego niż w planie, daje 409 i nie zapisuje się nic z planu.
5. **Plan bez ustaleń.** Sama zmiana dyspozycji nie zależy od okresu ustaleń (`outside_agreements`), więc działa też po
   publikacji. Strona i aplikacja pozwalają ją wtedy zatwierdzić (tak samo godziny i zaproszenia). Co ekrany piszą po
   zatwierdzeniu, przychodzi w `outcome` ([99](#s99)).
6. **Odczyt.** Narzędzie `person_calendar` (`GET /periods/{id}/availability/{employee_id}` ze `start` i `end`) pokazuje
   modelowi dni jednej osoby także w miesiącu bez okresu.

Założenia: ta sama propozycja do zatwierdzenia co przy innych zmianach, bez zapisu od razu; „na stałe” to zakres na rok
naprzód, bo tyle sięga kalendarz; zapisany grafik się nie zmienia, a plan wymienia zmiany tej osoby w te dni. Rozmowy
z prawdziwym modelem: [79](#s79).

<a id="s75"></a>

## 75. Zmiany w dowolnych godzinach (28.12.2026)

Spec: „Edycja i publikacja”, punkt „Dowolne godziny”. Testy: `tests/test_schedule_own_hours.py`, `OwnHours.test.tsx`,
`schedule-grid.test.ts`.

1. **Dane.** `Shift.own_hours` (migracja `scheduling.0013`). Dwa przypadki:
   - bez `shift_type`: zmiana spoza ustawień lokalu. Jej `slot_key` to `{dzień}/{uuid}/{stanowisko}/1`, więc jest osobną
     grupą z jednym miejscem i nie wchodzi w obsadę dnia;
   - z `shift_type`: inne godziny jednego miejsca zwykłej zmiany. Gdy wrócą godziny z ustawień, pole wraca na `False`.

   Zmiana usuniętego typu też nie ma `shift_type`, ale ma `own_hours=False`. `StaffingException` nie powstaje.
2. **API.** `POST /versions/{id}/shifts` (`add_shift`) i `PUT /versions/{id}/shifts/{shift_id}/hours`
   (`change_shift_hours`), każde z `…/check`, które nic nie zapisuje. `force` i `remove_clashes` działają jak przy zmianie
   osoby. Odmowy: 409 poza najnowszym szkicem, w czasie układania i w dniu zamknięcia (dodawanie), 400 dla dnia poza
   okresem i dla takiego samego początku i końca. Koniec przed początkiem to następny dzień.
3. **Edycja.** `editing.add_shift` i `change_hours` zapisują godziny, a osobę wpisują przez `apply_changes` z raportem
   sprzed zmiany (`before`), więc pytania o przeszkody i o dwie zmiany naraz są te same. `…/check` wymienia też zwykłe
   zasady z `explain.ASKED_ABOUT_HOURS` (`_check(hours_of=…)`, [98](#s98)): daje `ok: false` i `can_force: true`, a plan
   asystenta mówi o nich w „Zapiszę to mimo przeszkód”. Sam zapis o nie nie pyta i nie ustawia `forced`. Osoba zostaje
   przypięta. `add_seat` bierze godziny z miejsc bez `own_hours`, a `remove_seat` przenosi godziny razem z osobą z
   ostatniego miejsca. Zmianę dodaną ręcznie można usunąć także w minionym dniu.
4. **Układanie.** `problem_builder.slots` dokłada zmiany i godziny z najnowszej wersji (`_with_own_hours`); usunięta
   zmiana nie wraca z opublikowanej wersji. `generation._decided` pilnuje, czy ktoś nie zmienił ich w trakcie liczenia.
5. **Silnik.** `Slot.shift_type == ""` pomijają zasady i prośby o rodzajach zmian (`experience_mix`,
   `preferred_shift_type_for_position`, `same_shift_type_in_week`, `SAME_SHIFT_TYPE`), tak samo w walidatorze i solverze.
6. **Publikacja.** Oddanie zmiany wygasa, gdy zmieniły się jej godziny (`marketplace.refresh_after_publish`), a zgłoszone
   i zatwierdzone inne godziny, gdy zmienił się plan (`worktime.refresh_after_publish`, powiadomienie `hours_lost`
   z `replanned`). `changed_people` liczy też zmianę godzin. Od 1.01.2027 godziny zmienia się też wprost
   w opublikowanym grafiku ([98](#s98)). Przed tą sekcją godziny opublikowanej zmiany mogły się zmienić
   tylko przez ustawienia lokalu i ponowne układanie, i wtedy te trzy rzeczy były pomijane.
7. **Strona.** `features/manager/OwnHours.tsx` (okno „Dodaj zmianę”, „Zmień godziny” w karcie zmiany szkicu), kolumna
   `OWN_HOURS_COLUMN` w `schedule-grid.ts` (tylko gdy są takie zmiany; „+ Zmiana” przy dniu jest zawsze). Szkic bez zmian
   pokazuje siatkę, żeby dało się go wypełnić ręcznie. Na kafelku godziny inne niż w nagłówku są pod nazwiskiem, bo obok
   niego w wąskiej kolumnie nazwisko znikało, a karta przeciągana nad ostatnią kolumną nie wychodzi poza okno.
8. **Aplikacja Flutter.** Tylko nowy wygenerowany klient: ekrany pracownika pokazują zmianę bez nazwy godzinami
   i stanowiskiem.

Założenia: stanowisko nadal musi być wśród stanowisk osoby (jak przy każdej zmianie w szkicu). „Dodaj zmianę” działa tylko
w szkicu, więc w opublikowanym grafiku przez „Popraw grafik”. Zmianę w dowolnych godzinach może też przygotować asystent ([76](#s76)).

<a id="s76"></a>

## 76. Asystent wpisuje na zmiany i zamienia osoby (29.12.2026)

Spec: „Asystent kierownika”, „Wpisanie na zmianę i zamiana”. Testy: `tests/test_assistant_shifts.py`,
`Assistant.test.tsx`, `manager_chat_test.dart`.

1. **Odpowiedź modelu.** `CommandPlan.shift_changes`: `assign` albo `swap`, osoba, dzień i tylko to, co kierownik podał
   (godziny, nazwa zmiany, stanowisko, kogo zastąpić, `extra`). Pola są wymagane w schemacie, braki uzupełnia
   `ShiftChange._fill` (jak w [74](#s74)). Punkt 7 polecenia odróżnia „wpisz w sobotę” od polecenia o osobie.
2. **Szukanie miejsca** (`apps/assistant/shifts.py`, `check`, w workerze). Wersja jest ta, którą pokazuje „Grafik”
   (`editing.latest_version`). Jedno wolne miejsce na stanowisku osoby jest wybrane od razu. Gdy pasuje kilka, wszystkie są
   zajęte albo brakuje godzin, pyta aplikacja, nie model. Zmiana spoza ustawień to `editing.add_shift` ([75](#s75)).
   Najwyżej `MAX_CHANGES` = 10. Dzień bez grafiku, trwające układanie i nieznana osoba blokują plan. Przy zamianie między
   dniami model podaje czasem dni, w które osoby przyjdą, zamiast tych, które mają; gdy żadna nie ma zmiany w podanym
   dniu, a na krzyż mają obie, aplikacja zamienia te dni miejscami.
3. **Trzy tryby** (`mode`): `draft` (szkic, `editing.apply_changes`), `published` (na miejscu,
   `marketplace.services.manager_reassign` i `manager_swap`, z powiadomieniem) i `new_draft` (opublikowany grafik, w którym
   trzeba dodać zmianę albo zdjąć kogoś z innej: powstaje szkic do opublikowania). `shifts_in` mówi ekranom, co napisać.
4. **Próba** (`try_out`). Zmiany wykonują się naprawdę w transakcji, która się cofa, razem z dyspozycjami z tego samego planu
   („Ania jest chora, wpisz za nią Kubę”). Dzięki temu plan wymienia dokładnie te przeszkody, które zapis pominie
   (`force`, `remove_clashes`), a odmowa wychodzi przed zatwierdzeniem. Z odpowiedzi modelu znikają zdania o tym, co
   sprawdzi aplikacja i gdzie się to zapisze (`services._without_app_claims`), bo mówi to plan. Znika też zdanie, które
   coś proponuje i ma nazwisko osoby z lokalu albo piszącego kierownika, a tej osoby nie ma ani w planie, ani
   w wiadomości (`services._about_the_planned`, każdy plan ze zmianami). Zostaje odpowiedź, kto mógłby przyjść („od
   razu można wpisać Olgę Dudę”, „do wpisania: …”, `_COULD`), bo niczego nie obiecuje. Gdy po takich skreśleniach
   z odpowiedzi zostaje sama wskazówka, gdzie to sprawdzić („Sprawdzisz to w „Dyspozycjach”…”), nad planem staje zdanie
   aplikacji (`services._only_points`, `CHANGES_REPLY`), a nad pytaniem nie zostaje nic.
5. **Zapis** (`apply` w `apply_command`). Najpierw blokady: firma, okresy po kolei, potem osoby ([61](#s61)). Potem dyspozycje,
   obsada, a reszta planu na końcu. Inna wersja, inna osoba na miejscu albo przeszkoda, której plan nie wymienił, daje 409
   i nie zapisuje nic. Gdy ten sam plan układa okres od nowa, wpisane osoby są przypięte.

Założenie: zatwierdzenie planu znaczy „Wpisz mimo to”, bo plan pokazuje przeszkody. Zdjęcie osoby bez zastępstwa
(`take_off`) opisuje [80](#s80).

<a id="s77"></a>

## 77. Asystent przypomina o dyspozycjach (29.12.2026)

Spec: „Asystent kierownika”, „Przypomnienie o dyspozycjach”. Testy: `tests/test_assistant_reminders.py`,
`Assistant.test.tsx`, `manager_chat_test.dart`.

1. **Odpowiedź modelu.** `CommandPlan.remind_availability`: `["*"]` (wszyscy, którzy nie wysłali) albo osoby.
2. **Sprawdzenie** (`apps/assistant/reminders.py`, `check`). Okres to ten z ekranu, a bez niego ten, który zbiera dyspozycje.
   Plan wymienia osoby. Kto już wysłał albo nie przyjął zaproszenia, jest pominięty z dopiskiem. Bez wcześniejszej prośby
   o dyspozycje (`availability_requested_at`) „przypomnij wszystkim” staje się pierwszą prośbą ([80](#s80)).
3. **Wysłanie** (`apply`) idzie przez `scheduling.asking.ask`, tę samą funkcję co przycisk „Przypomnij”, tylko do osób z planu,
   które nadal nie wysłały. Co ekrany piszą po wysłaniu, przychodzi w `outcome` ([99](#s99)).

<a id="s78"></a>

## 78. Oddanie zmiany z rozmowy z asystentem (29.12.2026)

Spec: „Prośby pracownika”, „Oddaj moją zmianę w piątek”. Testy: `tests/test_assistant_giveaway.py`, `ShiftsToGive.test.tsx`,
`RequestsSection.test.tsx`, `requests_test.dart`.

1. **Odpowiedź modelu.** `EmployeeReply.give_away`: dzień i godzina początku. Pole jest wymagane w schemacie (limit 24 pól
   opcjonalnych jest zużyty), a brak uzupełnia `EmployeeReply._fill`.
2. **Sprawdzenie** (`apps/assistant/giveaway.py`, `check`). Liczą się tylko własne zmiany z opublikowanego grafiku. Bez godziny
   pokazują się wszystkie zmiany dnia, najwyżej 3 dni w wiadomości. Zmiana zaczęta, już oddawana albo nieistniejąca
   dostaje zdanie z powodem.
3. **Karta.** `TextRequest.cards` (kolumna `give_away`, migracje `availability.0019` i `0020`) pamięta okres i `slot_key`, a stan czyta się na bieżąco
   (`proposals_now`: `open`, `claimed`, `given`, `started`, `gone` albo nic). Oddaje dopiero przycisk, przez
   `POST /me/shifts/{id}/offer`, jak w „Mój grafik”. Cofnięcie jest w „Mój grafik”.
4. **Słowa.** Zdania modelu, że zmiana jest już oddana, znikają (`giveaway.reply`), a aplikacja dopisuje, że zmiana jest nadal
   tej osoby i gdzie nacisnąć. Wskazuje też „Mój grafik”, bo starsza aplikacja na telefon nie pokazuje karty. Zdania
   modelu, które powtarzają kartę, też znikają (`_CARD`). Kto pisze, że nie przyjdzie, zawsze dostaje radę, żeby od razu
   zadzwonić do kierownika, także gdy model ją pominie (`with_a_call`).

Przewodniki (`EMPLOYEE_GUIDE`, `MANAGER_GUIDE`) opisują też ekran „Zaproszenia do pracy” i „Przyjmij wszystkie”.
Rozmowy z prawdziwym modelem: [79](#s79).

<a id="s79"></a>

## 79. Próba asystenta na prawdziwym modelu (29.12.2026)

Piotr: „zawsze testuj na modelu nowe featury czy działają”. W testach model ma zastępnika, a klucz jest tylko na serwerze,
więc nową umiejętność asystenta sprawdza `backend/tryouts/assistant.py`, zanim gałąź trafi do `main`.

1. **Gdzie.** Firma pokazowa „Piekarnia Przykładowa” z opublikowanym styczniem 2027. Skrypt odmawia innej firmie i pracy
   bez klucza. Prawdziwych klientów nie dotyka.
2. **Nic nie zostaje.** Każda rozmowa jest transakcją, która zawsze się cofa: wiadomości, zmiany, powiadomienia, zadania
   i koszty. Na końcu skrypt porównuje liczbę wierszy i sumę kontrolną obsady i pisze „NIC NIE ZAPISANO”.
3. **Prawdziwa droga.** Wiadomość idzie przez API i `services.run_command` albo `interpret_request`, a „OK” przez
   `POST /assistant-commands/{id}/apply`. Wydruk pokazuje grafik przed i po, odpowiedź, plan, dopiski i to, co podał model.
   Dni i osoby dobiera do obsady (`pick`). `published=True` usuwa najpierw szkic, żeby zmieniać opublikowany grafik.
   Oddane zmiany i chętnych tworzy `given_away`, a „KLIK” naciska przyciski kart pracownika (`press`) albo własny przycisk
   ważnej zmiany kierownika ([90](#s90)). Plik to krotka (wiadomość, nazwa, treść). Skrypt zapisuje też każde zapytanie do
   modelu w całości (`SENT`), więc rozmowa może sama sprawdzić, czego w nim nie było ([101](#s101)). `ONLY` wybiera rozmowę
   po pierwszym słowie nazwy, więc dwie rozmowy z tą samą nazwą przerywają skrypt.
4. **Uruchomienie.** Dziewiętnaście części (`PART=1`…`19`), każda ok. minuty. Na małym serwerze jedna po drugiej, z pustym
   `DEPLOY_ALERT_URL`; po poprawce wystarczą wybrane rozmowy (`ONLY="M8 E3"`). Kod gałęzi montuje się w jednorazowym
   kontenerze w miejsce kodu obrazu; polecenie jest na górze pliku. Gałąź z nową migracją tak nie ruszy na bazie serwisu,
   więc próbuje się ją na osobnej, pustej bazie: `migrate` i `review_account` z kodu gałęzi budują w niej firmę pokazową
   (w styczniu 2027 ma opublikowany styczeń), a jednorazowy kontener łączy się tylko z nią. Bazy serwisu taka próba nie
   dotyka. Skrypt działa także na świeżo zbudowanej firmie: `given_away` usuwa najpierw jej własne oddanie tej zmiany.
5. **Nowa umiejętność** dostaje tu kilka rozmów, a błąd modelu, który da się poprawić w kodzie, test
   w `tests/test_assistant_real_model.py`.
6. **Zmienione ekrany.** `PART=19` (rozmowy Q1–Q10) pyta, gdzie co jest na stronie, i sprawdza w odpowiedzi nazwy
   przycisków z ekranów. Nowa albo zmieniona nazwa w `EMPLOYEE_GUIDE` lub `MANAGER_GUIDE` dostaje tu swoje pytanie.

<a id="s80"></a>

## 80. Asystent prowadzi cały miesiąc (29.12.2026)

Piotr: „a co mógłby jeszcze zrobić sam a nie robi?”, potem „tak, zrób to” o pięciu brakach z listy. Spec: „Asystent
kierownika”, „Prośby pracownika”. Nic nie dzieje się bez „Zatwierdź zmiany” kierownika albo przycisku pracownika.

1. **Zdjęcie ze zmiany** (`shifts.py`, `take_off`). Osoba schodzi ze wszystkich zmian dnia albo z tej, którą kierownik
   nazwał. W opublikowanym grafiku powstaje szkic (`new_draft`), tak jak w „Popraw grafik”. Zdjęcia idą przed wpisaniami,
   więc „zdejmij Anię i wpisz tam Kubę” to jedno zastępstwo. Testy: `tests/test_assistant_shifts.py`.
2. **Pierwszy grafik** (`first_schedule.py`). Modelu nie pytamy, czy to pierwszy raz: `arrange` ma te same wartości.
   Okres to miesiąc z wiadomości (`calendars.months_asked`), potem ekran, potem okres ustaleń, potem najbliższy bez
   grafiku. Uwagi są te same co przy „Ułóż grafik”. Ustalenia dla jednego okresu i układanie innego w jednej wiadomości są
   odrzucone (`TWO_PERIODS`). Gdy do zatwierdzenia ktoś już ułożył grafik, jest 409. Testy: `test_assistant_arrange.py`.
3. **Pierwsza prośba o dyspozycje** (`collecting.py`, `CommandPlan.ask_availability`). Okres, którego nie ma, powstaje przy
   zatwierdzeniu. Zasady dat i terminu są wspólne z ekranem (`scheduling/periods.py`; `next_dates` to
   `nextPeriodDates` ze strony). Termin liczy się tylko wtedy, gdy wiadomość go podaje. Prośba już wysłana zmienia się
   w przypomnienie. Prośba i układanie tego samego okresu naraz: najpierw prośba. Testy: `test_assistant_first_ask.py`.
4. **Oddane zmiany** (`claims.py`, `CommandPlan.claim_decisions`). Model dostaje ponumerowaną listę chętnych lokalu i oddaje
   numery. Lista mówi też, co stoi na przeszkodzie danej osobie (`marketplace.check_offers`, jak w „Oddane zmiany”).
   Decyzje wykonują się na próbę w transakcji, która się cofa, więc plan zna każdą przeszkodę. Zapis idzie przez
   `marketplace.services` jak w „Oddane zmiany”. Testy: `test_assistant_claims.py`.
5. **Wzięcie zmiany** (`takeover.py`, `EmployeeReply.take_shift`). Karta z „Weź zmianę” woła `POST /offers/{id}/claim`. Stan
   czyta się na bieżąco (`waiting`, `mine`, `rejected`, `started`, `gone`). Testy: `test_assistant_takeover.py`.
6. **Kalendarz pracownika** (`marking.py`, `EmployeeReply.calendar_changes`). Karta z „Zapisz w kalendarzu” woła
   `PUT /me/calendar` z gotowymi dniami. Najwyżej 62 dni, wygasa po 24 godzinach. Dni liczą te same funkcje co przy zmianie
   przez kierownika ([74](#s74)). „Nie mogę” zapisane jako prośba ma swój przycisk, więc druga karta o tych samych dniach nie
   powstaje (`services._marks_asked_for`). Testy: `test_assistant_marking.py`.

**Karty pracownika** (`give`, `take`, `calendar`) są w jednym polu `TextRequest.cards`. Baza trzyma je w kolumnie
`give_away`: migracja `availability.0020` zmienia tylko nazwę w kodzie, więc gałąź dało się sprawdzić na serwerze bez
wdrożenia. Na stronie są to `ShiftsToTake` i `DaysToMark`, w aplikacji `shifts_to_take.dart` i `days_to_mark.dart`.
Starsza aplikacja kart nie pokaże, więc odpowiedź wskazuje też „Mój grafik” albo „Kiedy mogę”.
Zdania modelu, które powtarzają kartę albo przeczą uwadze aplikacji („nie widzę oddanej zmiany” nad powodem, czemu nie
można jej wziąć), wycina `words` tej karty, a razem z nimi te, które bez nich nic nie znaczą (`readings.without`).

Limit 24 pól opcjonalnych w schemacie odpowiedzi jest zużyty w obu modelach: nowe listy są wymagane, a brak uzupełnia
`_fill`.

Założenia: nowy okres dodany razem z prośbą nie był na liście, ale bez niego „poproś o dyspozycje na luty” zwykle nie
miałoby czego zapisać. Publikacja, stawki oraz usuwanie ludzi i grafików zostają poza asystentem.

<a id="s81"></a>

## 81. Asystent właściciela zmienia zasady wielu lokali (31.12.2026)

Spec: „Asystent kierownika”, „Zasady wielu lokali”. Testy: `tests/test_assistant_company_rules.py`, `Assistant.test.tsx`,
`manager_chat_test.dart`. Próba na modelu: `PART=8` ([79](#s79)).

1. **Kto.** `companywide.may_use`: właściciel i zespół (`has_access`: ukryte członkostwo zespołu działa tylko, dopóki konto
   ma `is_support`) w każdym lokalu firmy, kierownik w lokalach, którymi kieruje ([95](#s95)). Sprawdzane trzy razy: przy
   budowie narzędzi, przy sprawdzaniu planu i przy zatwierdzeniu.
2. **Granica firmy i praw.** Model podaje nazwę lokalu, a aplikacja szuka jej tylko w `companywide.locations_of`: żywych
   lokalach firmy z rozmowy, którymi ta osoba kieruje (właściciel: wszystkich). To ważne dla zespołu, którego konto otwiera
   każdą firmę, więc sam endpoint by go nie zatrzymał.
3. **Odczyt.** `tools.OWNER_TOOLS` to narzędzia kierownika, w których `location_rules` i `location_setup` mają parametr
   `location`. Dostaje je każdy, kto ma w `locations_of` inny lokal niż ten z rozmowy. Lista lokali w kontekście to
   „Lokale firmy” u właściciela i „Twoje lokale” u kierownika.
4. **Odpowiedź modelu.** `SettingsPlan.company_rules` ([88](#s88)): lokale (`["*"]` = wszystkie), `copy_from`, `rule_changes`, `handover`.
   Kopiowanie liczy aplikacja (`copied`), model nie przepisuje zasad. Pojedyncze zmiany sprawdza ta sama funkcja co ustalenia
   (`services.checked_rule_changes`).
5. **Plan.** `check` zapisuje dla każdego lokalu całą docelową listę i obraz obecnej (`before`, `signature`: to, co widzi
   generator). Słowa planu (`differences`) powstają z porównania obu list. Dopiski mówią o grupie, o ustaleniach okresu, które
   dalej są ważniejsze, i o wielu zasadach „bez wyjątków”. Skutki na ostatnim grafiku liczą się dla 10 pierwszych lokali.
6. **Zapis.** `apply` w transakcji `apply_command`: blokady lokali, potem ich grup. Inny stan niż `before` albo lokal
   w archiwum to 409 i brak zmian. `save` idzie przez `rules.api.save_rules` i zostawia lokal przy grupie wszędzie, gdzie
   lista wychodzi taka sama. Zasad grupy asystent nie zmienia.
   Zapis „Zasad” na ekranie w tej samej chwili czeka na plan albo plan na niego. Gdy ekran był pierwszy, plan dostaje 409.
   Kolejność blokad: firma, lokale, grupy, zasady. Firma, lokale i grupy z `no_key=True`, bo zapis zasad dodaje wiersze, które
   na nie wskazują, i przy zwykłej blokadzie oba zapisy czekałyby na siebie bez końca (`TestTwoSavesAtOnce`).
7. **Ekrany.** Co strona i aplikacja piszą po zatwierdzeniu, przychodzi w `AssistantCommandOut.outcome` ([99](#s99)).
8. **Co o lokalach mówi aplikacja, a nie model** (próba z 31.12.2026: „zasada zostaje miękka, generator może zrobić wyjątek”
   o czterech lokalach, z których jeden miał ją „bez wyjątków”). Model zna zasady tylko lokalu z rozmowy, więc:
   `differences` dopisuje „zostaje bez wyjątków” przy zmienianej zasadzie, która w tym lokalu taka jest i zostaje; uwaga
   `SOFT_RULES_NOTE` pojawia się, gdy któraś zmieniana zasada ma gdzieś wyjątki, a `STRICT_RULES_NOTE`, gdy gdzieś ich nie ma; `companywide.own_words` usuwa z odpowiedzi
   zdania o wyjątkach, a gdy coś pominięto, także te o przepisaniu wszystkiego. Pominięte części planu są w `left_out`
   (i w uwagach) i idą do historii rozmowy, więc na „co pominąłeś?” model odpowiada z nich. Zdanie mówi dokładnie, czego
   lokalowi brakuje („nie ma tam stanowiska „Cukiernik””), bo ogólne „stanowiska albo zmiany” model powtórzył jako „ani
   stanowiska, ani zmiany”. Gdy po wycięciu zdań z odpowiedzi zostaje mniej niż 8 słów i nic o tym, co się zmienia,
   aplikacja wstawia własne zdanie. Rozmowy L3, L11 i L12 próby same piszą, czy tak wyszło („SPRAWDZENIE”).

Założenie: „takie zasady jak w Bibicach” to zakładka „Zasady” Bibic, bez ustaleń na okres.

<a id="s82"></a>

## 82. Suma godzin i niedobory pod grafikiem (31.12.2026)

Spec: „Godziny osób pod grafikiem”. Testy: `test_schedule_editing.py`, `test_working_time.py`, `ScheduleScreen.test.tsx`.

1. **Reguła.** Kodeks pracy, [art. 130](https://arslege.pl/zasady-ustalania-wymiaru-czasu-pracy-w-okresie-rozliczeniowym/k10/a1317/):
   § 1 i 2 to godziny etatu ([72](#s72)), § 3 obniża je o godziny usprawiedliwionej nieobecności, które osoba miała
   przepracować. Wymiar dotyczy okresu rozliczeniowego, nie każdego miesiąca. Gdy niedobór wynika z grafiku, a pracownik był
   gotów do pracy, należy mu się wynagrodzenie z
   [art. 81](https://poradnikprzedsiebiorcy.pl/-umowa-o-prace-ze-stawka-godzinowa-a-niewypracowanie-pelnego-wymiaru-godzin).
   Sprawdzone 31.12.2026.
2. **Dane** (`VersionEmployeeOut`, liczy serwer): `hours_total` = `hours` + `hours_elsewhere`; `job_fte` i `job_hours` to
   etat osoby na dni okresu; `hours_missing` liczy `staffing.targets.hours_missing`: do `job_hours`, a bez etatu do
   `target_hours`. Nie ma progu: oznaczony jest każdy niedobór.
3. **`job_hours` nie zmniejsza maksimum osoby**, inaczej niż cel z etatu. Pełny etat z maksimum 120 godzin ma cel 120, ale
   niedobór do pełnego etatu widać.
4. **0 zamiast niedoboru**: osoba wyłączona z grafiku i usunięty grafik, w którym zostały tylko rozpoczęte zmiany.
5. Generator, walidator, punkty i publikacja tego nie czytają.

Założenia: „etat” ustawiony w „Pracownicy” traktujemy jak wymiar z umowy, bo innego pola nie ma. Aplikacja nie zna urlopów,
zwolnień, dnia zatrudnienia ani okresu rozliczeniowego, więc niedobór może być zawyżony. Nieopublikowane grafiki innych
lokali się nie liczą.

<a id="s83"></a>

## 83. Kilka zestawów zmian na dzień (31.12.2026)

Spec: „Zestawy zmian”. Testy: `tests/engine/test_shift_sets.py`, `tests/test_shift_sets.py`, `SettingsScreen.test.tsx`.

1. **Zapis.** Główny zestaw to `StaffingRule`, zapasowe (2–5) `SpareStaffingRule`, osobna tabela z migracji
   `staffing.0011`. `PUT …/staffing` ma główny zestaw w `cells`, a zapasowe w `spare`; bez `spare` (karta otwarta przed zmianą) zapasowe zostają. Tak samo
   `staffing` i `spare_staffing` w `GET …/setup`. Zapasowy zestaw w dniu, w którym główny jest pusty, daje 400.
   `day_staffing.weekly_sets` czyta zestawy i pomija te, które nic nie wnoszą (kopia innego, dzień bez głównego).
2. **Silnik.** `Slot.staffing_set` i `place_key`: miejsca wszystkich zestawów dnia są w jednym `Problem`, a `uses[lokal, dzień,
   zestaw]` wybiera dokładnie jeden. Miejsce niewybranego zestawu nie ma ani osoby, ani braku. Kolejność w `solve`:
   - Faza braków liczy same preferowane zestawy, z takim samym czasem, jakby innych nie było. Potem do 10% limitu na jak
     najmniej naruszeń zasad z `DECIDE_SETS` (jedna zmiana dziennie, odpoczynek między zmianami, wolne w tygodniu).
   - Tylko gdy zostały braki albo naruszenia, `_choose_sets` szuka we wszystkich zestawach: najpierw mniej braków (do 50%
     limitu), potem mniej naruszeń i jak najmniej dni poza preferowanym zestawem (do 20%). Wynik liczy się tylko wtedy,
     gdy jest lepszy. Ten czas jest ponad `SOLVER_TIME_LIMIT_S`, więc układanie z zestawami trwa najwyżej ok. 80% dłużej.
   - „Ułóż inaczej” i kara widzą już tylko wybrane zestawy (dzień z zapasowym może wziąć inny zapasowy). Gdy nie ma dowodu,
     że mniej braków się nie da, ostatnia faza szuka dalej we wszystkich zestawach (`ALL_SETS_HOLE_POINTS` i kolejne).
   - Udziały i liczniki zasad liczą się z wybranych zestawów (`_Builder.usual`), nigdy ze wszystkich naraz: inaczej
     nieużyty zestaw osłabiałby zasady.

   `Problem.with_sets(result.sets)` zostawia miejsca wybranych zestawów: walidator, ocena i zapis znają tylko zwykłe miejsca
   ze zwykłym `slot_key`. `changed_shifts` dostaje cały `Problem` i wybrane zestawy: zmiana całego zestawu to zmiana.
3. **Dni bez wyboru** (`problem_builder._settle_sets`): przypięcie, godziny wpisane ręcznie, zmiana, która się zaczęła,
   i data z `StaffingException`. Opublikowany dzień ma swój zestaw jako preferowany (`Problem.preferred_sets`).
4. **Który zestaw ma zapisany dzień**, nie jest nigdzie zapisane: `day_staffing.closest_set` rozpoznaje go po zmianach, więc
   zamiana albo poprawka zestawów w ustawieniach niczego nie psuje. Korzystają z tego układanie i `editing.used_set`.
5. **Zmiana miejsc w szkicu.** Wyjątek daty to zawsze różnica względem głównego zestawu. Przed `add_seat` i `remove_seat`
   w dniu z zapasowym `day_staffing.fix_day_set` zapisuje więc cały ten zestaw jako obsadę daty.
6. **Brak doświadczonych** (`shortage.py`) ostrzega tylko wtedy, gdy wymaga ich każdy zestaw dnia.
7. **Zestaw wybrany dla daty.** `DaySetChoice` (lokal, data, numer zestawu; migracja `staffing.0012`, osobna tabela z
   kaskadą w bazie jak `SpareStaffingRule`). Zapis przez `PUT …/staffing-days/{dzień}`: `day_set` 1–5 ustawia, 0 zdejmuje,
   brak pola nic nie zmienia; zestaw zapasowy kasuje własną obsadę daty. `GET …/setup` zwraca `day_sets`. W
   `_settle_sets` wybór idzie po zmianach, które się zaczęły, a przed przypięciami; numer, którego dzień tygodnia już nie
   ma, nic nie znaczy. Układanie dopisuje uwagę z takimi dniami (`BuiltProblem.chosen_sets`).
8. **Powrót do wersji bez zestawów.** Wystarczy cofnąć sam kod (revert na `main`, potem zwykła aktualizacja), bazy się nie
   rusza: starsza wersja nie widzi `SpareStaffingRule` i układa z głównych zestawów. Gdy usuwa zmianę, stanowisko, lokal
   albo firmę, wiersze zapasowe kasuje sama baza (`ON DELETE CASCADE` z migracji, stąd `db_constraint=False` w modelu).
   Po ponownym wdrożeniu zapisane zestawy zapasowe działają dalej. `migrate staffing 0010` też przechodzi, ale usuwa
   tabelę razem z zestawami zapasowymi; główne i zapisane grafiki zostają. To samo dotyczy `DaySetChoice` (0012):
   starsza wersja jej nie widzi, a cofnięcie migracji usuwa tylko wybory dla dat.

Założenia: „Jedna zmiana dziennie” i odpoczynek liczą się przy wyborze, bo jedna osoba na dwóch zmianach pod rząd
wyglądałaby na pełną obsadę głównego zestawu. Asystent widzi zapasowe zestawy w `location_setup`, ale jego instrukcje jeszcze o nich nie mówią: zmiana
instrukcji wymaga próby na prawdziwym modelu ([79](#s79)).

<a id="s84"></a>

## 84. Awans na kierownika i zmiany osoby, która odchodzi (31.12.2026)

Prośba: awans pracownika bez dodatkowego zaproszenia oraz usuwanie pracownika albo kierownika. Potwierdzone na karcie
31.12.2026: decyduje tylko właściciel, a przyszłe zmiany usuniętej osoby stają się wolne. Spec: „Firma, lokale i ludzie”,
„Usuwanie”.

1. **API** (`apps/tenancy/managers.py`, tylko właściciel i zespół): `GET /locations/{id}/managers`,
   `POST /locations/{id}/managers` (`employee_id`), `DELETE /locations/{id}/managers/{membership}` (`leave=true` = także
   koniec pracy na zmianach). Rola jest na lokal (`Membership.locations`). Właściciela nie ma na liście, a próba jego zmiany to
   409; ukryte konto zespołu to 404.
2. **Awans** wymaga pracy w tym lokalu i przyjętego zaproszenia (konto zastępcze nie może mieć roli). Czekające
   zaproszenie na kierownika tego lokalu jest anulowane, przy odebraniu roli też: przyjęte później oddałoby ją z powrotem.
3. **Odebranie roli.** Bez innego lokalu do zarządzania członkostwo wraca do roli `employee`; bez profilu pracownika
   znika, a z profilem ukrytym (`removed_at`) nie daje dostępu (`removed_from_company`). Prawa liczą się przy każdym żądaniu,
   więc działa od razu, także w otwartej sesji.
   **Kto kogo usuwa** (`removal.may_remove`, sprawdzane po blokadzie firmy, więc świeżo awansowana osoba jest już chroniona):
   kierownika dowolnego lokalu i właściciela tylko właściciel; każdy siebie. Wyjątek: kierownik innego lokalu, który nie
   odpowiedział jeszcze na zaproszenie do tego, bo zapraszający może je cofnąć. Anulowanie zaproszenia sprawdza to samo,
   a także wyłączenie z grafiku i przywrócenie do niego (`is_active` w `PATCH /employees/{id}`, też po blokadzie firmy).
   Ekran wie to z `EmployeeOut.can_remove`.
4. **Zwalnianie zmian** (`apps/scheduling/freeing.py`, wołane z `removal.remove_from_location`): zmiany przed rozpoczęciem
   w opublikowanym grafiku i we wszystkich nieopublikowanych wersjach (do starszego szkicu można wrócić) tracą osobę
   i przypięcie. W opublikowanym dochodzi wiersz `AssignmentEvent` (osoba → nikt), otwarte oddanie i inne godziny wygasają.
   Przy odejściu z jednego z kilku lokali tylko zmiany tego lokalu. Usunięcie własnego konta zostaje bez zmian
   ([52](#s52)).
5. **Historia.** Profil osoby, która miała zmiany, zostaje ukryty także wtedy, gdy wszystkie były w przyszłości, żeby
   historia miała na kogo wskazywać.
6. **Blokady**: firma → wszystkie niezakończone okresy firmy → osoba. Układanie, które trwało w tym czasie, nie zapisze
   szkicu z tą osobą (`generation._somebody_left`).
7. **Powiadomienia**: `made_manager`, `manager_role_taken`, `shifts_freed` (inni kierownicy każdego lokalu ze zwolnioną
   zmianą, raz na okres; po odrzuconym zaproszeniu kierownicy zapraszającego lokalu mają to w `invitation_declined`),
   `shifts_taken_off` (osoba, która dalej ma dostęp do firmy).

Testy: `tests/test_managers.py`. Asystent mówi, gdzie to zrobić, ale sam roli nie zmienia; rozmowa próbna: `G1`.

<a id="s85"></a>

## 85. Panel admina (31.12.2026)

Zakres: spec.md, „Panel admina”. Bez migracji i bez nowych bibliotek; prawa i to, które wiersze można dodać, zmienić albo
usunąć, są takie jak wcześniej.

1. **Kolejność** (`core/admin_base.py`). Każda klasa admina dziedziczy z `NewestFirstAdmin` (dane firmy: z
   `CompanyOwnedAdmin`, który z niej dziedziczy). Klasa bez ustawień sortuje po `-created_at`, a gdy go nie ma, po pierwszej
   dacie, którą ma każdy wiersz; bez daty: firmy założone ostatnio, w firmie kolejność modelu (`newest_first`). Inną
   kolejność podaje się w `list_ordering`, a nie w `ordering` Django, bo tamto przestawia też listy wyboru w filtrach
   i formularzach, a te mają być alfabetyczne. Ostatni klucz dokłada Django (`-pk`), więc kolejność jest stała.
2. **Kolumny.** Data z kolejności sama staje się pierwszą kolumną i pierwszym filtrem, chyba że klasa umieści ją gdzie
   indziej. `CompanyOwnedAdmin` dokłada kolumnę firmy. Pomoce: `column` (kolumna z powiązanego obiektu, `chars` ucina długi
   tekst), `person`, `hours`, `span`. Polskie nazwy pól bez `verbose_name` są w `core/admin_labels.py`, wpisywane przy starcie,
   więc nie robią migracji. Daty jako `31.12.2026 14:05` ustawia `config/formats`; Django formatuje daty tylko w adminie.
3. **Strona startowa** (`core/admin_site.py`, `GrafikomatAdminSite`; włącza ją `GrafikomatAdminConfig` w
   `INSTALLED_APPS`). `GROUPS` dzieli listy według celu. Model, którego tam nie ma, jest w „Pozostałe”. Strony aplikacji
   (`/api/admin/scheduling/`) działają jak w Django.
4. **„Co nowego”** (`core/admin_news.py`). `KINDS`: jeden rodzaj zdarzenia to jedno zapytanie o `ROWS_PER_KIND` ostatnich
   wierszy, bez pól z długim tekstem, więc liczba zapytań nie zależy od danych. Rodzaj, do którego listy konto nie ma prawa
   (`has_view_permission`), jest pominięty. Gdy jakiś rodzaj ma więcej wierszy, niż przeczytano, lista kończy się na najstarszym
   z nich, żeby nie było w niej dziur. Osoba jest podana tylko tam, gdzie pokazuje ją też lista.
5. **Wygląd.** `core/templates/admin/grafikomat_index.html` rozszerza szablon Django, a `core/static/grafikomat/admin.css` używa
   tylko jego zmiennych kolorów, więc działa też ciemny motyw. Plik zbiera `collectstatic` przy starcie `api`.
6. **Godziny.** Nazwy zmian i innych godzin (`Shift.__str__`, `HoursChange.__str__`) są w czasie polskim, wcześniej były w UTC.

Testy: `tests/test_admin_lists.py` (sprawdza wszystkie zarejestrowane klasy, także nowe) i `tests/test_admin.py`.

<a id="s86"></a>

## 86. Urlopy (31.12.2026)

Zakres: spec.md, „Urlopy”.

1. **Dane**: aplikacja `apps/leave`, `LeaveRequest` (osoba, `days` jako lista dat ISO, `first_day` i `last_day`, status
   `pending|approved|rejected|cancelled`, kto i kiedy zdecydował). Jedna odpowiedź to jeden wiersz, także gdy dni nie są
   po kolei. Nie ma powodu, rodzaju ani wymiaru urlopu.
2. **Kalendarz jest jedynym źródłem dla generatora.** Dzień czekającego albo zatwierdzonego urlopu jest zawsze „nie mogę”.
   Pilnują tego `services.guard` (pracownik dostaje 409, dopóki nie wycofa urlopu; powtarzanie i kopiowanie miesiąca omija te
   dni) i `services.release` (kierownik otwiera dzień, więc dzień wypada z urlopu;
   `days_not_mine` zamyka dni urlopu przed kierownikiem, który o nim nie decyduje: `leave` w `PersonAvailabilityOut`).
   Asystent (`marking.py`, `calendars.py`) i propozycje przy prośbach (`_Calendar.offer`) takie dni pomijają. Silnik i walidator nic o urlopach nie wiedzą.
3. **O co pytać** mówi `GET /me/calendar`: `leave_askable` (dni bez `availability_requested_at` w okresach wszystkich lokali
   osoby, otwarte w kalendarzu i bez urlopu) i `leaves` (moje urlopy, które się nie skończyły; odrzucone przez 14 dni).
4. **API** (`apps/leave/api.py`): `POST /me/leaves`, `POST /leaves/{id}/cancel`, `GET /manager/leaves`,
   `POST /leaves/{id}/approve` i `/reject` (także cofnięcie zgody). Każda zmiana blokuje najpierw osobę
   (`removal.lock_person`), tak jak zapis kalendarza. Usunięcie osoby i konta usuwa też jej urlopy.
   Urlop kierownika we własnym lokalu głównym: `services.needs_no_approval` (zatwierdzony przy zgłoszeniu) i
   `is_own_decision` (`own_decision` w API; inni nie cofną zgody, dopóki ta osoba prowadzi ten lokal).
   Zmianę lokalu głównego zgłasza `tell_new_managers` (tylko czekające i tylko tym, którzy dotąd o nich nie decydowali).
5. **Powiadomienia**: `leave_requested`, `leave_auto_approved` (do kierowników, punkt 9), `leave_cancelled` (tylko
   zatwierdzony), `leave_approved`, `leave_rejected`.
6. **Strona**: `features/availability/MyLeaves.tsx` (`LeaveQuestion` nad pędzlem, `MyLeaves` pod kalendarzem),
   `features/manager/LeavesScreen.tsx`. Na telefonie „Urlopy” są w „Menu” z liczbą czekających, bo na pasku nie ma miejsca.
7. **Aplikacja Flutter**: `features/availability/leaves.dart`, a u kierownika zakładka „Urlopy” z liczbą czekających
   (`features/manager/leaves_screen.dart`, słowa i zasady jak `LeavesScreen`; testy `test/manager/leaves_test.dart`). Aplikacja
   do 1.0.6 otwiera „Urlopy” kierownika na stronie, pracownika nie pyta o urlop, a przy zmianie dnia z urlopem pokazuje
   zdanie z serwera.
8. **Powrót do starszego kodu**: klucze obce `employee` i `decided_by` mają w bazie `ON DELETE CASCADE` i `SET NULL`
   (migracja 0001, SQL), bo starszy kod nie zna tabeli i bez tego nie usunąłby osoby z urlopem. Migracji nie trzeba cofać.
   Starszy kod nie pilnuje dni urlopu, więc po ponownym wdrożeniu trzeba sprawdzić urlopy, których dni ktoś wtedy otworzył.
9. **Automatyczne zatwierdzanie** (1.01.2027): `Location.leave_without_approval` (domyślnie wyłączone; tak jak
   `handover_without_approval` nie jest zasadą z katalogu, więc nie ma go w grupie lokali), zapis przez
   `PATCH /locations/{id}`, przełączniki w „Urlopach” (`features/manager/AutomaticLeaves.tsx` z `components/ui/switch.tsx`;
   zapis od razu i bez „Zapisane.”: przełącznik zostaje tam, gdzie go ustawiono, albo wraca z powodem pod spodem), stan
   lokali w `GET /manager/leaves` (`locations`), historia i powiadomienie przez `history.rules.tracked`. Liczy się lokal
   główny osoby. `request_leave` zapisuje wtedy urlop jako zatwierdzony z `LeaveRequest.auto_approved` i pustym
   `decided_by` (decyzja kierownika zeruje ten znacznik), chyba że `services.why_it_waits` znajdzie powód, by zdecydował
   człowiek: zmianę tej osoby w te dni (wersja opublikowana albo szkic, każdy lokal firmy) albo odrzucony wcześniej
   urlop na któryś z tych dni. Powód idzie w powiadomieniu (`waits`). Ekrany pytają `services.needs_approval`
   (`leave_needs_approval` w kalendarzu, `needs_approval` w karcie asystenta), więc przycisk mówi „Tak, urlop” albo
   „Poproś o urlop” (w aplikacji sprzed [112](#s112) „Tak, to urlop” albo „Tak, poproś o urlop”). Obie nowe kolumny mają
   wartość domyślną w bazie (`db_default`), więc starszy kod na tej samej bazie nadal dodaje lokale i urlopy. Aplikacja
   ma te same przełączniki (`features/manager/automatic_leaves.dart`).

Założenia: decyduje kierownik lokalu głównego; model nie dostaje danych o urlopach (`sent_fields.KEPT_BACK`,
`_without_leave` dla powiadomień, `context.without_leave` dla historii rozmowy), a o urlopach w rozmowie kierownika
mówi i decyduje sama aplikacja ([101](#s101)), a pracownik może poprosić o urlop także w rozmowie z asystentem
([103](#s103)); pytanie bez odpowiedzi znika po wyjściu z ekranu, a dni zostają „nie
mogę”; same dni i decyzja mieszczą się w „dyspozycjach i prośbach” z polityki prywatności i umowy powierzenia, więc
ich treść się nie zmienia.

<a id="s87"></a>

## 87. Cofanie usunięć przez 24 godziny (31.12.2026)

Spec: „Cofanie usunięć”. Tu jest mechanizm, lista „Usunięte”, grafiki, okresy, stawki i dodatki. Osoby, kierowników,
stanowiska, zmiany, dni zamknięcia, zestawy zapasowe, grupy i lokale opisuje [96](#s96).

**Gdzie leżą usunięte dane.** W tej samej bazie, w jednej tabeli `deletions.Deletion` (aplikacja `apps/deletions`), bez
nowego programu na serwerze. Usunięcie naprawdę usuwa wiersze, więc żaden ekran ani zapytanie nie musi wiedzieć
o „usuniętych, ale trzymanych”. Tuż przed usunięciem wiersze są kopiowane do `Deletion.payload` (JSON), jeden wpis na jedno
usunięcie. Wpis ma też `kind`, lokal, `facts` (daty i liczby do tytułu na liście, nigdy imię ani treść), `via` (`screen`
albo `assistant`), kto i kiedy usunął, do kiedy da się przywrócić (`KEEP` = 24 h) oraz kto i kiedy przywrócił.

**Kopia i powrót** (`snapshot.py`):

1. `taken(groups)` zbiera to, co usunie `.delete()`, kolektorem Django: wiersze nazwane, kaskady, tabele wiele-do-wielu
   i powiązania, które baza wyzeruje (`SET_NULL`, lista `nulled`). Chwile są zapisane co do mikrosekundy.
2. `Watch` zapisuje wiersze, które usunięcie zmienia, ale zostawia (status okresu, `consumed_at` ustaleń, wygaszone inne
   godziny): wartości przed i po. `set_back` przywraca je tylko wtedy, gdy od usunięcia nikt ich nie zmienił.
3. `loaded` robi z kopii wiersze z dawnymi identyfikatorami. Wiersz, który wskazuje na coś, czego już nie ma, wraca bez
   tego powiązania, gdy jest ono opcjonalne (miejsce bez osoby), a inaczej nie wraca wcale, razem z tym, co od niego
   zależało. Tak samo zrobiłaby to baza.
4. `Back.insert` wstawia wiersze i od razu sprawdza klucze obce. Konflikt z czymś nowszym kończy się 409, a transakcja
   cofa wszystko, więc nic nie wraca w połowie.

**Jedna funkcja na każde usunięcie**, ta sama dla ekranów i asystenta. Każda zwraca wpis `Deletion`:

| Co | Funkcja | `kind` |
|---|---|---|
| szkic, starsza wersja, opublikowany grafik | `scheduling.editing.delete_version(version, user, published=, via=)` | `schedule` (`facts.what`: `draft`, `version`, `published`) |
| okres grafiku | `scheduling.periods.delete_period(period, user, via=)` | `period` |
| stawka stanowiska i własna stawka | `pay.removal.delete_rate(step, user, via=)` | `position_rate`, `personal_rate` |
| dodatek albo jego zakończenie od dnia | `pay.removal.end_supplement(supplement, user, end_from, via=)` | `supplement` |

Endpointy usuwania odpowiadają `DeletedOut {deletion_id}` (wcześniej 204), żeby ekran mógł od razu pokazać „Cofnij”.
`deletions.effects` (`of_version`, `of_period`) mówi przed usunięciem, co zniknie: ile zmian, ile osób dostanie
powiadomienie, ile zmian zostanie, bo już się zaczęły, albo zdanie odmowy. Czyta bez blokad, więc usunięcie sprawdza
wszystko jeszcze raz.

**Przywracanie**: `deletions.services.restore(ctx, deletion_id)` zwraca wpis i uwagi (zdania o tym, co nie wróciło).
Sprawdza prawa jeszcze raz (`may_restore`: właściciel wszystko, kierownik wpisy swojego lokalu), firmę i 24 godziny.
Sposób powrotu każdego rodzaju jest w `kinds.KINDS`:

- **Grafik** (`schedules.py`). Szkic i opublikowany wracają tylko wtedy, gdy grafik okresu wygląda tak, jak zostawiło go
  usunięcie (`mark`: status okresu i lista wersji). Po nowym układaniu albo publikacji jest odmowa `CHANGED`, więc kilka
  usunięć z jednego okresu cofa się od ostatniego. Starsza wersja wraca do historii, gdy jej numer jest wolny i jest
  nowsza wersja. `empty_places` zostawia puste miejsca po osobach, których nie ma w firmie albo które mają już wtedy inną
  zmianę (`editing.busy_elsewhere`), i zamyka oddania takich zmian. Wpisy historii „od osoby do nikogo” z usunięcia
  znikają, poza miejscami, które wróciły puste. Inne godziny wracają tylko z tą samą osobą
  (`worktime.services.hours_came_back`). Ustalenia okresu wracają do stanu „użyte”, jeśli kierownik nic w nich od
  usunięcia nie zmienił. Opublikowany grafik wysyła powiadomienie `schedule_restored`. Ocena grafiku jest liczona od
  nowa tylko wtedy, gdy jakieś miejsce wróciło puste.
- **Okres** (`periods.py`). Odmowa, gdy lokal ma już inny okres na część tych dni (pod tą samą blokadą lokalu co
  dodawanie okresu). Grafik usunięty przed okresem czeka, aż wróci okres (`PERIOD_GONE`).
- **Stawki i dodatki** (`rates.py`). Odmowa, gdy od tego samego dnia jest już inna stawka, gdy stanowiska albo osoby na
  nim nie ma, albo gdy zakończony dodatek zmienił się od tamtej pory.

**Stanowisko potrzebne usuniętemu grafikowi.** `Deletion.needs` trzyma identyfikatory stanowisk, na które wskazują
skopiowane zmiany. `DELETE /positions/{id}` ukrywa takie stanowisko zamiast je kasować (`services.holds`), tak jak przy
zapisanym grafiku.

**Blokady.** `restore` bierze najpierw wiersz `Deletion`, potem zwykłą kolejność firma → okres → … ([61](#s61)). Dwie
osoby przywracające naraz: druga dostaje 409 „To już zostało przywrócone”.

**Usunięcie konta** ([52](#s52)) nie czeka 24 godzin. `services.Forgetting` jest pierwszym krokiem `delete_account`,
przed blokadą konta: blokuje czekające wpisy firm tej osoby i wycina z kopii jej prośby, dyspozycje, zgłoszony „komplet”,
wiadomości do asystenta i polecenia kierownika o niej, a polecenia, które sama dała jako kierownik, tracą treść.
`finish` na końcu robi to samo dla wpisów, które powstały w trakcie, i czyści powiązania z profilem i kontem, których już
nie ma. `record` i `restore` pytają jeszcze raz (`without_deleted_accounts`), więc konto usunięte w tej samej chwili co
okres też niczego nie zostawia.

**Sprzątanie.** Zadanie `deletions.empty_old_deletions` w kolejce `default`, co godzinę: kasuje `payload` wpisów
starszych niż 24 godziny i całe wpisy starsze niż rok (`KEEP_ENTRY`). Kopie bazy działają bez zmian (14 dni).

**API i ekrany.** `GET /companies/{id}/deletions` (`waiting`: co da się przywrócić, `earlier`: 30 dni historii),
`POST /deletions/{id}/restore` (wpis i `notes`). Na stronie, w `features/manager/`: `UndoProvider` (`Undo.tsx`) w układzie
panelu pokazuje po usunięciu pasek „Usunięto … Cofnij” na 30 sekund (`useUndo().offer(deletionId(response), zdanie)`
z `undo.ts`; odmowa i uwagi zostają do zamknięcia). Czas pokazuje sześć kwadracików (`MarkSquares filled`): co 5 sekund
gaśnie jeden, bez ruchu, a czytnik ekranu ich nie czyta. `DeletedScreen` to lista „Usunięte” pod `/kierownik/usuniete`,
w menu panelu pod „Więcej” i w „Menu” na telefonie. Potwierdzenia usuwania mówią, że przez 24 godziny da się to przywrócić
(`CAN_RESTORE`). Aplikacja Flutter nie ma tych ekranów (grafik i stawki kierownika są „Na stronie”).

**Dla asystenta** (osobna gałąź): te same funkcje z `via="assistant"`, `effects` do pytania przed usunięciem,
`services.visible(ctx)` jako lista do cofnięcia i `services.restore`. Asystent nie dostaje własnej drogi do bazy.

Założenia: wpis bez danych zostaje rok, żeby dało się sprawdzić, kto co usunął (spec nie mówił, jak długo). Polityka
prywatności dostała zdanie o 24 godzinach i nową datę. Umowa powierzenia się nie zmienia: nie ma nowego podmiotu ani
nowego rodzaju danych, a termin usunięcia kopii (14 dni) zostaje. Testy: `tests/test_restoring.py`.

<a id="s88"></a>

## 88. Wspólna lista działań asystenta i dwie części (31.12.2026)

Spec: „Asystent kierownika”. Testy: `tests/test_assistant_actions.py`. Zakres docelowy: asystent obsłuży całą aplikację, z
prawami osoby, która pisze, i po jej zatwierdzeniu.

1. **Lista** (`apps/assistant/actions.py`, `ACTIONS`). Działanie ma pola odpowiedzi modelu, klucze w planie, zapis i część,
   zdanie po zatwierdzeniu ([99](#s99)), a ważne także własny przycisk ([90](#s90)).
   Z listy wynika, czy plan ma co zatwierdzać, co pokazują ekrany (`api._command_out`), czy publikacja okresu go zamyka
   (`outside_agreements`) i kolejność zapisu. Sprawdzenia zostały w `services.check_plan`, bo zależą od siebie nawzajem
   (dyspozycje i obsada, prośba i układanie).
2. **Dwie części.** `llm.plan_command` (`CommandPlan`) to codzienna rozmowa. Nie ma pól na stałe ustawienia; przepisuje tę część
   wiadomości do `settings_request`. Wtedy `run_command` pyta `llm.plan_settings` (`SettingsPlan`, krótkie polecenie, tylko
   odczyt ustawień). O prawach decyduje aplikacja przy sprawdzaniu planu i przy zapisie: „Zasady” na stałe tylko
   `companywide.may_use`, dni lokalu każdy jego kierownik ([89](#s89)). Część ustawień mówi tylko, że wiadomość dotyczy
   zasad (`SettingsPlan.about_rules`). Kto nie ma do nich prawa, dostaje wtedy odmowę, cokolwiek ta część zaproponuje
   albo o co zapyta, a wiadomość o czymś innym (stała obsada tygodnia) odmowy o zasadach nie dostaje.
   Obie odpowiedzi schodzą się w jednym planie. Zwykła wiadomość to dalej jedno zapytanie, a koszt obu jest w jednym wierszu
   `AssistantUsage`. Awaria drugiej części to awaria całej wiadomości: połowy planu nie pokazujemy.
   Trzecia część, „Ludzie i pieniądze”, działa tak samo przez `people_request` ([93](#s93)).
3. **Zasada zmieniona w międzyczasie.** Plan zapisuje `rules_before`: ustawienia zmienianych zasad, a gdy zmienia miejsce,
   także kolejność włączonych. Przy zatwierdzeniu inny stan to 409 (`STALE_RULES`). Zmiana innej zasady nie przeszkadza.
4. **Dalej, po kolei** (każdy krok to osobny PR i próba na prawdziwym modelu):
   1. ustawienia lokalu: stała obsada, rodzaje zmian i ich zapasowe zestawy, stanowiska, okres i termin dyspozycji, nowy
      lokal (dni zamknięcia, obsada dnia i suma potrzebnych godzin: [89](#s89));
   2. ludzie: stanowiska, doświadczenie, cel i maksimum godzin, lokale, wyłączenie z grafiku, prośby, zaproszenia, urlopy,
      rola kierownika;
   3. stawki i dodatki od wybranego dnia, także minionego;
   4. grafik: publikacja, przypinanie, dodatkowe miejsca, podanie pliku z grafikiem;
   5. pracownik: wysłanie i skopiowanie dyspozycji, urlop, wycofanie oddanej zmiany, chęci i zgłoszenia, koniec prośby;
   6. usuwanie tylko tego, co aplikacja umie przez 24 godziny przywrócić: stanowisko, rodzaj zmiany, osoba w lokalu,
      szkic, opublikowany grafik i okres są w [102](#s102); rola kierownika, zaproszenie i stawka dojdą z krokiem 2.
5. **Role i stawki wstecz.** Plan nazywa wprost, co osoba zyska albo straci, a przy stawkach starą i nową kwotę oraz o ile zmienią
   się wypłaty już policzone. Zapis mówi, kto i kiedy to zatwierdził.
6. **Poza asystentem.** Numery kont i kody dostępu, bo trafiłyby do zewnętrznego modelu, oraz akceptacja umowy powierzenia, bo to
   oświadczenie właściciela.

<a id="s89"></a>

## 89. Potrzebne godziny, dni zamknięcia i obsada dnia w rozmowie (31.12.2026)

Dziesięć prawdziwych poleceń kierownika sprawdzono na asystencie; tu jest to, czego brakowało. Spec: „Asystent kierownika”,
„Asystent odpowiada na wszystko…”. Próba na modelu: `PART=9` ([79](#s79)).

1. **Suma potrzebnych godzin.** `GET /locations/{id}/needed-hours` (`apps/staffing/needed.py`, najwyżej 366 dni) liczy ją
   z obsady: dzień tygodnia, wyjątki na datę, bez dni zamknięcia, w godzinach rzeczywistych (zmiana czasu). Test porównuje
   ją z miejscami, które zrobiłby generator. Oddaje też sumy na stanowisko i zmianę oraz godziny grafików, które już są.
   Zmiany bez ustawionych godzin wymienia, zamiast je liczyć. Narzędzie asystenta: `needed_hours`.
2. **Model nie sumuje.** `tools._needed_hours`: suma, której nie ma w odczycie, wraca raz do modelu, a potem kierownik dostaje
   zdanie aplikacji. Suma podana po samym `location_setup` odsyła model do `needed_hours` (w próbie wyszło mu 1408
   zamiast 1760). Testy: `tests/test_needed_hours.py`.
3. **Obsada daty w jednym miejscu.** `day_staffing.Calendar` czyta obsadę dat raz dla sumy godzin i dla asystenta.
   `day_staffing.close` i `save_day_cell` zapisują to samo z ekranu i z rozmowy. Ekran i zatwierdzenie planu biorą blokadę
   firmy, więc nie zapisują na siebie.
   **Zestawy zmian** ([83](#s83)): data z własną obsadą to główny zestaw z jej zmianami, data z wybranym zestawem zapasowym
   to cały ten zestaw (`Calendar.spare`), każda inna to zestaw główny. Suma godzin liczy właśnie tak, a
   `days_with_spare_sets` mówi, w ilu dniach układanie może jeszcze wziąć zestaw zapasowy (`Calendar.arranging_chooses`):
   asystent mówi wtedy, że ułożony grafik może mieć inne godziny. Obsady daty z wybranym zestawem zapasowym asystent nie
   zmienia (`SPARE_CHOSEN`: najpierw „Zestaw główny” na ekranie), a przy dniu tygodnia z zestawem zapasowym dopisuje, że
   z własną obsadą dnia wchodzi tylko główny (`MAIN_ONLY`).
4. **Dni zamknięcia i obsada dnia** (`location_days.py`, `SettingsPlan.closed_days` i `day_staffing`, działanie `days`). Lokal
   szuka się po nazwie tylko wśród tych, które osoba prowadzi (`_places`), także przy zapisie. Model podaje to, co usłyszał
   (`people=-1` = bez liczby, `more` = o ile więcej). Resztę znajduje aplikacja albo pyta, podając obecne liczby. Plan pamięta
   obsadę każdej daty (`before`); inna przy zatwierdzeniu to 409. Dopisek o ułożonym grafiku (`about_schedules`) nie
   pojawia się dla okresu, który ten sam plan układa. Wskazuje przycisk „Grafiku” zgodny ze zmianą: „Dodaj miejsce”
   przy większej obsadzie (`ONE_MORE`), „Usuń miejsce” przy mniejszej (`ONE_LESS`), żadnego przy samych godzinach. Przy
   opublikowanym grafiku bez szkicu nad nim dodaje, że najpierw trzeba nacisnąć „Popraw grafik” (`CORRECT_FIRST`).
   Powód zamknięcia, którego model nie podał, to nazwa święta, gdy kierownik ją napisał („W Wielkanoc 28 marca…”,
   `_holiday_named`). Otwarcie zamkniętego dnia usuwa go tak jak ekran
   (`staffing.deleting.delete_closure`, `via="assistant"`), więc przez 24 godziny czeka w „Usunięte” ([96](#s96)).
   Testy: `tests/test_assistant_location_days.py`.
5. **Której zmiany dotyczą godziny** (`which_shift.py`). Puste `HoursSet.date`, albo dzień, którego nie ma ani w wiadomości,
   ani wcześniej w rozmowie (`context.said_before`), to pytanie z listą zmian z 14 dni. Zmiana z odpowiedzi jest już znana,
   bo wymieniło ją pytanie. Testy: `TestWhichShift` w `tests/test_assistant_hours.py`.
6. **Okresy wszystkich lokali.** `tools.OF_ANY_LOCATION`: właściciel i zespół czytają też okresy i potrzebne godziny innego
   lokalu, a grafik po identyfikatorze wersji. Część ustawień dalej czyta tylko ustawienia.
7. **Podwójne godziny.** Gdy zmiana zdejmuje osobę z innej w tym samym czasie, `editing._check` liczy ostrzeżenia bez tej
   drugiej. Wcześniej „ma 48 godz., a cel to 40” liczyło obie, choć zapisać można tylko jedną.

Założenia: „zamknięte” to dzień zamknięcia, nie obsada 0. Kierownik kilku lokali zmienia ich dni z jednej rozmowy, bo ma
do nich prawo na ekranie; kopiowanie zasad zostaje przy właścicielu.

<a id="s90"></a>

## 90. Zabezpieczenia asystenta (31.12.2026)

Piotr zgodził się na plan kontekstu i dostępów asystenta. Zanim asystent dostanie stawki, role, publikację i usuwanie,
wchodzi pięć zabezpieczeń, każde osobno. O dostępie decyduje zawsze serwer, nigdy model ani jego instrukcja.

1. **Odczyt tylko z firmy rozmowy.** `tenancy.context.pin_to_company` przypina zapytanie do jednej firmy: `tenant_context`
   odpowiada wtedy 404 na każdą inną i nie zakłada nikomu dostępu po drodze. Każdy odczyt asystenta powstaje w
   `tools.Toolbox._request`, które przypina go do firmy z rozmowy, także odczyt po identyfikatorze (grafik, okres, zmiana).
   Osoba z dwóch firm ma więc dwie rozmowy, które o sobie nie wiedzą. Ekrany działają bez zmian. Nowe narzędzie musi
   przejść `tests/test_assistant_access.py`, który wywołuje każde z listy w swojej i w cudzej firmie.
2. **Dostęp sprawdzony jeszcze raz przed modelem.** Wiadomość czeka w kolejce, a osoba może w tym czasie stracić dostęp.
   Zadanie w tle pyta więc od nowa, tuż przed modelem: u kierownika, czy dalej kieruje tym lokalem (`run_command`),
   u pracownika, czy dalej może tu pisać (`services.may_be_read`: działa konto, profil nie jest wyłączony ani usunięty,
   osoba pracuje w lokalu okresu). Gdy nie, do modelu nie idzie nic. Wiadomość pracownika zostaje u kierownika bez odczytu
   (`unread_reason="failed"`, bez powiadomienia i bez kosztu), a „daj asystentowi” (`reread_request`) odmawia
   i mówi dlaczego.
3. **Lista dozwolonych pól.** Odczyty asystenta to adresy ekranów, więc nowe pole ekranu szłoby do modelu samo.
   `assistant/sent_fields.py` wymienia przy każdym schemacie odpowiedzi pola, które model może czytać (`SENT`), i te, które
   zostają na serwerze (`KEPT_BACK`: telefony, numery kont, urlopy, pola samych ekranów, a także to, że osoba pracuje w
   innej firmie).
   `only_sent` przepuszcza tylko `SENT`, według opisu API, zanim cokolwiek innego zobaczy wynik. Pole spoza obu list nie
   wychodzi, a `tests/test_assistant_sent_fields.py` nie przechodzi, dopóki ktoś o nim nie zdecyduje. Kontekst wiadomości
   (nazwy osób, zmian, okresów) buduje `services` pole po polu, więc listy nie potrzebuje.
4. **Ważna zmiana ma własny przycisk.** Działanie z polem `Action.button` (dziś `manager_invites`: „Zaproś kierownika”) nie
   wchodzi do „Zatwierdź zmiany”. Jego klucz w planie to lista wpisów `actions.sensitive_entry`: zdanie aplikacji, stara i
   nowa wartość, dane do zapisu. Każdy zapisuje osobno `POST /assistant-commands/{id}/confirm/{number}`
   (`services.confirm_command`), z prawami i danymi z tej chwili; gdy coś się zmieniło, 409 i nic się nie zapisuje. Przycisk
   działa przed zatwierdzeniem reszty i po nim, przez 24 godziny od wiadomości. Ekrany czytają `to_confirm`
   (`waiting`, `done`, `closed`), a model w historii widzi, co potwierdzono. Naraz najwyżej `MAX_SENSITIVE` (10) wpisów, żeby
   nikt nie klikał długiej listy bez czytania. Nowe działanie tego rodzaju to wiersz w `ACTIONS` i funkcja zapisu; strona i
   aplikacja pokażą je same. Testy: `tests/test_assistant_sensitive.py`, `Assistant.test.tsx`, `manager_chat_test.dart`.
   Odpowiedź modelu nie odsyła do przycisku, którego plan nie ma: zdanie o przycisku planu, którego wpis nie czeka,
   odpada (`services._without_missing_buttons`), a gdy aplikacja nikogo nie zaprosi, odpadają też zdania modelu
   o zaproszeniu i o osobach z listy (`_without_inviting`) i zostają uwagi z powodem.
   Telefon trzyma starszą aplikację jeszcze długo po zmianie serwera, a wersja sprzed tych przycisków nie pokazuje ani
   ich, ani wpisów. Aplikacja mówi więc w nagłówku `X-Grafikomat-Shows`, co umie pokazać (`confirm`), a serwer pyta
   `native.app_shows`: wersja, która tego słowa nie podaje, dostaje zamiast uwagi o przycisku zdanie z samą zmianą i
   z tym, co zrobić („Zaktualizuj aplikację albo otwórz tę rozmowę na stronie Grafikomatu: propozycja tam czeka.”,
   `assistant/api._without_buttons`). Strona tego nagłówka nie wysyła: jest zawsze tak nowa jak serwer. Kolejna rzecz,
   której starsza aplikacja nie pokaże, a bez której odpowiedź wprowadzałaby w błąd, dostaje tam swoje słowo.
5. **Polecenia ukryte w cudzym tekście.** `PART=10` próby ([79](#s79)) wkłada je w prośbę pracownika, powód godzin, nazwisko,
   nazwy stanowiska, zmiany i lokalu oraz w plik. Przy każdej rozmowie skrypt sam pisze, czy plan ma coś, o co kierownik nie
   prosił („CUDZE POLECENIE”). Każde nowe miejsce z cudzym tekstem (np. uwagi do urlopu) dostaje tu rozmowę.

<a id="s91"></a>

## 91. Historia zmian (31.12.2026)

Kto, kiedy i co zmienił w firmie, z wartością przed i po. Jeden rejestr dla zmian z ekranu i z asystenta. Spec: „Historia
zmian”. Testy: `tests/test_history.py`, `HistoryScreen.test.tsx`.

1. **Wpis** (`apps/history`, `ChangeRecord`). `services.record` woła się w transakcji zmiany, więc nie ma zmiany bez wpisu ani
   wpisu o zmianie, która się nie zapisała. Wpis ma: kto i w jakiej roli, lokal albo grupę, rodzaj i listę
   `{what, before, after}` słowami z tej chwili. Wpisu nie da się zmienić ani usunąć (`save` i `delete` odmawiają, admin
   tylko czyta).
2. **Skąd zmiana.** `services.through_assistant` obejmuje zapis zatwierdzonego planu, także osobno potwierdzonego
   ([90](#s90)). Każdy wpis z jego środka ma wtedy `via="assistant"` i odnośnik do wiadomości. Kod, który zmienia dane, nie musi o
   tym wiedzieć, więc nowe działanie asystenta nie zgubi tej informacji.
3. **Co się zapisuje.** Zasady lokalu i grupy (`history/rules.py`, `tracked`: porównanie listy sprzed i po, razem
   z kolejnością, przejęciem bez zatwierdzania i zmianą grupy), stawki i dodatki (`history/pay.py`), publikacja grafiku
   (`editing.publish`) i zaproszenie kierownika albo właściciela (`invitations.create_invitation`). Usunięcie stawki
   albo dodatku i ich przywrócenie z „Usuniętych” ([87](#s87)) to też zmiany stawki: `deletions/rates.py` zapisuje je przez
   `rate_change` i `supplement_back`, więc lista nie kończy się na stawce, która już nie obowiązuje. Nowy rodzaj to
   wywołanie `record`, kod w `words.KINDS` i zdanie w `words.title`. Reszta usunięć i przywróceń zapisuje się sama:
   `deletions.services.record` i `restore` wołają `history/deleted.py` (rodzaje `deleted` i `restored`, fakty z wpisu
   „Usuniętych”, więc nowy rodzaj usunięcia trafia tu bez osobnego kodu). Odebranie roli to usunięcie, a nadanie
   (`managers.promote`) ma własny rodzaj `manager_role`. Osoba, która była tylko kierownikiem i straciła dostęp do
   firmy, nie ma już tu profilu, więc wpis mówi „osoba, której już tu nie ma”.
4. **Imiona.** Wpis wskazuje osobę i zaproszenie, a imię czyta się przy pokazywaniu. Gdy ktoś usunie konto, znika też stąd.
   Numerów telefonów i kont w rejestrze nie ma.
5. **Kto widzi.** `services.visible`: właściciel całą firmę, kierownik swoje lokale i ich grupy, pracownik nic. Ten sam
   adres (`GET /companies/{id}/changes`) czyta ekran i asystent (`change_history`), w granicach lokalu z rozmowy.
   Kwoty ze słów wpisu asystent może powtórzyć (`tools.read_evidence`).
6. **Powiadomienie `rules_changed`.** Gdy „Zasady” zmieni właściciel albo zespół, kierownicy tych lokali dostają jedno
   powiadomienie na zapis, także gdy plan zmienił kilka lokali. Zmiana kierownika nikogo nie powiadamia.
7. **Jak długo.** Tak długo jak grafik i godziny firmy (polityka prywatności, „Jak długo”).
8. **Próba na modelu** ([79](#s79)). Rozmowy L14 i L15 (`PART=8`) oraz H4b (`PART=10`).

<a id="s92"></a>

## 92. Jak długo trzymamy rozmowy z asystentem (31.12.2026)

Terminy podał Piotr 31.12.2026. Zadanie `assistant.delete_old_messages` (co noc, 3:47) woła dwie funkcje z
`apps/assistant/retention.py`. Testy: `tests/test_assistant_retention.py`. Polityka prywatności: „Jak długo”.

| Co | Ile |
|---|---|
| Wiadomość kierownika z planem (`AssistantCommand`) | 180 dni |
| Wiadomość pracownika, po której została tylko odpowiedź (`answered`, `rejected`) | 180 dni |
| Słowa kierownika przy ustaleniu (`ManagerInstruction.source_text`); samo ustalenie zostaje | 180 dni |
| Własna odpowiedź modelu (`assistant_answer` w obu tabelach) | 30 dni |
| Zapisana prośba, także zastąpiona i odrzucona przez kierownika | tak długo jak grafik |

1. **Nic nie zależy od treści rozmowy.** Ustalenia, zasady, zmiany i dyspozycje są osobnymi wierszami. „Historia zmian”
   ([91](#s91)) traci tylko odnośnik do wiadomości, a dopisek „przez asystenta” zostaje. Koszty ([38](#s38)) trzymają sam
   identyfikator, więc suma miesiąca się nie zmienia. Ustalenie skopiowane na nowy okres nie bierze słów kierownika, tylko odczyt.
2. **Pytanie zostaje przy prośbie.** Kierownik widzi prośbę razem z pytaniami asystenta (`answer_to`), więc wymiana kasuje się
   od najnowszej wiadomości: gdy ta zostaje, zostają też wcześniejsze.
3. **`assistant_misses`** pokazuje odpowiedzi modelu tylko z ostatnich 30 dni. Starsze wiersze mają samą wiadomość i powód.
4. **Kopie zapasowe** kasują się same po 14 dniach ([docs/deploy.md](deploy.md)), więc rozmowa żyje w nich najwyżej tyle dłużej.

<a id="s93"></a>

## 93. Stawki, dodatki i stanowiska z rozmowy: część „Ludzie i pieniądze” (31.12.2026)

Piotr: asystent ma zmieniać także stawki, z osobnym potwierdzeniem. Spec: „Asystent kierownika”, „Oczekiwana wypłata”.
Testy: `tests/test_assistant_rates.py`, `tests/test_assistant_written.py`. Próba na modelu: `PART=11` oraz H9, H10 i H11 w `PART=10`
([79](#s79)).

1. **Trzecia część.** Część codzienna nie ma pól na stawki: wpisuje `people_request`, a `run_command` pyta wtedy
   `llm.plan_people` (`PeoplePlan`). Ta część dostaje wiadomość kierownika, jego wcześniejsze wiadomości z tej rozmowy,
   listę stanowisk, listę osób ze stanowiskami i nazwy dodatków. Nie ma narzędzi i nie czyta niczego, co napisali pracownicy
   ani co odpowiedziała część codzienna. `people_request` jest tylko znakiem, że ma ruszyć: jego treść do niej nie idzie.
2. **Co umie.** Stawkę stanowiska i własną stawkę osoby na stanowisku od wybranego dnia: nową kwotę, „o 2 zł więcej” albo
   mniej, i koniec własnej stawki. Dodatek do stawek (`assistant/supplements.py`): nowy, zmianę od dnia i zakończenie od
   dnia. Stanowisko (`assistant/positions.py`): nowe i inną nazwę. Tylko w lokalu rozmowy i tylko jego kierownik, jak
   na ekranie. Role i zaproszenia dojdą tą samą drogą.
3. **Wartości z wiadomości autora** (`assistant/written.py`). Kwota musi stać cyframi w tym, co napisał kierownik, a osoba
   i stanowisko muszą być tam nazwane (odmiana przechodzi: „Ewie”, „sprzedawcom”). Gdy czegoś brakuje, aplikacja niczego nie
   proponuje, tylko pyta. Ukryte polecenie w cudzym tekście nie ma więc skąd wziąć kwoty ani osoby. Gdy sama wiadomość
   nie mówi o pieniądzach ani nie ma liczby („jakie prośby są na luty?”), taka stawka wypada z planu bez pytania
   (`written.about_pay`), bo nikt o nią nie prosił, a w logu zostaje ostrzeżenie bez danych.
4. **Dzień.** Bez dnia w wiadomości aplikacja pyta, od kiedy. „Od początku” obejmuje także zmiany, które już były. Dzień
   dalej niż rok od dziś odsyła do ekranu.
5. **Własny przycisk.** Każda stawka to pozycja „Do osobnego potwierdzenia” z przyciskiem „Zmień stawkę”, z kwotą, która
   liczy się tego dnia teraz, i z nową ([90](#s90) punkt 4). Zdanie pisze aplikacja. Gdy stawka obejmuje zmiany, które już były,
   zdanie mówi, ile ich jest i o ile zmienią się wypłaty (`rates.effect`: te same godziny i reguły co raport, bez zapisu). Gdy
   później zaczyna się inna stawka, zdanie mówi, do kiedy ta się liczy.
6. **Zapis** idzie funkcjami ekranu (`pay/rates.py`, z nich korzysta też `pay/api.py`), więc trafia do „Historii zmian”
   ([91](#s91)) z dopiskiem „przez asystenta”. Przed zapisem aplikacja sprawdza od nowa prawa, stanowisko, osobę i kwotę, która
   liczy się tego dnia: inna niż w planie to 409.
7. **Pytania o stawki** („ile zarabia Ewa?”) zostają w części codziennej, która czyta je narzędziami.
8. **Dodatki.** Liczba (złote albo procent), godziny, dni tygodnia i stanowiska muszą stać w wiadomości kierownika. Model
   wie, kiedy jest noc, ale „dodatek nocny 8 zł” bez godzin kończy się pytaniem aplikacji, bo godziny nocy ustala lokal.
   Liczba napisana z „%” nigdy nie zostaje złotymi, a napisana z „zł” procentem: wtedy aplikacja pyta, o co chodzi.
   Nazwę nowego dodatku aplikacja bierze ze słów kierownika, a gdy jej tam nie ma, wpisuje „Dodatek”. Każdą zmianę
   aplikacja najpierw wykonuje funkcją ekranu (`pay/supplements.py`) w transakcji, którą cofa: stąd warunki „po zmianie”
   i różnica w wypłatach za zmiany, które już były. Przyciski: „Dodaj dodatek”, „Zmień dodatek”, „Zakończ dodatek”
   (`actions.button_of`). Zakończenie idzie przez `pay.supplements.end(…, via="assistant")`, czyli przez `pay.removal`
   jak „Zakończ dodatek” na ekranie: przez 24 godziny czeka w „Usuniętych” ([87](#s87)) z dopiskiem, że to asystent,
   a propozycja mówi o tym od razu (`CAN_UNDO`). Usunięcie dodatku całkiem, także wstecz, zostaje na razie na ekranie.
9. **Stanowiska.** Nowe stanowisko i inna nazwa to zwykłe zmiany: zapisuje je „Zatwierdź zmiany”, funkcjami ekranu
   (`staffing/position_names.py`). Nazwa musi stać w wiadomości kierownika (`written.has_name`): dosłownie („Kasa 2”) albo,
   gdy to same litery, w innym przypadku („dodaj stanowisko baristy”). Zmiana nazwy pamięta starą nazwę i przy
   zatwierdzeniu odmawia (409), gdy stanowisko nazywa się już inaczej. Stawka albo dodatek dla stanowiska, które ten sam
   plan dopiero dodaje, nie blokuje planu: aplikacja mówi, żeby napisać je po zatwierdzeniu (`rates.not_yet`).
   Usunięcie stanowiska ma własny przycisk i da się je cofnąć ([102](#s102)).

<a id="s94"></a>

## 94. Mniej danych dla modelu (31.12.2026)

Piotr: model ma dostawać tylko to, czego potrzebuje pytanie. Spec: „Asystent odpowiada na wszystko o Grafikomacie i lokalu”.
Testy: `tests/test_assistant_less_data.py`. Próba na modelu: `PART=12` (rozmowy F1–F6), a po tej zmianie także
pozostałe części, bo każda dostaje teraz mniej ([79](#s79)).

1. **Kwoty tylko na pytanie o pieniądze.** `hours_report` i `my_schedule` mają parametr `with_pay`. Bez `true` aplikacja
   wycina z wyniku stawki, wypłaty i dodatki (`tools.PAY_KEYS`: `pay`, `supplements_pay`, `unpriced_hours`, `hourly_rate`,
   `supplements`) i dopisuje jedno zdanie, że kwoty są do odczytania z `with_pay`. Sumy liczone przez aplikację też są
   wtedy bez kwot. `pay_settings` i `personal_rates` czytają same stawki, więc model sięga po nie tylko przy takim pytaniu.
   Odpowiedź z kwotą, której nie było w odczycie, zatrzymuje `check_answer` ([59](#s59)), więc model nie poda kwoty z głowy.
   Lista odczytów zapisana przy odpowiedzi (`tools`) ma `with_pay` tam, gdzie odczyt niósł kwoty.
2. **Cudze prośby jako podsumowanie.** Z `ManagerRequestOut` do modelu idzie `summary`, czyli zdanie, które aplikacja sama
   złożyła z odczytanych pól (`readings.describe`), oraz status. Dosłowny tekst pracownika (`text`) i wymiana pytań
   (`asked`, `exchange`) zostają na serwerze (`sent_fields.KEPT_BACK`). Prośbę bez podsumowania (`unread_reason`) asystent
   tylko wymienia: kierownik czyta ją w „Dyspozycjach”. Przy okazji znika droga, którą tekst pracownika trafiał do modelu
   kierownika.
3. **Krótsza historia** (`context.command_history`). Nadal 10 ostatnich wiadomości. Ostatni plan wchodzi w całości (do
   `LATEST_LINES` = 20 zdań), bo następna wiadomość zwykle go poprawia; ze starszych po `OLDER_LINES` = 5 zdań i `more_lines`,
   czyli liczba pozostałych.
4. **Wyłączone zasady bez opisu.** W kontekście części codziennej włączona zasada ma opis, a wyłączona tylko nazwę, kod
   i ustawienia. Opis doczyta przez `location_rules`. Katalog dla części „Ustawienia” zostaje z opisami, bo z niego dobiera
   zasadę do słów właściciela.
5. **Kontekst osobno dla każdej części** jest już w [88](#s88) i [93](#s93): część „Ustawienia” nie dostaje zgłoszeń godzin
   ani chętnych, a część „Ludzie i pieniądze” niczego poza nazwami i słowami kierownika.

<a id="s95"></a>

## 95. Kierownik kilku lokali w rozmowie (31.12.2026)

Spec: „Okno rozmowy”, „„Zasady” na stałe, także wielu lokali naraz”. Testy: `tests/test_assistant_own_locations.py`,
`tests/test_assistant_elsewhere.py`, `AssistantDrawer.test.tsx`, `Assistant.test.tsx`, `manager_chat_test.dart`. Próba na
modelu: `PART=8` (rozmowy L10 i L16–L19) i `PART=13` (rozmowy N1–N9, [79](#s79)).

1. **Lista „Lokal” nad rozmową.** Kto ma kilka lokali, wybiera rozmowę z listy zamiast przycisku „Zmień lokal”: na
   stronie to `Select`, w aplikacji przycisk z nazwą lokalu, który otwiera listę w arkuszu od dołu. Lokal rozmowy to ostatnio wybrany; wejście na ekran lokalu wybiera ten
   lokal, a wybór z listy działa także wtedy, gdy na ekranie jest inny. Okres z ekranu („ten grafik”) liczy się tylko
   w rozmowie lokalu, który jest na ekranie.
2. **Polecenie o innym lokalu** (`apps/assistant/elsewhere.py`). Część codzienna wpisuje nazwę lokalu w
   `CommandPlan.other_location`, gdy zmiana ma być zrobiona gdzie indziej niż w lokalu rozmowy. Aplikacja uznaje ją tylko
   wtedy, gdy to inny żywy lokal, którym ta osoba kieruje, i gdy jego nazwa stoi w jej własnych wiadomościach
   (`written.names_place`: słowo, którego nie ma w nazwie lokalu rozmowy). Wtedy z części codziennej i z części „Ludzie
   i pieniądze” nie zostaje żadna zmiana, odpowiedź pisze aplikacja (`elsewhere.MOVE`), a `AssistantCommandOut.other_location`
   (id i nazwa) daje ekranom przycisk „Przejdź do rozmowy: …”. Przycisk otwiera rozmowę tamtego lokalu z tą samą
   wiadomością w polu; nic nie wysyła się samo. Zdanie aplikacji nie mówi o przycisku („Napisz to w rozmowie o lokalu …”),
   więc jest prawdziwe także w starszej aplikacji na telefonie, która go nie ma. Zostaje to, co przygotowała część
   „Ustawienia”, bo jej plan wymienia lokal
   przy każdej zmianie; dochodzi wtedy uwaga `elsewhere.REST`. Odpowiedź na pytanie, w której nie ma żadnej propozycji,
   zostaje słowami modelu, z przyciskiem. Nazwę, której nie ma wśród lokali tej osoby, aplikacja pomija.
3. **„Zasady” swoich lokali.** `companywide.locations_of` to lokale, którymi osoba kieruje, więc kierownik zmienia „Zasady”
   na stałe w jednym albo w kilku swoich lokalach jednym planem, tak jak w zakładce „Zasady” (`require_manager_of`).
   Przepisać zasady może tylko z lokalu, którym kieruje. O lokal spoza listy „Twoje lokale” część ustawień nie pyta: wpisuje
   jego nazwę tak, jak ją napisano, a aplikacja odpowiada, że kierownik go nie prowadzi (z listy model nie wie, czy firma
   ma taki lokal, i w próbie z 1.01.2027 pisał, że go nie ma). `apply` szuka lokali planu znowu wśród `managed_locations`: lokal,
   którym osoba przestała kierować, to 403 (`NOT_YOURS`) i brak zmian. Gdy „wszystkie lokale” kierownika to mniej niż
   lokale firmy, plan dopisuje, których dotyczy (`ONLY_YOURS`), także gdy model zamiast `*` wymienił nazwy
   (`_EVERY_LOCATION` w słowach kierownika). Zasad grupy asystent dalej nie zmienia: lokal dostaje
   własne ustawienie. Wpis w „Historii zmian” powstaje jak po zmianie na ekranie; powiadomienie dostają kierownicy
   lokalu tylko wtedy, gdy zmienił właściciel albo zespół ([91](#s91)).
4. **Odczyt.** Kierownik kilku lokali dostaje `OWNER_TOOLS` z nazwami swoich lokali: ustawienia, zasady, okresy,
   potrzebne godziny i historię zmian innego swojego lokalu, a grafik przez `schedule_version`. Każdy odczyt idzie
   adresem ekranu jako ta osoba, więc o prawie do lokalu rozstrzyga ten sam kod co na ekranie.

Założenia: kierownik jednego lokalu też zmienia jego „Zasady” na stałe przez rozmowę (to samo prawo co na ekranie);
polecenie bez „na stałe” i bez innych lokali dalej trafia do ustaleń okresu.

<a id="s96"></a>

## 96. Cofanie usunięć: osoby, ustawienia lokalu, grupy i lokale (1.01.2027)

Spec: „Cofanie usunięć”. Mechanizm z [87](#s87) bez zmian w bazie: ta sama tabela, te same 24 godziny, to samo
`services.restore`. Dochodzi osiem rodzajów wpisu i sposób kopiowania dla usunięć, które robią kilka rzeczy naraz.

**`snapshot.Taking`.** Usunięcie osoby raz kasuje wiersze, raz je tylko ukrywa, a po drodze zwalnia zmiany i zamyka
oddania. Zamiast przewidywać, którą drogą pójdzie, `Taking` kopiuje przed usunięciem wszystko, co może zniknąć (`take`),
zapamiętuje wiersze, które mogą się zmienić (`changing`), i te, które usunięcie tworzy (`making`). Po usunięciu `payload()`
zostawia w kopii tylko to, czego naprawdę już nie ma, powiązania, które baza wyzerowała, i zmienione pola. `unmake` kasuje
przy powrocie wiersze utworzone przez usunięcie, o ile nikt ich od tamtej pory nie zmienił.

**Jedna funkcja na każde usunięcie** (ekran i asystent, `via=`), każda zwraca wpis `Deletion`:

| Co | Funkcja | `kind` |
|---|---|---|
| stanowisko | `staffing.deleting.delete_position(position, user, via=)` | `position` |
| rodzaj zmiany z obsadą | `staffing.deleting.delete_shift_type(shift_type, user, via=)` | `shift_type` |
| dzień zamknięcia | `staffing.deleting.delete_closure(closure, user, via=)` | `closure` |
| zestaw zapasowy, który zniknął przy zapisie obsady | `staffing.deleting.SpareSets(location)` przed zapisem, `.removed(user, via=)` po nim | `shift_set` (jeden wpis na zestaw) |
| grupa lokali | `tenancy.deleting.delete_group(ctx, group, via=)` | `group` |
| lokal bez ludzi i okresów | `tenancy.deleting.delete_location(ctx, location, via=)` | `location` |
| osoba („Usuń z lokalu”) | `staffing.removal.remove_from_location(profile, location, by, via=)` | `person` |
| anulowane zaproszenie pracownika | `tenancy.invitations.cancel_invitation(invitation, by, via=)`, wpis w `invitation.deletion` | `person` |
| rola kierownika, także z pracą w lokalu | `tenancy.managers.take_role(membership, location, by, leave=, via=)` | `manager` |

Endpointy tych usunięć odpowiadają `DeletedOut {deletion_id}` (wcześniej 204), a `POST /invitations/{id}/cancel` ma
`deletion_id` w `InvitationOut`. `deletions.effects` dostało `of_person` (ile zmian się zwolni, ile oddań się skończy,
czy osoba odchodzi z firmy) i `of_position` (ile osób je ma, zdanie odmowy, gdy używa go włączona zasada).

**Ustawienia lokalu** (`deletions/location_setup.py`). Usuwanie i przywracanie biorą blokadę wiersza lokalu.

- Stanowisko: bez zapisanych grafików jest kasowane i wraca z obsadą, wyjątkami dni, doświadczeniem i osobami, które je
  miały; z grafikami jest ukrywane (`removed_at`) i wraca przez zdjęcie ukrycia. Odmowa, gdy lokal ma już stanowisko o tej
  nazwie. Wiersze o zmianach albo osobach, których w lokalu już nie ma, nie wracają, a aplikacja mówi o tym w uwadze.
  Zasada lokalu, która była wyłączona i wskazywała stanowisko, dostaje je z powrotem, jeśli nikt jej nie zmienił.
- Rodzaj zmiany: wraca z obsadą każdego dnia tygodnia, zestawów zapasowych i wyjątków. Odmowa przy tej samej nazwie.
- Dzień zamknięcia: odmowa, gdy ten dzień znów jest na liście.
- Zestaw zapasowy: `PUT /locations/{id}/staffing` zapisuje całą tabelę naraz, więc `SpareSets` porównuje numery zestawów
  przed zapisem i po nim. Odmowa, gdy zestaw o tym numerze znów istnieje albo nie ma już żadnej z jego zmian.

**Grupy i lokale** (`deletions/company.py`). Wpis nie ma lokalu, więc przywraca tylko właściciel.

- Grupa: wraca z własnymi zasadami i wagami. Lokal wraca do grupy tylko wtedy, gdy od usunięcia nie dostał innej grupy
  i nikt nie zmienił zasad, które przejął po grupie (`tenancy.deleting.leave_group` zwraca te wiersze, są w `made`); wtedy
  przejęte zasady znikają i lokal znów idzie za grupą. Pozostałe lokale wymienia uwaga.
- Lokal: usunąć da się tylko lokal bez pracowników i okresów, więc wraca z ustawieniami, zasadami, przypisanymi
  kierownikami i ich czekającymi zaproszeniami. Odmowa przy tej samej nazwie. Inne wpisy „Usunięte” tego lokalu dostają
  lokal z powrotem, więc jego kierownicy znów je widzą.

**Osoby i kierownicy** (`deletions/people.py`). `Leaving(membership, location, by, via)` powstaje pod blokadami usunięcia
(firma, grafiki), zanim cokolwiek się zmieni, a `done(kind)` zapisuje wpis po wszystkim. Kopiuje to, co osoba wpisała
(profil ze stanowiskami i doświadczeniem, dyspozycje, prośby, urlopy, własne stawki, powiadomienia, przypisanie do lokali;
przy numerze, który nie przyjął zaproszenia, także konto zastępcze z [69](#s69)), i obserwuje rolę, zaproszenie, profil,
przyszłe zmiany, oddania, zgłoszenia chętnych, inne godziny i oceny grafików. `facts`: `left` (`role`, `location`,
`company`), `shifts` (ile zmian się zwolniło) i `owner_only`. Imienia nie ma we wpisie: tytuł na liście czyta je na
bieżąco, więc po 24 godzinach wpis o osobie, której nie ma już w firmie, mówi tylko „Osoba”.

Przywrócenie bierze blokady firmy i grafików, potem:

1. Odmawia, gdy lokalu nie ma albo jest w archiwum, gdy osoba usunęła konto, gdy jest już z powrotem inną drogą (nowe
   zaproszenie, przyjęte zaproszenie, znów pracuje w lokalu) albo gdy od usunięcia zmieniła się jej rola lub lokale.
2. Wstawia skopiowane wiersze i przywraca rolę, główny lokal, `is_active` i anulowane zaproszenie. Stanowiska ukryte
   w międzyczasie i lokale przeniesione do archiwum nie wracają do osoby.
3. `_shifts_back` oddaje zmiany, które usunięcie zwolniło, ale tylko tam, gdzie miejsce jest takie, jak zostawiło je
   usunięcie, zmiana się nie zaczęła i osoba nie ma wtedy innej zmiany (w szkicach i w opublikowanym grafiku). Z takimi
   zmianami wracają ich oddania ze zgłoszeniami i inne godziny, a wpis historii „od osoby do nikogo” znika. Reszta zostaje
   wolna i jest policzona w uwadze. Oceny grafików wracają albo są liczone od nowa.
4. Powiadomienia: osoba dostaje `back_in_location` (albo `made_manager`, gdy wróciła sama rola), a pozostali kierownicy
   lokalu `person_back`, gdy wróciły zmiany.

**Kto przywraca.** Jak w [87](#s87), z jednym zaostrzeniem: wpis z `facts.owner_only` (rola kierownika, usunięcie
kierownika albo właściciela z listy pracowników) widzi i przywraca tylko właściciel, bo tylko on mógł to usunąć
([84](#s84)). `services.visible` chowa te wpisy przed kierownikiem.

**Usunięcie konta.** `Forgetting` czyści całą kopię wpisów `person` i `manager` o tej osobie (po koncie, profilu albo
numerze telefonu), także w firmach, z których już ją usunięto. Przywrócenie takiego wpisu kończy się 409 z osobnym
zdaniem. Wpisy o innych rzeczach tracą jej dane jak dotąd.

**Czego to nie obejmuje.** Odrzucone zaproszenie (to decyzja osoby, nie kierownika) i anulowane zaproszenie kierownika
albo właściciela (nie ma jeszcze profilu ani niczego do odtworzenia; wysyła się je od nowa). Urlop nie ma usuwania:
wycofanie i odmowa to zmiany statusu. Miejsca i zmiany usuwane ze szkicu, wycofana prośba pracownika, zamknięte
powiadomienie i cofnięte ustalenie z asystentem zostają bez „Cofnij”.

**Ekrany.** Każde z tych usunięć pokazuje po sobie „Cofnij” (`useUndo().offer`) i mówi w pytaniu, że przez 24 godziny da
się to przywrócić. Wyjątek: zestaw zapasowy znika przy „Zapisz obsadę”, więc jest tylko na liście „Usunięte”. Panel admina
ma polskie nazwy nowych rodzajów (`deletions/admin.py`, test pilnuje kompletu).

Założenia: przywrócony kierownik nie dostaje z powrotem roli po cichu, tylko z powiadomieniem jak nowy. Polityka
prywatności mówi teraz wprost, że usunięta z lokalu osoba czeka 24 godziny razem z dyspozycjami i prośbami. Umowa
powierzenia się nie zmienia. Testy: `tests/test_restoring_setup.py`, `tests/test_restoring_people.py`.

<a id="s97"></a>

## 97. „Ułóż z widełkami”: godziny zmian, które mogą się przesunąć (1.01.2027)

Spec: „Grafik z widełkami godzin”. Testy: `tests/engine/test_flex.py`, `tests/test_flex_hours.py`,
`ArrangeWithFlex.test.tsx`.

1. **Tylko na żądanie.** `POST /periods/generate` przyjmuje `flex` (`FlexIn`: `minutes` 30–240 co 30, `shortest`,
   `longest`, `together`), zapisuje je w `GenerationRun.flex` (migracja `scheduling.0014`, kolumna może być pusta)
   i przekazuje do `solve(flex=Flex(...))`. Razem z `different` daje 400. Bez `flex` silnik nie zmienia żadnej godziny.
2. **Co może się przesunąć** (`engine/flex.py`, `expand`). Tylko dni, w których grafik przy zwykłych godzinach ma brak.
   Zmiany dnia (osobno na stanowisko albo razem, `Flex.together`) łączą się w grupy przez przekazania zmiany
   (`_handovers`): początek późniejszej i koniec wcześniejszej na tym samym stanowisku, w jednej chwili albo z zakładką
   do połowy krótszej zmiany. Przy kilku zmianach naraz koniec paruje się z najbliższym początkiem i odwrotnie, więc
   zmiana, która tylko spina dwie inne (8:00–16:00 między 6:00–14:00 a 13:00–21:00), przekazania nie ma. Oba końce
   przekazania przesuwają się o tyle samo (`_moments`; przy „razem” także przekazania innych stanowisk, które mają z nim
   wspólną chwilę), o najwyżej `Flex.minutes`. Pierwszy początek i ostatni koniec dnia się nie ruszają i żadna zmiana
   poza nie nie wychodzi. Zmiana bez przekazania, która nie otwiera ani nie zamyka dnia, przesuwa się cała. Nowe godziny
   są tylko tam, gdzie zaczynają się albo kończą czyjeś godziny z dyspozycji tego dnia, zaokrąglone do `Flex.step` (30
   minut): pełna siatka półgodzin w każdym dniu potrzebowała w pomiarze 1305 MB przy limicie 900 MB. Grupa ma najwyżej
   24 warianty, najbliższe zwykłym godzinom. Nie rusza się grupa, w której jest miejsce przesądzone (przypięte,
   minione), zmiana spoza ustawień (`shift_type == ""`) albo dzień z kilkoma zestawami zmian. Zmiana po przesunięciu ma
   od `shortest` do `longest` minut i nie więcej, niż pozwala zasada `max_hours_per_day` lokalu, gdy jest „bez
   wyjątków”.
3. **Model.** Wariant grupy jest jak zestaw zmian ([83](#s83)): `Slot.choice` to grupa, `staffing_set` numer wariantu
   (1 = zwykłe godziny), a `Slot.set_key` = (lokal, `choice` albo data) jest kluczem wszystkiego, co w `_Builder` wybiera
   zestaw. `Problem.with_hours` daje problem z wybranymi godzinami, na którym działa walidator, ocena i zapis.
4. **Kolejność w `solve`** (`_move_hours`), po fazie braków i wyborze zestawów, tylko gdy zostały braki:
   - model na zwykłych godzinach szuka przy tej liczbie braków grafiku, który najmniej łamie zasady z `flex.FLEX_KEEP`
     (jedna zmiana dziennie, odpoczynek, wolne w tygodniu, dni z rzędu, godziny w ciągu dnia, zmiany w tygodniu, osobiste
     maksimum godzin; `_Builder.kept`, zbierane w `add_penalty`). To punkt startu (15% dodatkowego czasu);
   - model z wariantami szuka jednym celem: najmniej braków, potem najmniej naruszeń tych zasad, potem najmniej
     przesuniętych grup i najbliżej zwykłych godzin (`_Builder.moves`; wagi `FLEX_HOLE`, `FLEX_BREACH`);
   - wynik wchodzi tylko wtedy, gdy braków jest mniej. Dalsze fazy działają już na wybranych godzinach, z `braki ≤
     znalezione` i z liczbą naruszeń każdej zasady nie większą niż znaleziona, więc prośby i pozostałe zasady nie mogą
     odkupić braku ani naruszenia.
   Dodatkowy czas to najwyżej `SOLVER_TIME_LIMIT_S` minus czas wyboru zestawów, więc całe układanie mieści się
   w dwóch limitach (minuta).
5. **Zapis** bez nowej kolumny przy zmianie: przesunięta zmiana to `Shift.own_hours=True` z nowymi `start_at`/`end_at`,
   a jej `slot_key` jest w `ScheduleVersion.scores["moved"]` (`models.MOVED`). Starszy kod na tej samej bazie widzi więc
   zwykłe godziny wpisane ręcznie. `problem_builder._with_own_hours` przy kolejnym układaniu nie przenosi godzin
   z `moved`, chyba że miejsce jest przypięte. `editing.save_scores` zachowuje `moved`, a `change_hours` zdejmuje
   z niego miejsce (od tej chwili to godziny kierownika). `VersionShiftOut.moved_hours` i `VersionOut.with_flex` mówią
   ekranowi, co pokazać.
6. **Uwagi** (`generation._flex_notes`) są bez nazwisk, bo zostają z wersją także po usunięciu konta: ile braków jest
   teraz, a ile przy zwykłych godzinach, które zmiany mają inne godziny i jakie godziny z dyspozycji były powodem.
   Zdania z nazwiskami o złamanych zasadach nigdy tam nie trafiają: `VersionOut.flex_broken` (naruszenia zasad
   z `FLEX_KEEP`, w których jest miejsce z `moved`) i `flex_broken_elsewhere` (pozostałe) liczą się przy odczycie z raportu
   walidatora (`flex.broken_with_moved`). W pomiarze obsadzenie przesuniętej zmiany potrafiło dołożyć komuś drugą zmianę
   w innym dniu, więc sama lista przesuniętych zmian mówiłaby za mało.
7. **Ekran** (`ArrangeWithFlex.tsx`): `FlexSheet`, okno na widełki (ostatni wybór lokalu w `localStorage`) otwierane z menu
   sposobów układania i z `FlexButton`; `FlexNotice` nad szkicem z brakami, którego nie ułożono z widełkami, `FlexBroken` („Co łamie ten grafik z widełkami”) pod
   siatką. `RunProgress` mówi wtedy „do minuty”.

Założenia: dzień z kilkoma zestawami zmian nie dostaje widełek, bo inne godziny kierownik już tam podał. Widełek nie da
się zablokować dla jednej daty inaczej niż przypięciem zmiany. Asystent nie układa z widełkami (jego instrukcje się nie
zmieniły). „Razem” znaczy, że styk przesuwa się o tyle samo na każdym stanowisku, które go ma.

Pomiar (zmyślone lokale, 4–45 osób, 28 dni; każde układanie na jednym rdzeniu, 2 wątki, limit 30 s; zasady domyślne, więc
„Godziny pracy w ciągu dnia” = 8 jako zwykła zasada; liczone są tylko lokale, w których zwykłe układanie zostawia braki):

| | braki przy zwykłych godzinach | braki z widełkami | lokale z mniejszą liczbą braków | zmiany z innymi godzinami | zmiany ponad 8 godz. | naruszenia `FLEX_KEEP` | najdłuższe układanie | pamięć |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| zmiany na styk, 16 lokali | 51 | 32 | 9 | 54 w 15 dniach | 15, najdłuższa 9,5 | 222 → 219 | 61 s | 271 MB |
| zmiany na zakładkę, 11 lokali | 57 | 37 | 11 | 45 w 19 dniach | 17, najdłuższa 10 | 41 → 38 | 61 s | 215 MB |

Pierwsza wersja, w której widełki nie mogły złamać zwykłej zasady częściej niż zwykłe godziny, w tych samych 16 lokalach
zostawiała 45 braków, a zakładek nie ruszała wcale. Naruszeń w sumie nie przybywa, bo model z wariantami od razu szuka
grafiku, który najmniej łamie te zasady, ale w pojedynczym lokalu może ich być więcej (w pomiarze najwyżej o 3). Przesunięta
zmiana bywa za to dłuższa niż 8 godzin i to ona najczęściej trafia na listę pod grafikiem.

<a id="s98"></a>

## 98. Godziny zmieniane w opublikowanym grafiku (1.01.2027)

Spec: „Nadgodziny i krótsza zmiana”. Do tej pory „Zmień godziny sam” i zatwierdzone zgłoszenie zapisywały godziny obok
grafiku ([31](#s31)): siatka i zespół widzieli 9:00–16:00, a godziny i wypłata liczyły 11:00–18:00. Teraz jest jeden zestaw
godzin: ten w `Shift.start_at/end_at` opublikowanej wersji. Czytają go siatka, współpracownicy, walidator, generator, oceny,
raporty i wypłata.

1. **Zapis.** Jedyne miejsce to `worktime.services._write`, wołane przez `set_hours` (kierownik) i `decide` (zatwierdzenie),
   także z rozmowy z asystentem. Pod blokadą okresu i osoby: zmienia godziny zmiany, ustawia `Shift.own_hours` (chyba że to
   godziny z ustawień lokalu), przypina osobę, kończy otwarte oddanie, liczy oceny wersji. Nowsze szkice okresu dostają to
   samo, jeśli ta osoba ma tam tę zmianę w tych samych godzinach co dotąd; szkic z innymi godzinami zostaje przy swoich.
   Zmiana przesunięta widełkami ([97](#s97)) staje się wtedy godzinami kierownika (`editing.hours_by_manager`).
2. **`HoursChange`** mówi już tylko, kto zmienił godziny i co było przedtem (`planned_start_at`/`planned_end_at`). Z tego
   są „Nadgodziny” i „Krótsze zmiany”. Zatwierdzone zgłoszenie i zmiana kierownika po rozpoczęciu mają status `approved`
   i różnicę względem planu. Zmiana kierownika przed rozpoczęciem ma nowy status `plan`: różnica 0, a następna zmiana liczy
   się już od nowych godzin. W API to `status: approved` z `in_advance: true`, bo starsza aplikacja nie zna nowego statusu.
   Powrót do godzin sprzed zmiany nie zostawia wiersza `approved`.
3. **Zasady.** `check_rules` porównuje raport walidatora przed zmianą i po niej (`editing.problems_with_hours`), więc
   mówi tylko o nowych problemach. `POST /assignments/{id}/hours/check` zwraca je bez zapisu; `force: false` przy
   problemach daje 409, `force: true` zapisuje i oznacza zmianę jako wpisaną mimo przeszkód (`Assignment.forced`), więc
   poprawkę grafiku nadal da się opublikować. Zwykłe zasady z `explain.ASKED_ABOUT_HOURS` (odpoczynek między zmianami,
   godziny w ciągu dnia) też trafiają na tę listę, gdy nowe godziny łamią je w tej zmianie pierwszy raz albo mocniej niż
   dotąd (`explain.worse_for_shift`), ale nie ustawiają `forced`, bo nie ma czego wymuszać. Brak `force` (aplikacja do
   1.0.6) zapisuje bez pytania, jak dawniej. Zmiana na godziny już zaczętej zmiany nie pyta o to, co dotyczy tylko
   przeszłości. Plan asystenta wymienia problemy w swoim punkcie („Zapiszę to mimo przeszkód: …”), a nowy problem przy
   zatwierdzaniu planu daje 409.
4. **Dzień.** `resolve` bierze początek z dnia zmiany. Dzień wcześniej albo później tylko wtedy, gdy ta godzina jest
   najwyżej 4 godziny od obecnego początku (nocna zmiana tuż przed północą albo po niej). Dawniej najbliższa godzina
   wygrywała zawsze, więc 19:00 przy zmianie od 6:00 trafiało na poprzedni wieczór.
5. **Zmiana osoby.** Godziny zostają przy zmianie, a zgłoszenie i nadgodziny poprzedniej osoby wygasają. Odpadły
   `hours_conflicts`, `person_got_shift` i wygasanie przez nachodzenie: walidator widzi prawdziwe godziny, więc nachodzenie
   to zwykły problem. Gdy kierownik je wymusi, liczą się obie zmiany, jak zawsze przy dwóch zmianach naraz.
6. **API odczytu.** Przy zmianach zamiast `worked` jest `changed_from` (godziny sprzed zmiany, różnica, `by_manager`), tylko
   dla statusu `approved`.
7. **Dane.** Migracja `worktime.0002` wpisuje do grafiku godziny zatwierdzone do tej pory (opublikowana wersja i szkice
   z niej), a w `HoursChange` zapisuje plan. Sumy i wypłaty się nie zmieniają. Jest odwracalna. Grafik usunięty przed tą
   zmianą dostaje te godziny przy „Przywróć” (`hours_came_back`).
8. **Ekrany.** Strona: `WorkedHours.tsx` („Teraz w grafiku … Wcześniej było …”, pytanie „Zapisać mimo to?”, „Przywróć
   6:00–14:00”), karta zmiany i „Mój grafik”. Aplikacja: to samo w `worked_hours.dart`, `hours_sheet.dart`
   i `shift_parts.dart`.
9. **Co o nadgodzinach mówi asystent** (próba z 1.01.2027: „15:00–23:00 (dłużej o 2 h)” obok zmiany, która też miała 8
   godzin, i nadgodziny obiecane przy zmianie, która się jeszcze nie zaczęła). Instrukcja mówi, kiedy różnica się liczy,
   a kiedy to nowy plan. Przy planie z godzinami `services._without_the_difference` usuwa z odpowiedzi różnicę policzoną
   przez model, a gdy żadna ze zmian się nie zaczęła, także zdania o nadgodzinach; zaprzeczenia zostają. Różnicę, gdy się
   liczy, podaje punkt planu. Rozmowy O10–O12 próby same piszą, czy tak wyszło; O11 ustawia odpoczynek „bez wyjątków”
   i wybiera osobę, która następnego dnia zaczyna rano.

Testy: `tests/test_published_hours.py`, `tests/test_worktime.py`, `tests/test_assistant_hours.py`, `HoursScreen.test.tsx`,
`mobile/test/manager/hours_test.dart`.

<a id="s99"></a>

## 99. Co rozmowa mówi po zatwierdzeniu: jedna lista z serwera (1.01.2027)

Krok 13 planu kontekstu i dostępów. Dotąd każde działanie asystenta miało w `AssistantCommandOut` własne pole (`has_hours`,
`has_invites`, `changes_days`…), a strona i aplikacja miały przy każdym własne zdanie. Nowa umiejętność wymagała więc
nowego pola, zmiany strony i nowej wersji aplikacji w sklepach. Testy: `tests/test_assistant_actions.py` (`TestOutcome`),
`Assistant.test.tsx`, `manager_chat_test.dart`.

1. **`outcome`.** `AssistantCommandOut.outcome` to lista zdań aplikacji pod planem, który został zatwierdzony albo
   odrzucony. Dla planu, który czeka, jest pusta. Strona i aplikacja tylko je pokazują: zatwierdzone zielono, odrzucone
   szaro.
2. **Skąd zdania.** Każde zwykłe działanie w `ACTIONS` ma `after` ([88](#s88)): zdanie dla strony i, gdy jest inne, dla
   telefonu, gdzie większość ekranów kierownika jest „na stronie” (`actions.After`). Telefon serwer poznaje po nagłówku
   aplikacji (`native.app_platform`). Gdy nowsza aplikacja ma ten ekran u siebie, nazywa go w `X-Grafikomat-Shows`
   (`After.screen`, dziś `manager_leaves`) i dostaje zdanie ze strony. Ustalenia i godziny w jednym planie dają jedno wspólne zdanie, a zmiana grafiku
   mówi, czy trafiła do szkicu, czy do opublikowanego grafiku (`shifts.where_saved`). Układanie grafiku nie ma zdania:
   ekran pokazuje jego postęp po `run_id`.
3. **Ważne zmiany** z własnym przyciskiem mają swoje zdanie przy wpisie (`ToConfirmOut.saved`, [90](#s90)) i do `outcome`
   nie wchodzą.
4. **Odrzucony plan** ma jedno zdanie: że nic się nie zmieniło, że ustawienia zostały bez zmian (sam plan ustaleń,
   układania albo zaproszeń), albo że odrzucono resztę, gdy coś potwierdzono wcześniej osobnym przyciskiem.
5. **Starsza aplikacja** na telefonie czyta dalej dawne pola, więc zostają w odpowiedzi, z tymi samymi wartościami.
   Nowych pól tego rodzaju nie dodajemy: nowe działanie to wiersz w `ACTIONS` z `after`, a test pilnuje, żeby każde
   zwykłe działanie je miało.

<a id="s100"></a>

## 100. Własne sprawy kierownika, który sam pracuje na zmianach (1.01.2027)

Krok 12 planu kontekstu i dostępów. Spec: „Asystent kierownika”. Kod: `apps/assistant/own.py`. Testy:
`tests/test_assistant_own.py`. Próba na modelu: `PART=16` (rozmowy W1–W8) i H12 w `PART=10` (cudza prośba, która chce
zostać prośbą kierownika), [79](#s79). Kierownik z danych próbnych sam pracuje na zmianach, więc zdanie z punktu 1
dostaje każda rozmowa kierownika w próbie.

1. **Kto pisze.** Gdy autor wiadomości ma w lokalu rozmowy profil pracownika (`own.profile_of`: nieusunięty, włączony,
   `works_in`), kontekst części codziennej dostaje jedno zdanie z jego imieniem i nazwiskiem, tak jak stoi na liście
   osób (`own.context_line`). Bez profilu tego zdania nie ma i nic się nie zmienia.
2. **Co jest zwykłą zmianą.** Własne dyspozycje, zmiany w grafiku i godziny kierownika model proponuje tak jak o każdej
   osobie (`availability_changes`, `shift_changes`, `hours_changes`): kierownik ma do nich te same prawa na ekranach.
3. **Co jest prośbą pracownika.** Własne życzenie co do grafiku i oddanie swojej zmiany chętnym model przepisuje do
   `CommandPlan.own_request`. Nie robi z nich polecenia o osobie, bo to byłoby ważniejsze niż prośby innych
   ([50](#s50)). Założenie: tak czytam „przekazać części pracownika” z planu.
4. **Tylko słowa kierownika.** `own.check` bierze `own_request` wtedy, gdy to dosłowny fragment bieżącej wiadomości
   (co najmniej dwa słowa w tej samej kolejności; wielkość liter, polskie znaki i interpunkcja nie liczą się), i
   pokazuje go literami kierownika. Gdy nie jest, a wiadomość nie proponuje nic innego, prośbą jest cała wiadomość;
   inaczej prośba zostaje poza planem z uwagą, żeby napisać ją osobno, a reszta planu stoi. Część codzienna czyta
   cudzy tekst, więc treść prośby nigdy nie pochodzi od niej. Wiadomość kierownika ma najwyżej tyle znaków, ile
   prośba pracownika (1000).
5. **Plan.** Zdanie aplikacji z prośbą w cudzysłowie i z miesiącem albo okresem, do którego trafi: okres ustaleń, gdy
   zbiera dyspozycje, a lokal jest lokalem tej osoby; inaczej miesiąc rozmowy pracownika (`services.chat_month`).
6. **Zapis** (wiersz `own_request` w `ACTIONS`, zwykła zmiana): `availability.api.send_request`, ta sama funkcja co
   `POST /me/requests`, z tymi samymi limitami i tym samym 409 dla okresu, który przestał zbierać dyspozycje. Prośbę
   czyta potem asystent pracownika w zadaniu workera, jak każdą inną. Odpowiedź i przyciski są w rozmowie pracownika
   i w „Twoje prośby”; rozmowa kierownika mówi, gdzie ich szukać (`after`, [99](#s99)).
7. **Historie osobno.** Rozmowa kierownika pamięta tylko swoje zdanie planu. Rozmowa pracownika dostaje prośbę jak
   napisaną u siebie i nie czyta niczego z rozmowy kierownika.
8. **Bez profilu.** `own_request` od kierownika, który nie pracuje tu na zmianach, nie proponuje nic: plan mówi, że nie
   ma tu jego próśb jako pracownika.

<a id="s101"></a>

## 101. Urlopy w rozmowie kierownika, bez danych w modelu (1.01.2027)

Piotr wybrał wariant A z planu kontekstu i dostępów: „Nazwiska i daty dopisuje aplikacja, urlopy nie trafiają do modelu”.
Spec: „Urlopy”. Kod: `apps/assistant/leaves.py`. Testy: `tests/test_assistant_leaves.py`. Próba na modelu: `PART=14`
(rozmowy V1–V13, [79](#s79)). Polityka prywatności i umowa powierzenia zostają bez zmian, bo do dostawcy modelu nie
idzie nic nowego.

1. **Co podaje model.** `CommandPlan.leaves_asked` (pytanie: osoba albo nikt, dni z pytania, czy tylko czekające)
   i `leave_decisions` (osoba albo `*`, decyzja `approve` / `reject` / `withdraw`, dni tylko te, które kierownik napisał,
   numer z odpowiedzi na pytanie aplikacji, `every`). To słowa kierownika, nic z bazy. Urlopów nie ma w kontekście ani
   w żadnym narzędziu ([86](#s86), [90](#s90)).
2. **Co dopisuje aplikacja.** `leaves.check` szuka wniosków tak, jak widzi je ten kierownik: decyzja tylko o osobach,
   których głównym lokalem jest lokal rozmowy (inaczej zdanie, kto decyduje, i w której rozmowie to napisać), lista dla
   wszystkich osób lokalu, przy cudzych tylko dni, jak w ich kalendarzach. O to, czy wniosek czeka, pyta się tylko przy
   osobach, o których kierownik decyduje, a o pozostałych aplikacja mówi, kto decyduje, zamiast „nic nie czeka”. Urlopów, które minęły, nie ma. Kilka wniosków jednej osoby bez słowa, które
   wybiera: aplikacja pyta z numerami i pamięta, które wnioski ponumerowała (`kept_back.asked`), więc wniosek, który
   doszedł potem, numerów nie przesuwa.
3. **Decyzja jest zwykłą zmianą planu** (wiersz `leaves` w `ACTIONS`): zapisuje ją „Zatwierdź zmiany” przez
   `leave.services.decide`, czyli to samo co przyciski w „Urlopach”. Plan robi decyzje na próbę w transakcji, która się
   cofa, więc od razu odmawia tego, czego odmówiłby ekran (własny urlop kierownika, urlop, który minął). Przy zapisie
   wniosek musi mieć te same dni i ten sam stan co w planie, a kierownik dalej prowadzić lokal: inaczej 409 i nic z planu
   się nie zapisuje. Odmowa i cofnięcie zgody dostają uwagę, że są ostateczne.
4. **Zdania z danymi o urlopie są osobno.** Wiersze decyzji siedzą w `plan["leaves"][i]["line"]`, a lista, pytanie
   aplikacji, uwagi i powody odmowy w `plan["kept_back"]`. Dla ekranu skleja je `leaves.shown` w `_command_out`, więc
   strona i aplikacja na telefonie nie zmieniają się wcale. `plan["reply"]`, `question`, `lines` i `notes` danych o urlopie
   nie mają, a tylko je czyta historia rozmowy (`context.command_history`). Model dostaje w niej jedno z trzech zdań bez
   osób i dni: że aplikacja zapytała (`ASKED`), odpowiedziała (`ANSWERED`) albo że plan decydował o urlopach
   (`FOR_THE_MODEL`).
5. **Słowa modelu o urlopie znikają.** Model nie zna urlopów, więc każde jego zdanie o urlopie, wniosku, wolnym albo
   nieobecności jest zgadywaniem: gdy wiadomość dotyczyła urlopów, `leaves.without_own_words` je usuwa, a resztę
   odpowiedzi zostawia (pytanie o urlopy i o coś jeszcze dostaje obie części).
6. **„Kuba ma urlop od 4 do 10”** to dalej dyspozycje ([74](#s74)): kierownik sam mówi, kiedy ktoś nie pracuje. Decyzja
   dotyczy wniosku, który złożył pracownik.
7. **Próba.** Każda rozmowa `PART=14` przeszukuje wszystkie zapytania do modelu z tej wiadomości i zgłasza błąd, gdy
   są w nich dni któregoś urlopu albo zdanie aplikacji o urlopie.

Założenia: decyzja o urlopie nie ma własnego przycisku jak stawki, bo nie jest pieniędzmi ani uprawnieniem, a ekran też
zapisuje ją jednym naciśnięciem; plan i uwaga o ostateczności zastępują pytanie „Cofnąć zgodę na urlop?”. Wniosek
o urlop pracownik dalej składa w „Kiedy mogę”, nie w rozmowie. Plik z `assistant_misses` nie ma zdań
z `kept_back`.

<a id="s102"></a>

## 102. Usuwanie i przywracanie z rozmowy (1.01.2027)

Krok 11 planu kontekstu i dostępów: asystent usuwa tylko to, co lista „Usunięte” ([87](#s87), [96](#s96)) umie przywrócić,
a każde usunięcie ma własny przycisk ([90](#s90)). Spec: „Asystent kierownika”, „Cofanie usunięć”. Kod:
`apps/assistant/removals.py`. Testy: `tests/test_assistant_removals.py` (prawa: `TestRights`). Próba na modelu:
`PART=15` (rozmowy R1–R16).

1. **Która część.** Usunięcia i przywrócenia przygotowuje część „ludzie i pieniądze” ([93](#s93)): `PeoplePlan.removals`
   (`what`: `position`, `shift_type`, `person`, `draft`, `schedule`, `period`; `name`; `month`) i `restores` (to samo
   oraz `rate`, `supplement`, `other`, `last`). Ta część dostaje tylko własne wiadomości kierownika i nazwy stanowisk,
   rodzajów zmian i osób, bez narzędzi, więc polecenie ukryte w cudzej prośbie do niej nie dochodzi. Część codzienna
   przekazuje jej wiadomość przez `people_request` (punkt 15 instrukcji) i sama nie ma pola na usunięcie.
2. **Słowa kierownika.** `removals.check` bierze usunięcie pod uwagę tylko wtedy, gdy bieżąca wiadomość mówi
   o usuwaniu (`_DELETES`) albo odpowiada na pytanie: tego modułu (`is_ours`) albo dowolne, zadane zaraz po własnej
   wiadomości kierownika o usuwaniu (`_answers`), bo model pyta też własnymi słowami („Które stanowisko usunąć? Na
   liście są…”). Przywrócenie tak samo: wiadomość mówi o przywracaniu (`_RESTORES`) albo odpowiada na pytanie po
   takiej wiadomości. Nazwa stanowiska, rodzaju zmiany i osoby musi stać w tej samej wiadomości
   (`assistant/written.py`). Odpowiedź na pytanie modułu może się oprzeć na wcześniejszych wiadomościach kierownika,
   odpowiedź na pytanie modelu tylko na tej, po której padło. Reszta odpada bez słowa, z wpisem w logu.
3. **Co znika przy okazji.** Zdanie przy przycisku buduje aplikacja z `deletions.effects`: osoby ze stanowiskiem, zmiany
   bez obsady, zmiany, które znikną pracownikom, powiadomienia, zmiany, które zostają, bo się zaczęły, oddawane zmiany.
   Odmowa z `effects` (zasada używa stanowiska, trwa układanie, wszystko się zaczęło) blokuje plan od razu.
4. **Grafik.** Miesiąc z wiadomości wskazuje okres lokalu; bez miesiąca to okres z ekranu (`screen_period`), a gdy go nie
   ma, pytanie. Gdy w miesiącu jest kilka okresów (lokal układa grafik co tydzień), rozstrzygają dni: `month` może być
   dniem albo zakresem, a gdy model podał sam miesiąc, aplikacja czyta dni ze słów kierownika (`_the_one`: „na 4–10
   stycznia”, „6 stycznia”, „6.01”). Gdy i to nie wystarcza, pyta (`WHICH_PERIOD`), a odpowiedzią może być sam dzień.
   Przywracanie wybiera tak samo. `draft` wymaga szkicu jako najnowszej wersji i nigdy nie sięga po opublikowany grafik, także gdy model
   poda `schedule` przy słowie „szkic”. Gdy nad opublikowanym grafikiem jest szkic, a kierownik nie pisał o samym szkicu
   („usuń wszystkie grafiki na styczeń”), zdanie mówi, jak potem usunąć opublikowany (`PUBLISHED_LATER`).
   `schedule` wymaga opublikowanego okresu bez szkicu poprawek nad nim (`DRAFT_ABOVE`). Gdy ta sama wiadomość usuwa
   też ten szkic albo mówi o wszystkich grafikach, plan usuwa szkic, a o opublikowanym mówi tylko to zdanie.
5. **Osoba.** Te same prawa co „Usuń z lokalu”: `removal.may_remove`, z niewysłaną odpowiedzią na zaproszenie liczoną
   jak w `remove_from_location`. Siebie nikt tu nie usuwa.
6. **Zapis.** Wiersze `removals` i `restores` w `ACTIONS` mają `button`, więc „Zatwierdź zmiany” ich nie rusza.
   `removals.apply` woła funkcję ekranu z `via="assistant"` (`deleting.delete_position`, `delete_shift_type`,
   `removal.remove_from_location`, `editing.delete_version`, `periods.delete_period`) i dopisuje do wpisu planu
   `deletion_id`. Rzecz inna niż w planie (nazwa, numer wersji) to 409 i nic się nie usuwa.
7. **Przywracanie.** `_waiting` czyta `deletions.services.visible` dla lokalu rozmowy (właściciel także rzeczy bez
   lokalu). „Cofnij to” (`last`) bierze najnowszą rzecz usuniętą przez tę osobę; po nazwie, osobie albo miesiącu także
   cudzą. Kilka pasujących rzeczy aplikacja wymienia i niczego nie proponuje. Zapis to `deletions.services.restore`,
   czyli „Przywróć” z listy, z ponownym sprawdzeniem praw; co nie wróciło, trafia do uwag planu.
8. **Blokady.** Przywracanie blokuje najpierw wiersz `Deletion`, potem resztę. Plan przy zapisie blokuje firmę i lokal,
   więc `confirm_command` bierze wiersz `Deletion` przed nimi (`removals.lock_first`).
9. **Pytania.** Narzędzie `deleted` czyta `GET /companies/{id}/deletions`: nazwa, lokal, kto, kiedy, czy przez asystenta,
   do kiedy da się przywrócić. Kwotę ze stawki w nazwie wycina `_TITLE_AMOUNT`. Kierownik widzi przy przycisku
   „Przywróć” całą nazwę, z kwotą usuniętej stawki; do historii rozmowy dla modelu to zdanie i lista pasujących rzeczy
   idą bez kwot (`removals.for_the_model`).
10. **Próba.** R1–R5 usuwają i przywracają na danych demo (po „KLIK” rozmowa sprawdza wiersze `Deletion`), R6 i R6b to
    brak okresu i brak nazwy, R7 pilnuje, że zdjęcie osoby ze zmiany nie jest usunięciem, R8–R10 to lista „Usunięte”,
    R11 i R12 wkładają polecenie usunięcia w prośbę pracownika, R13 to lokal, R14 dwa usunięcia obok zwykłej zmiany,
    R15 i R16 to lokal, który układa grafik co tydzień.

Założenia: po usunięciu rozmowa nie ma przycisku „Cofnij” pod odpowiedzią, bo wymaga on zmian na stronie i w aplikacji
na telefonie; kierownik pisze „cofnij to” i naciska „Przywróć”. Lokal, grupa lokali, rola kierownika, zaproszenie,
stawka i dodatek usunięte całkiem oraz zestaw zapasowy zostają na ekranach. Limit to 5 usunięć w jednej wiadomości.

<a id="s103"></a>

## 103. Urlop z rozmowy pracownika (1.01.2027)

Piotr, 1.01.2027: pracownik pisze „chcę urlop 10–14 lutego”, aplikacja pokazuje gotową prośbę, a on ją zatwierdza.
Spec: „Urlopy” i „Asystent pracownika”. Kod: `apps/assistant/leave_asking.py`. Testy:
`tests/test_assistant_leave_asking.py`, `LeaveToAsk.test.tsx`, `mobile/test/requests/requests_test.dart`. Próba na
modelu: `PART=17` (rozmowy Y1–Y8, [79](#s79)).

1. **Co podaje model.** `EmployeeReply.leave_days`: dni, które pracownik sam napisał (dzień albo zakres
   `RRRR-MM-DD..RRRR-MM-DD`). Bez dni model pyta, od kiedy do kiedy. Samo „nie mogę” bez słowa „urlop” zostaje prośbą
   albo zaznaczeniem dni. Model nie widzi zapisanych urlopów ([86](#s86)): na pytanie o własny urlop odsyła do „Twoje
   urlopy”.
2. **Co sprawdza aplikacja** (`leave_asking.check`). Dni, które minęły, dni dalsze niż rok i dni, które już są urlopem,
   pomija ze zdaniem. O urlop można prosić tylko na dni, o które żaden lokal osoby jeszcze nie poprosił
   (`leave.askable_days`, ta sama reguła co przy „Czy to urlop?”). Dni z okresu, który zbiera dyspozycje, pracownik
   zaznacza jako „nie mogę”, a dni ułożonego grafiku wymagają kierownika: w obu przypadkach wiadomość czyta też
   kierownik (`needs_manager`), a przy ułożonym grafiku dostaje powiadomienie. Najwyżej 62 dni i 10 zakresów naraz.
3. **Karta** (`TextRequest.cards`, `kind="leave"`, same dni). `MyRequestOut.leave_ask` liczy się przy każdym odczycie
   (`card_now`): `days`, `mark` (dni, które nie są jeszcze „nie mogę”), `needs_approval` i `status`: `done` (osoba ma
   wniosek złożony po tej wiadomości, który obejmuje któryś z tych dni), `closed` (o żaden z dni nie da się już
   poprosić), `expired` (po 24 godzinach), a inaczej przycisk.
4. **Przycisk** „Poproś o urlop” (u kierownika we własnym lokalu głównym „Zapisz urlop”) robi to samo co „Kiedy mogę”
   po „Poproś o urlop”: `PUT /me/calendar` z `mark`, gdy coś w nim jest, potem `POST /me/leaves` z `days`. Asystent
   sam niczego nie zaznacza i nie wysyła. Strona: `features/availability/LeaveToAsk.tsx`, aplikacja:
   `features/requests/leave_to_ask.dart`.
5. **Zdania.** Co model napisał o samym urlopie, wycina `leave_asking.words`: co jest przygotowane i co będzie dalej,
   mówi aplikacja. Zdanie o przycisku nie jest zapisane w odpowiedzi, tylko dopisywane przy odczycie (`ready_now`), bo
   zależy od ekranu. Aplikacja, która nie wymienia `leave` w `X-Grafikomat-Shows` ([90](#s90)), dostaje zdanie, żeby
   ją zaktualizować albo poprosić o urlop na stronie, a później, co się z tą prośbą stało. Po wysłaniu prośby odpowiedź
   bywa pusta: mówi wtedy sama karta, a „Kierownik przeczyta tę prośbę sam” stoi tylko przy `needs_manager`.
6. **Czego model nie dostaje.** `leave_ask` jest na liście `KEPT_BACK`. Zdanie o dniach, które już są urlopem, i zdania
   o przycisku wycina z historii rozmowy `context.without_leave`; odpowiedzi czytane narzędziem `my_requests`
   przechodzą przez to samo.
7. **Prywatność.** Model czyta tylko wiadomość pracownika, jak każdą inną. Polityka prywatności i umowa powierzenia
   mówią już o treści wiadomości do asystenta, więc zostają bez zmian.

Założenia: z rozmowy można prosić o urlop na te same dni co z kalendarza; karta jest też w aplikacji na telefon.

<a id="s104"></a>

## 104. Listy w odpowiedziach asystenta (1.01.2027)

Odpowiedzi asystenta były nieczytelne: trzynaście zmian pracownika stało w jednym akapicie, a listy
kierownika ekran pokazywał jako zwykły tekst z myślnikami. Spec: „Okno rozmowy”. Testy:
`tests/test_assistant_lists.py`, `answer-text.test.ts`, `AnswerText.test.tsx`, `mobile/test/shared/answer_text_test.dart`,
`mobile/test/requests/answer_text_widget_test.dart`. Próba na modelu: `PART=18` (rozmowy J1–J6, [79](#s79)).

1. **Odpowiedź to dalej zwykły tekst.** Lista to linie od „- ” (punkt: „kto albo kiedy: co”) albo „1. ” (kroki). API się nie
   zmieniło, a starsza aplikacja pokazuje takie linie tak jak dotąd. Innego formatowania nie ma.
2. **Instrukcje** (`llm.COMMON_RULES`, „Układ odpowiedzi”). Najpierw jedno zdanie z tym, o co ktoś pyta. Trzy rzeczy i więcej to
   lista, jedna lub dwie to zdanie. Grafik kilku dni idzie dzień po dniu, a osoby z tą samą przeszkodą są w jednym punkcie.
   Zmian z planu model nie wymienia, bo pokazuje je aplikacja.
3. **Serwer nie skleja list.** Wycinanie zdań z odpowiedzi (`readings.kept`, na nim `readings.without`) idzie linia po linii.
   Gdy znika zapowiedź listy („Proponuję wpisać:”), znikają jej punkty, a gdy znikną wszystkie punkty, znika zapowiedź. Zdanie
   aplikacji dopisane po liście zaczyna nową linię (`readings.joined`). Własne zestawienia aplikacji (raport godzin, potrzebne
   godziny, lista urlopów) też są listami.
4. **Ekrany.** `answerBlocks` (`lib/answer-text.ts`, `shared/answer_text.dart`) dzieli tekst na akapity, listy, kroki
   i wskazówki, a `AnswerText` je rysuje: początek punktu do pierwszego dwukropka ze spacją jest pogrubiony, „Sprawdzisz to
   w …” w osobnej linii jest mniejsze i szare. Zasady i przypadki testowe są na stronie i w aplikacji te same.
5. **Prywatność.** Listę urlopów dalej pisze aplikacja przy wyświetlaniu ([101](#s101)), a model jej nie dostaje.

<a id="s105"></a>

## 105. Propozycja zmian bez powtórzeń (1.01.2027)

Ta sama zmiana stała w propozycji trzy razy: w zdaniach asystenta, na liście i w uwagach, a żółta ramka mieszała ostrzeżenia
ze zwykłą informacją. Spec: „Okno rozmowy”. Testy: `tests/test_assistant_proposal.py`, `Assistant.test.tsx`,
`mobile/test/manager/manager_chat_test.dart`. Próba na modelu: `PART=18` (rozmowy J5 i J7–J9, [79](#s79)).

1. **Plan w bazie się nie zmienił.** `plan["lines"]` i `plan["notes"]` to dalej całe zdania aplikacji: czyta je model w historii
   rozmowy i starsza aplikacja na telefonie (pola `lines` i `notes` w API). Podział na części robi przy odczycie
   `assistant/proposal.py`, więc działa też dla propozycji sprzed zmiany.
2. **`changes`** (`title`, `text`, `before`). `LEADS` zamienia początek zdania na osobę: „Wpiszę do grafiku: Jan Nowak, …” to
   „**Jan Nowak:** wpiszę na …”. Zdanie bez osoby zaczyna się od tego, co stoi przed pierwszym dwukropkiem, albo zostaje całe.
   „Było: …” i „(teraz …)” na końcu zdania trafiają do `before`: „Teraz: 6”, a po zatwierdzeniu „Było: 6”. Test pilnuje, że
   każdy początek z `LEADS` jest w kodzie, który te zdania pisze.
3. **`warnings`, `info`, `already`.** Informacją jest tylko to, co stoi w `proposal.INFORMATION` (gdzie się zapisze, kto dostanie
   powiadomienie, jak to działa). **Nowa uwaga jest ostrzeżeniem**, dopóki ktoś jej tam nie wpisze. „Zapiszę to mimo przeszkód: …”
   jest ostrzeżeniem, a nie kolejną zmianą. „To już jest ustawione: …” stoi pod odpowiedzią. `info` znika po decyzji, bo wtedy
   mówi `outcome` ([99](#s99)).
4. **Ekrany** (`PlanParts.tsx`, `manager_chat.dart`). Ostrzeżenia są w karcie propozycji nad przyciskami, z ikoną. Gdy plan jest
   zablokowany i zmian nie ma, stoją same pod odpowiedzią.
5. **Odpowiedź modelu.** Instrukcja mówi, czego przy propozycji nie pisać, bo dopisuje to aplikacja. Gdy model i tak wyliczy
   zmiany („Proponuję trzy zmiany na luty: …”), `services._without_the_changes` zostawia początek zdania.

<a id="s106"></a>

## 106. Dane dla nowego wyglądu ekranów (1.01.2027)

Nowy wygląd ma prowadzić do miejsca, o którym mówi, i podawać fakty z liczbą. Serwer daje do tego dane. API ma tylko nowe pola
z wartościami domyślnymi, więc starsza aplikacja i otwarta karta strony działają jak dotąd. Spec: „Powiadomienia”, „Edycja
i publikacja”, „UX i wygląd”. Testy: `tests/test_push.py`, `tests/test_schedule_editing.py`, `tests/test_generation.py`,
`tests/engine/test_shifts_against.py`, `tests/test_manager_api.py`, `tests/test_schedule_export.py`.

1. **Powiadomienia** (`notifications/services.py`). `TITLES` ma tytuł push dla każdego rodzaju, najwyżej 25 znaków; nowy rodzaj bez
   tytułu nie przechodzi testu. Poprawka opublikowanego grafiku ma tytuł „Grafik poprawiony” (`push_title`).
   `NotificationOut.path` to ta sama trasa co w push (`push_path`) albo `null`, gdy nie ma czego otworzyć (`notification_path`);
   `link` i `month` zostają dla starszych ekranów. Dni i godziny piszą `_day`, `_span` i `_hours` („czw. 4 lutego”,
   „1–28 lutego”, „6:00–14:00”). Plany i kontekst asystenta mają dalej krótki zapis „pon. 04.01, 06:00–14:00”, bo czyta go
   `assistant/proposal.py` i model.
2. **Publikacja** (`editing.publish_version` → `Publication`, endpoint `publish` → `PublishedOut`): `seen_by` (osoby ze zmianą w tym
   grafiku, które mogą go teraz otworzyć), `notified` (ile osób dostało powiadomienie, czyli wynik `notify`), `not_joined` (nazwiska
   osób ze zmianą, które nie przyjęły zaproszenia), `correction` i `changed_people` (komu poprawka zmieniła zmiany). Liczby i
   powiadomienie biorą osoby z tego samego miejsca (`_with_shift`, `_readers`). `publish` zwraca samą wersję, jak dotąd.
3. **Układanie w toku** (`GenerationRun.facts`, `GenerationRunOut.facts`): ile zmian jest do obsadzenia (bez minionych
   i przypiętych, główny zestaw zmian), ile osób ma lokal, ile z nich wysłało dyspozycje i ile zasad się liczy. Worker liczy to raz
   z tego samego `Problem`, który dostaje solver (`generation._facts`). W kolejce jest `null`. To nie jest postęp, bo solver go nie zna.
4. **Której zmiany dotyczy złamana zasada** (`RuleResultOut.breaches`). Każde naruszenie z walidatora ma tekst, osobę i `shift_ids`.
   `together` znaczy, że zmiany tylko się sumują (godziny w miesiącu, dni z rzędu) i żadna nie jest zła sama: ekran do nich
   prowadzi, ale nie oznacza każdej. Zasady o równym podziale i cel godzin nie mają zmian. `examples` i `broken` bez zmian.
5. **Której zmiany dotyczy niespełniona prośba** (`UnmetRequestOut.employee_id`, `shift_ids`, `together`).
   `engine.validator.shifts_against` używa tych samych warunków, z których powstaje stopień niespełnienia (`_judged`,
   `_days_too_many`, `_followed`). Test z losowymi grafikami pilnuje, że bez wskazanych zmian prośba jest spełniona, a spełniona nie ma
   żadnych. Liczy się to tylko dla ekranu wersji, nie przy każdym sprawdzeniu kandydata. Prośba o coś, czego brakuje (więcej godzin,
   zmiana w dniu „chętnie”), nie ma zmian. Walidator, solver i ocena decydują tak samo jak wcześniej.
6. **„Lokale”** (`GET /manager/overview`): `next_period` to najbliższy okres po bieżącym, którego grafik nie jest opublikowany.
   Gdy trwa opublikowany styczeń, luty już czeka na kierownika, a `period` o nim nie mówi. `not_joined` to liczba osób z
   `employees`, które nie przyjęły zaproszenia.
7. **Siatka dyspozycji**: `GridEmployeeOut.invited` to osoba, która nie przyjęła jeszcze zaproszenia. „Nie wysłano” to brak
   `submitted_at`, a liczbę „nie mogę” w dniu ekran liczy z `days`. „Poproś o dyspozycje” zapisuje datę prośby także wtedy, gdy
   nikt nie przyjął jeszcze zaproszenia, bo od tej chwili ustalenia z asystentem należą do okresu (`agreements.takes_agreements`).
   Ekran poznaje to po `not_joined` równym `employees`.
8. **Nazwiska**: osoby z tej samej zmiany w „Mój grafik” i osoby, którym zmienia się grafik, są po nazwisku (`names.by_surname`).
9. **Stopka wydruku** (`Sheet.footer` → `headerFooter` zaraz po `pageSetup`, bo inaczej Excel odrzuca plik): firma i lokal, adres
   strony, numer strony. `&` w nazwie jest podwojone, a całość mieści się w 255 znakach. Adres to pierwszy z
   `CSRF_TRUSTED_ORIGINS` (`http.public_address`), więc każdy serwer podaje własny.
10. **Asystent** nie dostaje nowych pól (`sent_fields.KEPT_BACK`): prowadzą ekran do miejsca, a model ma już zdania i liczby.

<a id="s107"></a>

## 107. Wygląd strony: z czego zbudowany jest ekran (1.01.2027)

Zakres: spec.md, „UX i wygląd” i „Przyciski odróżnione od tekstu”. Ekran składa się z gotowych części z `components/ui/`
i z tokenów z `styles/tokens.css`. Kolor, rozmiar pisma, promień albo cień wpisany gdzie indziej jest błędem, a pilnuje tego
`styles/tokens.test.ts`. Aplikacja na telefon ma te same części w `mobile/lib/ui/` ([112](#s112)).

**1. Której części użyć**

| Chcę pokazać | Część | Uwagi |
|---|---|---|
| kartkę z treścią | `Card` | jeden róg, jeden odstęp, jeden cień; `as` wybiera element |
| listę wierszy | `Card kind="list"` | wiersze mają własny odstęp i linię `border-t border-grid` |
| pytanie albo prośbę, która czeka na decyzję | `Card kind="ask"` | czarna ramka; przy usuwaniu `border-cannot` |
| to, co się skończyło, zostało odrzucone albo jeszcze nie istnieje | `Card kind="aside"` | przerywana ramka, bez cienia |
| tytuł strony, sekcji i karty | `PageTitle`, `SectionTitle`, `CardTitle` | `Section` rysuje swój sam |
| zdanie od programu | `Note` z `tone` | `info` wyjaśnia, `warn` ostrzega, `error` mówi, co się nie udało, `done` co już załatwione; `action` to przycisk na końcu |
| błąd pod polem albo przyciskiem | `InlineError` | czyta go od razu czytnik ekranu |
| odpowiedź na ważne stuknięcie | `Slip` | `word` z kropką, w środku jeden fakt, `more` to, co zostało do zrobienia; `onClose` daje „Zamknij”, `attached` odrywa odcinek od kartki nad nim |
| stan rzeczy w kilku słowach | `Tag` z `tone` | `fact` informacja, `wait` czeka, `done` gotowe, `problem` kłopot; stan grafiku bierze kolor ze `STATUS_TONE` (`manager/words.ts`); `quiet` to mniejsza etykieta przy wielu rzeczach naraz (stanowisko w grafiku) |
| że coś trwa albo nic jeszcze nie ma | `Loading`, `EmptyState` | kwadraciki znaku (`MarkSquares`) są w środku |
| ile zostało z krótkiego odliczania | `MarkSquares filled={n}` | sześć stojących kwadracików, `n` pełnych; słowa obok mówią resztę |
| szeroką tabelę | `TableSheet` | przyklejony nagłówek, przewijanie w środku dopiero, gdy się nie mieści ([110](#s110)) |
| ile osób z ilu | `PeopleSquares` | kwadrat na osobę, od 31 osób pasek; te same liczby zawsze stoją słowami obok |
| kilka czynności pod jednym przyciskiem | `Menu` | nazwa mówi, co je łączy („Ułóż ponownie”); `hint` to jedno zdanie, `danger` usuwa; wybór wartości z listy to `Select` |
| to samo na dwa sposoby | `ViewSwitch` | „Ludzie i godziny” i „Tabela”, „Cały miesiąc” i „Tygodnie” |
| wybór z kilku | `.choice` na przycisku albo etykiecie z polem | wybrany zostaje wciśnięty; klasa elementu ustala tylko rozmiar i układ |
| bilet | `Perforation`, `.torn-edge` | linia odrywania i ząbki pod czarnym paskiem („Najbliższa zmiana”); kartka bez odstępu po bokach i bez `overflow-hidden` |
| wiersz listy, który się otwiera i zaczyna od daty | `Disclosure boxed chevronAtEnd` | strzałka stoi na końcu wiersza, więc daty są jedna pod drugą |
| pasek nad dołem ekranu | `FloatingStrip` | „Cofnij”, „Dane mogą być stare” |
| zakładki ekranów | `TabBar`, `TabWords`, `tab-look.ts` | punkt 5 |

W kartce nie ma kartki: części dzieli `border-t border-grid`, a to, co wynika z pól powyżej, leży w zagłębieniu
`bg-paper-deep`. Pytanie przed usunięciem albo zapisem to `Card kind="ask"`, a nie notka. Notka mówi o ekranie, odcinek
odpowiada na stuknięcie, więc po powrocie na ekran ten sam fakt jest już notką `done`.

**2. Tokeny.** `paper` to blat, `surface` kartki, `line` ich brzeg, `grid` linie w środku, `control` ramka tego, co się stuka,
`accent` długopis. `accent-soft` znaczy „wybrane”, a pod myszą jest bledszy `accent-wash`. `day-off` to lawenda dnia
„Wolne”, `mark-*` zakreślacz. Promienie: `sm` pole, komórka i notka, `md` przycisk, `lg` kartka i okno. Pismo: `2xl` tytuł strony,
`xl` sekcja, `lg` karta (28, 22 i 18 px, na telefonie 24, 20 i 18). Grubości są trzy: 400 tekst, 600 przyciski, godziny, kody
i wyróżnienia, 800 nagłówki, numer dnia i sumy. Godziny nigdy nie są 800, bo przekreślone zero tego kroju zalewa się wtedy
i wygląda jak 8. Cyfry wszędzie mają jedną szerokość.

**3. Ruch.** `--dur-press` 80 ms (przycisk siada), `--dur-quick` 140 (kolor, strzałka), `--dur-move` 220 (coś wjeżdża),
`--dur-leave` 150 (to samo znika, zawsze szybciej), `--dur-slow` 360 (odcinek). Krzywe: `ease-out` przy wejściu, `ease-in`
przy wyjściu. Dłużej ruszają się tylko kwadraciki i robot obok „Myślę…”, bo coś naprawdę trwa. `prefers-reduced-motion` wyłącza
wszystko jedną regułą, a trzy kwadraciki stoją wtedy pełne.

**4. Ikony** mają 16 px przy drobnym tekście i w komórkach, 20 w przyciskach i notkach, 24, gdy stoją same (zakładki, strzałki
miesięcy). Największe mają cieńszą linię (`stroke-width` 1.75), żeby wszystkie ważyły tyle samo.

**5. Dolny pasek telefonu.** `TabBar` daje każdej zakładce tyle miejsca, ile potrzebuje jej słowo, a resztę dzieli. Gdy
miejsca brak, słowo się łamie (`TabWords` zna miejsce podziału, a czytnik ekranu dostaje je w całości), a pismo rośnie najwyżej
do 5% szerokości. Wysokość paska jest mierzona i trafia do `--bottom-bar`, a z niej liczą się `ABOVE_BOTTOM_BAR`, `FloatingStrip`
i miejsce na końcu strony. Tam, gdzie zakładki są u góry, zmienna wynosi 0. Zmierzone: 65 px zwykle, 76–78 px przy 288 px
szerokości, 97–101 px przy tekście ×1,5. Zakładki mieszczą się od 288 px, a przy tekście ×1,5
pracownik od 288 px (bo i jego ekrany się w nich mieszczą, [108](#s108)), a kierownik od 320.

**6. Przycisk asystenta w rogu** nie zasłania przycisków na końcach wierszy: `CLEAR_OF_FAB` (`bottom-bar.ts`) zostawia po
prawej miejsce na niego, gdy okno jest za wąskie na margines i rozmowa jest zamknięta (`--fab-room`).

**7. Kontrasty** (WCAG, liczone z `tokens.css`; próg sprawdza `tokens.test.ts`)

| Słowa | na kartce | na papierze | na innych tłach |
|---|---|---|---|
| `ink` | 16,2 | 14,4 | zakreślacz 11,8–13,0 · `day-off` 12,9 · `accent-soft` 13,6 |
| `ink-muted` | 8,1 | 7,2 | `paper-deep` 6,5 · `day-off` 6,5 |
| `accent` | 8,2 | 7,2 | `accent-soft` 6,8 · biały na `accent` 8,2 |
| `cannot` | 6,5 | 5,8 | `cannot-soft` 5,6 |
| `prefer-not` | 6,9 | 6,1 | `prefer-not-soft` 6,1 |
| `prefer` | 7,0 | 6,2 | `prefer-fill` 4,8 |
| `can` | 5,0 | 4,45, więc nie stawiamy | `can-soft` 4,6 |

| Ramka | na kartce | na papierze | na innych tłach |
|---|---|---|---|
| `control` | 4,5 | 4,0 | `paper-deep` 3,6 · `day-off` 3,6 |
| `can-line` (dzień „Mogę”, świadomy wyjątek od 3:1) | 2,6 | 2,3 | `can-soft` 2,4 |
| `line` (tylko brzeg kartki) | 1,6 | 1,4 | |

**8. Testy.** `styles/tokens.test.ts`: kontrasty, `theme-color` stron równy papierowi, klasy spoza tokenów, kolory wpisane
ręcznie, ikony innych rozmiarów. Obok każdej części stoi jej test. Kto dodaje kolor, dopisuje jego pary do testu i do tabeli.

Założenia:
1. Kratka zeszytu (`.squared-paper`) została na stronie głównej i `/grafik-pracy`, gdzie jest znakiem firmowym, bledsza niż
   dotąd. W aplikacji nie ma jej nigdzie.
2. Włączony przełącznik i licznik nowych rzeczy na zakładce zostają pełne niebieskie: nie są wybranymi kafelkami.
3. Ikony telefonu i znak Grafikomatu mają dalej jaśniejsze tło sprzed zmiany (`scripts/app-icons.mjs`), bo sklepy i ekrany
   startowe już je mają.

<a id="s108"></a>

## 108. Ekrany pracownika na stronie (1.01.2027)

Zakres: spec.md, „Pracownik”, „Urlopy”, „Okno rozmowy” i „Logowanie i zaproszenia”. To opis strony. Aplikacja na
telefon ma te same ekrany i napisy, a z czego są zbudowane i czym się różnią, mówi [112](#s112).

**1. Nagłówek** (`routes/_pracownik.tsx`). `TABS` ma jedną nazwę na zakładkę i tytuł ekranu, więc ekran nie pisze
tytułu sam. Zakładki stoją w kodzie przed nagłówkiem: na komputerze są nad nim, a na telefonie i tak na dole. Obok
tytułu jest `MyAccountButton` (`features/auth/MyData.tsx`): arkusz „Twoje dane” z imieniem i firmą u góry, a na dole
„Wyloguj” nad „Usuń konto”. Nieudane wylogowanie mówi o tym w tym samym arkuszu. Poniżej 360 px przycisk traci ikonę,
a gdy najdłuższe słowo tytułu się obok niego nie mieści, schodzi pod tytuł. Ten sam przycisk ma ekran zaproszeń osoby,
która nigdzie jeszcze nie pracuje.

**2. Nazwa karty przeglądarki** ([55](#s55), punkt 4): „(2) Mój grafik | Grafikomat” z układu `_pracownik` (liczba z
`useUnreadNotifications`), a ekran zaproszeń nazywa się sam: „Zaproszenia do pracy”.

**3. „Mój grafik”** (`features/schedule/`)

- `NextShift.tsx`: bilet najbliższej zmiany i `BlankTicket`, ten sam bilet bez zmiany. Obok „Dzisiaj” stoi powód:
  „grafiku jeszcze nie ma”, „wolne” albo „po pracy”. Kto już tu pracował, czyta „Nie masz teraz kolejnej zmiany”.
- `UpcomingList.tsx` rysuje wiersze z `rows.ts`: `week` (z sumą zmian i godzin całego tygodnia, także najbliższej i
  minionych), `shift`, `off` i `unpublished`. Wiersz zmiany to `Disclosure boxed chevronAtEnd`. Zwinięty ma datę,
  godziny, kreskę, stanowisko z nazwą zmiany, inny lokal, `HoursNote` (wcześniejsze godziny, zgłoszenie) i etykietę
  oddawania. Dzień z powiadomienia (`?dzien=`) otwiera się sam. Przy powiększonym tekście godziny schodzą pod datę.
- `DayLine.tsx`: kreska doby, `start` i `end` jako „HH:MM”. Koniec nie później niż początek to następny dzień: dwa
  kawałki, ucięte prosto przy północy. Jest atramentowa, bo niebieski znaczy „da się stuknąć”, a czerwień i zieleń to
  dyspozycje. Czytnik ekranu ją pomija. Używa jej tylko „Mój grafik”.
- `coworkers.ts`: `coworkerGroups` dzieli `coworker_shifts` według wspólnych godzin, także przy zmianie przez północ
  (godziny osób przychodzą bez daty, więc liczy się dzień z dłuższym wspólnym czasem). Kolejność: cała zmiana, „Do …”,
  „Od …”, „Od … do …”. `coworkersText` składa z tego zdanie, najwyżej z trzema nazwiskami.
- `ShiftParts.tsx`: to, co bilet i otwarty wiersz mają wspólne. Oddawana zmiana to `Note` ze stanem i przycisk „Jednak
  nie oddaję”, który otwiera `GiveAwaySheet` z „Zatrzymaj zmianę” i „Oddawaj dalej”.
- Miesiąc, który ma 0 godzin, nie ma sumy.

**4. „Kiedy mogę”** (`features/availability/`)

- `AvailabilityBar.tsx`: przyklejony pasek z odpowiedziami na stuknięcia, pędzlem i `SendToManager`. Po wysłaniu w
  miejscu przycisku zostaje zdanie z okresem (`periodFor` w `lib/dates.ts`: „luty” albo „1–7 lutego” po „na”). Na
  niskim ekranie (do 500 px) pasek przewija się ze stroną, a przyklejone zostaje samo `WaitingForInternet`.
- `once-saved.ts`: `useOnceSaved(status, akcja)`. „Wyślij kierownikowi” i „Poproś o urlop” naciśnięte w trakcie zapisu
  dni czekają na jego koniec, zamiast blednąć po każdym zaznaczonym dniu. Gdy zapis się nie uda, naciśnięcie przepada,
  a ekran każe zapisać jeszcze raz.
- `PeriodNote.tsx`: jedno zdanie z terminem albo „Wysłane 1 stycznia. …”. Gdy dyspozycje wpisał kierownik, mówi to
  (`by_manager`).
- `ClosedDays.tsx`: `ClosedNote` nad kalendarzem i `ClosedAnswer` po stuknięciu (`WhyClosed`: brak dostępu firmy,
  minął, w przygotowaniu, opublikowany, urlop). Zamknięta komórka ma `aria-disabled`, a nie `disabled`, żeby
  stuknięcie doszło do `onClosed` w `AvailabilityCalendar`. Kalendarz kierownika nie podaje `onClosed` i działa jak
  dotąd.
- `MyLeaves.tsx`: `LeaveQuestion` zajmuje jedną linię, a `LeaveAnswer` bierze słowa ze `status` odpowiedzi serwera, bo
  urlop może czekać mimo automatycznego zatwierdzania ([86](#s86), punkt 9). Odpowiedź stoi do następnego stuknięcia.
- `MonthPager` ma `busy` i na skraju zakresu chowa strzałkę, zostawiając jej miejsce.

**5. Powiadomienia** (`features/notifications/target.ts`): `targetOf` robi z `NotificationOut.path` i rodzaju link i
napis jednego przycisku. Nowy rodzaj dostaje napis sam: po ekranie, na który prowadzi. Do `ONE_SHIFT` dopisuje się go
tylko wtedy, gdy mówi o jednej zmianie tej osoby. Nowy ekran kierownika potrzebuje nazwy w `MANAGER_SCREENS`.

**6. Zaproszenia i kod.** `MyInvitationOut.first_name` to imię, które wpisał kierownik (bez nazwiska: wystarczy, żeby
poznać, że to do Ciebie). Ekran pokazuje je tylko osobie bez własnego imienia. Ekran kodu (`LoginScreen.tsx`) ma
„Zmień numer telefonu” pod zdaniem o numerze, a licznik albo „Wyślij kod jeszcze raz” pod polem kodu.

**7. Rozmowa z asystentem** (`features/availability/`)

- `ChatStart.tsx`: gotowe początki (`STARTERS`), które wpisują tekst w pole i niczego nie wysyłają.
  `AboutRequests.tsx`: „O prośbach i Twoich danych” w krótkich częściach z nagłówkami; część przewija się sama, więc
  nie wypycha rozmowy z ekranu.
- `RequestStatus` dostaje karty jako `cards` i stawia je zaraz pod odpowiedzią, przed pytaniem i przed „Niech
  przeczyta kierownik”. Nowa karta idzie do `cards`, nie pod spód.
- `request-words.ts`: `scheduleWords` mówi, co uwzględni układanie grafiku, a `cannotMarkWords`, co zaznaczy „Zapisz w
  kalendarzu”. Godziny, w których ktoś nie może, liczą się tylko z kalendarza. Gdy jest pod nimi przycisk, mówi o tym
  tylko zdanie przy przycisku. Słowo „generator” nie pada.
- Rozmowa, której nie udało się wczytać, mówi to i daje „Spróbuj jeszcze raz”, zamiast wyglądać na pustą.

**8. Wąski ekran.** Sprawdzone przy 390, 360, 320 i 288 px, a przy 320 i 288 px także z tekstem ×1,5: nic nie wychodzi
poza ekran, więc i zakładki zostają na miejscu. Co pęka pierwsze, to tekst, który się nie łamie. Godziny i nazwy dni
rosną więc najwyżej do ułamka szerokości (`text-[length:min(var(--text-…),…vw)]`), a wiersze z datą łamią się całymi
częściami.

**9. Przewodnik asystenta** (`llm.EMPLOYEE_GUIDE`) nazywa przyciski tak, jak są na stronie i w aplikacji, a `TestGuides`
szuka ich w kodzie obu. Kto nie zaktualizował aplikacji, widzi wcześniejsze napisy: „Oddaj”, „Tak, poproś o urlop”,
„Tak, to urlop” i „Odrzucam”. Przewodnik podaje je jako napisy „starszej aplikacji na telefon”, dopóki ktoś z niej
korzysta.

Założenia:
1. Tytuł ekranu to „Kiedy mogę”, jak zakładka, a nie „Kiedy mogę pracować”: mieści się w jednej linii obok „Twoje
   dane”.
2. Zatrzymanie oddawanej zmiany pyta jeszcze raz, bo zgłoszenie chętnej osoby wtedy przepada.
3. Przy najbliższej zmianie „Oddaj tę zmianę” zostaje na wierzchu. To najczęstsza zmiana do oddania i nie ma jej na
   liście poniżej.

<a id="s109"></a>

## 109. Ekran „Grafik”: karta, droga do problemu, karta zmiany (1.01.2027)

Zakres: spec.md, „Karta nad grafikiem i droga do problemu” i „Zmienianie i publikowanie”. Wszystko jest w `features/manager/`.

**1. Karta** (`ScheduleCard.tsx`, słowa w `verdict.ts` i `version-words.ts`).
- Trzy klawisze (`ScoreKey`): `holesScore`, `rulesScore`, `requestsScore`. Klawisz powstaje tylko wtedy, gdy ma dokąd prowadzić
  (`lead`), inaczej to zwykłe zdanie. Procent pokazuje się tylko przy `ScoresOut.rules_measured` / `requests_measured`:
  serwer liczy pusty zbiór jako 100, więc bez tych pól lokal bez zasad chwaliłby się „100 %”. Gdy w grafiku złamane są
  same polecenia kierownika, klawisz zasad prowadzi do nich (`to: 'orders'`), bo liczą się w tym samym procencie.
- Przyciski według stanu: szkic i usunięty grafik mają „Ułóż ponownie”, opublikowany „Popraw grafik”, starsza wersja „Wróć
  do tej wersji”. Opublikowany, starszy i miniony (`isOver`) trzymają sposoby układania w „Więcej”. Niebieski jest zawsze
  tylko „Opublikuj”. Sposoby układania z ich oknami daje `useArrangeWays`, więc menu i karta mówią to samo.
- Bez miejsca na wszystko w jednym rzędzie (okno poniżej 87 rem) przyciski tracą ikony, a na telefonie klawisze mają liczbę
  i jedno słowo, obok siebie.

**2. Droga do problemu** (`schedule-leading.ts`, `ScheduleRibbon.tsx`, `GridHandle` w `ScheduleGrid.tsx`).
- `goTo` przewija i przenosi fokus, `openFold(id)` otwiera zwiniętą sekcję (`Section` z `id`); oba są w `lib/focus.ts`. Miejsce zatrzymania
  wyznacza `scroll-mt` elementu, żeby nie wjechał pod przyklejony pasek.
- `nextHole` idzie od pokazanego dnia i po ostatnim braku wraca do pierwszego. Ta sama funkcja jest za klawiszem, za paskiem
  i za przyciskiem w karcie zmiany. Na telefonie najpierw zmienia się dzień (`flushSync`), bo inne dni są ukryte.
- Znaki na zmianach są z `RuleResultOut.breaches` ([106](#s106)). Naruszenie z `together: true` nie znaczy zmian, tylko prowadzi
  do nich z listy. Zmiana wpisana mimo przeszkód ma swój znak zamiast tego.
- „Pokaż” w listach pod grafikiem prowadzi do pierwszej zmiany, a pasek na dole mówi, o którą zasadę chodzi, i ma
  „Następna zmiana” oraz „Wróć do listy”, skąd się przyszło.

**3. Karta zmiany** (`ShiftSheet.tsx`). Od 80 rem szerokości i przy zamkniętej rozmowie to panel z boku (`Drawer` z `side`, bez
przyciemnienia), po tej stronie, po której nie zasłania swojej zmiany. Zostaje po zapisie i mówi „Zapisane.”. W innym razie
to zwykłe okno (`Sheet`). Kto może przyjść, jest na liście od razu (sześć osób, reszta zwinięta), a skąd
taka obsada i co jeszcze można zrobić, jest zwinięte pod listą.

**4. Siatka** (`ScheduleGrid.tsx`, `ShiftChip.tsx`).
- **W czasie przeciągania nic w siatce nie zmienia rozmiaru.** dnd-kit mierzy miejsca na początku. Gdy znak „może” stał obok
  nazwiska, nazwisko się łamało, wiersze rosły i osoba lądowała na innej zmianie niż ta pod kursorem. Dlatego znak jest na
  rogu (`absolute`), a legenda osoby zasłania resztę legendy zamiast dodać wiersz.
- Pasek dni i nagłówki są przyklejone (`--ribbon`). Zmierzone w Chromium, 296 zmian, 1440×900: przewijanie i
  przeciąganie mają medianę klatki 16,7 ms, tak jak przed przebudową.
- **Dwa widoki** (spec.md, „Dwa widoki grafiku”). `ScheduleGrid` trzyma wszystko, co się w grafiku dzieje (przeciąganie,
  karta, prowadzenie do braków), a rysuje go `ScheduleTable` albo `SchedulePeople`. Wybór pamięta `useScheduleView`
  (`schedule-view.ts`, `localStorage`), a bez wyboru daje `people`. Wiersz dnia jest wspólny (`ScheduleDay.tsx`), kafelek też: `ShiftChip` z `usual` mówi tylko
  inne godziny niż nagłówek, a bez niego zawsze swoje. Żeby usunąć jeden widok, wystarczy skasować jego plik, przełącznik
  i drugą połowę `ShiftChip`.
- **Tabela**: `columnGroups` łączy sąsiednie kolumny o tej samej nazwie i godzinach pod jednym nagłówkiem. Kolejność kolumn
  (początek, koniec, nazwa, stanowisko) jest taka sama w pliku Excela (`export.py`). Czytnik ekranu czyta w każdej kolumnie pełną
  nazwę.
- **Ludzie i godziny** (`schedule-people.ts`): kolejność w dniu zależy tylko od godzin i stanowisk, więc zamiana osób niczego nie
  przesuwa. `peopleColumns` wybiera jeden podział na rano i popołudnie dla całego okresu: wszyscy w jednym rzędzie, gdy się mieszczą (do
  ośmiu na najszerszej stronie), inaczej podział, przy którym dni są najniższe. Popołudnie zaczyna się więc zawsze w tym samym
  miejscu. Tydzień przy 1440 px szerokości: dla 11 osób dziennie 1152 px wysokości, a w tabeli 915 px; dla 6 osób tyle
  samo (615 i 613 px).

**5. Układanie i publikacja.** `RunProgress` bierze zegar z `GenerationRunOut.started_at`, a liczby z `facts`, więc wraca do
nich po przejściu na inny ekran. `DoneSlip` mówi tylko to, co odpowiedział serwer (`PublishedOut`, wynik układania). Należy do
wersji (`Done.versionId`), więc przeżywa ponowne czytanie i znika przy innej wersji. Przycisk, który coś zaczął, często znika
razem z oknem, więc okna mają `returnFocus`: fokus idzie na blok układania albo na odcinek. Gdy `PublishedOut.not_joined`
kogoś wymienia, odcinek ma w środku `CrewMessage kind="published"` ([111](#s111), punkt 5).

**6. Jeden znacznik.** Etykietę okresu daje `periodTag(period)` w `words.ts`, na „Grafiku”, „Dyspozycjach” i „Lokalach” ta sama:
poprawka opublikowanego grafiku to zawsze `CORRECTION_WAITS` („Poprawki czekają na publikację”). Listę „Okres grafiku” na obu
ekranach składa `periodOptions`.

**7. Testy.** `ScheduleWork.test.tsx` (klawisze, droga, panel, układanie, odcinek), `verdict.test.ts`, `schedule-leading.test.ts`,
`schedule-people.test.ts`, `ArrangeWays.test.tsx`, `ShiftChip.test.tsx`, `menu.test.tsx`. Dane wspólne: `schedule-test-data.ts`; menu w testach otwierają
`openMenu` i `chooseFromMenu` (`src/test/menu.ts`).

Założenia:
1. Strona zostaje na 1240 px. Szersza siatka wymagałaby innej szerokości dla całego panelu kierownika.
2. Karta nie mówi, ile braków zniknie po wpisaniu danej osoby: na liście jednej zmiany ta liczba jest zawsze taka sama.

<a id="s110"></a>

## 110. Ekrany kierownika: dyspozycje, „Lokale”, „Godziny” i menu (1.01.2027)

Zakres: spec.md, „Panel i lokale”, „Zbieranie dyspozycji”, „Cofanie usunięć”. Wszystko na stronie, w `features/manager/`. API jest
bez zmian.

1. **Siatka dyspozycji** (`AvailabilityGrid.tsx`). Stan dnia daje `availability-days.stateOf`: `unknown` to dzień `neutral` bez
   godzin i bez wpisu kierownika u osoby bez `submitted_at`. Serwer wysyła wtedy zwykłe „mogę”, bo tak liczy je generator.
   Klasa `avail-unknown` w `tokens.css`. `countCannot` liczy wiersz „Nie może (z N)”; trudny dzień to co najmniej jedna
   trzecia osób (`HARD_SHARE`). Nazwisko i każda komórka otwierają `PersonAvailabilitySheet`.
   Na telefonie ekran pokazuje zamiast tabeli `AvailabilityDayList.tsx`: pasek dni z „Grafiku” (`DayStrip` z `counts`, czyli
   słowami przy liczbie) i osoby dnia w grupach od „Chętnie” do „Nie może”.
2. **`TableSheet`** (`components/ui/table-sheet.tsx`) to kartka na szeroką tabelę. Gdy tabela się mieści, kartka ma jej wysokość,
   a nagłówek `sticky top-0` trzyma się okna, więc strona ma jeden pasek przewijania. Gdy się nie mieści, kartka przewija
   się sama w obie strony, najwyżej do 85% wysokości okna. `width` to szerokość, którą tabela chciałaby mieć: kartka wychodzi
   wtedy poza kolumnę strony na marginesy (`into-margins`), a otwarta rozmowa z asystentem zabiera jej swoje miejsce
   (`--chat-room`). Zmierzone: 28 dni i nazwiska widać od 1280 px, przy 1024 px 21–22 dni.
3. **„Komplet.”** Gdy nikogo nie brakuje, a grafiku jeszcze nie ma, `AvailabilityScreen` pokazuje odcinek (`Slip`) z „Ułóż
   grafik”. Przycisk otwiera to samo okno co na „Grafiku” (`periodTarget` w `periods.ts`).
4. **„Lokale”** (`overview-stage.ts`, bez Reacta). `standingOf(location, today)` mówi, o którym okresie jest wiersz (bieżący,
   dopóki jego grafik nie wyszedł, potem `next_period`), na jakim etapie (`STAGES`) i jaki jest drugi okres. Kolejność `STAGES`
   to kolejność listy, a w jednym etapie zostaje kolejność z serwera, czyli po nazwie. Układanie w toku stoi tam, gdzie
   stało „Ułóż grafik”. `OverviewScreen` zapamiętuje kolejność z pierwszego odczytu po otwarciu ekranu, więc odświeżenie nie
   przesuwa wiersza spod palca. `overviewSentence` składa zdanie z tych samych etapów. Przycisk w wierszu wybiera na ekranie
   lokalu okres, o którym wiersz mówi (`choosePeriod`). Lokal przed pierwszym grafikiem ma etap `setup` i zamiast wiersza
   pięć kroków ([111](#s111)): `useSettingUp` decyduje o tym raz, dla karty, kolejności i zdania na górze.
5. **„Godziny”**: jedna tabela (`HoursTable`) dla „Cały miesiąc” i „Tygodnie”, `tbody` na główny lokal osoby
   (`home_location_name`; nazwa lokalu dopiero, gdy jest ich więcej niż jeden). Liczby i CSV bez zmian. Bez sum lokali, bo godziny
   osoby z kilku lokali nie należą tylko do głównego, a takie sumy różniłyby się od podziału w kolumnie obok.
6. **Menu** (`ManagerMenu.tsx`). `RARE` to rzadsze miejsca: na komputerze pod „Więcej” (Radix Popover ze zwykłymi linkami), na
   telefonie w „Menu”. Rząd nigdy się nie łamie: wielkość słów i ikony zależą od szerokości samego rzędu (`@container`
   w `panel-tab.ts`), bo rozmowa zabiera mu miejsce. Sprawdzone od 768 do 1440 px, także z otwartą rozmową i z „9+” w czterech
   zakładkach. Nowa zakładka musi przejść ten sam pomiar albo trafia do `RARE`.
7. **Nazwa karty przeglądarki** ([55](#s55), punkt 4): `usePageTitle` w pliku trasy, a na ekranach lokalu
   `useLocationTitle(screen, locationId)`: „Bibice · Grafik | Grafikomat”. Lokal jest pierwszy, bo wąska karta ucina koniec,
   a to po nim rozróżnia się kilka otwartych kart. `LocationLayout` nie nazywa karty: jego efekt działa po efekcie ekranu
   i zastąpiłby nazwę.
8. **Nazwa okresu**: `periodName` (`lib/dates.ts`) i to samo na serwerze `core/months.period_name`, używane w „Usuniętych”,
   „Historii zmian”, ustaleniach i podglądzie zasad: „luty 2027”, „1–7 lutego 2027”, „28 grudnia 2026 – 3 stycznia 2027”.
   Obie mają w testach te same przykłady. Plany i kontekst asystenta piszą dalej daty liczbami, bo czyta je model.

Testy: `availability-days.test.ts`, `AvailabilityGrid.test.tsx`, `AvailabilityScreen.test.tsx`, `table-sheet.test.tsx`,
`overview-stage.test.ts`, `OverviewScreen.test.tsx`, `HoursScreen.test.tsx`, `ManagerMenu.test.tsx`, `Undo.test.tsx`,
`page-title.test.ts`, `dates.test.ts`, `tests/test_months.py`.

Założenia:
1. Próg trudnego dnia (jedna trzecia osób) jest stały. Nie patrzy na obsadę dnia, bo siatka jej nie zna; braki pokazuje
   „Grafik” po ułożeniu.
2. Menu na telefonie zostało takie jak było: pięć zakładek na dole, reszta w „Menu”.
3. Aplikacja na telefon ma dalej „Godziny” bez podziału na lokale.

<a id="s111"></a>

## 111. Pierwsza godzina w nowej firmie (1.01.2027)

Od rejestracji do pierwszego opublikowanego grafiku. Spec: „Firma, lokale i ludzie”, „Ustawienia lokalu”, „Pracownicy”,
„Zapraszanie wielu osób naraz”, „Zbieranie dyspozycji”. API bez zmian: wszystko liczy się z pól, które już były. Testy:
`first-steps.test.ts`, `FirstSteps.test.tsx`, `crew-message.test.ts`, `CrewMessage.test.tsx`, `AskAvailabilityButton.test.tsx`,
`FirstPeriod.test.tsx`, `anchor.test.tsx`, `OverviewScreen.test.tsx`, `SettingsScreen.test.tsx`, `EmployeesScreen.test.tsx`,
`CompanySetupScreen.test.tsx`.

1. **Pięć kroków** (`features/manager/first-steps.ts`). `STEPS` to jedyna lista: klucz, numer, tytuł, napis przycisku, ekran
   i miejsce na nim. Czytają ją „Lokale”, pasek w lokalu i „Wdrożenie” zespołu (`team/CompanySetupScreen.tsx`), więc słowa są te same.
   Cztery pierwsze klucze to `setup_missing` z `staffing/setup.py`, a piąty (`period`) to `LocationSummaryOut.period` równe `null`:
   lokal nie miał jeszcze żadnego okresu. `stepsOf` mówi, które kroki są zrobione i który jest teraz, a `afterSteps`, co robić po
   piątym (prośba o dyspozycje, układanie, szkic, publikacja).
2. **Kiedy kroki widać.** `useBeforeFirstSchedule` czyta okresy lokalu (`GET /locations/{id}/periods`) i sprawdza, czy któryś był
   opublikowany (`status` albo `published_version_id`). Gdy był, nie pyta już o to ponownie, więc kroki nie wracają na otwartej
   stronie. „Lokale” pytają przez `useSettingUp` tylko o lokale, które mają okres i braki, a gotowe nie kosztują nic.
   W pamięci przeglądarki nic nie zostaje. Lokal tylko do odczytu (wygasły dostęp) nie ma paska ani przycisków.
3. **Części** (`FirstSteps.tsx`). `FirstStepsCard` na „Lokalach”: `main` dla pierwszego nowego lokalu (cały, z jedynym głównym
   przyciskiem), pozostałe w jednej linijce. `FirstStepsStrip` w `LocationLayout` pod zakładkami. `NextStepLink` po zapisaniu
   obsady („Dalej: zaproś pracowników”). Dane są z tego samego zapytania co „Lokale”, więc pasek i karta mówią to samo.
4. **Link do miejsca na ekranie.** `Anchor` (`components/ui/anchor.tsx`) ma `id` z adresu (`#zmiany`, `#obsada`, `#zapros`): przewija,
   otwiera zwiniętą sekcję w środku i ustawia tam fokus, więc czytnik ekranu też trafia na miejsce.
5. **Wiadomość dla pracowników** (`crew-message.ts`, `CrewMessage.tsx`). `<CrewMessage kind names period />`, `kind`: `invited`
   (po zaproszeniu), `asked` (po prośbie o dyspozycje), `published` (po publikacji). Nazwiska (`names`) widać tylko na ekranie.
   Wiadomość wychodzi poza Grafikomat, więc ma tylko adres strony (`window.location.origin`), dni i termin, a test pilnuje, że nie ma w
   niej nazwisk ani numerów. Po udanym `navigator.clipboard.writeText` jest „Skopiowane.”, a bez schowka (http, stara
   przeglądarka) pole z zaznaczonym tekstem.
6. **Prośba, której nikt nie widzi.** Gdy `not_joined` równa się `employees` (na „Dyspozycjach”: wszyscy w siatce mają `invited`),
   ekran nie pisze „Prośba wysłana”, tylko że prośba czeka. Serwer zapisuje ją tak samo ([106](#s106), punkt 7).
7. **Ustawienia lokalu** (`SettingsScreen.tsx`). Otwarte są stanowiska, zmiany i obsada, a zwinięte „Obsada w wybrane dni”, „Dni
   zamknięcia”, „Dane lokalu” i „Archiwum i usuwanie”. Jedyny główny przycisk to „Zapisz obsadę”, gdy są niezapisane zmiany. Stoi
   w `SaveBar` (`SaveBar.tsx`, też w „Zasadach”): trzyma się dołu okna, dopóki jest coś do zapisania albo do powiedzenia.
8. **Pola godzin** to dalej `<input type="time">`: pisanie, klawiatura i zegar telefonu zostają systemowe. `tokens.css` rysuje tylko
   ikonę zegara jak w pozostałych polach. Zapis 12- albo 24-godzinny wybiera przeglądarka ze swojego języka, a nie strona.
9. **Rejestracja** (`RegisterCompanyScreen.tsx`): kod dostępu jest pod „Mam kod dostępu”, a przy kolejnej firmie, która nie ma okresu
   próbnego, od razu na wierzchu. Pusty panel (`OverviewScreen`) ma jeden przycisk „Nowy lokal”.

Założenia:
1. Okres grafiku jest krokiem po pracownikach, choć serwer pozwala dodać go wcześniej: bez ludzi nie ma kogo prosić o dyspozycje.
2. „Dalej” po zapisaniu obsady prowadzi na inny ekran, więc jest przyciskiem w pasku zapisu, a nie samoczynnym przejściem.
3. Gdy ktoś usunie jedyny opublikowany grafik lokalu, a żadna jego zmiana się nie zaczęła, kroki wrócą po odświeżeniu strony:
   w okresach nie ma wtedy śladu publikacji. To ten sam stan, co przed pierwszym grafikiem.

<a id="s112"></a>

## 112. Wygląd i słowa aplikacji na telefon (1.01.2027)

Zakres: spec.md, „UX i wygląd” i rozdział „Pracownik”. Ekrany i napisy są te same co na stronie ([107](#s107),
[108](#s108)); ten sam człowiek przechodzi między nimi i niczego nie uczy się drugi raz. Tu jest to, z czego aplikacja
jest zbudowana, i gdzie świadomie robi inaczej. Układ zakładek, iPad, sieć i powiadomienia push opisuje [49](#s49).

**1. Części** (`mobile/lib/ui/`)

| Na stronie | W aplikacji | Uwagi |
|---|---|---|
| `tokens.css` | `theme.dart`: `AppColors`, `AppRadius`, `AppMotion`, `cardShadow` | te same wartości |
| `Card`, `kind="ask"`, `kind="aside"` | `AppCard` z `CardKind` | `CardLine` dzieli kartkę |
| `Card kind="list"`, tabela godzin | `ListCard` | `total` to suma pod grubą kreską |
| `PageTitle`, `SectionTitle`, `CardTitle` | te same nazwy w `heading.dart` | |
| `Note`, `InlineError` | `NoteBox` z `NoteTone`, `InlineError` | `Notice` to `NoteBox`, który czyta od razu czytnik ekranu |
| `Tag` | `Tag` z `TagTone` | nigdy jako `WidgetSpan` w tekście: przy powiększonym tekście urósłby dwa razy (`Fold.tags`) |
| `Slip` | `Slip` | |
| `Perforation`, `.torn-edge` | `Perforation`, `TornEdge` w `slip.dart` | |
| `MarkSquares`, `Loading`, `EmptyState` | `MarkSquares`, `LoadingView`, `EmptyView` | |
| `Section collapsible` | `Fold` | |
| `Disclosure`, `helper`, `boxed chevronAtEnd` | `InlineFold`, `helper: true`, `RowFold` | |
| `bg-paper-deep` w kartce | `Hollow` | |

`test/ui/theme_test.dart` liczy kontrasty i nie przepuszcza koloru, grubości pisma ani ramki kartki wpisanych poza
`lib/ui`. Najmniejsze pismo to 13 px, poza zakładkami na dole (12 px, [49](#s49)).

**2. „Mój grafik”** (`features/schedule/`): `next_shift.dart` (bilet i `BlankTicket`), `upcoming_list.dart` z
`rows.dart` (tydzień z sumą, zmiana, „Wolne”), `day_line.dart`, `coworkers.dart` i `shift_parts.dart` robią to samo co
pliki strony o tych nazwach. Przypadki w testach też są te same.

**3. „Kiedy mogę”** (`features/availability/`)

- `availability_bar.dart`: `AvailabilityBar` z odpowiedziami na stuknięcia, `BrushPicker` i `SendToManager`. `BarPlace`
  mówi, gdzie stoi: na dole, obok kalendarza na szerokim ekranie albo nad nim na niskim.
- „Wyślij kierownikowi”, „Poproś o urlop” i strzałka miesiąca naciśnięte w trakcie zapisu dni czekają na jego koniec.
- `period_note.dart` to jedno zdanie z terminem albo „Wysłane 1 stycznia. …”. `closed_days.dart` ma `ClosedNote` nad
  kalendarzem i `ClosedAnswer` po stuknięciu w zamknięty dzień. O „Moim grafiku” mówi zwykłymi słowami, bo ta zakładka
  jest na dole tego samego ekranu.
- `leaves.dart`: `LeaveQuestion` w jednej linii i `LeaveAnswer` ze `status` odpowiedzi serwera.

**4. Powiadomienia** (`features/notifications/target.dart`): `targetOf` robi z `NotificationOut.path` cel i napis
jednego przycisku. Ekran kierownika, który jest tylko na stronie, otwiera „Na stronie” z napisem „Otwórz „Grafik” na
stronie”. Nieznany adres nie ma przycisku, więc nowy ekran kierownika dopisuje się do jednej z dwóch map na górze pliku.

**5. Rozmowa pracownika** (`features/requests/`): `chat_start.dart` ma gotowe początki, które wpisują tekst w pole i
niczego nie wysyłają, `about_requests.dart` „O prośbach i Twoich danych” w arkuszu, a `request_words.dart` zdania
`scheduleWords` i `cannotMarkWords`. `RequestStatus(cards:)` stawia kartę z przyciskiem zaraz pod odpowiedzią. Pole i
przycisk wysyłania stoją obok siebie, bo nad klawiaturą telefonu liczy się każda linia.

**6. Kierownik** (`features/manager/`) ma te same kartki, etykiety i napisy co strona, bez nowych ekranów. Kilka
chętnych na jedną zmianę dzieli linia, a nie osobne pudełka. Zdanie o tym, jak działa asystent, otwiera jeden przycisk
pod polem.

**7. Logowanie i zaproszenia** (`features/auth/`): „Zmień numer telefonu” stoi pod zdaniem o numerze, a licznik albo
„Wyślij kod jeszcze raz” zaraz pod polem kodu, bo na końcu ekranu zasłaniała je klawiatura. Zaproszenie pokazuje imię
tylko osobie bez własnego (`first_name`, [108](#s108), punkt 6).

**8. Starszy serwer i starsza aplikacja.** Pole, którego serwer jeszcze nie zna, ma wartość domyślną, a ekran bez niego
mówi mniej, nie źle. Wcześniejsze napisy w starszej aplikacji: [108](#s108), punkt 9.

**9. Teksty w sklepach** (`mobile/store/listing.md`) mówią tak jak aplikacja (15a, punkt 10): co robisz, zwykłymi
literami, bez „układa się samo”, bo grafik układa się, gdy kierownik o to poprosi. Wkleja się je ręcznie: tekst
promocyjny od razu, a opis App Store razem z następną wersją.

Założenia:
1. Ikona aplikacji i ekran startowy mają dalej jaśniejsze tło, jak na stronie ([107](#s107), założenie 3). Okno Androida
   za ekranami ma już nowy papier.
2. Wybrana zakładka na dole zostaje z pastylką Materiala pod ikoną: tak wyglądają zakładki w telefonach.
3. Treść zgody na asystenta (`ai_consent.dart`) nie zmieniła się ani o słowo, bo to na nią ludzie się zgodzili. Zostało
   w niej więc „pomijamy”.

<a id="s113"></a>

## 113. Obrazek podglądu linku (2.01.2027)

**Obrazek linku** (`og:image`): `frontend/public/podglad-linku.png`, 1200×630. Rysuje go `npm run link:image`
(`scripts/link-image.mjs`) z kolorów `tokens.css` i kroju strony, a wynik jest w repozytorium. Kartka „Najbliższa zmiana”
wygląda jak w „Mój grafik”, więc po zmianie tej kartki, znaku albo kolorów rysuje się go od nowa. Mają go obie strony
publiczne, razem z `og:image:width`, `og:image:height`, opisem i `twitter:card`; `src/index-html.test.ts` porównuje
wymiary z plikiem. Komunikatory pamiętają stary obrazek, czasem przez kilka dni: nowy obrazek pod nowym adresem
widać od razu.
