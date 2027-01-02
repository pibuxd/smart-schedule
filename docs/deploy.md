# Wdrożenie na serwer VPS

Cały Grafikomat (strona, API, baza i procesy w tle) działa na jednym serwerze z Dockerem. Wystarczy mały VPS:
2 rdzenie i 4 GB RAM, Debian 12/13 albo Ubuntu 24.04, z własnym adresem IPv4.

| Chcę | Sekcja |
|---|---|
| postawić serwer od zera | [1](#1-pierwsze-uruchomienie), potem [2](#2-pierwsze-logowanie) i [5](#5-zabezpieczenie-dostępu-do-serwera) |
| wdrożyć nową wersję teraz albo sprawdzić, dlaczego nie weszła | [3](#3-aktualizacja) |
| ustawić albo przywrócić kopię bazy | [4](#4-kopie-zapasowe) |
| zobaczyć, co się dzieje na serwerze | [6](#6-przydatne-polecenia) |

W przykładach `ADRES` to adres IP serwera, a `PORT` to port SSH podany przez dostawcę (zwykle 22).
Haseł, kluczy i adresu serwera nie zapisujemy w repozytorium ani w tym pliku.

## 1. Pierwsze uruchomienie

Ustaw u rejestratora rekord `A` domeny na adres serwera i poczekaj, aż zacznie działać (`ping twoja-domena.pl` pokazuje
adres serwera). Potem zaloguj się na serwer i wklej:

```bash
ssh -p PORT root@ADRES
curl -fsSL https://raw.githubusercontent.com/pibuxd/smart-schedule/main/deploy/setup-server.sh | sh -s -- twoja-domena.pl
```

Za pierwszym razem skrypt zatrzyma się z prośbą o token bramki SMS, bo bez niej nikt się nie zaloguje. Wpisz go
w `/opt/grafikomat/.env` (`SZYBKISMS_TOKEN`, z panelu szybkisms.pl po włączeniu REST API) i uruchom to samo polecenie
jeszcze raz.

Skrypt `deploy/setup-server.sh`:

1. instaluje Dockera i potrzebne pakiety, dodaje 2 GB pamięci wymiany, jeśli serwer jej nie ma,
2. pobiera kod do `/opt/grafikomat`,
3. tworzy `/opt/grafikomat/.env` z `.env.production.example`; `DJANGO_SECRET_KEY` i hasło bazy losuje na serwerze
   i nigdzie ich nie wysyła,
4. sprawdza, czy ta wersja ma na GitHubie zielone testy,
5. buduje i uruchamia kontenery (`docker-compose.yml` + `docker-compose.prod.yml`: porty 80 i 443, baza niewidoczna
   z zewnątrz), a potem sprawdza publiczny adres i każdą kolejkę zadań,
6. ustawia codzienną kopię bazy o 03:15, codzienne przycinanie cache budowania o 04:43 i automatyczne wdrażanie nowych
   wersji (sekcja 3).

Pierwsze budowanie trwa kilka minut. Skrypt można uruchomić ponownie: istniejącego `.env` i bazy nie rusza.

### Adres i HTTPS

Logowanie działa tylko przez HTTPS (ciasteczko sesji jest wysyłane wyłącznie szyfrowanym połączeniem). Certyfikat
pobiera i odnawia Caddy.

- **Zmiana domeny**: popraw w `/opt/grafikomat/.env` trzy wartości (`SITE_ADDRESS`, `DJANGO_ALLOWED_HOSTS`,
  `DJANGO_CSRF_TRUSTED_ORIGINS`) i uruchom `docker compose up -d`. Aplikacje w sklepach mają adres serwera wpisany przy
  budowaniu (`API_ORIGIN`, [mobile.md](mobile.md)), więc stary adres musi działać, dopóki ktoś ma starą kompilację.
- **Kilka adresów naraz**: w `SITE_ADDRESS` rozdziel je przecinkiem i spacją (zapis `a,b` Caddy odrzuca), a główny wpisz
  jako pierwszy, bo to jego sprawdza wdrożenie. `DJANGO_ALLOWED_HOSTS` i `DJANGO_CSRF_TRUSTED_ORIGINS` wymieniają
  wszystkie, w CSRF każdy z `https://`. Każdy adres potrzebuje własnego rekordu `A`.
- **Bez domeny** (serwer do prób): pomiń ją w poleceniu, a skrypt użyje darmowej nazwy `<ip-z-myślnikami>.sslip.io`.

#### Produkcja: grafikomat.app

Grafikomat działa pod `https://grafikomat.app` (od 1.12.2026) i tylko tego adresu używamy: w aplikacjach, w sklepach
i w dokumentacji. Wyjątek to adres strony na kartach w sklepach: `www.grafikomat.app` (Piotr, 2.01.2027), dlatego
przekierowanie z niego na domenę główną musi działać. Robi to plik, który jest tylko na serwerze,
`deploy/local/www-redirect.caddy`:

```
@www host www.grafikomat.app
redir @www https://grafikomat.app{uri} permanent
```

Docelowe wartości w `.env`:

```bash
SITE_ADDRESS=grafikomat.app, www.grafikomat.app
DJANGO_ALLOWED_HOSTS=grafikomat.app,www.grafikomat.app,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://grafikomat.app,https://www.grafikomat.app
```

28.12.2026 serwer odpowiada jeszcze pod tymczasowym adresem sprzed 1.12.2026, bo miały go wpisane pierwsze kompilacje
aplikacji. W obu sklepach są już kompilacje z `https://grafikomat.app`, więc ten adres można usunąć z tych trzech
wartości. Kto ma jeszcze kompilację sprzed 1.12.2026, musi wtedy zaktualizować aplikację.

Po zmianie `.env` uruchom `docker compose up -d`. Po zmianie samego pliku w `deploy/local/` wystarczy
`docker compose restart caddy`.

## 2. Pierwsze logowanie

Wszystkie polecenia z katalogu `/opt/grafikomat`.

```bash
docker compose exec api python manage.py createsuperuser     # konto do panelu /api/admin/ (login = numer telefonu)
docker compose exec api python manage.py seed_demo           # opcjonalnie: dane przykładowe (4 piekarnie i kawiarnia)
docker compose exec api python manage.py seed_test_data --reset  # opcjonalnie: 3 firmy testowe do testów ręcznych
```

Kody logowania wysyła bramka szybkisms.pl (`SMS_BACKEND=apps.accounts.sms.SzybkiSmsSender` i `SZYBKISMS_TOKEN` w
`.env`). Produkcja nie wystartuje z wypisywaniem kodów do logu, więc w logach serwera kodów nie ma.

Kody na darmowy dostęp dla firm tworzy się w panelu administratora: Kody dostępu → Dodaj. Konto zespołu Grafikomatu,
które widzi wszystkie firmy i ustawia dostęp bez kodu, to osoba z zaznaczonym polem „zespół Grafikomatu” w tym samym
panelu.

### Asystent (OpenRouter)

Asystent działa, gdy w `/opt/grafikomat/.env` jest klucz OpenRouter (openrouter.ai/keys). Wystarczy jedna linia, model
(`deepseek/deepseek-v4.1-flash`) i głębokość myślenia (`low`) mają wartości domyślne:

```bash
OPENROUTER_API_KEY=sk-or-...        # klucz tylko w .env na serwerze, nigdy w repozytorium
# OPENROUTER_MODEL=deepseek/deepseek-v4.1-flash
# OPENROUTER_EFFORT=low
```

Saldo OpenRouter w panelu zespołu wymaga osobnego klucza, bo kluczowi asystenta OpenRouter go nie pokazuje. Na
openrouter.ai/settings/management-keys wybierz „New key”, w „Access level” zaznacz „Custom” i tylko „Billing: Read Only”
(ten klucz czyta saldo, ale niczego nie kupi ani nie zmieni). Potem dopisz go do `.env`:

```bash
OPENROUTER_BALANCE_KEY=sk-or-...
```

Po zmianie `.env` uruchom `docker compose up -d` (kontenery wstaną z nowym kluczem).
Czy działa: napisz do asystenta i sprawdź jego log. Każda odpowiedź zostawia jedną linię z czasem, modelem,
dostawcą i kosztem:

```bash
docker compose logs assistant --since 10m | grep "assistant "
```

Błąd `status 401` znaczy zły klucz, `status 402` brak środków na koncie OpenRouter. Limit wydatków ustawisz przy kluczu
na openrouter.ai/keys. Produkcja wysyła zapytania przez OpenRouter wyłącznie do dostawców deklarujących zerową retencję
(ZDR). Bez zgodnej trasy odczyt kończy się błędem. Bezpośrednie API Anthropic działa tylko z `DJANGO_DEBUG=1`, więc na
serwerze klucz `ANTHROPIC_API_KEY` nic nie daje.

`.env.production.example` włącza limity pisania do asystenta: 400 wiadomości kierowników firmy na miesiąc
(`ASSISTANT_COMMANDS_MONTHLY_LIMIT`) i 40 wiadomości pracownika na dzień (`ASSISTANT_MESSAGES_PER_DAY`). `0` = bez
limitu.

## 3. Aktualizacja

**W skrócie:** to, co trafi na `main` i ma zielone testy, wchodzi samo. Na grafikomat.app dzieje się to w nocy, między
3:00 a 3:59. Bez czekania na noc wdraża `/opt/grafikomat/deploy/update.sh`: sam poczeka na testy i zacznie, gdy przejdą.

Serwer aktualizuje się sam. Co 5 minut `deploy/auto-update.sh` (cron `/etc/cron.d/grafikomat-auto-update`) sprawdza, czy
na gałęzi `main` w GitHubie jest nowy kod z zielonymi testami. Jeśli jest, uruchamia `deploy/update.sh`: kopia bazy,
pobranie kodu, przebudowanie kontenerów i ponowne uruchomienie (migracje bazy wykonują się przy starcie API). Nowa
wersja działa po kilkunastu minutach od merge'u, a z `DEPLOY_WINDOW` (niżej) po najbliższej nocy. Strona działa cały
czas, a zapytania do API czekają na start nowej wersji (kilkanaście sekund, najwyżej 60; `lb_try_duration` w
`deploy/Caddyfile`), zamiast dostać błąd.

- Przy mniej niż 4 GB RAM budowanie trwa dłużej, a nowe API może wstawać kilka minut (14.12.2026, 1,4 GB: kwadrans
  budowania i ponad 2 minuty startu). Gdy trwa to ponad minutę, strona i aplikacje dostają błąd 502 i piszą
  „To błąd po stronie Grafikomatu”. `update.sh` uruchamia najpierw samo API, a worker, asystenta, solver i Caddy dopiero,
  gdy ono odpowiada, żeby nie zostały wyłączone.
- Po udanym wdrożeniu `update.sh` usuwa stare obrazy. Cache budowania przycina do 3 GB (warstwy obecnych obrazów się w
  to nie wliczają) na końcu każdego wdrożenia, które zaczęło budować, także nieudanego; kod wyjścia skryptu zostaje
  ten sam. Poza wdrożeniami robi to cron codziennie o 04:43 (`/etc/cron.d/grafikomat-build-cache`), pod tą samą blokadą
  co wdrożenie, więc nigdy w trakcie budowania. Minuta nie dzieli się przez 5, bo wtedy blokadę bierze na chwilę
  `auto-update.sh`. Jedno i drugie usuwa tylko cache: obrazy, kontenery i wolumeny zostają. Ile zajmuje:
  `docker system df`. Na serwerze postawionym wcześniej plik crona trzeba utworzyć raz ręcznie (wiersz jest w
  `deploy/setup-server.sh`); wyłączenie: `rm /etc/cron.d/grafikomat-build-cache`.
- Co się działo, także dlaczego coś nie weszło: `tail -n 50 /var/log/grafikomat-update.log`.
- Jeśli wdrożenie się nie uda (także wtedy, gdy API nie wstanie po aktualizacji), automat próbuje jeszcze raz
  po 5 minutach. Po drugiej porażce zostawia tę wersję i czeka na następny commit (poprawkę). W logu jest wtedy
  wpis `UPDATE FAILED`; zajrzyj: `cd /opt/grafikomat && docker compose ps`.
- Powiadomienie o nieudanym wdrożeniu (opcjonalne): wpisz w `/opt/grafikomat/.env` adres w `DEPLOY_ALERT_URL`. Po
  drugiej porażce serwer wysyła tam krótką wiadomość (HTTP POST). Najprościej: darmowa aplikacja ntfy na telefonie i
  własny, trudny do zgadnięcia temat, np. `DEPLOY_ALERT_URL=https://ntfy.sh/grafikomat-<losowe-znaki>`. Bez tego ślad
  zostaje tylko w logu. Pod ten sam adres przychodzi wiadomość, gdy nie uda się kopia bazy i gdy OpenRouter odmawia
  asystentowi (brak środków, zły klucz, limit klucza), najwyżej raz na 6 godzin. Po wpisaniu adresu uruchom `docker
  compose up -d`, bo asystent czyta go przy starcie. Sprawdzenie, czy wiadomości dochodzą: `docker compose exec api
  python manage.py shell -c "from apps.core.alerts import alert; print(alert('test', 'Test'))"`.
- Wdrożenia tylko w nocy (zalecane, odkąd z aplikacji korzystają prawdziwi ludzie): `DEPLOY_WINDOW=3-4` w `.env` (tak
  jest na grafikomat.app od 26.12.2026). Automat zaczyna wtedy wdrożenie tylko między 3:00 a 3:59 czasu serwera
  (`timedatectl`), bo druga liczba to godzina, od której już nie wdraża. Pilną poprawkę wdróż ręcznie. Bez tego
  ustawienia każdy merge do `main` trafia na działający serwis od razu, o dowolnej porze.
- Ręcznie, bez czekania na noc: `/opt/grafikomat/deploy/update.sh`, także zaraz po merge'u. Testy na `main` lecą wtedy
  jeszcze raz (około 9 minut), a skrypt pyta o nie GitHuba co minutę i zaczyna wdrożenie, gdy przejdą. Wdraża wersję,
  która była na `main`, gdy go uruchomiono; to, co dojdzie później, wymaga kolejnego uruchomienia albo wejdzie w nocy.
  Czeka tylko na testy w toku, najwyżej 40 minut (5, gdy w ogóle nie ruszyły). Gdy testy nie przeszły, zostały przerwane
  albo GitHub nie odpowiada trzy razy z rzędu, kończy, pisze dlaczego i niczego nie wdraża. Ctrl+C w czasie czekania też
  niczego nie zmienia. Automat nie czeka, tylko sprawdza testy przy każdym uruchomieniu i zapisuje powód w logu; gdy
  działa `update.sh`, także gdy dopiero czeka, automat nic nie robi.
- To samo w tle: `/opt/grafikomat/deploy/update-background.sh`. Po 5 sekundach pokazuje, na co czeka (albo dlaczego nie
  ruszył), i można zamknąć terminal i komputer. Wynik: `tail -n 50 /var/log/grafikomat-update.log`. Gdy inna
  aktualizacja trwa albo czeka na testy, drugiej nie zaczyna.
- Wyłączenie automatu: `rm /etc/cron.d/grafikomat-auto-update`. Ponowne włączenie: uruchom jeszcze raz polecenie z
  punktu 1.
- Nie zmieniaj na serwerze plików śledzonych w repo (np. `deploy/Caddyfile`): `git pull` zatrzyma się na nich i automat
  przestanie wdrażać. Dodatki tylko dla tego serwera (np. własna strona) wpisz w pliku `deploy/local/<nazwa>.caddy`
  (folder poza repo, opis w `deploy/local/README.md`), potem `docker compose restart caddy`.

### Co sprawdza wdrożenie

Skrypt wdraża dokładnie tę rewizję, której testy (workflow `ci.yml`) przeszły na danej gałęzi, dlatego serwer musi mieć
dostęp do publicznego API GitHuba. Nowe ustawienia sprawdza (`manage.py check`), zanim wyłączy stare kontenery, a po
starcie odpytuje publiczny adres HTTPS i zleca po jednym krótkim zadaniu każdej kolejce (`default`, `assistant`,
`solver`).

Serwer może śledzić inną gałąź niż `main` (`git -C /opt/grafikomat switch <gałąź>`; automat bierze gałąź, na której jest
serwer). CI rusza samo tylko dla `main` i pull requestów, więc na innej gałęzi uruchom je ręcznie (Actions → CI →
Run workflow).

### Ile procesów

Liczbę procesów HTTP ustawia `WEB_CONCURRENCY`. Na małej maszynie zacznij od jednego i zmierz pamięć oraz opóźnienia
w czasie układania grafiku. Każdy proces obsługuje naraz `WEB_THREADS` żądań (domyślnie 4), żeby jedno czekające, na
przykład na bramkę SMS, nie zatrzymało strony dla innych; każdy wątek ma swoje połączenie z bazą.

### Pamięć

Najwięcej pamięci bierze układanie grafiku. Po każdym układaniu worker `solver` oddaje ją systemowi
(`apps/core/memory.py`). Pomiar z 31.12.2026 na zmyślonych danych (jeden rdzeń, `SOLVER_WORKERS=2`, okres 28 dni):

| Lokal | Najwięcej w trakcie | Po układaniu | Przed tą zmianą po układaniu |
|---|---|---|---|
| 16 osób | 283–310 MB | 223–237 MB | 286–327 MB |
| 20 osób | 318 MB | 236 MB | 324–325 MB |
| 60 osób | 548–579 MB (wcześniej 602–640 MB) | 240–245 MB | 458–531 MB |

Zaraz po starcie proces ma ok. 140 MB. Każdy z pozostałych procesów Pythona (HTTP, `worker`, `assistant`) zajmuje
ok. 170–190 MB i nie rośnie z liczbą zapytań.

Są dwa limity, oba w `.env`:

- `SOLVER_MEMORY_LIMIT_MB` (domyślnie 900, 0 wyłącza): program sprawdza pamięć co sekundę i powyżej limitu przerywa
  układanie. Kierownik widzi, że zabrakło pamięci, a wiadomość idzie też na `DEPLOY_ALERT_URL`. Limit dotyczy całego
  procesu, więc przy `SOLVER_CONCURRENCY=2` dzielą go dwa grafiki. Więcej wątków to więcej pamięci: przy `SOLVER_WORKERS=8`
  na czterech rdzeniach lokal z 60 osobami potrzebował 1226 MB, więc limit 900 pasuje do `SOLVER_WORKERS=2`.
- `SOLVER_CONTAINER_MEMORY` (domyślnie `1300m`): limit Dockera na wypadek, gdyby pamięć urosła szybciej. Docker zatrzymuje
  wtedy tylko kontener `solver` i uruchamia go od nowa, a grafik po 10–20 minutach dostaje „Układanie grafiku zostało
  przerwane”. Ma być wyraźnie większy od pierwszego limitu.

Gdy pamięci ubywa, sprawdź najpierw, kto ją bierze: `docker stats --no-stream`, `free -m`, a po nagłym restarcie
kontenera `dmesg -T | grep -i oom`. Wdrożenie buduje obrazy na tym samym serwerze, więc wtedy pamięci też brakuje najłatwiej.

## 4. Kopie zapasowe

- `deploy/backup.sh` zapisuje zrzut bazy do `/var/backups/grafikomat` i usuwa go, zanim skończy 14 dni. Uruchamia go
  cron codziennie o 03:15 (`/etc/cron.d/grafikomat-backup`), wynik jest w `/var/log/grafikomat-backup.log`. Przed każdym
  wdrożeniem robi to też `deploy/update.sh`.
- Nocna kopia idzie potem zaszyfrowana do Cloudflare R2, gdy w `.env` są ustawienia `BACKUP_*` (niżej). Gdy wysyłka się
  nie uda, kopia na serwerze zostaje, a na `DEPLOY_ALERT_URL` przychodzi wiadomość.
- W zrzucie nie ma pliku `.env` ani katalogu `secrets/` (klucze powiadomień push, [mobile.md](mobile.md)). Klucze,
  których nie da się wygenerować od nowa (SMS, OpenRouter, push, R2), trzymaj w menedżerze haseł.

### Kopia poza serwerem (Cloudflare R2)

Decyzja Piotra z 25.12.2026, na grafikomat.app działa od 26.12. Do 10 GB jest za darmo. Są trzy klucze, żaden nie trafia
do repozytorium ani na czat:

| Klucz | Gdzie jest | Co umie |
|---|---|---|
| R2 (Access Key ID i Secret) | `.env` na serwerze | dodaje i czyta pliki w jednym buckecie |
| publiczny `age1…` | `.env` na serwerze | tylko szyfruje, nie jest tajny |
| prywatny `AGE-SECRET-KEY-…` | menedżer haseł i drugie miejsce, **nigdy na serwerze** | odczytuje kopie; bez niego przepadają |

R2 nie ma klucza, który umie tylko dodawać: „Object Read & Write” może też kasować. Dlatego kopii pilnuje reguła
bucketu (Bucket lock), której tym kluczem nie da się zmienić. Kto włamie się na serwer, nie skasuje i nie nadpisze kopii
z ostatnich 12 dni, a pobrane pliki są dla niego nieczytelne.

Ustawienie, raz:

1. Bucket w [Cloudflare → R2](https://dash.cloudflare.com/?to=/:account/r2/overview) z miejscem **European Union**
   (Specify jurisdiction; później nie da się tego zmienić). Adres ma wtedy w środku `.eu.r2.`. Publiczny dostęp zostaje
   wyłączony.
2. W buckecie **Settings**:
   - **Bucket lock rules → Add rule**: bez prefiksu, 12 dni;
   - **Object lifecycle rules → Add rule**: bez prefiksu, usuwanie po 13 dniach. Cloudflare kasuje w ciągu doby po
     terminie, więc kopia żyje najwyżej 14 dni, tak jak obiecuje polityka prywatności. Blokada musi być krótsza niż ten
     termin.
3. **R2 → Overview → API Tokens → Manage → Create Account API token**: uprawnienie **Object Read & Write**, tylko ten
   jeden bucket. Skopiuj Access Key ID i Secret Access Key, strona pokazuje je raz.
4. Na swoim komputerze (Mac): `brew install age`, potem `age-keygen -pq=false`. Linię `AGE-SECRET-KEY-…` zapisz w
   menedżerze haseł i w drugim miejscu, na przykład na wydruku. Linia `public key: age1…` idzie na serwer. Bez
   `-pq=false` nowe `age` (1.4) tworzy klucz `age1pq1…`, którego `age` z Debiana 13 (1.2.1) nie zna.
5. Na serwerze, w `/opt/grafikomat/.env` (gdy brakuje programu `age`: `apt-get install -y age`):

   ```bash
   BACKUP_AGE_RECIPIENT=age1...
   BACKUP_R2_URL=https://<konto>.eu.r2.cloudflarestorage.com/<bucket>
   BACKUP_R2_KEY_ID=...
   BACKUP_R2_SECRET=...
   ```

6. Sprawdzenie: `/opt/grafikomat/deploy/backup.sh`. Na końcu ma być `copied to Cloudflare R2`, a w buckecie plik
   `.sql.gz.age`.

### Przywracanie

Kopię z R2 pobierz w panelu Cloudflare na swój komputer (bucket → plik → Download) i odszyfruj ją tam, nie na serwerze.
Na Macu skopiuj klucz prywatny z menedżera haseł do schowka i wklej:

```bash
pbpaste | age -d -i - <plik>.sql.gz.age > kopia.sql.gz
scp -P PORT kopia.sql.gz root@ADRES:/root/
```

Na innym systemie zamiast `pbpaste |` wpisz samo `age -d -i - …`, wklej klucz i naciśnij Ctrl+D. Kopia z samego serwera
(`/var/backups/grafikomat/<plik>.sql.gz`) nie jest zaszyfrowana, więc te dwa kroki pomijasz.

Przywrócenie na serwerze (zastępuje obecne dane; na nowym serwerze najpierw punkt 1):

```bash
cd /opt/grafikomat
docker compose stop api worker assistant solver
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
gunzip -c /root/kopia.sql.gz | docker compose exec -T db sh -c 'psql -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
docker compose up -d
rm /root/kopia.sql.gz
```

### Próba odtworzenia

Raz po ustawieniu, a potem co kilka miesięcy: odtwórz kopię z R2 do osobnej bazy. Prawdziwych danych to nie rusza.

```bash
cd /opt/grafikomat
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" proba'
gunzip -c /root/kopia.sql.gz | docker compose exec -T db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d proba' > /dev/null
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d proba -c "select (select count(*) from tenancy_company) as firmy, (select count(*) from accounts_user) as osoby, (select count(*) from scheduling_assignment) as przydzialy"'
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" proba'
rm /root/kopia.sql.gz
```

## 5. Zabezpieczenie dostępu do serwera

Hasło roota od dostawcy przychodzi mailem, więc zastąp je kluczem SSH.

Na swoim komputerze (klucz prywatny zostaje tylko u Ciebie):

```bash
ssh-keygen -t ed25519            # raz; zatwierdź domyślną ścieżkę i ustaw hasło do klucza
ssh-copy-id -p PORT root@ADRES   # wgrywa klucz publiczny, pyta ostatni raz o hasło roota
ssh -p PORT root@ADRES           # sprawdź, że wchodzisz już bez hasła roota
```

Dopiero gdy logowanie kluczem działa, wyłącz na serwerze logowanie hasłem i zmień hasło roota:

```bash
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n' > /etc/ssh/sshd_config.d/00-keys-only.conf
sshd -t && systemctl reload ssh
passwd
```

Nie zamykaj bieżącego połączenia, dopóki w drugim oknie nie sprawdzisz, że nowe logowanie kluczem działa.

## 6. Przydatne polecenia

Kontenery: `db` (Postgres), `api` (Django), `worker` (powiadomienia i porządki), `assistant` (wiadomości do asystenta),
`solver` (układanie grafików), `caddy` (strona, HTTPS).

```bash
cd /opt/grafikomat
docker compose ps                                         # czy wszystko działa
docker compose logs -f api                                # log API
docker compose logs -f caddy                              # log serwera WWW (certyfikat HTTPS)
docker compose logs -f solver                             # log układania grafików
docker compose logs assistant --since 10m | grep "assistant "   # odpowiedzi asystenta: czas, model, koszt
docker compose logs worker | grep push                    # powiadomienia push
docker compose exec api python manage.py check_queues     # czy każda kolejka wykonuje zadania
docker compose restart api worker assistant solver
tail -n 50 /var/log/grafikomat-update.log                 # wdrożenia
tail -n 20 /var/log/grafikomat-backup.log                 # kopie bazy
```
