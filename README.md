# Grafikomat

[![testy](https://img.shields.io/github/actions/workflow/status/pibuxd/smart-schedule/ci.yml?branch=main&label=testy)](https://github.com/pibuxd/smart-schedule/actions/workflows/ci.yml?query=branch%3Amain)
[![wersja](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2Fpibuxd%2Fsmart-schedule%2Fmain%2Fmobile%2Fpubspec.yaml&search=%5Eversion%3A%20%28%5B%5Cd.%5D%2B%29&replace=%241&flags=m&label=wersja)](mobile/pubspec.yaml)

Grafikomat układa grafiki pracy dla lokali zmianowych: piekarni, kawiarni, restauracji i hoteli. Pracownik zaznacza
w telefonie, kiedy może pracować, a kierownik jednym przyciskiem dostaje gotowy grafik, który poprawia i publikuje.

**Strona:** [grafikomat.app](https://grafikomat.app) · **iPhone i iPad:** [App Store](https://apps.apple.com/pl/app/grafikomat-grafik-pracy/id6841488892) · **Android:** [Google Play](https://play.google.com/store/apps/details?id=pl.grafikomat.app)

![Grafik lokalu w panelu kierownika](frontend/src/features/home/images/grafik.webp)

## Co robi

- **Pracownik** zaznacza dni w „Kiedy mogę”, pisze prośby zwykłymi słowami, widzi swoje zmiany, godziny i wypłatę,
  oddaje i bierze zmiany, zgłasza nadgodziny i dostaje powiadomienia na telefon.
- **Kierownik** ustawia lokal (stanowiska, zmiany, obsadę, stawki), zaprasza ludzi, układa zasady od najważniejszej,
  układa grafik, poprawia go z podpowiedziami na żywo, publikuje i zamyka godziny miesiąca plikiem CSV.
- **Generator** (OR-Tools CP-SAT) najpierw obsadza jak najwięcej zmian, potem godzi zasady kierownika z prośbami
  pracowników. Każdy wynik sprawdza osobny walidator.
- **Asystent** (model językowy) zamienia słowa na ustawienia i zmiany w grafiku, odpowiada na pytania. Sam nic nie
  zmienia: kierownik zatwierdza plan, a grafik zawsze układa generator.

## Uruchomienie

Potrzebny jest Docker z Docker Compose.

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api python manage.py seed_demo      # dane przykładowe: 4 piekarnie i kawiarnia
```

1. Otwórz http://localhost:8080 i wpisz jeden z numerów kierownika, które wypisała ostatnia komenda.
2. Kod logowania jest w logu, bo lokalnie SMS-y nie wychodzą: `docker compose logs api | grep "SMS to"`.
3. Wejdź w lokal, otwórz „Grafik”, naciśnij „Ułóż grafik”, a potem „Opublikuj”.

Asystent działa po wpisaniu `OPENROUTER_API_KEY` do `.env` ([openrouter.ai/keys](https://openrouter.ai/keys)). Bez klucza
działa cała reszta, a prośby pracowników czyta kierownik. Pozostałe ustawienia opisuje [.env.example](.env.example).

## Dokumentacja

| Plik | Co w nim jest |
|---|---|
| [docs/spec.md](docs/spec.md) | co Grafikomat robi i dlaczego tak: wymagania i decyzje |
| [docs/plan.md](docs/plan.md) | jak jest zbudowany: architektura, model danych, API, założenia |
| [docs/deploy.md](docs/deploy.md) | serwer: pierwsze uruchomienie, nowe wersje, kopie bazy, awarie |
| [docs/mobile.md](docs/mobile.md) | aplikacja na iPhone'a i Androida: budowanie, push, sklepy |
| [CLAUDE.md](CLAUDE.md) | komendy, testy i konwencje dla programistów |

Kod: `backend/` (Python, Django, Django Ninja, PostgreSQL), `frontend/` (TypeScript, React), `mobile/` (Flutter) i
`deploy/` (skrypty serwera). Testy i sprawdzenia, które musi przejść każda zmiana, są w [CLAUDE.md](CLAUDE.md), sekcja
„Commands”. Wersja u góry to numer aplikacji na telefon. Strona ma zawsze kod z gałęzi `main`.
