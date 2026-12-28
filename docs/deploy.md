# Wdrożenie na serwer VPS

Cały Grafikomat (baza, API, worker, generator, Caddy z frontendem) działa na jednym serwerze z Dockerem.
Wystarczy mały VPS: 2 rdzenie i 4 GB RAM, Debian 12/13 albo Ubuntu 24.04, z własnym adresem IPv4.

W przykładach `ADRES` to adres IP serwera, a `PORT` to port SSH podany przez dostawcę (zwykle 22).
Haseł i kluczy nie zapisujemy w repozytorium ani w tym pliku.

## 1. Pierwsze uruchomienie

Zaloguj się na serwer i wklej jedno polecenie:

```bash
ssh -p PORT root@ADRES
curl -fsSL https://raw.githubusercontent.com/pibuxd/smart-schedule/main/deploy/setup-server.sh | sh
```

Skrypt `deploy/setup-server.sh`:

1. instaluje Dockera i gita, dodaje 2 GB pamięci wymiany, jeśli serwer jej nie ma,
2. pobiera kod do `/opt/grafikomat`,
3. tworzy `/opt/grafikomat/.env` z `.env.production.example`; `DJANGO_SECRET_KEY` i hasło bazy losuje na serwerze
   i nigdzie ich nie wysyła,
4. buduje i uruchamia kontenery (`docker-compose.yml` + `docker-compose.prod.yml`: porty 80 i 443, baza niewidoczna z zewnątrz),
5. ustawia codzienną kopię bazy o 03:15.

Na końcu wypisuje adres aplikacji. Pierwsze budowanie trwa kilka minut. Skrypt można uruchomić ponownie:
istniejącego `.env` i bazy nie rusza.

### Adres i HTTPS

Logowanie działa tylko przez HTTPS (ciasteczko sesji jest wysyłane wyłącznie szyfrowanym połączeniem).

- Bez własnej domeny skrypt używa darmowej nazwy `<adres-ip-z-myślnikami>.sslip.io`, która wskazuje na adres serwera.
  Caddy sam pobiera dla niej certyfikat. To rozwiązanie na start i na testy: nazwa jest brzydka, a wydanie certyfikatu
  może się czasem opóźnić, bo z tej samej usługi korzysta wiele osób.
- Z własną domeną: ustaw u rejestratora rekord `A` domeny na adres serwera, poczekaj, aż zacznie działać
  (`ping twoja-domena.pl` pokazuje adres serwera), i podaj ją skryptowi:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/pibuxd/smart-schedule/main/deploy/setup-server.sh | sh -s -- twoja-domena.pl
  ```

  Jeśli aplikacja już działa pod nazwą sslip.io, zmień w `/opt/grafikomat/.env` trzy wartości
  (`SITE_ADDRESS`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`) i uruchom `docker compose up -d`.

#### Kilka adresów naraz

Serwer może odpowiadać pod kilkoma adresami. W `SITE_ADDRESS` rozdziel je przecinkiem i spacją. Caddy odrzuca zapis
`a,b` bez spacji. `DJANGO_ALLOWED_HOSTS` i `DJANGO_CSRF_TRUSTED_ORIGINS` muszą wymieniać wszystkie te adresy, a w CSRF
każdy zaczyna się od `https://`. Każdy adres potrzebuje u rejestratora rekordu `A` na adres serwera, bo Caddy
pobiera certyfikat dla każdego z nich osobno.

#### Produkcja: grafikomat.app

Grafikomat działa pod `https://grafikomat.app` (od 1.12.2026) i tylko tego adresu używamy: w aplikacjach, w sklepach,
w dokumentacji. `www.grafikomat.app` przekierowuje na domenę główną. Robi to plik tylko z serwera
`deploy/local/www-redirect.caddy`:

```
@www host www.grafikomat.app
redir @www https://grafikomat.app{uri} permanent
```

Tymczasowo serwer obsługuje też stary adres `31-3-218-37.sslip.io`, bo kompilacja aplikacji wysłana do recenzji Apple
przed 1.12.2026 ma go wpisanego na stałe (`API_ORIGIN`, `docs/mobile.md`). Nie wyłączaj go, dopóki ta kompilacja jest
w sklepie albo w recenzji. Do tego czasu `.env` na serwerze ma:

```bash
SITE_ADDRESS=grafikomat.app, www.grafikomat.app, 31-3-218-37.sslip.io
DJANGO_ALLOWED_HOSTS=grafikomat.app,www.grafikomat.app,31-3-218-37.sslip.io,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://grafikomat.app,https://www.grafikomat.app,https://31-3-218-37.sslip.io
```

Gdy zastąpi ją nowa kompilacja z `API_ORIGIN=https://grafikomat.app`, usuń stary adres z tych trzech wartości:

```bash
SITE_ADDRESS=grafikomat.app, www.grafikomat.app
DJANGO_ALLOWED_HOSTS=grafikomat.app,www.grafikomat.app,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://grafikomat.app,https://www.grafikomat.app
```

Po zmianie `.env` uruchom `docker compose up -d` (kontenery wstaną z nowymi adresami). Po zmianie samego pliku
w `deploy/local/` wystarczy `docker compose restart caddy`.

## 2. Pierwsze logowanie

Wszystkie polecenia z katalogu `/opt/grafikomat`.

```bash
docker compose exec api python manage.py createsuperuser     # konto do panelu /api/admin/ (login = numer telefonu)
docker compose exec api python manage.py seed_demo           # opcjonalnie: dane przykładowe (4 piekarnie i kawiarnia)
docker compose exec api python manage.py seed_test_data --reset  # opcjonalnie: 3 firmy testowe do testów ręcznych
```

Przed uruchomieniem produkcji ustaw w `.env` backend `apps.accounts.sms.SzybkiSmsSender` i token
`SZYBKISMS_TOKEN`. Po pierwszym utworzeniu pliku uruchom instalator ponownie. Produkcja odrzuca wysyłanie
kodów do logu. Instalacja wykorzystująca odczyt logów do dostarczania SMS wymaga przejścia na bramkę przed aktualizacją.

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

Po zmianie `.env` uruchom `docker compose up -d` (kontenery `api`, `worker` i `solver` wstaną z nowym kluczem).
Czy działa: napisz do asystenta i sprawdź log workera. Każda odpowiedź zostawia jedną linię z czasem, modelem,
dostawcą i kosztem:

```bash
docker compose logs assistant --since 10m | grep "assistant "
```

Błąd `status 401` znaczy zły klucz, `status 402` brak środków na koncie OpenRouter. Limit wydatków ustawisz przy
kluczu na openrouter.ai/keys. Produkcja wysyła zapytania przez OpenRouter wyłącznie do dostawców deklarujących
zerową retencję (ZDR). Bez zgodnej trasy odczyt kończy się błędem. Bezpośrednie API Anthropic działa w trybie deweloperskim.

Kody na darmowy dostęp dla firm tworzy się w panelu administratora: Kody dostępu → Dodaj.

## 3. Aktualizacja

Serwer aktualizuje się sam. Co 5 minut `deploy/auto-update.sh` (cron `/etc/cron.d/grafikomat-auto-update`) sprawdza,
czy na gałęzi `main` w GitHubie jest nowy kod. Jeśli jest, uruchamia `deploy/update.sh`: kopia bazy, pobranie kodu,
przebudowanie kontenerów i ponowne uruchomienie (migracje bazy wykonują się przy starcie API). Nowa wersja działa
zwykle do 10 minut po merge'u, a z `DEPLOY_WINDOW` (niżej) po najbliższej nocy. Strona działa cały czas, a zapytania do
API czekają na start nowej wersji (kilkanaście sekund, najwyżej 60; `lb_try_duration` w `deploy/Caddyfile`), zamiast
dostać błąd.

- Przy mniej niż 4 GB RAM budowanie trwa dłużej, a nowe API może wstawać kilka minut (14.12.2026, 1,4 GB: kwadrans
  budowania i ponad 2 minuty startu). Gdy trwa to ponad minutę, strona i aplikacje dostają błąd 502 i piszą
  „To błąd po naszej stronie”. `update.sh` uruchamia najpierw samo API, a worker, asystenta, solver i Caddy dopiero,
  gdy ono odpowiada, żeby nie zostały wyłączone.
- Co się działo: `tail -n 50 /var/log/grafikomat-update.log`.
- Jeśli wdrożenie się nie uda (także wtedy, gdy API nie wstanie po aktualizacji), automat próbuje jeszcze raz
  po 5 minutach. Po drugiej porażce zostawia tę wersję i czeka na następny commit (poprawkę). W logu jest wtedy
  wpis `UPDATE FAILED`; zajrzyj: `cd /opt/grafikomat && docker compose ps`.
- Powiadomienie o nieudanym wdrożeniu (opcjonalne): wpisz w `/opt/grafikomat/.env` adres w `DEPLOY_ALERT_URL`.
  Po drugiej porażce serwer wysyła tam krótką wiadomość (HTTP POST). Najprościej: darmowa aplikacja ntfy na telefonie
  i własny, trudny do zgadnięcia temat, np. `DEPLOY_ALERT_URL=https://ntfy.sh/grafikomat-<losowe-znaki>`.
  Bez tego ślad zostaje tylko w logu. Pod ten sam adres przychodzi wiadomość, gdy nie uda się kopia bazy
  i gdy OpenRouter odmawia asystentowi (brak środków, zły klucz, limit klucza), najwyżej raz na 6 godzin. Po wpisaniu
  adresu uruchom `docker compose up -d`, bo asystent czyta go przy starcie. Sprawdzenie, czy wiadomości dochodzą:
  `docker compose exec api python manage.py shell -c "from apps.core.alerts import alert; print(alert('test', 'Test'))"`.
- Wdrożenia tylko w nocy (zalecane, odkąd z aplikacji korzystają prawdziwi ludzie): `DEPLOY_WINDOW=3-4` w `.env`
  (tak jest na grafikomat.app od 26.12.2026). Automat zaczyna wtedy wdrożenie tylko między 3:00 a 3:59 czasu serwera
  (`timedatectl`), bo druga liczba to godzina, od której już nie wdraża. Pilną poprawkę wdróż ręcznie.
- Ręcznie, bez czekania: `/opt/grafikomat/deploy/update.sh`. Po merge'u testy na `main` lecą jeszcze raz (zwykle kilka
  minut) i dopóki nie są zielone, skrypt niczego nie wdraża. Pisze wtedy dlaczego (testy jeszcze nie ruszyły, trwają,
  nie przeszły albo GitHub nie odpowiada) i podaje link do nich; uruchom go ponownie, gdy będą zielone. Automat zapisuje
  ten sam powód w logu.
- Wyłączenie automatu: `rm /etc/cron.d/grafikomat-auto-update`. Ponowne włączenie: uruchom jeszcze raz polecenie z punktu 1.
- Nie zmieniaj na serwerze plików śledzonych w repo (np. `deploy/Caddyfile`): `git pull` zatrzyma się na nich i automat
  przestanie wdrażać. Dodatki tylko dla tego serwera (np. własna strona) wpisz w pliku `deploy/local/<nazwa>.caddy`
  (folder poza repo, opis w `deploy/local/README.md`), potem `docker compose restart caddy`.
- Na serwerze, który powstał przed dodaniem automatu, wystarczy raz uruchomić polecenie z punktu 1 (niczego nie kasuje).

Uwaga: bez `DEPLOY_WINDOW` każdy merge do `main` trafia od razu na działający serwis, o dowolnej porze, z krótkim
oczekiwaniem na restart. Bramka SMS działa, a aplikacja jest publiczna w Google Play (24.12.2026), więc wdrażaj w nocy (`DEPLOY_WINDOW`)
albo przełącz serwer na osobną gałąź wydań (`git -C /opt/grafikomat switch <gałąź>`; automat śledzi gałąź, na której
jest serwer). Razem z tym: kopia bazy poza serwerem (sekcja 4).

## 4. Kopie zapasowe

- Klucze powiadomień push dla aplikacji iOS i Android (`docs/mobile.md`) leżą w `secrets/` w katalogu aplikacji na
  serwerze (poza repozytorium, nie ma ich w zrzucie bazy). Trzymaj ich kopię w menedżerze haseł.

- `deploy/backup.sh` zapisuje zrzut bazy do `/var/backups/grafikomat` i usuwa go, zanim skończy 14 dni. Uruchamia go cron
  codziennie o 03:15 (`/etc/cron.d/grafikomat-backup`), wynik jest w `/var/log/grafikomat-backup.log`. Przed każdym
  wdrożeniem robi to też `deploy/update.sh`.
- Nocna kopia idzie potem zaszyfrowana do Cloudflare R2, gdy w `.env` są ustawienia `BACKUP_*` (niżej). Gdy wysyłka się nie
  uda, kopia na serwerze zostaje, a na `DEPLOY_ALERT_URL` przychodzi wiadomość.
- W zrzucie nie ma pliku `.env` ani katalogu `secrets/`. Klucze, których nie da się wygenerować od nowa (SMS, OpenRouter,
  push, R2), trzymaj w menedżerze haseł.

### Kopia poza serwerem (Cloudflare R2)

Decyzja Piotra z 25.12.2026. Do 10 GB jest za darmo. Są trzy klucze, żaden nie trafia do repozytorium ani na czat:

| Klucz | Gdzie jest | Co umie |
|---|---|---|
| R2 (Access Key ID i Secret) | `.env` na serwerze | dodaje i czyta pliki w jednym buckecie |
| publiczny `age1…` | `.env` na serwerze | tylko szyfruje, nie jest tajny |
| prywatny `AGE-SECRET-KEY-…` | menedżer haseł i drugie miejsce, **nigdy na serwerze** | odczytuje kopie; bez niego przepadają |

R2 nie ma klucza, który umie tylko dodawać: „Object Read & Write” może też kasować. Dlatego kopii pilnuje reguła
bucketu (Bucket lock), której tym kluczem nie da się zmienić. Kto włamie się na serwer, nie skasuje i nie nadpisze kopii
z ostatnich 12 dni, a pobrane pliki są dla niego nieczytelne.

Ustawienie, raz:

1. Bucket w [Cloudflare → R2](https://dash.cloudflare.com/?to=/:account/r2/overview) z miejscem **European Union** (Specify
   jurisdiction; później nie da się tego zmienić). Adres ma wtedy w środku `.eu.r2.`. Publiczny dostęp zostaje wyłączony.
2. W buckecie **Settings**:
   - **Bucket lock rules → Add rule**: bez prefiksu, 12 dni;
   - **Object lifecycle rules → Add rule**: bez prefiksu, usuwanie po 13 dniach. Cloudflare kasuje w ciągu doby po
     terminie, więc kopia żyje najwyżej 14 dni, tak jak obiecuje polityka prywatności. Blokada musi być krótsza niż ten
     termin.
3. **R2 → Overview → API Tokens → Manage → Create Account API token**: uprawnienie **Object Read & Write**, tylko ten jeden
   bucket. Skopiuj Access Key ID i Secret Access Key, strona pokazuje je raz.
4. Na swoim komputerze (Mac): `brew install age`, potem `age-keygen -pq=false`. Linię `AGE-SECRET-KEY-…` zapisz w menedżerze
   haseł i w drugim miejscu, na przykład na wydruku. Linia `public key: age1…` idzie na serwer. Bez `-pq=false` nowe `age`
   (1.4) tworzy klucz `age1pq1…`, którego `age` z Debiana 13 (1.2.1) nie zna.
5. Na serwerze: `apt-get install -y age`, a w `/opt/grafikomat/.env`:

   ```bash
   BACKUP_AGE_RECIPIENT=age1...
   BACKUP_R2_URL=https://<konto>.eu.r2.cloudflarestorage.com/<bucket>
   BACKUP_R2_KEY_ID=...
   BACKUP_R2_SECRET=...
   ```

6. Sprawdzenie: `/opt/grafikomat/deploy/backup.sh`. Na końcu ma być `copied to Cloudflare R2`, a w buckecie plik `.sql.gz.age`.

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

```bash
cd /opt/grafikomat
docker compose ps                         # czy wszystko działa
docker compose logs -f api                # log API (także kody logowania)
docker compose logs -f caddy              # log serwera WWW (certyfikat HTTPS)
docker compose logs -f solver             # log generatora
docker compose restart api worker assistant solver
```

### Kontrole przy aktualizacji

Aktualizator wdraża dokładny SHA z pomyślnym zadaniem CI GitHuba dla danej gałęzi (zdarzenie push). Dla osobnej
gałęzi wdrożeniowej włącz dla niej CI. Publiczne API GitHuba musi być osiągalne z VPS. Weryfikacja obejmuje
publiczny adres HTTPS i wykonanie krótkiego zadania przez każdą kolejkę. Worker AI ma osobny proces.
Liczbę procesów HTTP ustawia `WEB_CONCURRENCY`. Dla małej maszyny zacznij od jednego i zmierz pamięć oraz
opóźnienia w czasie generowania grafiku. Każdy proces obsługuje naraz `WEB_THREADS` żądań (domyślnie 4), żeby jedno
czekające, na przykład na bramkę SMS, nie zatrzymało strony dla innych; każdy wątek ma swoje połączenie z bazą.

Na innej gałęzi niż `main` uruchom workflow CI ręcznie dla wybranej rewizji przed instalacją lub aktualizacją.
