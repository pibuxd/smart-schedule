# Aplikacje na iPhone'a i Androida

Aplikacja we Flutterze (`mobile/`) działa na iOS i Androidzie. Łączy się przez HTTPS z tym samym API co strona, a klucz
sesji trzyma w bezpiecznym magazynie telefonu. Jest w
[App Store](https://apps.apple.com/pl/app/grafikomat-grafik-pracy/id6841488892) i w
[Google Play](https://play.google.com/store/apps/details?id=pl.grafikomat.app).
Co robi, opisuje [spec.md](spec.md#aplikacje-na-iphonea-i-androida), a jak jest zbudowana [plan.md](plan.md#s49).

| Chcę | Sekcja |
|---|---|
| uruchomić aplikację i testy | [Praca nad aplikacją](#praca-nad-aplikacją) |
| obejrzeć ekrany albo zrobić zrzuty do sklepów | [Przegląd ekranów](#przegląd-ekranów) |
| wydać nową wersję | [Wersje](#wersje), [Budowanie do sklepów](#budowanie-do-sklepów), [Publikacja](#publikacja) |
| włączyć powiadomienia push | [Powiadomienia push](#powiadomienia-push) |
| dać dostęp recenzentom sklepów | [Konto dla recenzentów](#konto-dla-recenzentów) |
| wypełnić formularze o prywatności | [Prywatność](#prywatność) |

## Praca nad aplikacją

Wymagania: Flutter 3.50 (stable, Dart 3.14). Android: JDK 21 i Android SDK (Android Studio). iOS: Mac z Xcode 26 albo
nowszym.

```bash
cd mobile
cp config/example.json config/local.json      # raz; adres serwera w API_ORIGIN, np. https://grafikomat.app
flutter pub get
flutter run --dart-define-from-file=config/local.json      # na podłączonym telefonie albo w symulatorze
flutter analyze && flutter test                 # przed każdym PR (CI robi to samo)
dart run swagger_parser                         # po zmianie API: klient z ../frontend/openapi.json
```

- Adres serwera jest wpisany w aplikację przy budowaniu (`API_ORIGIN`); `config/local.json` jest poza repozytorium.
  Wersja do sklepu bez adresu `https://` pokazuje błąd zamiast ekranów. Podczas pracy telefon może łączyć się
  z komputerem w tej samej sieci przez `http://`.
- Żądania aplikacji mają nagłówek `X-Grafikomat-Client` i klucz sesji w `X-Grafikomat-Session`
  (`apps/core/native.py`). Telefon nie wysyła originu, więc `NATIVE_APP_ORIGINS` dotyczy tylko podglądu w przeglądarce.
  W `X-Grafikomat-Shows` aplikacja wymienia, co umie pokazać, a czego starsza wersja nie miała (dziś `confirm`: osobny
  przycisk ważnej zmiany w rozmowie z asystentem, `leave`: karta „Poproś o urlop” pod odpowiedzią asystenta,
  i `manager_leaves`: zakładka „Urlopy” kierownika); serwer układa wtedy odpowiedź dla tego, co telefon ma (`plan.md` 90,
  99 i 103).
- Podgląd ekranów bez telefonu: `flutter build web --profile --dart-define=API_ORIGIN=http://localhost:8000`, katalog
  `build/web` serwowany lokalnie, a serwer Django z `NATIVE_APP_ORIGINS=http://localhost:<port>`. Tego podglądu nie
  publikujemy.

### Przegląd ekranów

`tool/tour.py` uruchamia prawdziwą aplikację na symulatorze iPhone'a/iPada albo emulatorze Androida, loguje się kodem
z logu serwera, przechodzi po zakładkach i robi zrzut na każdym kroku (`build/tour/`). Potrzebuje Maca z Xcode albo
Android SDK; w chmurze nie zadziała.

```bash
docker compose up -d                            # serwer z danymi demo na :8080
docker compose exec api python manage.py seed_demo --reset
docker compose exec api python manage.py generate_schedule --company <id> --publish
cd mobile && python3 tool/tour.py --device <UDID albo emulator-5554>
```

- `--manager`: ekrany kierownika. `--rotate`: także w poziomie. `--ask-push`: pokazuje pytanie systemu o powiadomienia
  (domyślnie pomijane, bo zasłania zrzuty).
- Serwer bez Dockera: `--server http://localhost:8000 --log-cmd "cat runserver.log"`.
- `--screen 1080x1920` (tylko Android) zmienia na czas przeglądu ekran emulatora i czyści pasek stanu. Tak powstają
  zrzuty do Google Play, który odrzuca obraz o dłuższym boku ponad dwa razy dłuższym od krótszego (np. 1080×2400 prosto
  z emulatora).
- Obrót: aplikacja sama prosi o niego system. Gdy Android nie pozwala, robi to `adb`. iPad nigdy nie obraca się sam
  (aplikacja działa na podzielonym ekranie, więc iPadOS pomija prośbę), a Xcode 27 nie ma już aplikacji Simulator, którą
  dałoby się obrócić ze skryptu. Skrypt prosi wtedy o obrót ręczny (Cmd+strzałka) i czeka 30 s.
- Zimny emulator czasem zrywa połączenie, a symulator potrafi stanąć na ekranie startowym. Bez pierwszego zrzutu po
  10 minutach (`--start-timeout`, w sekundach) skrypt sam próbuje jeszcze raz.

### Mac: częste kłopoty

- **Python serwera**: `backend/.python-version` (3.13), bo `uv` wybrałby najnowszego Pythona, dla którego OR-Tools może
  nie mieć paczki.
- **JDK**: Flutter potrzebuje JDK 21 (`JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home`).
- **„failed to strip debug symbols”** przy `flutter build appbundle`: pakiet jest gotowy i dobry, brakuje tylko
  `cmdline-tools`. Raz: `brew install --cask android-commandlinetools` i `flutter doctor --android-licenses`.
- **`avdmanager` nie widzi SDK z Homebrew**: przed `avdmanager create avd …` ustaw
  `export AVDMANAGER_OPTS="-Dcom.android.sdkmanager.toolsdir=$ANDROID_HOME/cmdline-tools/latest"`.
- **Mało miejsca**: jeden symulator naraz, po testach usuń `mobile/build/app` i `mobile/build/ios`. Runtime iOS to ok. 8
  GB: pobierz jedną wersję w Xcode → Settings → Components (`xcodebuild -downloadPlatform iOS` pobiera drugą), a zbędną
  usuń przez `xcrun simctl runtime list` i `xcrun simctl runtime delete <id>`.

## Wersje

`version:` w `mobile/pubspec.yaml`, np. `1.0.6+9`: wersja w sklepie 1.0.6, numer kompilacji 9. Numer kompilacji musi
rosnąć przy każdym wysłaniu do TestFlight albo Google Play, a Apple zamyka wersję po zatwierdzeniu, więc każda następna
ma też wyższy numer wersji. Dotyczy to także samych zrzutów: w zatwierdzonej wersji App Store już ich nie zmienisz, a
Google Play przyjmie nowe bez nowej kompilacji. Z pola `version:` czyta też badge „wersja” w README, bez numeru
kompilacji, bo ten jest tylko dla sklepów.

| Wersja | Kiedy | Gdzie |
|---|---|---|
| 1.0.6 (9) | 28.12.2026 | w obu sklepach, wysłana do sprawdzenia, ukaże się sama po zatwierdzeniu (kod z `main` 9729896) |
| 1.0.5 (8) | 28.12.2026 | tylko App Store (nowe zrzuty; kod z `main` ba4778d) |
| 1.0.4 (7) | 28.12.2026 | w obu sklepach |
| 1.0.3 (6) | 27.12.2026 | w obu sklepach, zastąpiona przez 1.0.4 |
| 1.0.2 (5) | 24.12.2026 | Google Play, pierwsza na produkcji (od 2.12 w teście zamkniętym) |
| 1.0.1 (4) i 1.0.0 (4) | 2.12.2026 | App Store i test zamknięty Google Play, ten sam kod |

Następna wersja: co najmniej 1.0.7 (10), w obu sklepach. Po wysłaniu dopisz ją tutaj.

Najpierw serwer, potem sklepy: aplikacja wymaga pól, które dodała do API jej własna wersja kodu, więc przed wysłaniem
commit z pliku `.deployed-commit` na serwerze musi zawierać ten, z którego budujesz (`git merge-base --is-ancestor
<budowany> <wdrożony>`).

## Budowanie do sklepów

Zawsze z aktualnego `main` i z `API_ORIGIN=https://grafikomat.app` w `config/local.json`.

```bash
cd mobile
# Android: podpisany pakiet dla Google Play → build/app/outputs/bundle/release/app-release.aab
flutter build appbundle --release --dart-define-from-file=config/local.json
# iOS (Mac): archiwum do App Store Connect, albo Product → Archive w Xcode (open ios/Runner.xcworkspace)
flutter build ipa --release --dart-define-from-file=config/local.json
```

### Android

- **Klucz przesyłania**: nowy tworzy
  `keytool -genkeypair -v -keystore grafikomat-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000`.
  Google podpisuje aplikację swoim kluczem (**Play App Signing**), a ten służy tylko do wysyłania.
- **Dane do podpisu** są w `mobile/android/key.properties` (poza repozytorium) albo w zmiennych
  `GRAFIKOMAT_KEYSTORE_FILE`, `GRAFIKOMAT_KEYSTORE_PASSWORD`, `GRAFIKOMAT_KEY_ALIAS`, `GRAFIKOMAT_KEY_PASSWORD`. Wersja
  `release` wymaga wszystkich czterech wartości; tylko do prób na swoim telefonie wystarczy
  `GRAFIKOMAT_LOCAL_DEBUG_SIGNING=1`:

  ```
  storeFile=/pełna/ścieżka/grafikomat-upload.jks
  storePassword=…
  keyAlias=upload
  keyPassword=…
  ```

- **Klucz Grafikomatu** (30.11.2026) leży na Macu Piotra w `~/grafikomat-keys/grafikomat-upload.jks`, hasło w pęku
  kluczy macOS (usługa `grafikomat-upload-keystore`). Kopię obu trzymaj w menedżerze haseł: bez nich klucz przesyłania
  resetuje się przez pomoc Google Play. Odcisk SHA-256 certyfikatu:
  `30:46:D5:B9:22:77:BC:80:DF:64:95:53:23:DE:DD:7C:CD:6F:63:B7:FB:97:9D:FA:84:08:CE:0D:62:B4:AC:FE`
- **Przed wysłaniem** porównaj odcisk z `keytool -printcert -jarfile app-release.aab` z certyfikatem przesyłania w
  Konsoli Play, a numer kompilacji z najwyższym na wszystkich ścieżkach.
- **Push**: wersja `release` przerywa budowanie, gdy brakuje `mobile/android/app/google-services.json`, bo bez niego
  nikt nie dostałby powiadomienia. Wersję bez pushy buduje się świadomie: `GRAFIKOMAT_WITHOUT_PUSH=1 flutter build apk
  --release …`.

### iOS

- **Podpis**: Xcode → target Runner → Signing & Capabilities → Team = konto Apple Developer, „Automatically manage
  signing”, i **Push Notifications** na liście. Xcode sam podpisuje archiwum do App Store wersją produkcyjną APNs.
- **iPhone i iPad** (Piotr, 29.11.2026): `TARGETED_DEVICE_FAMILY = "1,2"`, na iPadzie wszystkie orientacje i podzielony
  ekran. Treść stoi w kolumnie 560 px na środku (`columnPadding` w `lib/ui/theme.dart`).
- **Opis prywatności dla Apple**: `ios/Runner/PrivacyInfo.xcprivacy`, te same dane co w sekcji „Prywatność”.
- **Szyfrowanie**: `ITSAppUsesNonExemptEncryption = NO` (tylko HTTPS), więc App Store Connect o nie nie pyta.

### Ikony i ekrany startowe

Powstają ze znaku z `Wordmark.tsx`: `node tool/app_icons.mjs` w `mobile/` (potrzebuje globalnie zainstalowanego
Playwrighta). Wynik jest w repozytorium, razem z `mobile/store/google-play-icon-512.png` do karty w Google Play.
Aplikacja ma tylko jasny wygląd, także ekran startowy.

## Publikacja

Wysłanie wersji do sklepów zatwierdza Piotr.

1. Podnieś `version:` w `pubspec.yaml` i „Co nowego” w [`mobile/store/listing.md`](../mobile/store/listing.md). Tam są
   też wszystkie teksty karty; limity znaków sprawdza `python3 tool/store_lengths.py` w `mobile/`.
2. Zbuduj obie wersje z `main` i przejdź listę „Co sprawdzić na prawdziwych telefonach”.
3. Sprawdź, czy [konto dla recenzentów](#konto-dla-recenzentów) loguje się i pokazuje grafik na bieżący miesiąc.
4. **App Store**: Product → Archive → Distribute App → App Store Connect → Upload. Po kilkunastu minutach kompilacja
   jest w TestFlight. Potem App Store Connect → nowa wersja → wybór kompilacji → Submit for Review.
5. **Google Play** przez API, bez wgrywania w przeglądarce:

   ```bash
   python3 tool/play_upload.py --check         # czy klucz widzi aplikację, jakie są ścieżki
   python3 tool/play_upload.py --aab build/app/outputs/bundle/release/app-release.aab --track production --send
   ```

   Bez `--send` zostaje wersja robocza, a `--track alpha` to test zamknięty. „Co nowego” narzędzie bierze z `listing.md`
   (`--notes "…"` daje inny tekst). Wydanie stopniowe ustawia się tylko w Konsoli Play. Klucz to konto usługi
   `play-publisher@` z projektu Google Cloud „Grafikomat”, dodane w Konsoli Play → Użytkownicy i uprawnienia; plik JSON
   leży poza repozytorium (`~/grafikomat-keys/` albo `GRAFIKOMAT_PLAY_KEY`). `--track production --send` wymaga prawa do
   wydań produkcyjnych, którego to konto nie ma (28.12.2026, błąd 403). Dopóki Piotr go nie doda: `--track internal` bez
   `--send`, potem Konsola Play → Produkcyjna → nowa wersja → „Dodaj z biblioteki”.
6. Dopisz wersję do tabeli w sekcji „Wersje”.

Gdy zmienia się wygląd, zrób nowe zrzuty (`mobile/store/listing.md`, „Zrzuty ekranu”): iPhone 1206×2622, iPad 13"
2064×2752, telefon z Androidem 1080×1920. Grafikę promocyjną Google Play 1024×500 rysuje `node tool/store_graphic.mjs`.

### Zasady Apple'a, których pilnujemy

- **4.2, minimalna funkcjonalność**: aplikacja nie może być „stroną w ramce”, dlatego jest natywna, we Flutterze.
- **3.1.3(c), sprzedaż firmom**: Grafikomat sprzedajemy firmom dla ich pracowników, poza aplikacją. Aplikacja nie
  pokazuje cen, „Dostępu” ani linków do zakupu, a notatki dla recenzenta to mówią.
- **5.1.2(i), zgoda na model językowy**: sekcja „Prywatność”.
- **2.3.7, słowa kluczowe**: bez nazw innych aplikacji.

## Powiadomienia push

Serwer wysyła powiadomienia przez APNs (iOS) i Firebase (Android). Bez kluczy aplikacja działa, tylko bez pushy:
powiadomienia są wtedy w samej aplikacji. Każdy może wyłączyć push na swoim telefonie przełącznikiem „Na tym telefonie”
w „Powiadomieniach” (serwer odpina wtedy ten telefon, a wybór zostaje w aplikacji dla tej osoby).

### Apple (APNs)

1. developer.apple.com → Certificates, Identifiers & Profiles → Identifiers: `pl.grafikomat.app` z usługą **Push
   Notifications**.
2. Keys → „+” → **Apple Push Notifications service (APNs)** → pobierz `AuthKey_XXXX.p8` (tylko raz). Zapisz Key ID i
   Team ID (Membership).
3. Na serwerze: plik do `./secrets/`, a w `.env`:

   ```
   PUSH_APNS_KEY_FILE=/run/secrets/grafikomat/AuthKey_XXXX.p8
   PUSH_APNS_KEY_ID=XXXX
   PUSH_APNS_TEAM_ID=YYYY
   ```

   potem `docker compose up -d`. Jeden klucz działa dla wersji z Xcode (sandbox) i z TestFlight/App Store (produkcja);
   serwer sam próbuje drugiego środowiska, gdy Apple odrzuci token.

Po stronie aplikacji: uprawnienie `aps-environment` w `ios/Runner/Runner.entitlements`, kod w `AppDelegate.swift`
(`PhoneChannel`) i `SceneDelegate.swift` (dotknięcie, które uruchomiło aplikację). Tryb w tle nie jest potrzebny, a
Firebase na iOS nie ma.

### Google (Firebase Cloud Messaging)

1. console.firebase.google.com → projekt → aplikacja Android `pl.grafikomat.app`.
2. `google-services.json` do `mobile/android/app/`, tylko na komputerze, który buduje. Bez tego pliku aplikacja nie
   prosi o zgodę na powiadomienia i nie rejestruje telefonu.
3. Project settings → Service accounts → **Generate new private key**: plik JSON do `./secrets/` na serwerze, w `.env`
   `PUSH_FCM_CREDENTIALS_FILE=/run/secrets/grafikomat/firebase.json`, potem `docker compose up -d`.

Kanał powiadomień „Grafik i zmiany” (`grafik`) tworzy aplikacja. Kod: `MainActivity.kt` (zgoda, token, dotknięcia, kod
z SMS-a) i `PushMessagingService.kt`.

### Czy dochodzą

Push wysyła kontener `worker`: `docker compose logs worker | grep push`. Powiadomienie, które nie dotrze na telefon
w ciągu 6 godzin od zapisania (`PUSH_MAX_AGE_S`), Apple i Google porzucają.

## Sekrety (nigdy w repozytorium)

| Sekret | Gdzie trzymać |
|---|---|
| Klucz APNs `AuthKey_XXXX.p8` | serwer: `./secrets/` obok `docker-compose.yml` i menedżer haseł |
| Konto usługi Firebase (JSON) | serwer: `./secrets/` i menedżer haseł |
| `google-services.json` (Firebase, Android) | `mobile/android/app/` tylko na komputerze, który buduje |
| Klucz przesyłania Androida (`.jks`) i hasła | menedżer haseł, a przy budowaniu `mobile/android/key.properties` albo zmienne |
| Klucz do wysyłania wersji do Google Play (JSON) | `~/grafikomat-keys/` na Macu i menedżer haseł |
| Certyfikaty i profile Apple | pęk kluczy Maca (Xcode zarządza nimi sam) |
| Numer i kod konta recenzenta | `.env` na serwerze i formularze sklepów |

## Konto dla recenzentów

Apple i Google sprawdzają aplikację na koncie, które podajesz w formularzu, i nie dostaną SMS-a. Dlatego jeden numer
loguje się stałym kodem bez SMS-a i widzi tylko firmę przykładową „Piekarnia Przykładowa” (wymyśleni ludzie, grafik na
ten miesiąc, dyspozycje na następny, oddana zmiana do decyzji; `apps/core/review_data.py`).

1. W `.env` serwera `REVIEW_LOGIN_PHONE` (numer, który nie pracuje w żadnej firmie w Grafikomacie) i `REVIEW_LOGIN_CODE`
   (6 cyfr), potem `docker compose up -d`. Stały kod otwiera tylko konto firmy przykładowej: numer z innej firmy albo
   z zespołu Grafikomatu dostaje zwykły kod SMS-em.
2. `docker compose exec api python manage.py review_account` tworzy firmę i konto (Alicja Nowicka, kierowniczka, która
   też pracuje na zmianach) i wypisuje gotowy tekst do formularzy po angielsku.
3. App Store Connect → App Review Information → Sign-in required: „User name” = numer, „Password” = kod, „Notes” =
   notatki z `listing.md`. Konsola Play → Treść aplikacji → Dostęp do aplikacji: numer, kod i tekst z punktu 2.
4. Przed wysłaniem do sklepu firma musi mieć opublikowany grafik na bieżący miesiąc. `review_account --reset` buduje ją
   od nowa z dzisiejszymi datami, a `--delete` usuwa razem z kontem.

**`--reset` kasuje wszystko, co ktoś dodał do tej firmy**: lokale, ludzi, grafiki. Od 27.12.2026 „Piekarnia Przykładowa”
na grafikomat.app służy też do pokazywania Grafikomatu i ma dodatkowe dane, więc na produkcji nie uruchamiaj `--reset`
bez zgody Piotra. Zamiast tego ułóż w niej i opublikuj bieżący miesiąc.

Numer i kod działają dla wielu osób naraz, więc może je dostać cały serwis testowy. Gdy ktoś usunie to konto, wszyscy są
wylogowani, a następne logowanie tym kodem zakłada je od nowa w tej samej firmie, z jej zmianami od dziś.

## Testowanie z ludźmi

- **TestFlight (iOS)**: testerzy wewnętrzni (do 100 osób z dostępem do App Store Connect) dostają kompilację od razu.
  Zewnętrzni (do 10 000, także przez link publiczny) po krótkim przeglądzie Apple przy pierwszej kompilacji.
- **Google Play, testy wewnętrzne**: do 100 osób z listy e-mail, wersja jest dostępna w kilka minut.
- **Google Play, test zamknięty**: konto osobiste założone po 13.11.2023 musi go przejść raz przed produkcją (co
  najmniej 12 osób zapisanych bez przerwy przez 14 dni). Grafikomat ma to za sobą od 24.12.2026.

### Lokal testerów

Sposób na wpuszczenie obcych testerów bez zapraszania każdego (Piotr, 28.11.2026). Każdy nowy numer, który zaloguje się
na zwykłym ekranie, sam dołącza do wspólnego, na start pustego lokalu, losowo jako kierownik albo pracownik, aż do 3
kierowników i 15 pracowników (`apps/tenancy/testers.py`). Potem nowy numer słyszy, że miejsca są zajęte. **Od 24.12.2026
wyłączony**: aplikacja jest w sklepach dla wszystkich.

1. `docker compose exec api python manage.py tester_location --name "Nazwa lokalu"` tworzy pustą firmę z lokalem (dostęp
   na 90 dni) i wypisuje linię `TESTERS_LOCATION_ID=…`. Dopisz ją do `.env` i uruchom `docker compose up -d`.
2. To samo polecenie bez `--name` pokazuje, ile miejsc zajęto; `--days 60` daje dostęp na 60 dni od dziś.
3. Numery z innych krajów też działają, jeśli to komórki; SMS-ów z kodem za granicę idzie najwyżej
   `TESTERS_CODES_ABROAD_PER_DAY` na dobę (domyślnie 40). Do niektórych krajów dochodzą różnie, więc serwisom testowym
   daj konto dla recenzentów.
4. Po teście usuń `TESTERS_LOCATION_ID` z `.env` (dopóki jest, każde polecenie `manage.py` ostrzega `accounts.W003`).
   Testerzy zostają w swojej firmie testowej; usuniesz ją w panelu admina.

### Co sprawdzić na prawdziwych telefonach

- Logowanie: na Androidzie systemowe okno „Zezwól na odczyt wiadomości” po SMS-ie i wpisany kod; na iPhonie kod nad
  klawiaturą. Wpisanie ręczne.
- Zamknięcie aplikacji (usunięcie z ostatnich) i ponowne uruchomienie: nadal zalogowany.
- Pytanie o zgodę na powiadomienia po zalogowaniu (Android 13+, iOS).
- Scenariusz: pracownik A oddaje zmianę → pracownik B dostaje push przy zamkniętej aplikacji → dotknięcie otwiera
  „Zmiany do wzięcia” z obrysowaną zmianą → „Weź zmianę” → kierownik dostaje push → dotknięcie otwiera „Oddane
  zmiany” z tą zmianą → „Zatwierdź” → B dostaje push, dotknięcie otwiera tę zmianę w „Mój grafik”.
- Przełącznik „Na tym telefonie”: wyłączony, push nie przychodzi, także po ponownym zalogowaniu. Gdy powiadomienia są
  zablokowane w telefonie, „Otwórz ustawienia telefonu” prowadzi tam, a po powrocie przełącznik działa. Push przy
  otwartej aplikacji pokazuje się, a dzwonek na zakładce rośnie.
- Urlop: pracownik zaznacza „nie mogę” na dni bez prośby o dyspozycje i odpowiada „Tak, poproś o urlop” → kierownik dostaje
  push → dotknięcie otwiera „Urlopy” → „Zatwierdź urlop” → pracownik dostaje push o decyzji. Drugi raz z włączonym
  „Automatyczne zatwierdzanie” na dole „Urlopów”: pracownik widzi „Tak, to urlop” i od razu „Zatwierdzony”, a kierownik
  dostaje push, że ta osoba ma urlop.
- Kierownik: dotknięty push o „Dyspozycjach” albo „Grafiku” otwiera „Na stronie”, a „Otwórz na stronie” właściwy ekran
  w przeglądarce telefonu.
- „Wyloguj” → kolejne powiadomienia nie przychodzą na ten telefon. „Wyloguj” w trybie samolotowym → komunikat
  „Sesja trwa dalej” i nadal zalogowany po restarcie.
- iPhone: dotknięcie powiadomienia przy całkiem zamkniętej aplikacji otwiera właściwą zmianę, i tylko raz.
- „Otwórz „Godziny” na stronie” otwiera przeglądarkę telefonu; pobrany tam plik CSV i grafik z „Pobierz do Excela” i „Pobierz CSV”
  otwierają się w Excelu z poprawnymi polskimi literami.
- Wycięcie ekranu (notch), pasek stanu i dolny pasek nawigacji nie zasłaniają przycisków.
- iPad: obrót ekranu, podzielony ekran z inną aplikacją (Split View, Slide Over) i klawiatura zewnętrzna; treść w
  kolumnie na środku, nic nie ucieka za krawędź.
- Ikona na ekranie głównym (Android: w kilku kształtach, także okrągła) i ekran startowy: kolor papieru ze znakiem, bez
  białego ani czarnego błysku, także przy ciemnym motywie telefonu.
- „Kiedy mogę” bez zasięgu: dzień zaznaczony w trybie samolotowym pokazuje „Nie zapisano”; po wyłączeniu trybu
  samolotowego i powrocie do aplikacji zapisuje się sam.

## Prywatność

Aplikacja nie śledzi, nie ma reklam ani analityki, nie dzieli się danymi. Wszystko szyfrowane w drodze (HTTPS).

**App Store Connect → App Privacy** (i `PrivacyInfo.xcprivacy`): zbierane, powiązane z osobą, cel „App Functionality”,
bez śledzenia:

| Dane | Skąd |
|---|---|
| Numer telefonu (Contact Info → Phone Number) | logowanie |
| Imię i nazwisko (Contact Info → Name) | konto, zaproszenia |
| Inne dane finansowe (Financial Info → Other) | numer konta do wypłaty, stawki i wypłaty |
| Inne treści użytkownika (User Content → Other) | dyspozycje, prośby i wiadomości do asystenta |
| Identyfikator urządzenia (Identifiers → Device ID) | token powiadomień push |

**Google Play → Data safety**: te same dane (Personal info: Name, Phone number; Financial info: Other; Messages:
Other in-app messages; Device or other IDs), zbierane, nieudostępniane, szyfrowane w drodze, cel „App functionality”
i „Account management”. Treść wiadomości do asystenta przetwarza model językowy (przez OpenRouter) jako
podmiot przetwarzający, nie trzecia strona w rozumieniu Data safety. Odpowiedzi do obu formularzy, pole po polu:
[`mobile/store/listing.md`](../mobile/store/listing.md), „Prywatność w formularzach sklepów”.

**Polityka prywatności i usuwanie konta** (od 30.11.2026) są publicznymi stronami serwisu, bez logowania:
`https://grafikomat.app/prywatnosc` i `https://grafikomat.app/usuwanie-konta` (`frontend/src/features/legal/`;
dane administratora w `operator.ts`). Caddy podaje je jak każdą ścieżkę aplikacji. Aplikacja otwiera politykę
w przeglądarce telefonu z ekranu logowania, z „Twoje dane” i ze zgody na asystenta
(`lib/features/auth/privacy_link.dart`).

**Zgoda na asystenta** (Apple 5.1.2(i), od 30.11.2026): zanim pierwsza wiadomość trafi do modelu, aplikacja pokazuje
w miejscu czatu, kto dostaje jakie dane (OpenRouter, dostawca modelu bez zapisywania treści, nigdy numery
telefonów i kont), z „Zgadzam się”, „Nie teraz” i linkiem do polityki. Zgoda jest zapisana na telefonie dla tej
osoby (jak wybór pushy) i wycofuje się ją w „Twoje dane” → „Wycofaj zgodę na asystenta”
(`lib/features/requests/ai_consent.dart`). Gdy asystent nie czyta wiadomości (wyłączony na serwerze), aplikacja nie
pyta. Strona WWW o zgodę nie pyta.

Treść powiadomień push (godziny i miejsca zmian, imiona) przechodzi przez serwery Apple i Google, bez numeru konta.

Uprawnienia: Android `INTERNET`, `POST_NOTIFICATIONS` (i dodane przez Firebase). Brak dostępu do SMS-ów, kontaktów,
lokalizacji, aparatu. Dane aplikacji nie trafiają do kopii zapasowej Androida (logowanie się nie przenosi).
