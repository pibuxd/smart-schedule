# Grafikomat: aplikacja na iPhone'a i Androida (Flutter)

Natywna aplikacja Grafikomatu. Rozmawia z tym samym API co strona, przez HTTPS. Pracownik robi w niej wszystko, kierownik
szybkie sprawy; grafik układa się na stronie.

- Co robi: [docs/spec.md](../docs/spec.md#aplikacje-na-iphonea-i-androida)
- Jak jest zbudowana: [docs/plan.md, sekcja 49](../docs/plan.md#s49)
- Uruchamianie, wersje, push i sklepy: [docs/mobile.md](../docs/mobile.md)
- Teksty kart w sklepach: [store/listing.md](store/listing.md)

```bash
cp config/example.json config/local.json      # raz; wpisz adres serwera w API_ORIGIN
flutter pub get
flutter run --dart-define-from-file=config/local.json
flutter analyze && flutter test
dart run swagger_parser                         # klient API z ../frontend/openapi.json po zmianie API
```

Katalog `web/` służy tylko do podglądu ekranów w przeglądarce (zrzuty ekranu bez telefonu); nie jest publikowany.
