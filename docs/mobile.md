# Aplikacje iOS i Android

Od 27.11.2026 powstaje natywna aplikacja we Flutterze (`mobile/`, [plan.md](plan.md) sekcja 49), która zastąpi
aplikacje z Capacitora. Do czasu jej publikacji obie są w repozytorium: nowa w `mobile/`, stara (ten sam frontend
React/Vite spakowany w aplikacji przez Capacitor 8) w `frontend/ios` i `frontend/android`. Obie łączą się z API
Django przez HTTPS tak samo (sesja w nagłówku, push z workera). Strona WWW działa bez zmian. Zakres opisuje
[spec.md](spec.md) („Aplikacje na iPhone'a i Androida”), a technikę [plan.md](plan.md) (sekcje 46 i 49). Ten plik
mówi, jak zbudować aplikacje, podpisać je, przetestować i opublikować.

## Aplikacja Flutter (`mobile/`)

Wymagania: Flutter 3.50 (stable, Dart 3.14). Android: JDK 21 i Android SDK (Android Studio). iOS: Mac z Xcode 26.

```bash
cd mobile
cp config/example.json config/local.json      # raz; adres serwera w API_ORIGIN, np. https://grafikomat.app
flutter pub get
flutter run --dart-define-from-file=config/local.json      # na podłączonym telefonie albo w symulatorze
flutter analyze && flutter test                 # przed każdym PR (CI robi to samo)
dart run swagger_parser                         # po zmianie API: klient z ../frontend/openapi.json
```

- Adres serwera jest wpisany w aplikację przy budowaniu (`API_ORIGIN`); `config/local.json` jest poza
  repozytorium. Wersja do sklepu (`flutter build ipa` / `flutter build appbundle`) bez adresu `https://` pokazuje
  błąd zamiast ekranów. Podczas pracy telefon może łączyć się z komputerem w tej samej sieci przez `http://`.
- Serwer musi przepuścić aplikację: żądania mają nagłówek `X-Grafikomat-Client` i klucz sesji w
  `X-Grafikomat-Session` (`apps/core/native.py`). Telefon nie wysyła originu, więc `NATIVE_APP_ORIGINS` dotyczy
  tylko podglądu w przeglądarce.
- Podgląd ekranów bez telefonu (np. zrzuty w chmurze): `flutter build web --profile
  --dart-define=API_ORIGIN=http://localhost:8000`, katalog `build/web` serwowany lokalnie, a serwer Django
  z `NATIVE_APP_ORIGINS=http://localhost:<port>`. Ten podgląd nie jest publikowany.
- Przegląd ekranów na symulatorze iPhone'a/iPada albo emulatorze Androida (Mac z Xcode lub Android SDK; w chmurze
  się nie da): serwer z danymi demo na `:8080` (`docker compose up -d`, potem `seed_demo --reset` i
  `generate_schedule --company … --publish`), a w `mobile/` `python3 tool/tour.py --device <UDID albo
  emulator-5554>` (`--manager` dla kierownika, `--rotate` także w poziomie). Skrypt uruchamia
  `integration_test/tour_test.dart` w prawdziwej aplikacji: loguje się kodem z logu serwera, przechodzi po
  zakładkach i robi zrzut całego ekranu na każdym kroku (`build/tour/`). Pytanie systemu o powiadomienia jest
  pomijane, bo zasłoniłoby zrzuty (`--ask-push`, żeby je zobaczyć). Serwer bez Dockera (`runserver` na `:8000`):
  `--server http://localhost:8000 --log-cmd "cat runserver.log"`.
  - `--rotate`: aplikacja sama prosi system o obrót (najpierw pionowo, bo Pixel Tablet startuje w poziomie). Gdy
    system nie pozwala, Android obraca `adb` (`user_rotation` liczone od naturalnej orientacji z `wm size`), a iOS
    menu aplikacji Simulator (Xcode do 26, terminal potrzebuje dostępu w „Dostępności”). Xcode 27 nie ma już
    aplikacji Simulator (jest DeviceHub), więc skrypt prosi o obrót ręczny (Cmd+strzałka) i czeka 30 s. iPad
    nigdy nie obraca się sam (aplikacja działa na podzielonym ekranie, więc iPadOS pomija jej prośbę), więc przy
    przeglądzie iPada w poziomie ktoś musi być przy symulatorze.
  - `--screen 1080x1920` (tylko Android): na czas przeglądu `adb shell wm size` zmienia ekran emulatora, a tryb
    demo paska stanu pokazuje 9:41, pełną baterię i zasięg, bez powiadomień; na końcu oba wracają. Tak powstają
    zrzuty do Google Play, który odrzuca obraz z dłuższym bokiem ponad dwa razy dłuższym od krótszego (np.
    1080×2400 prosto z emulatora).
  - Zimny emulator czasem zrywa połączenie, zanim przegląd ruszy („Service connection disposed”), a symulator
    potrafi stanąć na ekranie startowym: bez pierwszego zrzutu po 10 min (`--start-timeout`, w sekundach) skrypt
    przerywa `flutter test` i próbuje jeszcze raz, sam.
- Mac, który tylko testuje (doświadczenia z 29.11.2026):
  - Python serwera: `backend/.python-version` (3.13), bo `uv` wybrałby najnowszego Pythona, dla którego OR-Tools
    nie ma jeszcze paczki.
  - Android SDK z Homebrew: `avdmanager` nie widzi SDK. Pomaga
    `export AVDMANAGER_OPTS="-Dcom.android.sdkmanager.toolsdir=$ANDROID_HOME/cmdline-tools/latest"` przed
    `avdmanager create avd …`.
  - Symulator iOS: najpierw `df -h ~` (runtime iOS to ok. 8 GB), potem Xcode → Settings → Components i tylko ta
    jedna wersja iOS. `xcodebuild -downloadPlatform iOS` pobiera drugi, niepotrzebny runtime i może zapełnić dysk;
    zbędny usuniesz przez `xcrun simctl runtime list` i `xcrun simctl runtime delete <id>`.
  - Mało miejsca: jeden emulator naraz, a po testach usuń `mobile/build/app` i `mobile/build/ios`.
- Identyfikator `pl.grafikomat.app` jest ten sam co w aplikacji z Capacitora, więc nowa aplikacja zajmuje w obu
  sklepach jej miejsce (ta sama karta, te same instalacje, aktualizacja zamiast drugiej aplikacji).

### Wersja do sklepów (Flutter)

```bash
cd mobile
# Android: podpisany pakiet dla Google Play (potrzebuje google-services.json i klucza przesyłania, niżej)
flutter build appbundle --release --dart-define-from-file=config/local.json
#   → build/app/outputs/bundle/release/app-release.aab
# iOS (Mac): archiwum do App Store Connect, albo Product → Archive w Xcode (open ios/Runner.xcworkspace)
flutter build ipa --release --dart-define-from-file=config/local.json
```

- **Numer wersji**: `version:` w `mobile/pubspec.yaml`, np. `1.0.1+3` = wersja w sklepie 1.0.1, numer kompilacji 3
  (Android `versionName`/`versionCode`, iOS `CFBundleShortVersionString`/`CFBundleVersion`). Numer kompilacji
  musi rosnąć przy każdym wysłaniu do TestFlight albo Google Play; jednorazowo można go podać przy budowaniu
  (`--build-name 1.0.1 --build-number 3`). Numeracja zaczęła się od `1.0.0+2`: 2, bo aplikacja z Capacitora miała
  numer 1, a sklep nie przyjmie kompilacji o tym samym numerze. 2.12.2026 z main `fe7b78c` poszły 1.0.0 (4) do
  Google Play i 1.0.1 (4) do App Store: Apple zamyka wersję po zatwierdzeniu, a 1.0.0 (3) było zatwierdzone z kodem
  sprzed main. Następna kompilacja musi mieć wyższą wersję i numer w obu sklepach.
- **Ikony i ekrany startowe** powstają ze znaku z `Wordmark.tsx`: `node tool/app_icons.mjs` w `mobile/`
  (potrzebuje globalnie zainstalowanego Playwrighta). Wynik jest w repozytorium: ikony Androida (zwykła, okrągła
  i warstwa ikony adaptacyjnej na tle koloru papieru), znak na ekranie startowym (Android do 11 i iOS; Android 12+
  pokazuje ikonę na kolorze papieru sam), ikona iOS 1024 px bez kanału alfa (Xcode robi z niej resztę rozmiarów)
  i `mobile/store/google-play-icon-512.png` do karty w Google Play. Aplikacja ma tylko jasny wygląd, także ekran
  startowy.
- **Android, podpis**: klucz przesyłania jak niżej w „Podpisywanie” (jeśli aplikacja z Capacitora była już
  wysłana do Google Play, ten sam klucz). Dane w `mobile/android/key.properties` (git-ignored; `storeFile` pełną
  ścieżką, `storePassword`, `keyAlias`, `keyPassword`) albo w tych samych zmiennych `GRAFIKOMAT_KEYSTORE_FILE`,
  `GRAFIKOMAT_KEYSTORE_PASSWORD`, `GRAFIKOMAT_KEY_ALIAS`, `GRAFIKOMAT_KEY_PASSWORD`. Wersja `release` wymaga wszystkich czterech wartości.
  Wyłącznie lokalnie można użyć `GRAFIKOMAT_LOCAL_DEBUG_SIGNING=1` z kluczem debug.
  Przed wysłaniem AAB porównaj SHA-256 z `keytool -printcert -jarfile app-release.aab` z certyfikatem
  przesyłania w Play Console oraz versionCode z najwyższym numerem na wszystkich ścieżkach.
  Klucz przesyłania Grafikomatu (30.11.2026) leży na Macu Piotra w `~/grafikomat-keys/grafikomat-upload.jks` (alias
  `upload`, hasło w pęku kluczy macOS, usługa `grafikomat-upload-keystore`), a `key.properties` wskazuje na niego.
  Odcisk SHA-256 certyfikatu: `30:46:D5:B9:22:77:BC:80:DF:64:95:53:23:DE:DD:7C:CD:6F:63:B7:FB:97:9D:FA:84:08:CE:0D:62:B4:AC:FE`
  (Konsola Play pokaże go po pierwszym przesłaniu). Kopia pliku i hasła w menedżerze haseł: bez nich klucz
  przesyłania resetuje się przez pomoc Google Play.
- **Android na Macu**: Flutter potrzebuje JDK 21 (`JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home`).
  Bez `cmdline-tools` w Android SDK `flutter build appbundle` kończy się „failed to strip debug symbols”, choć
  pakiet jest gotowy i dobry; raz `brew install --cask android-commandlinetools` (albo SDK Manager w Android Studio)
  i `flutter doctor --android-licenses`.
- **Aktualizacja z Capacitora na Androidzie** zachowuje wyłączenie push osobno dla każdej osoby.
  Flutter prosi o nowe logowanie SMS, jeśli nie ma własnej sesji. Starą sesję kończy oddzielnym
  żądaniem wylogowania. Bez sieci ponowi tę operację przy następnym uruchomieniu.
- **Android, push**: wersja `release` przerywa budowanie, gdy brakuje `mobile/android/app/google-services.json`,
  bo bez niego aplikacja w sklepie nigdy nie dostałaby powiadomienia. Wersję bez pushy (np. do sprawdzenia
  ekranów) buduje się świadomie: `GRAFIKOMAT_WITHOUT_PUSH=1 flutter build apk --release …`.
- **iOS, podpis**: Xcode → target Runner → Signing & Capabilities → Team = konto Apple Developer, „Automatically
  manage signing”, i sprawdź **Push Notifications**. Xcode sam podpisuje archiwum do App Store wersją
  produkcyjną APNs. Wysyłka (Distribute App → App Store Connect) to decyzja Piotra.
- **iPhone i iPad** (Piotr, 29.11.2026): `TARGETED_DEVICE_FAMILY = "1,2"`, na iPadzie wszystkie orientacje i
  podzielony ekran. Treść ekranów stoi w kolumnie 560 px na środku (`columnPadding` w `lib/ui/theme.dart`). App
  Store wymaga wtedy zrzutów iPada 13" (2064×2752): zrób je w symulatorze „iPad Pro 13-inch” (Cmd+S) albo na iPadzie.
- **Opis prywatności dla Apple**: `ios/Runner/PrivacyInfo.xcprivacy` (te same dane co w „Prywatność” niżej).
  Flutter i `flutter_secure_storage` mają własne; kod aplikacji nie używa API, które wymagają podania powodu.

### Push i kod z SMS-a we Flutterze

Serwer wysyła push tak samo jak do aplikacji z Capacitora (te same klucze APNs i Firebase, opis niżej w
„Powiadomienia push”). Po stronie aplikacji:

- Android: `google-services.json` z tego samego projektu Firebase (aplikacja `pl.grafikomat.app`) kopiuje się do
  `mobile/android/app/` (git-ignored, tylko na komputerze, który buduje). Bez niego aplikacja buduje się i działa,
  ale nie prosi o zgodę na powiadomienia i nie rejestruje telefonu. Kanał powiadomień „Grafik i zmiany” (`grafik`)
  tworzy aplikacja; serwer wysyła na niego (`ANDROID_CHANNEL`). Kod: `MainActivity.kt` (kanał
  `pl.grafikomat.app/phone`, zgoda, token, dotknięcia, kod z SMS-a) i `PushMessagingService.kt`.
- iOS: uprawnienie `aps-environment` jest w `ios/Runner/Runner.entitlements`; w Xcode target Runner → Signing &
  Capabilities sprawdź, że jest **Push Notifications**. Bez Firebase: aplikacja wysyła serwerowi token APNs. Kod:
  `AppDelegate.swift` (`PhoneChannel`) i `SceneDelegate.swift` (dotknięcie, które uruchomiło aplikację).
- Na prawdziwych telefonach sprawdź to samo co w „Co sprawdzić na prawdziwych telefonach” niżej, a do tego
  przełącznik „Na tym telefonie” (wyłączony: push nie przychodzi, także po ponownym zalogowaniu), zablokowane
  powiadomienia w ustawieniach telefonu („Otwórz ustawienia telefonu”, po powrocie przełącznik działa) i push przy
  otwartej aplikacji (pokazuje się, a dzwonek na zakładce rośnie). Kod Swift nie był jeszcze budowany (w chmurze
  nie ma Xcode): pierwsza kompilacja na Macu może wymagać drobnych poprawek.
- Kierownik (etap 6): dotknięty push o „Dyspozycjach” albo „Grafiku” otwiera „Na stronie”, a „Otwórz na stronie”
  otwiera ten sam ekran w przeglądarce telefonu (`openWebsite` w `MainActivity.kt` i `AppDelegate.swift`, bez
  wtyczki). Sprawdź na obu telefonach, że przeglądarka się otwiera, a po zalogowaniu tam numerem pokazuje właściwy
  ekran.

## Aplikacja z Capacitora (`frontend/ios`, `frontend/android`)

Wszystko poniżej dotyczy aplikacji z Capacitora, dopóki nowa jej nie zastąpi (poza „Powiadomienia push”,
„Podpisywanie”, „Testy przed sklepem”, „Prywatność” i „Publikacja”, które dotyczą obu). Aplikacja z Capacitora
zostaje w repozytorium, dopóki aplikacja Flutter nie zostanie zbudowana na Macu i sprawdzona na prawdziwym iPhonie i
Androidzie; potem usuwa ją osobny PR.

**Wysłanie wersji do sklepów to decyzja Piotra.** Nic w repozytorium nie wysyła niczego do App Store Connect ani do
Google Play.

## Co gdzie jest

| Miejsce | Co |
|---|---|
| `frontend/capacitor.config.ts` | identyfikator `pl.grafikomat.app`, nazwa, katalog z frontendem (`dist`) |
| `frontend/ios/` | projekt Xcode (Swift Package Manager, bez CocoaPods), `App.entitlements`, `PrivacyInfo.xcprivacy` |
| `frontend/android/` | projekt Gradle, `GrafikomatPlugin.java` (kod z SMS-a, sprawdzenie Firebase), podpisywanie w `app/build.gradle` |
| `frontend/src/native/` | sesja w aplikacji, push, kod SMS, zapis pliku CSV |
| `frontend/scripts/` | `app-icons.mjs` (ikony i ekrany startowe, także ikony strony w `public/`), `app-version.mjs` (numer wersji) |
| `backend/apps/core/native.py` | sesja w nagłówku zamiast ciasteczka, CORS tylko dla aplikacji |
| `backend/apps/notifications/push.py` | rejestracja telefonów, wysyłka przez APNs i FCM |

## Sekrety (nigdy w repozytorium)

| Sekret | Gdzie trzymać |
|---|---|
| Klucz APNs `AuthKey_XXXX.p8` | serwer: `./secrets/` obok `docker-compose.yml` (git-ignored) i menedżer haseł |
| Plik konta usługi Firebase (JSON) | serwer: `./secrets/` i menedżer haseł |
| `google-services.json` (Firebase, Android) | `frontend/android/app/` i `mobile/android/app/` tylko na komputerze, który buduje (git-ignored) |
| Klucz przesyłania Androida (`.jks`) i hasła | menedżer haseł + `frontend/android/keystore.properties` (git-ignored) albo zmienne środowiska |
| Certyfikaty i profile Apple | pęk kluczy Maca (Xcode zarządza nimi sam) |
| Adres serwera dla aplikacji | `frontend/.env.native.local` (git-ignored) |

`.gitignore` w `frontend/android` i `frontend/ios` blokuje `*.jks`, `*.keystore`, `keystore.properties`,
`google-services.json`, `*.p8`, `*.p12`, `*.mobileprovision`. Klucza przesyłania Androida nie da się odtworzyć:
zrób kopię w dwóch miejscach (Play App Signing pozwala go wymienić, ale tylko przez zgłoszenie do Google).

## Budowanie

Wymagania: Node 22 i `npm install` w `frontend`. Android: JDK 21 i Android SDK 36 (Android Studio albo
`cmdline-tools`). iOS: Mac z Xcode 26 (od 28.04.2026 App Store przyjmuje tylko kompilacje z Xcode 26).

```bash
cd frontend
cp .env.native.example .env.native.local   # raz; wpisz adres serwera, np. VITE_API_ORIGIN=https://grafikomat.app
npm run build:native                       # frontend w trybie aplikacji + kopiowanie do ios/ i android/
npx cap open android                       # Android Studio, albo bez niego:
cd android && ./gradlew assembleDebug      # app/build/outputs/apk/debug/app-debug.apk
npx cap open ios                           # Xcode (tylko na Macu)
```

Budowanie w trybie `native` przerywa się, gdy `VITE_API_ORIGIN` nie jest adresem `https://`. Aplikacja wysyła
zapytania na ten adres; serwer musi znać jej origin (`NATIVE_APP_ORIGINS`, domyślnie `capacitor://localhost` i
`https://localhost`, czyli nic nie trzeba ustawiać).

Po każdej zmianie frontendu, która ma trafić do aplikacji: `npm run build:native` i nowa wersja w sklepie. Aplikacja
nie pobiera frontendu z serwera, więc zmiana w API musi być zgodna wstecz z wersją zainstalowaną na telefonach.

Ikony i ekrany startowe powstają ze znaku z `Wordmark.tsx`: `npm run app:icons` (potrzebuje globalnie
zainstalowanego Playwrighta). Ten sam skrypt rysuje ikony strony w `frontend/public/` (karta przeglądarki, skrót na
ekranie telefonu). Wynik jest w repozytorium.

## Numer wersji

```bash
npm run app:version -- 1.0.1 2    # wersja widoczna w sklepie, numer kompilacji
```

Skrypt zmienia `android/gradle.properties` (`versionName`, `versionCode`) i projekt Xcode (`MARKETING_VERSION`,
`CURRENT_PROJECT_VERSION`). Numer kompilacji musi rosnąć przy każdym wysłaniu do TestFlight albo Google Play.

## Powiadomienia push

Bez kluczy aplikacja działa, tylko bez pushy (powiadomienia są w aplikacji jak dotąd).

Każdy może wyłączyć push na swoim telefonie przełącznikiem „Na tym telefonie” w „Powiadomieniach” (serwer odpina
wtedy ten telefon, `DELETE /api/me/push-devices`; wybór zostaje w aplikacji dla tej osoby).

### Apple (APNs)

1. developer.apple.com → Certificates, Identifiers & Profiles → Identifiers: identyfikator `pl.grafikomat.app`
   z usługą **Push Notifications** (Xcode zrobi to sam przy pierwszym podpisaniu, potem zaznacz usługę).
2. Keys → „+” → **Apple Push Notifications service (APNs)** → pobierz `AuthKey_XXXX.p8` (tylko raz). Zapisz Key ID
   i Team ID (Membership).
3. Na serwerze: plik do `./secrets/`, w `.env`:
   ```
   PUSH_APNS_KEY_FILE=/run/secrets/grafikomat/AuthKey_XXXX.p8
   PUSH_APNS_KEY_ID=XXXX
   PUSH_APNS_TEAM_ID=YYYY
   ```
   potem `deploy/update.sh`. Jeden klucz działa dla wersji z Xcode (sandbox) i z TestFlight/App Store (produkcja);
   serwer sam próbuje drugiego środowiska, gdy Apple odrzuci token.
4. W Xcode: target App → Signing & Capabilities → sprawdź, że jest **Push Notifications** (uprawnienie jest już
   w `App.entitlements`). Tryb w tle nie jest potrzebny.

### Google (Firebase Cloud Messaging)

1. console.firebase.google.com → nowy projekt → dodaj aplikację Android `pl.grafikomat.app`.
2. Pobierz `google-services.json` do `frontend/android/app/` (tylko na komputerze, który buduje). Bez tego pliku
   aplikacja Android działa, ale nie prosi o zgodę na powiadomienia i nie rejestruje telefonu.
3. Project settings → Service accounts → **Generate new private key**: plik JSON do `./secrets/` na serwerze,
   w `.env` `PUSH_FCM_CREDENTIALS_FILE=/run/secrets/grafikomat/firebase.json`, potem `deploy/update.sh`.

Push wysyła kontener `worker` (kolejka `default`). Log: `docker compose logs worker | grep push`. Powiadomienie,
które nie dotrze na telefon w ciągu `PUSH_MAX_AGE_S` (6 h) od zapisania, Apple i Google porzucają.

## Podpisywanie

### Android

```bash
keytool -genkeypair -v -keystore grafikomat-upload.jks -alias upload -keyalg RSA -keysize 2048 -validity 10000
```

`frontend/android/keystore.properties` (git-ignored):

```
storeFile=/pełna/ścieżka/grafikomat-upload.jks
storePassword=…
keyAlias=upload
keyPassword=…
```

albo zmienne `GRAFIKOMAT_KEYSTORE_FILE`, `GRAFIKOMAT_KEYSTORE_PASSWORD`, `GRAFIKOMAT_KEY_ALIAS`,
`GRAFIKOMAT_KEY_PASSWORD`. Potem `cd frontend/android && ./gradlew bundleRelease` →
`app/build/outputs/bundle/release/app-release.aab`. Bez tych danych wersja wydania wychodzi niepodpisana.
W Google Play włącz **Play App Signing** (domyślne): Google podpisuje aplikację swoim kluczem, a ten plik jest
tylko kluczem przesyłania.

### iOS

1. Konto Apple Developer Program (99 USD rocznie; dla firmy potrzebny numer D-U-N-S).
2. Xcode → target App → Signing & Capabilities → Team = konto firmy, „Automatically manage signing”.
3. Product → Archive → Distribute App → App Store Connect → Upload (to już wysyłka: robi ją Piotr).

## Testy przed sklepem

### TestFlight (iOS)

1. App Store Connect → Apps → „+” → nowa aplikacja: nazwa „Grafikomat”, język polski, bundle ID
   `pl.grafikomat.app`, SKU dowolne.
2. Wyślij archiwum z Xcode (wyżej). Po kilkunastu minutach kompilacja jest w TestFlight.
3. Testerzy wewnętrzni (do 100 osób z dostępem do App Store Connect) testują od razu. Zewnętrzni (do 10 000, np.
   pracownicy Pszepiekarni przez link publiczny) wymagają krótkiego przeglądu Apple przy pierwszej kompilacji.
4. Pytanie o szyfrowanie: aplikacja ma `ITSAppUsesNonExemptEncryption = NO` (tylko HTTPS), więc App Store Connect
   nie pyta przy każdej kompilacji.

### Google Play

1. play.google.com/console → konto dewelopera (25 USD jednorazowo; konto firmy potrzebuje numeru D-U-N-S).
2. Utwórz aplikację, wyślij `.aab` do **Testy wewnętrzne** (do 100 osób z listy e-mail, dostępne w kilka minut).
3. Konto osobiste założone po 13.11.2023 (konto Piotra) musi przed produkcją przejść **test zamknięty: co najmniej
   12 osób zapisanych bez przerwy przez 14 dni przed wnioskiem** (pomoc Google, „App testing requirements for new
   personal developer accounts”). Osoba, która się wypisze, przestaje się liczyć; lepiej zebrać 15–20 osób.
   Test zamknięty da się uruchomić dopiero po wypełnieniu „Treści aplikacji” (polityka prywatności, dane logowania
   dla recenzenta, bezpieczeństwo danych z usuwaniem konta). Testerzy niczego nie instalują z pliku: lista ich
   adresów Gmail w Konsoli Play, link „Zostań testerem” i instalacja ze Sklepu Play na telefonie z Androidem.
   Po 14 dniach: Panel → „Zgłoś do produkcji” (ankieta w trzech częściach, odpowiedź zwykle w ciągu 7 dni).

#### Lokal testerów (Piotr, 28.11.2026)

Testerzy dostają w Grafikomacie jeden wspólny lokal, na start pusty. Każdy nowy polski numer, który zaloguje się na
zwykłym ekranie logowania, sam do niego dołącza, losowo jako kierownik albo pracownik, aż do 3 kierowników
i 15 pracowników (`apps/tenancy/testers.py`). Potem nowy numer słyszy, że miejsca są zajęte.

1. Bramka SMS: w panelu szybkisms.pl włącz REST API i wygeneruj token. W `.env` serwera:
   `SMS_BACKEND=apps.accounts.sms.SzybkiSmsSender`, `SZYBKISMS_TOKEN=…`, opcjonalnie `SZYBKISMS_SENDER=…` (nazwa
   nadawcy zatwierdzona w panelu; puste = domyślna konta). `SZYBKISMS_SANDBOX=1` sprawdza połączenie bez wysyłania.
2. Konto recenzenta: niżej, „Konto dla recenzentów”. Recenzent nie jest w lokalu testerów i ich nie widzi.
3. `docker compose exec api python manage.py tester_location --name "Nazwa lokalu"` tworzy pustą firmę z lokalem
   (dostęp na 90 dni, zasady dobrej praktyki, bez stanowisk, zmian i ludzi) i wypisuje linię
   `TESTERS_LOCATION_ID=…`. Dopisz ją do `.env` i uruchom `deploy/update.sh` (albo `docker compose up -d`), żeby
   kontenery ją przeczytały.
4. To samo polecenie bez `--name` pokazuje, ile miejsc zajęto; `--days 60` daje dostęp na 60 dni od dziś.
   Kierownika lub pracownika, który odpadł, usuwa się w aplikacji jak każdego (zwalnia miejsce).
5. **Przed pierwszym testerem**: strona `/sms-logs` na serwerze wyłączona (pokazuje kody każdemu), a zgodnie z
   [plan.md](plan.md) (sekcja 19, punkt 3) wdrażanie tylko na Twoje polecenie zamiast automatu z `main` i kopia bazy
   poza serwerem. Popsute logowanie w środku testu przerywa 14 dni, których wymaga Google.
6. **Przed publikacją dla wszystkich** usuń `TESTERS_LOCATION_ID` z `.env` (każde polecenie `manage.py` ostrzega
   `accounts.W003`, dopóki jest ustawione). Testerzy zostają w swojej firmie testowej z tym, co w niej zrobili; kto
   chce, usuwa konto w „Twoje dane” → „Usuń konto”, a firmę testerów usuniesz w panelu admina.

#### Konto dla recenzentów

Apple i Google sprawdzają aplikację na koncie, które podajesz w formularzu, i nie dostaną SMS-a. Dlatego jeden numer
loguje się stałym kodem bez SMS-a i widzi tylko firmę przykładową „Piekarnia Przykładowa” (wymyśleni ludzie, grafik
na ten miesiąc, dyspozycje na następny, oddana zmiana do decyzji; `apps/core/review_data.py`).

1. W `.env` serwera `REVIEW_LOGIN_PHONE` (numer, który nie pracuje w żadnej firmie w Grafikomacie, np. Twój zapasowy;
   SMS-ów i tak nie dostaje) i `REVIEW_LOGIN_CODE` (6 cyfr), potem `deploy/update.sh`.
2. `docker compose exec api python manage.py review_account` tworzy firmę przykładową i konto (Alicja Nowicka,
   kierowniczka, która też pracuje na zmianach) i wypisuje gotowy tekst do formularzy po angielsku.
3. App Store Connect → aplikacja → App Review Information → Sign-in required: numer i kod (pole „User name” = numer,
   „Password” = kod), a w „Notes” notatki z `mobile/store/listing.md` (mówią też o zgodzie na asystenta i usuwaniu
   konta). Konsola Play → Treść aplikacji → Dostęp do aplikacji: numer, kod i tekst z punktu 2.
4. **Przed każdym wysłaniem do sklepu** `review_account --reset`: buduje firmę od nowa z bieżącymi datami (grafik na
   bieżący miesiąc). Także wtedy, gdy recenzent usunął konto (to częsty punkt przeglądu Apple): numer jest wtedy
   wolny i bez `--reset` logowanie odpowie „Nie znamy tego numeru”. `--delete` usuwa firmę i konto.

### Co sprawdzić na prawdziwych telefonach

- Logowanie: na Androidzie systemowe okno „Zezwól na odczyt wiadomości” po SMS-ie i wpisany kod; na iPhonie kod nad
  klawiaturą. Wpisanie ręczne.
- Zamknięcie aplikacji (usunięcie z ostatnich) i ponowne uruchomienie: nadal zalogowany.
- Pytanie o zgodę na powiadomienia po zalogowaniu (Android 13+, iOS).
- Scenariusz: pracownik A oddaje zmianę → pracownik B dostaje push przy zamkniętej aplikacji → dotknięcie otwiera
  „Zmiany do wzięcia” z obrysowaną zmianą → „Weź zmianę” → kierownik dostaje push → dotknięcie otwiera „Oddane
  zmiany” z tą zmianą → „Zatwierdź” → B dostaje push, dotknięcie otwiera tę zmianę w „Mój grafik”.
- „Wyloguj” → kolejne powiadomienia nie przychodzą na ten telefon. „Wyloguj” w trybie samolotowym → komunikat
  „Sesja trwa dalej” i nadal zalogowany po restarcie.
- iPhone: dotknięcie powiadomienia przy całkiem zamkniętej aplikacji otwiera właściwą zmianę (dotknięcie przekazuje
  `SceneDelegate`), i tylko raz.
- „Pobierz CSV” w „Godzinach” otwiera „Udostępnij”; plik otwarty w Excelu ma poprawne polskie litery.
- Wycięcie ekranu (notch), pasek stanu i dolny pasek nawigacji nie zasłaniają przycisków.
- iPad: obrót ekranu, podzielony ekran z inną aplikacją (Split View, Slide Over) i klawiatura zewnętrzna; treść w
  kolumnie na środku, nic nie ucieka za krawędź.
- Ikona na ekranie głównym (Android: w kilku kształtach launchera, także okrągła) i ekran startowy: kolor papieru
  ze znakiem, bez białego ani czarnego błysku, także przy ciemnym motywie telefonu.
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

## Publikacja

1. Karta sklepu: teksty po polsku do wklejenia (nazwa, podtytuł, opisy, słowa kluczowe, notatki dla recenzenta po
   angielsku, kategorie, wiek) są w [`mobile/store/listing.md`](../mobile/store/listing.md); limity znaków sprawdza
   `python3 tool/store_lengths.py` w `mobile/`. Zrzuty ekranu (iPhone 6,9" 1320×2868, iPad 13" 2064×2752, Android
   telefon) robi `tool/tour.py`. Google Play: ikona 512 px (`mobile/store/google-play-icon-512.png`) i grafika
   promocyjna 1024×500 (`mobile/store/google-play-feature.jpg`, `node tool/store_graphic.mjs`).
2. Adres polityki prywatności (oba sklepy): `https://grafikomat.app/prywatnosc`; dla Google Play adres strony o
   usuwaniu konta: `https://grafikomat.app/usuwanie-konta` (kroki w aplikacji i bez niej, co znika, a co zostaje).
3. Dane logowania dla recenzentów (wyżej, „Konto dla recenzentów”), kwestionariusz treści (IARC w Google Play),
   grupa docelowa 18+.
4. iOS: App Store Connect → wybór kompilacji z TestFlight → Submit for Review. Android: z testów do Produkcji
   (najlepiej stopniowo, np. 20%).
5. Android przez API (bez wgrywania w przeglądarce, plik ma ponad 50 MB): `python3 tool/play_upload.py --aab
   build/app/outputs/bundle/release/app-release.aab --track alpha --notes "…"` zapisuje wersję roboczą na teście
   zamkniętym, `--send` od razu wysyła ją do sprawdzenia, `--check` tylko sprawdza dostęp. Klucz to konto usługi
   `play-publisher@` z projektu Google Cloud „Grafikomat” (ten sam co Firebase), dodane w Play Console → Użytkownicy
   i uprawnienia z prawem do wersji testowych; plik JSON leży poza repozytorium (`~/grafikomat-keys/`,
   albo `GRAFIKOMAT_PLAY_KEY`).

## Zanim aplikacje trafią do sklepów (otwarte)

- **Polityka prywatności** i strona o usuwaniu konta są od 30.11.2026 (wyżej, „Prywatność”); tekst warto dać do
  przeczytania prawnikowi przed publikacją dla wszystkich.
- **Zgoda na asystenta** jest od 30.11.2026 (wyżej, „Prywatność”).
- **Konto dla recenzentów** i **bramka SMS** są od 30.11.2026 (`REVIEW_LOGIN_*`, `SzybkiSmsSender`, sekcja „Lokal
  testerów”); trzeba je tylko ustawić w `.env` serwera. Dla podpowiedzi kodu na Androidzie SMS musi przyjść od
  nadawcy spoza kontaktów (tak działa każda bramka). Strona `/sms-logs` na serwerze (spoza repozytorium) pokazuje
  kody każdemu: wyłącz ją, zanim aplikację dostanie ktoś obcy.
- **Domena serwera**: serwer działa pod `https://grafikomat.app`. Każdą kompilację budujemy z
  `API_ORIGIN=https://grafikomat.app` i tylko takie wysyłamy do sklepów. Kompilacja wysłana do recenzji Apple przed
  1.12.2026 łączy się jeszcze ze starym adresem sslip.io, więc serwer obsługuje go tymczasowo, aż zastąpi ją nowa
  kompilacja (`docs/deploy.md`, „Produkcja: grafikomat.app”).
- **Wytyczna Apple 4.2** (minimalna funkcjonalność): aplikacja na tym samym kodzie co strona może zostać uznana za
  „stronę w ramce”. Dlatego do sklepów idzie natywna aplikacja we Flutterze (`mobile/`), nie aplikacja z Capacitora.
- **Wytyczna Apple 3.1.3(c)**: Grafikomat sprzedajemy firmom dla ich pracowników, poza aplikacją. Aplikacja nie
  pokazuje cen, „Dostępu” ani linków do zakupu (dlatego „Dostęp” nie otwiera się z aplikacji); notatki dla
  recenzenta to mówią.
