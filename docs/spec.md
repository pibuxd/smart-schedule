# Grafikomat: specyfikacja

Co Grafikomat robi i dlaczego tak. To źródło prawdy dla zakresu: gdy decyzja się zmienia, najpierw poprawiamy ten plik,
potem kod. Jak to jest zbudowane (architektura, dane, API, założenia), opisuje [plan.md](plan.md).

Plik jest ułożony **tematami** i mówi o tym, co jest dzisiaj. Nową decyzję wpisujemy w jej temat i usuwamy z niego to, co
przestało być prawdą. Data w nawiasie mówi, kiedy zapadła decyzja, której powód warto znać. Starsze brzmienie jest
w historii gita.

**Spis treści**

1. Podstawy: [Cel](#cel) · [Zasady projektowe](#zasady-projektowe) · [Firma, lokale i ludzie](#firma-lokale-i-ludzie)
   · [Pierwsza godzina: pięć kroków](#pierwsza-godzina-pięć-kroków)
2. Pracownik: [Mój grafik](#mój-grafik) · [Kiedy mogę](#kiedy-mogę) · [Oddawanie i branie zmian](#oddawanie-i-branie-zmian)
   · [Powiadomienia](#powiadomienia) · [Twoje dane](#twoje-dane)
3. Kierownik: [Panel i lokale](#panel-i-lokale) · [Ustawienia lokalu](#ustawienia-lokalu) · [Pracownicy](#pracownicy)
   · [Wiadomość dla pracowników](#wiadomość-dla-pracowników)
   · [Zapraszanie wielu osób naraz](#zapraszanie-wielu-osób-naraz) · [Zbieranie dyspozycji](#zbieranie-dyspozycji)
   · [Kierownik zmienia dyspozycje pracowników](#kierownik-zmienia-dyspozycje-pracowników) · [Usuwanie](#usuwanie)
   · [Historia zmian](#historia-zmian)
4. Grafik: [Reguły i zasady](#reguły-i-zasady) · [Generator](#generator) · [Edycja i publikacja](#edycja-i-publikacja)
   · [Inny grafik na prośbę kierownika](#inny-grafik-na-prośbę-kierownika)
5. Godziny i pieniądze: [Nadgodziny i krótsza zmiana](#nadgodziny-i-krótsza-zmiana)
   · [Oczekiwana wypłata](#oczekiwana-wypłata)
6. Asystent: [Co robi, a czego nie](#asystent-co-robi-a-czego-nie) · [Prośby pracownika](#prośby-pracownika)
   · [Rodzaje próśb](#rodzaje-próśb) · [Asystent pracownika dopytuje](#asystent-pracownika-dopytuje)
   · [Prośby na stałe](#prośby-na-stałe) · [Asystent kierownika](#asystent-kierownika)
   · [Ustalenia asystenta na okres grafiku](#ustalenia-asystenta-na-okres-grafiku)
   · [Asystent odpowiada na wszystko o Grafikomacie i lokalu](#asystent-odpowiada-na-wszystko-o-grafikomacie-i-lokalu)
   · [Okno rozmowy](#okno-rozmowy) · [Asystent przez OpenRouter](#asystent-przez-openrouter)
   · [Koszty asystenta](#koszty-asystenta)
7. Konto i dostęp: [Logowanie i zaproszenia](#logowanie-i-zaproszenia) · [Usuwanie konta](#usuwanie-konta)
   · [Dostęp i subskrypcja](#dostęp-i-subskrypcja)
   · [Konto i panel zespołu Grafikomatu](#konto-i-panel-zespołu-grafikomatu) · [Panel admina](#panel-admina)
8. Aplikacje i strona publiczna: [Aplikacje na iPhone'a i Androida](#aplikacje-na-iphonea-i-androida)
   · [Wydanie w sklepach](#wydanie-w-sklepach) · [Konto recenzenta i lokal testerów](#konto-recenzenta-i-lokal-testerów)
   · [Strona główna z logowaniem](#strona-główna-z-logowaniem) · [Umowa powierzenia danych](#umowa-powierzenia-danych)
   · [Kopia bazy poza serwerem](#kopia-bazy-poza-serwerem)
9. Wygląd i niezawodność: [UX i wygląd](#ux-i-wygląd) · [Przyciski odróżnione od tekstu](#przyciski-odróżnione-od-tekstu)
   · [Słaba sieć i praca kilku osób naraz](#słaba-sieć-i-praca-kilku-osób-naraz)
10. [Dane przykładowe](#dane-przykładowe) · [Czego Grafikomat nie robi](#czego-grafikomat-nie-robi)

## Cel

Aplikacja do układania grafików pracy w lokalach zmianowych: piekarniach, kawiarniach, restauracjach i hotelach. Ma być
wygodna, oszczędzać czas i być łatwa także dla osób starszych i niechętnych technologii (np. piekarzy). Dwa cele do
zmierzenia w pilotażu: pracownik zaznacza dyspozycje na tydzień w mniej niż minutę, bez instrukcji, a kierownik publikuje
grafik czterech lokali w mniej niż 15 minut.

## Zasady projektowe

- **Klikanie przed pisaniem.** Co da się zaznaczyć palcem albo wybrać z listy, robi się bez pisania i bez modelu
  językowego. Asystent jest do tego, czego nie da się zaznaczyć.
- **Nikt nie widzi i nie ustawia liczbowych wag.** Ekrany nie używają słów „waga”, „solver”, „optymalizacja”. Ważność
  zasad to ich kolejność na jednej liście.
- **Zasady, wagi i prośby należą do lokalu albo grupy lokali**, nigdy do całego systemu.
- **Głos kierownika waży zdecydowanie więcej** niż prośby pracowników (80 do 20).
- **Kierownik ma ostatnie słowo** (Piotr, 18.11.2026: „kierownik ma władzę absolutną i Grafikomat nie powinien mu nic
  blokować”). Twarde reguły wiążą generator, a kierownikowi aplikacja mówi, co jest nie tak, i pyta raz.
- **Nic nie dzieje się samo.** Grafik powstaje tylko na polecenie kierownika, a asystent niczego nie zmienia bez
  zatwierdzenia.

## Firma, lokale i ludzie

- Firma → grupa lokali (opcjonalna) → lokal. Zasada grupy obowiązuje w jej lokalach; lokal może ją u siebie zmienić albo
  wyłączyć. Dane firm są od siebie odizolowane.
- Role: **właściciel** (wszystkie lokale, grupy, zapraszanie kierowników), **kierownik** (lokale, które mu przypisano;
  może ich mieć wiele) i **pracownik**. Kierownik może też sam pracować na zmianach.
- **Kierowników mianuje i odwołuje tylko właściciel** (i zespół Grafikomatu), w „Pracownicy” lokalu:
  - „Zrób kierownikiem tego lokalu” przy osobie, która tu pracuje: od razu, bez nowego zaproszenia, z powiadomieniem.
    Osoba zachowuje zmiany, stanowiska i godziny. Kto nie przyjął jeszcze zaproszenia, musi to zrobić najpierw.
  - „Odbierz rolę kierownika”: zostaje pracownikiem, jeśli pracuje na zmianach. Kto nie ma już w firmie żadnego lokalu, traci
    do niej dostęp.
  - „Usuń z lokalu” przy kierowniku zabiera rolę i pracę w tym lokalu naraz; inne lokale tej osoby zostają.
  - Ostatniego kierownika też można usunąć, bo właściciel zarządza każdym lokalem. Właściciela nie da się odwołać.
  - Zwykły kierownik nie usunie z lokalu ani nie wyłączy z grafiku innego kierownika ani właściciela, także gdy pracują
    tu na zmianach. Siebie może zdjąć ze zmian i dalej zarządza.
- Jedna osoba to jedno konto na numer telefonu w całym systemie. Może pracować w kilku firmach (wybiera firmę
  w nagłówku, a ekran startowy zależy od firmy wybranej ostatnio na tym urządzeniu) i w kilku lokalach jednej firmy.
- Pracownik ma jeden **lokal główny** i dowolnie wiele **dodatkowych**. Dyspozycje, stopień, cel i maksimum godzin
  oraz wyłączenie z grafiku są wspólne i ustawia je kierownik lokalu głównego (kierownika i właściciela wyłącza tylko
  właściciel); stanowiska ustawia kierownik każdego lokalu u siebie. Generator każdego z lokali osoby może ją układać.
  Praca w lokalu, do którego ktoś nie należy, to wyjątek: wzięcie oddanej zmiany.
- Grafikomat nie zna typu umowy i nie sprawdza Kodeksu pracy (Piotr, 13.11.2026). Limity czasu pracy to zwykłe zasady,
  a za zgodność grafiku z prawem odpowiada kierownik.
- **Nowa firma** podaje tylko swoją nazwę, imię i nazwisko właściciela i akceptuje umowę powierzenia. Od razu ma 30 dni na
  wypróbowanie wszystkiego. Kod dostępu, jeśli ktoś go ma, jest pod „Mam kod dostępu”. Pusty panel ma jeden przycisk:
  „Nowy lokal”. Grupę można założyć, gdy lokale są co najmniej dwa.

### Pierwsza godzina: pięć kroków

Nowy lokal prowadzi do pierwszego grafiku pięcioma krokami, zawsze w tej kolejności: **stanowiska**, **zmiany i godziny**,
**obsada**, **pracownicy**, **okres grafiku**.

- Na „Lokalach” widać wszystkie pięć. Zrobiony krok to jedna linijka z tym, co już jest („Kelner, Kucharz”, „24 miejsca
  w tygodniu”), a bieżący ma jedno zdanie i jedyny główny przycisk. Gdy nowych lokali jest kilka, w całości widać pierwszy,
  a pozostałe mają po jednej linijce.
- Na ekranach lokalu pod zakładkami jest pasek „Krok 3 z 5: Obsada” z przyciskiem, który prowadzi prosto do miejsca, gdzie
  się to robi. Po piątym kroku pasek mówi, co dalej: poproś o dyspozycje, ułóż grafik, sprawdź i opublikuj.
- **Po publikacji pierwszego grafiku pasek i kroki znikają na dobre.** Wracają tylko wtedy, gdy ktoś usunie jedyny grafik lokalu,
  zanim ktokolwiek według niego pracował.
- Stan kroków bierze się z danych lokalu, a nie z pamięci przeglądarki, więc jest ten sam u właściciela, kierownika
  i zespołu Grafikomatu, na każdym urządzeniu. Krok zrobiony w innej kolejności też się liczy.
- To, na które dni układa się grafik, wszędzie nazywa się **„okres grafiku”**.

# Pracownik

Pracownik używa Grafikomatu głównie na telefonie: w aplikacji albo na stronie. Ma zakładki „Mój grafik”, „Kiedy mogę”,
„Powiadomienia” i „Asystent”.

Zakładka i jej ekran mają tę samą nazwę. Na stronie obok tytułu jest tylko „Twoje dane”, a pod nim to, co ma niewiele
osób: wybór firmy, „Przejdź do panelu kierownika” i przycisk nowego zaproszenia. Karta przeglądarki nazywa się jak
ekran, z liczbą nowych powiadomień na początku: „(2) Mój grafik | Grafikomat”.

## Mój grafik

- Opublikowane zmiany: data, lokal, godziny, stanowisko. Najbliższa zmiana stoi na górze jak bilet, a minione są
  w zwijanej sekcji „Minione zmiany”.
- **„Kolejne dni” to jeden wiersz na zmianę** (Piotr, 1.01.2027), tak żeby tydzień zmieścił się na ekranie telefonu.
  Stuknięcie w wiersz otwiera resztę: kto pracuje i co można z tą zmianą zrobić. Zanim wiersz się otworzy, widać już
  inny lokal, zmienione godziny i to, że zmiana jest oddawana. Dwie zmiany jednego dnia to dwa wiersze. Nad każdym
  tygodniem stoi jego suma: „5 zmian · 40 godz.”, razem z najbliższą zmianą i minionymi z tego tygodnia.
- **Kreska doby** przy godzinach pokazuje, na którą część dnia wypada zmiana: cała doba od lewej do prawej, zmiana
  wypełniona, znaczniki o 6:00, 12:00 i 18:00. Zmiana nocna dochodzi do prawego końca i wraca od lewego. Jest tylko
  tutaj.
- **„Z Tobą” dzieli osoby na te, które są całą zmianę z Tobą, i te, które mijasz**: „Całą zmianę z Tobą (3)”, „Do
  14:00 (4)”, „Od 13:00 (4)”, z nazwiskiem i stanowiskiem. Kto przychodzi wcześniej i wychodzi później, też jest całą
  zmianę. Przy najbliższej zmianie to samo mówi jedno zdanie, najwyżej z trzema nazwiskami: „Adam Szczepański, Halina
  Olszewska i 4 osoby do 14:00”.
- „Wolne” to cienki lawendowy pasek, bez przycisku, tylko przy dniach z opublikowanych grafików. Przy innych stoi, że
  grafiku jeszcze nie ma, a gdy kierownik ma już szkic, że grafik na te dni jest w przygotowaniu.
- „Oddaj tę zmianę” jest przy najbliższej zmianie od razu, a przy kolejnych po otwarciu wiersza. „Zgłoś inne godziny”
  jest przy dzisiejszej i minionych.
- Suma godzin każdego miesiąca i wypłata brutto, gdy stanowiska mają stawki ([Oczekiwana wypłata](#oczekiwana-wypłata)).
  Miesiąc bez godzin nie ma sumy.
- **Bez grafiku** w miejscu najbliższej zmiany stoi pusty bilet z dzisiejszą datą: gdzie pojawi się pierwsza zmiana,
  kiedy, i przycisk „Zaznacz, kiedy możesz pracować”.
- „Zmiany do wzięcia” to zwijana sekcja, zwinięta na start, z liczbą zmian w nagłówku.
- Pracownik widzi tylko opublikowany grafik. Nie widzi, czy jego prośby zostały spełnione, ani powodów.

## Kiedy mogę

- Dyspozycje to wyłącznie kalendarz. Dzień ma jeden z trzech stanów: **nie mogę**, **mogę** albo **chętnie**. Każdy dzień jest od początku „mogę”, więc nie ma pustych dni. Życzenia typu „wolałbym mieć wolne”
  to prośba do asystenta, a nie stan w kalendarzu.
- **Zaznaczanie pędzlem**: pracownik wybiera na dole „Nie mogę”, „Mogę”, „Chętnie” albo „Godziny”, a potem stuka w dni
  albo przejeżdża po nich palcem. Palec, który rusza w bok, zaznacza każdy dzień po drodze (dalej może zejść do innych
  tygodni), a ruszający w górę albo w dół przewija ekran. Myszką przeciąga się w dowolną stronę. Wszystko zapisuje się od
  razu. Nie ma „Cofnij”: dzień poprawia się jednym stuknięciem.
- **Te same godziny w wielu dniach** (Piotr, 28.12.2026): „Godziny” pyta raz, np. „Mogę” od 5:00 do 14:00, i potem
  zaznacza się nimi dni tak samo jak stanem. Wybrane godziny zostają też w następnym miesiącu. Stuknięcie w dzień, który
  już ma to, co jest wybrane, otwiera ten jeden dzień.
- **Godziny** ma tylko „mogę” i „chętnie”. Znaczą „tylko w tych godzinach”: zmiana spoza nich liczy się tego dnia jak
  „nie mogę”. Dzień może mieć dwa przedziały: przy „lub” można dostać zmianę w każdym z nich, przy „albo” najwyżej jedną.
  Koniec przed początkiem to godziny do rana. Pod kalendarzem jest lista „Dni z godzinami”, zwinięta, gdy dni jest
  więcej niż cztery.
- **„Nie mogę” jest zawsze na cały dzień** (Piotr, 25.11.2026). Kto nie może tylko od 9 do 11, ma „mogę” w pozostałych
  godzinach dnia. Gdy napisze to asystentowi, dostaje przycisk, który tak zaznaczy te dni.
- Dni można też **podyktować asystentowi** („zaznacz, że od 4 do 10 nie mogę”). Kalendarz zmienia dopiero przycisk „Zapisz
  w kalendarzu” pod jego odpowiedzią ([Prośby pracownika](#prośby-pracownika)).
- Kalendarz jest otwarty zawsze: od bieżącego miesiąca do trzech naprzód, także zanim kierownik o coś poprosi. Na
  skraju tego zakresu znika strzałka, która nigdzie by nie prowadziła. Zamknięte są tylko dni, które minęły, i dni z
  ułożonym grafikiem (szkicem albo opublikowanym).
- **Zamknięty dzień jest czytelny i płaski**: cienka ramka na papierze, bez koloru tła, a stan dalej pokazuje ikona i
  wzór. Nad kalendarzem stoi notka z kłódką, dlaczego dni są zamknięte. **Stuknięcie w taki dzień odpowiada**: że już
  minął, że kierownik układa na niego grafik, że grafik jest opublikowany („Zobacz „Mój grafik””) albo że jest tam
  urlop i gdzie się go wycofuje.
- Otwiera się na okresie, na który kierownik zbiera dyspozycje, a bez niego na bieżącym miesiącu. Miesiąc zaczyna się od
  tygodnia pierwszego dnia, który da się zaznaczyć.
- Gdy kierownik poprosi o dyspozycje, nad kalendarzem jest jedno zdanie z terminem, a **„Wyślij kierownikowi” stoi na
  pasku z pędzlem i nie znika przy przewijaniu**. Po wysłaniu w tym samym miejscu zostaje „Wysłane. Kierownik ma Twoje
  dyspozycje na 1–7 lutego.”, a nad kalendarzem, kiedy to było i do kiedy można jeszcze coś zmienić. Po terminie dni
  można poprawiać dalej, aż grafik zostanie ułożony; kierownik widzi przy nich znak „po terminie”.
- Obok liczby dni „chętnie”, „mogę” i „nie mogę” stoi „Zapisuję…” albo „Zapisane”. Przycisk naciśnięty w trakcie
  zapisu czeka na jego koniec. Gdy zapis się nie uda albo nie ma internetu, mówi to zdanie, które nie znika przy
  przewijaniu.
- Odpowiedzieć da się zawsze. Gdy wszystkie dni, o które pyta drugi lokal, są już w grafiku pierwszego, ekran mówi, czemu nie
  ma czego zaznaczyć, a „Wyślij kierownikowi” zostaje.
- **Urlop**: „nie mogę” na dni, o które kierownik jeszcze nie poprosił, wywołuje na pasku z pędzlem jedno pytanie:
  „6–7 kwietnia: czy to urlop?” ([Urlopy](#urlopy)).
- Pod kalendarzem są „Twoje urlopy” i „Twoje prośby” ([Prośby pracownika](#prośby-pracownika)).

## Oddawanie i branie zmian

1. Pracownik naciska „Oddaj tę zmianę” przy swojej przyszłej, opublikowanej zmianie. Do decyzji kierownika zmiana jest
   nadal jego. Jak idzie oddawanie, mówi notka przy zmianie, a „Jednak nie oddaję” pyta jeszcze raz i zatrzymuje
   zmianę.
2. Powiadomienie dostają osoby z całej firmy, które mają stanowisko o tej samej nazwie, nie zaznaczyły „nie mogę”, nie
   pracują wtedy gdzie indziej i nie złamią twardych reguł. Kierownicy lokalu też dostają powiadomienie, z liczbą osób,
   które mogą tę zmianę wziąć.
3. Chętny naciska „Weź zmianę” (i może się rozmyślić przyciskiem „Zrezygnuj”).
4. Kierownik zatwierdza albo odrzuca w „Oddane zmiany” albo w rozmowie z asystentem. Po zatwierdzeniu zmiana od razu przechodzi w opublikowanym
   grafiku, jest przypięta (ponowne układanie nie cofnie uzgodnienia), a wszyscy zainteresowani dostają powiadomienie.

Kierownik może w „Zasadach” lokalu włączyć „Przejęcie oddanej zmiany bez zatwierdzania” (domyślnie wyłączone). Wtedy
pierwsza osoba, która może wziąć zmianę, dostaje ją od razu.

W „Oddanych zmianach” kierownik może też sam wybrać dowolną osobę na oddawaną zmianę, zakończyć oddawanie, poszukać
chętnych na zmianę pracownika w jego imieniu, a w opublikowanym grafiku wpisać inną osobę albo zamienić dwie osoby
zmianami. Aplikacja pokazuje zastrzeżenia, ale kierownik może je pominąć („Wpisz mimo to”). Działa to też dla zmian,
które już się zaczęły albo minęły, żeby godziny zgadzały się z tym, kto naprawdę pracował.

## Powiadomienia

- Lista w aplikacji i na stronie, z licznikiem nowych: prośba o dyspozycje, nowy albo poprawiony grafik, zmiana do
  wzięcia, decyzje kierownika, zgłoszone godziny, zmiana numeru konta, dyspozycje wpisane przez kierownika, zmiana
  „Zasad” lokalu przez właściciela albo zespół (dla kierowników tego lokalu) i inne. Każdy
  usuwa swoje powiadomienia pojedynczo albo wszystkie naraz.
- Telefon z aplikacją iOS albo Android dostaje ten sam tekst jako push
  ([Aplikacje na iPhone'a i Androida](#aplikacje-na-iphonea-i-androida)). SMS-em idzie tylko kod logowania, a e-maili nie
  wysyłamy.
- **Pierwszy, pogrubiony wiersz push** mówi w dwóch, trzech słowach, co się stało („Nowy grafik”, „Zmiana do decyzji”,
  „Podaj dyspozycje”), żeby wystarczył na zablokowanym ekranie. Nazwę Grafikomat dopisuje sam telefon.
- Dni i godziny są zapisane jak na ekranach: „czw. 4 lutego, 6:00–14:00”, „1–28 lutego”.
- Dotknięcie powiadomienia na telefonie otwiera to, czego dotyczy. Na liście prowadzi tam jeden przycisk, który mówi,
  co otworzy: „Zobacz tę zmianę”, „Zobacz „Mój grafik””, „Zaznacz, kiedy możesz”, „Otwórz „Grafik””. W aplikacji
  przycisk do ekranu kierownika, który jest tylko na stronie, mówi to: „Otwórz „Grafik” na stronie”.

## Twoje dane

- Imię, nazwisko i nieobowiązkowy **numer konta do wypłaty**. Tu też jest „Usuń konto” ([Usuwanie konta](#usuwanie-konta)),
  link do polityki prywatności i „Wyloguj”, a na stronie pracownika także nazwa firmy.
- Numer konta to zwykły tekst, zapisany tak, jak ktoś go wpisał, bo ludzie mają konta w różnych bankach, także
  zagranicznych. Aplikacja porządkuje tylko spacje i pilnuje długości (100 znaków).
- Imię i numer należą do osoby: są jedne we wszystkich firmach. Za kogoś zmienia je tylko kierownik jego lokalu głównego
  albo właściciel firmy, a imię i numer kierownika i właściciela tylko właściciel. Nikt nie zmienia ich za osobę, która
  pracuje też w innej firmie. O zmianie numeru osoba dostaje powiadomienie z czterema ostatnimi znakami.
- Numer widzą tylko: sama osoba, kierownicy lokali, w których pracuje (także w pliku CSV z „Godzin”), i administrator
  Grafikomatu. Asystent nigdy go nie dostaje.

# Kierownik

Kierownik pracuje głównie na komputerze, ale cały panel działa też na telefonie, z paskiem zakładek na dole. Aplikacja na
telefon ma tylko szybkie sprawy kierownika; resztę otwiera na stronie.

## Panel i lokale

- „Lokale” to ekran startowy. Zaczyna się od jednego zdania z danych: „1 lokal czeka na publikację, 2 zbierają dyspozycje
  (termin pon 25 stycznia).”. Niżej stoi każdy lokal z okresem, terminem, liczbą osób, które wysłały dyspozycje, i jednym
  głównym przyciskiem, który prowadzi do następnego kroku (poproś o dyspozycje → ułóż grafik → opublikuj). Nowy lokal ma
  zamiast tego [pięć kroków](#pierwsza-godzina-pięć-kroków).
- **Najpierw lokale, które czekają na kierownika** (mają ciemną lewą krawędź), potem te, które czekają na pracowników, na
  końcu te z gotowym grafikiem. Wśród swoich najwyżej stoi lokal najbliższy końca: publikacja, ułożenie grafiku, prośba
  o dyspozycje. Przy tym samym kroku decyduje nazwa. Grupy zostają, a kolejność nie zmienia się, dopóki ekran jest otwarty.
- **Lokal ma jedną etykietę stanu**, tymi samymi słowami co zdanie na górze: gdy wszyscy wysłali dyspozycje, jest to „Czeka na
  ułożenie”, a poprawiany grafik, który już wyszedł, to „Poprawki czekają na publikację”. Gdy grafik bieżącego okresu
  jest opublikowany, wiersz mówi o następnym okresie, a bieżący ma pod spodem jedną linię.
- Lokal ma zakładki „Dyspozycje”, „Grafik”, „Ustalenia”, „Pracownicy”, „Ustawienia” i „Zasady”.
- **Menu na komputerze** to jeden rząd: „Lokale”, „Pracownicy” (wszyscy z lokali tego kierownika, z wyszukiwaniem), „Oddane
  zmiany”, „Urlopy”, „Godziny” i „Powiadomienia”, a pod „Więcej” rzadsze „Usunięte”, „Historia zmian” i „Dostęp”. Liczba
  przy zakładce mówi, ile spraw czeka. Kierownik, który sam pracuje na zmianach, ma „Mój grafik” w nagłówku obok „Twoich
  danych”, bo prowadzi poza panel.
- **Karta przeglądarki** nazywa się jak lokal i ekran („Bibice · Grafik | Grafikomat”), a liczba na początku mówi, ile spraw
  czeka na ekranie („(2) Oddane zmiany | Grafikomat”).
- **Okres ma wszędzie tę samą nazwę**: cały miesiąc „luty 2027”, inne dni „1–7 lutego 2027”.
- **Na telefonie** zakładki są na dole, a rzadsze miejsca pod „Menu” u góry. „Grafik” pokazuje jeden dzień: nad nim jest
  tydzień z liczbą braków przy dniach, a „Następny dzień bez pełnej obsady” prowadzi przez braki po kolei. Osobę
  przenosi się po przytrzymaniu, bo zwykłe przesunięcie palcem przewija.
- Kto prowadzi jedną firmę, a w drugiej pracuje, wybiera obie z listy „Firma” u góry.
- Kierownik, który sam pracuje na zmianach, dodaje siebie przyciskiem „Dodaj mnie jako pracownika”.

## Ustawienia lokalu

Aplikacja niczego nie zakłada z góry. Kierownik ustawia:

- **stanowiska** i ich stawki,
- **zmiany** z godzinami: stałymi albo dowolnymi, także przez północ, z oznaczeniem, które zamykają lokal,
- **obsadę**: ile osób na każdym stanowisku i zmianie w każdy dzień tygodnia, w tym ilu doświadczonych,
- **zapasowe zestawy zmian** na dzień tygodnia, gdy ten sam dzień można obsadzić na kilka sposobów
  ([Zestawy zmian](#zestawy-zmian)),
- **inną obsadę wybranego dnia** w kalendarzu (tak samo działa „Dodaj miejsce” i „Usuń miejsce” w edycji grafiku),
- **dni zamknięcia** lokalu, cały dzień bez obsady,
- **dane lokalu**: nazwę, adres, grupę, grafik na miesiąc albo tydzień i na ile dni przed nim mija termin dyspozycji,
- dodatki do stawek ([Oczekiwana wypłata](#oczekiwana-wypłata)).

Na ekranie od razu widać stanowiska, zmiany i obsadę. To, co zmienia się rzadko, jest zwinięte, a nagłówek mówi, co tam jest
(„2 dni”, „grafik na miesiąc”). Główny przycisk jest jeden: „Zapisz obsadę”, i tylko wtedy, gdy coś czeka na zapis. Na
końcu jest „Archiwum i usuwanie”. **Archiwum** to przerwa: lokal znika z listy, dane zostają i da się go przywrócić zawsze.
**Usunięcie** zabiera lokal na dobre (można je cofnąć przez 24 godziny) i działa tylko, gdy nie ma w nim pracowników ani
grafików.

### Zestawy zmian

Dzień tygodnia może mieć kilka równoważnych zestawów zmian z obsadą, np. 5:30–12:30 + 8:00–16:00 + 12:30–20:00 albo
5:30–15:00 + 8:00–16:00 + 15:00–20:00. Jeden jest **główny**, do czterech jest **zapasowych**. Lokal z jednym zestawem
działa bez zmian.

- Generator bierze na każdą datę jeden cały zestaw i nigdy nie miesza zmian z dwóch.
- **Każdy dzień osobno.** Dni zaznaczone w zestawie zapasowym mówią tylko, w które dni tygodnia wolno go użyć. Wybór
  zapada dla każdej daty z osobna: zapasowy może wejść w jeden wtorek, a reszta tygodnia zostaje na głównym. „Obsada”
  mówi to przy każdym zestawie.
- **Główny ma pierwszeństwo.** Zapasowy wchodzi tylko wtedy, gdy przy głównym w całym grafiku zostałoby więcej zmian bez
  obsady (przez dyspozycje, doświadczenie, zasady „bez wyjątków”) albo ktoś musiałby mieć więcej zmian jednego dnia, niż
  pozwala zasada „Jedna zmiana dziennie”, albo odpoczywać krócej, niż każą zasady „Odpoczynek między zmianami” i „Wolne
  w tygodniu” (gdy są włączone). Prośby, cele godzin i pozostałe zwykłe zasady nie zmieniają zestawu.
- Zestawy zapasowe nigdy nie pogarszają obsady: gdy z nimi nie wychodzi lepiej albo brakło czasu, zostaje główny.
- Zapasowy zestaw może mieć mniej miejsc niż główny. Braki liczą się wtedy z zapasowego, więc grafik może nie pokazać
  braków, choć pracuje mniej osób. „Obsada” ostrzega, w które dni tak jest.
- Zapasowe są między sobą równe: generator bierze ten, z którym grafik wychodzi lepiej.
- W „Obsadzie” włączenie dnia w zestawie zapasowym kopiuje do niego główny zestaw tego dnia, żeby zmienić tylko to, co
  inne. „Ustaw jako główny” zamienia zestawy miejscami. Zapasowy zestaw nie otwiera dnia, w którym główny jest pusty.
- Uwagi nad grafikiem mówią, w które dni wszedł zestaw zapasowy.
- Zestaw dnia zostaje przy ponownym układaniu, gdy jest w nim przypięta zmiana, godziny wpisane ręcznie albo zmiana,
  która już się zaczęła. W opublikowanym grafiku pierwszeństwo ma zestaw, który ludzie już znają.
- **Zestaw na stałe dla daty.** W „Obsadzie w wybrane dni” kierownik może wybrać zestaw zmian jednego dnia: główny albo
  zapasowy. „Ułóż od nowa” i „Ułóż inaczej” biorą wtedy ten zestaw, także gdy zostaną przy nim braki (widać je jak
  zwykle), aż kierownik wróci do „Wybiera Grafikomat”. Wybór ma pierwszeństwo przed przypiętymi zmianami tego dnia, ale
  nie przed zmianą, która już się zaczęła. Kalendarz oznacza takie dni, a uwagi pod grafikiem je wymieniają. Zapasowy
  zestaw wchodzi na datę cały, bez własnych liczb tego dnia.
- Data z własną obsadą w kalendarzu nie ma wyboru: liczy się główny zestaw z jej zmianami. „Dodaj miejsce” i „Usuń miejsce”
  w dniu z zestawem zapasowym zapisują cały ten zestaw jako obsadę daty.

## Pracownicy

- Przy osobie kierownik ustawia stanowiska, stopień doświadczenia, cel i maksimum godzin w miesiącu, własną stawkę,
  numer konta i wyłączenie z grafiku.
- **Cel godzin w miesiącu** (Piotr, 28.12.2026) to pełny etat, 3/4 etatu, 1/2 etatu albo własna liczba. Przy etacie
  aplikacja sama liczy godziny każdego miesiąca: po 8 za każdy dzień od poniedziałku do piątku, minus 8 za każde święto,
  które nie wypada w niedzielę (styczeń 2027: 152, 114 i 76). Pod wyborem widać godziny najbliższych miesięcy. Cel nie
  przekracza maksimum tej osoby. To tylko sposób liczenia celu, a nie rodzaj umowy: limitów Kodeksu pracy nie ma.
- **Stopień doświadczenia**: początkujący, samodzielny (domyślny) albo doświadczony. Można go ustawić inaczej na wybranym
  stanowisku. Pracownik nigdy go nie widzi.
- Ile osób na zmianie ma być doświadczonych, to twardy wymóg obsady: generator woli zostawić lukę, niż postawić tam kogoś
  mniej doświadczonego, i nikt taki nie weźmie oddanej zmiany. Kierownik może go złamać ręcznie. Przed układaniem aplikacja
  ostrzega, gdy lokal ma mniej doświadczonych osób, niż wymaga jedna zmiana.
- **Zaproszony pracownik jest w lokalu od razu** (Piotr, 27.12.2026: „to ważne żeby móc skonfigurować lokal na start”). Ma
  na liście oznaczenie „Zaproszenie czeka” i można ustawić mu wszystko, wpisać dyspozycje i dać zmiany.
  - Zanim przyjmie zaproszenie, nic nie widzi i nie dostaje powiadomień. Przy publikowaniu kierownik czyta, komu trzeba
    powiedzieć o zmianach samemu. Ma do tego [gotową wiadomość](#wiadomość-dla-pracowników).
  - Literówkę w numerze poprawia kierownik lokalu głównego. Razem z nią na nowy numer przechodzą tylko te zaproszenia,
    które on sam może wysłać. Po przyjęciu numer jest loginem i zmienia go tylko administrator Grafikomatu. Tak samo jest
    u kogoś, kto już tu pracował i wraca: jego dawne zmiany i prośby otworzy tylko ten sam numer.
  - Gdy numer ma już konto, kierownik widzi tylko to, co sam wpisał, a nie dane z tamtego konta.
  - Po przyjęciu osoba ma wszystko, co jej ustawiono. Imię, nazwisko i numer konta uzupełniają tylko puste pola konta,
    a numer konta tylko wtedy, gdy osoba nie pracuje w innej firmie.
  - Po odrzuceniu znika z listy, a kierownicy dostają powiadomienie, także o zmianach, które miała w opublikowanym
    grafiku. „Anuluj zaproszenie” robi to samo.
- Kto pracuje już w innym lokalu firmy, dostaje nowy lokal od razu, a odrzucenie zabiera mu tylko ten lokal.
- Lista pokazuje przy osobie tylko to, co odbiega od zwykłych ustawień: inny stopień niż „samodzielny”, cel albo limit
  godzin, wyłączenie z grafiku.

### Wiadomość dla pracowników

Grafikomat nie wysyła zaproszeń SMS-em, więc o pierwszym wejściu mówi ludziom kierownik. **„Skopiuj wiadomość dla
pracowników”** daje mu gotowy tekst do SMS-a albo na grupę: jaki adres otworzyć i że loguje się numerem telefonu.

- Są trzy teksty: po zaproszeniu, po prośbie o dyspozycje (z okresem i terminem) i po publikacji grafiku. Przycisk jest
  tylko wtedy, gdy ktoś nie przyjął jeszcze zaproszenia, a obok widać, kto.
- W wiadomości nie ma nazwisk, numerów ani niczego o firmie, więc można ją wkleić w dowolne miejsce.
- Po skopiowaniu widać „Skopiowane.” i cały tekst. Gdy przeglądarka nie pozwala kopiować, tekst jest zaznaczony i kopiuje
  się go ręcznie.

## Zapraszanie wielu osób naraz

- „Pracownicy” → „Zaproś kilka osób”: kierownik wkleja listę (jedna osoba w wierszu) albo wybiera plik CSV, Excel (.xlsx)
  albo PDF z tekstem, do 2 MB. Aplikacja sama, bez asystenta, znajduje osoby, stanowiska i lokale.
- Przed wysłaniem widać listę i przy każdej osobie, co przeszkadza (brak numeru, zły numer, już pracuje, ma zaproszenie,
  powtórka). Osobę można poprawić albo usunąć. Kogo nie dało się zaprosić, zostaje na liście z powodem.
- Asystent kierownika też przyjmuje plik (spinacz przy polu wiadomości), także w innym układzie, i proponuje zaproszenia
  jak każdy plan. Osoba, której nie da się zaprosić, nie blokuje reszty.
- **Asystent nie widzi numerów telefonów**: aplikacja zastępuje je znacznikami i wstawia z powrotem do planu, więc
  asystent nie może żadnego wymyślić ani przekręcić. Z pliku zostaje tylko nazwa.
- Kierownik zaprasza tylko do swoich lokali. Kierownika zaprasza tylko właściciel, a przez asystenta tylko wtedy, gdy
  numer tej osoby jest w jego wiadomości, a nie w samym pliku. W planie ma ono własny przycisk „Zaproś kierownika”.
- Po zaproszeniu, jednej osoby i wielu, ekran od razu podsuwa [wiadomość dla nich](#wiadomość-dla-pracowników).
- Naraz najwyżej 300 osób z ekranu i 100 z asystenta.

## Zbieranie dyspozycji

- Kierownik zakłada okres grafiku (daty) i dzień, do którego czeka na dyspozycje. „Poproś o dyspozycje” wysyła
  powiadomienie wszystkim pracownikom lokalu, a „Przypomnij” tylko tym, którzy jeszcze nie wysłali. Okres, prośbę
  i przypomnienie może też przygotować asystent ([Asystent kierownika](#asystent-kierownika)).
- Dopóki nikt nie przyjął zaproszenia, prośby nikt nie widzi. Ekran mówi wtedy, że **prośba czeka**, a nie że jest wysłana,
  i daje [wiadomość dla pracowników](#wiadomość-dla-pracowników). Kto przyjmie zaproszenie, zobaczy prośbę od razu.
- „Dyspozycje” pokazują siatkę pracownicy × dni („Kto kiedy może”), kto wysłał, dni zmienione po terminie i prośby
  z interpretacją asystenta. Prośbę kierownik może odrzucić albo oznaczyć jako ważniejszą lub mniej ważną.
- **Na komputerze cały miesiąc mieści się na szerokość** (w węższym oknie, np. na tablecie, siatka przewija się w swoim polu,
  a nazwiska i dni zostają na widoku). Pod dniami stoi, ile osób danego dnia nie może („Nie może (z 23)”). Dzień,
  w którym nie może co trzecia osoba albo więcej, jest zaznaczony na czerwono, bo trudno go obsadzić.
- **Na telefonie widać jeden dzień**, jak w „Grafiku”: nad nim pasek dni z liczbą przy trudnych, pod nim kto pracuje
  chętnie, kto może, kto nie wysłał i kto nie może.
- **Brak odpowiedzi nie wygląda jak „mogę”.** Dzień osoby, która nie wysłała dyspozycji, ma kropkowaną ramkę i blade ukośne
  kreski, także gdy zaznaczyła już inne dni. Przy układaniu liczy się jak „mogę” i legenda to mówi. Osoba, która nie
  przyjęła jeszcze zaproszenia, ma przy nazwisku osobną etykietę.
- Grafik układa się, gdy minie termin albo gdy wszyscy wyślą dyspozycje (Piotr, 12.11.2026: ludzie zwlekają do ostatniej
  chwili, więc grafik ma sens dopiero przy komplecie). Aplikacja może to tylko podpowiedzieć: gdy wszyscy wysłali,
  „Dyspozycje” mówią „Komplet. Wszyscy wysłali dyspozycje.” i mają obok „Ułóż grafik”. Same niczego nie układają.

## Kierownik zmienia dyspozycje pracowników

Piotr, 27.12.2026: „niech kierownik też ma władzę nad dyspozycją pracowników”. Bez tego przed startem lokalu trzeba było
czekać, aż wszyscy się zalogują, a kartki od kogoś bez telefonu nie było gdzie wpisać.

- Może to każdy kierownik lokalu i zespół Grafikomatu, przy każdej osobie z lokalu, także przed przyjęciem zaproszenia.
- „Dyspozycje” → „Kto kiedy może” → nazwisko osoby (albo jej dzień) otwiera ten sam kalendarz, który ma pracownik.
  Miesiące zmieniają strzałki, także na dalsze, na które nie ma jeszcze okresu. Wszystko zapisuje jeden przycisk „Zapisz
  dyspozycje”, a wyjście bez zapisu pyta.
- **„To już komplet dyspozycji tej osoby”** (gdy okres zbiera dyspozycje): osoba liczy się jak ta, która wysłała
  dyspozycje, i nie dostaje przypomnień.
- **Pracownik wie o każdej zmianie**: dostaje jedno powiadomienie na zapis. Dopóki grafik nie jest ułożony, może dni sam
  poprawić; liczy się ostatni zapis.
- Można zmienić dni od dzisiaj w przód, także po ułożeniu i opublikowaniu grafiku (np. ktoś zachorował). Grafik się od tego
  nie zmienia, ale „Grafik” pokaże problem przy zmianie, która teraz nie pasuje. Zamknięte są dni, które minęły, i dni
  ułożone w lokalu tej osoby, którego ten kierownik nie prowadzi.
- **To samo można napisać asystentowi** (Piotr, 28.12.2026: „asystent, żeby mógł w imieniu kierownika zmienić pracownikowi
  dyspo”), np. „Ania nie może we wtorki w styczniu”, „Kuba ma urlop od 4 do 10”, „Ewa w soboty może tylko do 14”. Asystent
  pokazuje, komu, w które dni i na co zmieni dyspozycje, a zapisuje je dopiero „Zatwierdź zmiany”. Prawa, zamknięte dni
  i powiadomienie są takie same jak w oknie z dniami osoby.
  - Bez podanego miesiąca chodzi o okres na ekranie, a plan mówi, które to dni. Bez żadnych dni asystent o nie pyta.
  - „Nie może od 9 do 11” wycina te godziny z dnia, bo „nie mogę” jest zawsze na cały dzień. Dnia, który jest już „nie
    mogę”, to nie otwiera.
  - „Może tylko od 5 do 14” to „mogę” w tych godzinach. „Chętnie” wpisuje się tylko, gdy kierownik tak napisze.
  - Gdy pracownik zmienił te same dni po przygotowaniu propozycji, nic się nie zapisuje i trzeba napisać jeszcze raz.
  - Gdy osoba ma już w grafiku zmianę w taki dzień, plan ją wymienia: grafik poprawia kierownik.

## Urlopy

Zlecenie z 31.12.2026: „gdy pracownik zaznaczy w „kiedy mogę” na czerwono coś w okresie, na który nie ma jeszcze prośby
o dyspozycje, zapytaj go, czy to urlop, a gdy to potwierdzi, daj to u kierownika w zakładce urlopy do zaakceptowania”.

- **Kiedy pytamy**: tylko przy „nie mogę” na dni, o które żaden lokal pracownika nie wysłał jeszcze „Poproś o
  dyspozycje”. Okres, który kierownik tylko założył, nie jest jeszcze prośbą. Pytanie zbiera kolejno zaznaczane dni,
  także z dwóch miesięcy, więc odpowiada się raz: „Poproś o urlop” albo „Nie”, a tam, gdzie urlop nie czeka na zgodę,
  „Tak, urlop” albo „Nie”. W miejscu pytania zostaje odpowiedź z tym, co się naprawdę stało: „Wysłane. Prośba o urlop
  6–7 kwietnia czeka na kierownika.”, „Zapisane. Urlop 6–7 kwietnia jest zatwierdzony.” albo, gdy mimo automatycznego
  zatwierdzania ktoś musi zdecydować, „Wysłane. Urlop 6–7 kwietnia musi zatwierdzić kierownik.”
- **Dni od razu są „nie mogę”** i takie zostają, zanim kierownik zdecyduje. W kalendarzu mają napis „urlop”.
- **Decyduje kierownik lokalu głównego** (albo właściciel) w zakładce „Urlopy”: „Zatwierdź urlop” albo „Odrzuć”. Dostaje
  powiadomienie o prośbie, a pracownik o decyzji. Zgodę można cofnąć. Gdy osoba z czekającą prośbą zmienia lokal główny,
  powiadomienie dostaje też kierownik nowego.
- **Kierownik sam decyduje o swoim urlopie** (31.12.2026), właściciel też: urlop jest od razu zatwierdzony, nikt nie
  dostaje prośby, a w „Urlopach” widać, że to własny urlop kierownika. Wycofać go może tylko on sam. Dotyczy to jego lokalu
  głównego: kto prowadzi tylko inny lokal, prosi jak każdy. Kto został kierownikiem, gdy jego prośba już czekała,
  zatwierdza ją sam w „Urlopach”.
- **Automatyczne zatwierdzanie** (1.01.2027: „dodaj też możliwość automatycznego zatwierdzania urlopów”): na dole
  „Urlopów” kierownik włącza je osobno w każdym swoim lokalu. Na początku jest wyłączone. Urlop osoby, której to jest
  lokal główny, jest wtedy zatwierdzony od razu po prośbie, a kierownicy dostają powiadomienie i mogą cofnąć zgodę.
  - Na decyzję kierownika nadal czekają prośby wysłane przed włączeniem, prośby na dni, w które ta osoba ma już zmianę
    w opublikowanym grafiku albo w szkicu dowolnego lokalu (grafik sam się nie zmieni, więc ktoś musi znaleźć
    zastępstwo), i prośby na dni, na które kierownik wcześniej odmówił albo cofnął zgodę. W dwóch ostatnich
    przypadkach powiadomienie mówi dlaczego.
  - Nie ma limitu osób na urlopie tego samego dnia i kierownik widzi to przy przełączniku.
  - Włączenie i wyłączenie jest w „Historii zmian”, a gdy zrobi to właściciel, kierownicy lokalu dostają powiadomienie,
    jak przy „Zasadach”.
  - Asystent tego ustawienia nie zmienia, tylko mówi, gdzie ono jest.
- **Decyzja nie zmienia grafiku ani kalendarza.** Po odmowie dni to nadal „nie mogę”: otwiera je sam pracownik albo
  kierownik przez „Zmień” w „Dyspozycjach”.
- **Dni z urlopem** pracownik zmienia dopiero po „Wycofaj urlop”, żeby przypadkowe stuknięcie nie skasowało zgody.
  O wycofaniu zatwierdzonego urlopu kierownicy dostają powiadomienie. Dzień, który kierownik decydujący o urlopie
  zmieni w „Dyspozycjach” na „mogę”, wypada z urlopu, a kierownik, który ten urlop zatwierdził, dostaje powiadomienie. Kto
  nie decyduje o urlopie (kierownik tylko dodatkowego lokalu, albo gdy to własny urlop kierownika), tych dni nie zmieni,
  także przez asystenta, i widzi dlaczego.
- Urlop nie zmniejsza celu godzin z etatu.
- **W rozmowie z asystentem** (1.01.2027) kierownik pyta, kto ma urlop albo które wnioski czekają, i pisze decyzję:
  „zatwierdź urlop Ewy”, „odrzuć wniosek Kuby”, „cofnij zgodę na urlop Oli”, „zatwierdź wszystkie wnioski”. Model nie
  dostaje, kto ma urlop ani kiedy: przekazuje tylko słowa kierownika, a osoby i dni dopisuje aplikacja na naszym
  serwerze, pod odpowiedzią i w planie. Decyzję zapisuje dopiero „Zatwierdź zmiany”, tak jak przyciski w „Urlopach”,
  i tylko w rozmowie głównego lokalu tej osoby. Gdy osoba ma kilka wniosków, aplikacja pyta, o który chodzi. Polityka
  prywatności i umowa powierzenia się przez to nie zmieniają.
- **Pracownik w rozmowie z asystentem** (Piotr, 1.01.2027: „pracownik pisze „chcę urlop 10–14 lutego”, aplikacja pokazuje
  gotową prośbę, a on ją zatwierdza”): asystent odczytuje z wiadomości dni, a aplikacja pokazuje je pod odpowiedzią
  z przyciskiem „Poproś o urlop” (u kierownika własnego lokalu „Zapisz urlop”). Dopiero przycisk zaznacza te dni jako
  „nie mogę” i wysyła prośbę, tak samo jak „Poproś o urlop” w „Kiedy mogę”. Do naciśnięcia nic się nie zmienia.
  - Zapisują się same dni, bez powodu. Bez dni („chcę urlop w lutym”) asystent pyta, od kiedy do kiedy.
  - Tak jak w „Kiedy mogę”, chodzi o dni, o które żaden lokal tej osoby nie poprosił jeszcze o dyspozycje. O dniach,
    o które kierownik już poprosił, asystent pisze, żeby zaznaczyć je jako „nie mogę”, a o dniach z ułożonym grafikiem, żeby
    powiedzieć kierownikowi. W obu przypadkach wiadomość czyta też kierownik, jak dotąd.
  - Dni, które minęły, dni dalej niż rok naprzód i dni, na które osoba ma już urlop, są pominięte z wyjaśnieniem.
  - Propozycja wygasa po 24 godzinach, a po wysłaniu prośby karta mówi, gdzie ją znaleźć („Twoje urlopy”).
  - Model czyta tylko wiadomość pracownika. Zapisanych urlopów ani decyzji kierownika nie dostaje, więc na pytanie,
    czy urlop jest przyznany, wskazuje „Twoje urlopy”. Polityka prywatności i umowa powierzenia się przez to nie
    zmieniają: treść wiadomości do asystenta model czytał już wcześniej.
  - Aplikacja na telefon w wersji bez tej karty dostaje zamiast zdania o przycisku zdanie, żeby zaktualizować aplikację
    albo poprosić o urlop na stronie.
- Dni urlopu asystent pomija, gdy przygotowuje kalendarz.

## Usuwanie

Kierownik może usunąć wszystko, co dodał, a historia grafików i godzin zostaje. Każde z tych usunięć da się przez
24 godziny cofnąć („Cofanie usunięć”).

- **Osoba** („Usuń z lokalu”): bez żadnej zmiany w zapisanych grafikach znika całkiem. Ze zmianami znika z list i traci
  dostęp, ale jej dawne zmiany i godziny zostają; po 24 godzinach wraca tylko przez nowe zaproszenie. Kto pracuje w kilku lokalach,
  odchodzi tylko z tego jednego. **Zmiany, które się jeszcze nie zaczęły, stają się wolne**, w szkicach i w opublikowanym
  grafiku, a pozostali kierownicy dostają o tym powiadomienie. Tak samo przy anulowanym i odrzuconym zaproszeniu,
  także w innym lokalu, który tę osobę pożyczył.
- **Stanowisko**: znika z ustawień i od ludzi, a dawne grafiki dalej pokazują jego nazwę.
- **Grupa lokali** (właściciel): lokale zostają i zachowują zasady grupy jako własne. Tak samo lokal wyjęty z grupy;
  gdy wraca, zasady takie same jak w grupie znów idą za nią.
- **Lokal** (właściciel): usunąć można tylko lokal bez pracowników i okresów. Lokal, który działał, idzie do archiwum.
- **Okres grafiku**: gdy nie ma opublikowanego grafiku i nikt w nim nie pracował. Znika ze szkicami i prośbami na ten
  okres, dyspozycje zostają.
- **Grafik** („Więcej” w „Grafiku”): znika tylko wersja na ekranie, zawsze po potwierdzeniu.
  - **Szkic**: bieżąca jest znów wersja sprzed niego, a gdy nie zostaje żadna, okres wraca do zbierania dyspozycji.
  - **Opublikowany grafik** („Usuń grafik”): pracownicy przestają go widzieć i dostają powiadomienie. Zostaje nowszy
    szkic, jeśli był; inaczej wersja sprzed niego wraca jako szkic (sama się nie publikuje), a gdy nie ma żadnej, okres
    wraca do zbierania dyspozycji. Potem układa się i publikuje nowy grafik.
  - **Zmiany, które już się zaczęły, zostają**, jeśli ktoś na nich był: liczą się z nich godziny i wypłata, a nowy grafik
    układa się wokół nich. Gdy zaczęły się wszystkie, grafiku usunąć się nie da.
  - Z usuniętymi zmianami znikają ich oddania i zgłoszenia chętnych, a inne godziny tych zmian wygasają. Osoby, których
    to dotyczy, dostają powiadomienie.
  - **Starsza wersja** z historii po prostu znika, a bieżący grafik zostaje bez zmian.

## Cofanie usunięć

Usuniętą rzecz da się przywrócić przez 24 godziny. Potem jej dane znikają na dobre.

- **Co da się przywrócić**: grafik (szkic, starszą wersję, opublikowany), okres grafiku, stawkę stanowiska, własną stawkę
  osoby, dodatek do stawek i jego zakończenie, osobę usuniętą z lokalu, anulowane zaproszenie pracownika, rolę kierownika,
  stanowisko, rodzaj zmiany, dzień zamknięcia, zestaw zapasowy zmian, grupę lokali i lokal.
- **„Cofnij”** pojawia się od razu po usunięciu na pół minuty, a sześć gasnących kwadracików pokazuje, ile czasu zostało. Lista
  **„Usunięte”** w panelu kierownika (na komputerze pod „Więcej”, na telefonie pod „Menu”) pokazuje, co usunięto, kto, kiedy
  i ile czasu zostało, z przyciskiem „Przywróć”. Pod spodem jest historia z 30 dni: co wróciło, a czego już się nie da
  przywrócić. To samo da się napisać asystentowi: „cofnij to”, „przywróć stanowisko Kasjer”
  ([„Asystent kierownika”](#asystent-kierownika)).
- **Rzecz wraca ze wszystkim, co z nią zniknęło**:
  - grafik: zmiany, ludzie, przypięcia, oddania i zgłoszenia chętnych, inne godziny. Opublikowany wraca jako opublikowany,
    a każdy, kto dostał powiadomienie o usunięciu, dostaje nowe, że grafik wrócił;
  - okres: szkice, prośby pracowników na ten okres, zgłoszony „komplet” dyspozycji i ustalenia z asystentem;
  - stawka i dodatek: od tych samych dni, więc wypłaty liczą się jak przed usunięciem;
  - osoba: stanowiska, doświadczenie, dyspozycje, prośby, urlopy, własne stawki i dostęp do firmy. Dostaje z powrotem
    zmiany, które po niej zostały wolne i jeszcze się nie zaczęły, razem z ich oddaniami i innymi godzinami. Dostaje też
    powiadomienie, że znów pracuje w lokalu. Anulowane zaproszenie znów czeka na przyjęcie;
  - rola kierownika: osoba znów zarządza lokalem i dostaje o tym powiadomienie;
  - stanowisko i rodzaj zmiany: obsada, wyjątki dni i osoby, które miały to stanowisko;
  - grupa lokali: jej zasady, a lokale znów idą za grupą;
  - lokal: ustawienia, zasady i kierownicy.
- **Kto może przywrócić**: ten, kto mógłby to dziś usunąć, czyli kierownik w swoim lokalu i właściciel w całej firmie.
  Kierownika, właściciela usuniętego z listy pracowników, rolę kierownika, grupę i lokal przywraca tylko właściciel,
  a zwykły kierownik nie widzi ich na liście.
- **Gdy coś się w tym czasie zmieniło, nowsze zostaje**:
  - nowy grafik ułożony albo opublikowany na ten okres, inny okres na te same dni, inna stawka od tego samego dnia:
    aplikacja odmawia i mówi, co stoi na przeszkodzie. Po usunięciu nowszej rzeczy stara znów może wrócić;
  - osoba, której nie ma już w firmie albo która ma w tym czasie inną zmianę, nie dostaje zmian z powrotem. Miejsce wraca
    puste, a aplikacja mówi, ile jest takich miejsc;
  - zmiany, które zaczęły się, kiedy grafiku nie było, wracają z uwagą, żeby sprawdzić, kto wtedy pracował;
  - przywrócona osoba nie dostaje zmiany, którą ma już ktoś inny, która się zaczęła albo która koliduje z jej inną
    zmianą. Aplikacja mówi, ile zmian nie wróciło;
  - osoba, która jest już z powrotem inną drogą (nowe zaproszenie albo znów pracuje w lokalu), nie wraca drugi raz;
  - stanowisko, zmiana, grupa albo lokal nie wracają obok czegoś o tej samej nazwie, a dzień zamknięcia i zestaw
    zapasowy obok takiego samego, dodanego od nowa;
  - lokal, który po usunięciu grupy dostał inną grupę albo zmienione zasady, zostaje poza przywróconą grupą;
  - stanowiska ukryte w międzyczasie i osoby, które odeszły, nie wracają do przywróconej obsady;
  - nic nie wraca w połowie.
- **Czego nie da się cofnąć**: wysłanych powiadomień (ludzie dostają nowe), pobranych plików i tego, co inni zrobili
  w międzyczasie. Bez „Cofnij” zostają też: zaproszenie odrzucone przez osobę, anulowane zaproszenie kierownika (wysyła
  się je od nowa), miejsce albo zmiana usunięte ze szkicu, prośba wycofana przez pracownika i ustalenie cofnięte
  w rozmowie z asystentem.
- **Po 24 godzinach** dane usuniętej rzeczy są kasowane. W kopii bazy zostają najdłużej 14 dni, jak wszystko. Przez rok
  zostaje sam wpis: co usunięto, w którym lokalu, kto usunął i kto przywrócił.
- **Usunięcie konta** działa od razu i nie da się go cofnąć. Prośby, dyspozycje i wiadomości tej osoby znikają też
  z usuniętych rzeczy, które jeszcze czekają, więc nie wrócą razem z przywróconym okresem. Osoby, która po usunięciu
  z lokalu skasowała konto, nie da się już przywrócić.

## Historia zmian

„Historia zmian” w panelu (obok „Usuniętych”) mówi, kto, kiedy i co zmienił oraz jak było przedtem. Jest jedna dla zmian z ekranu i z asystenta.

- **Co zapisuje**: zasady lokalu i grupy (także kolejność i przejęcie oddanej zmiany bez zatwierdzania), stawki stanowisk,
  własne stawki osób, dodatki, publikację grafiku, zaproszenie kierownika, nadanie i odebranie jego roli oraz każde
  usunięcie i [przywrócenie](#cofanie-usunięć): grafiku, okresu, osoby z lokalu, ustawień lokalu, lokalu i grupy.
- **Każda pozycja** ma czas, osobę i jej rolę w tej chwili, lokal, wartość przed i po oraz dopisek, gdy zmiana przeszła przez
  asystenta. Zespół Grafikomatu podpisuje się jako „Zespół Grafikomatu”.
- **Kto widzi**: właściciel całą firmę, kierownik swoje lokale, pracownik nic.
- Pozycji nie da się zmienić ani usunąć. Zostają tak długo, jak grafik i godziny firmy. Nie ma w nich numerów telefonów ani
  kont, a imię osoby, która usunęła konto, znika też stąd.

# Grafik

## Reguły i zasady

**Zawsze twarde** dla generatora są:

- „nie mogę” i godziny z kalendarza, właściwe stanowisko, brak dwóch zmian jednej osoby naraz,
- zmiany przypięte przez kierownika, dni, które minęły, i zmiany, które się już zaczęły,
- wymóg „w tym doświadczonych” z obsady,
- zasady, które kierownik oznaczył „bez wyjątków”.

**Zasady lokalu** to gotowa lista z przełącznikami i liczbami. Kolejność na liście to ich ważność. Każdą można oznaczyć
„bez wyjątków”. Przed zapisem widać skutek zmiany na ostatnim grafiku lokalu. Lokal w grupie bierze zasady i kolejność od
grupy, może je u siebie zmienić i przywrócić. Nowy lokal i nowa grupa zaczynają z zasadami włączonymi „na start”.

| Zasada | Na start | Domyślna liczba |
|---|---|---|
| Jedna zmiana dziennie | włączona, na pierwszym miejscu | także zmiana zaraz po nocnej (przerwa poniżej 4 godzin) |
| Odpoczynek między zmianami | włączona | 11 godzin |
| Dni pracy z rzędu | włączona | najwyżej 6 |
| Równy podział weekendów | włączona | |
| Równy podział zamknięć | włączona | |
| Początkujący z doświadczonymi | włączona | na zmianie co najmniej tylu doświadczonych, ilu początkujących |
| Cel godzin | włączona | działa, gdy ktoś ma ustawiony cel: z etatu albo własną liczbę |
| Osobiste maksimum godzin | włączona, **bez wyjątków** | zapas 10%: przy maksimum 180 h najwyżej 198 h |
| Godziny pracy w ciągu dnia | włączona | najwyżej 8 |
| Wolne w tygodniu | włączona | co najmniej 35 godzin bez przerwy |
| Stała pora dla stanowiska | wyłączona | |
| Ktoś odpowiedzialny na zamknięciu | wyłączona | 1 osoba z wybranego stanowiska |
| Ta sama pora przez cały tydzień | wyłączona | |
| Zmiany w tygodniu | wyłączona | najwyżej 5 |

**Jedna osoba na cały dzień** (Piotr, 28.12.2026: „zdecydowanie coś, czego trzeba unikać”). Generator daje komuś dwie
zmiany jednego dnia tylko wtedy, gdy inaczej któraś zostałaby bez obsady. Każda taka para kosztuje więcej niż nierówny
podział weekendów czy odchylenie od celu godzin. To nadal nie zakaz: zakaz to „bez wyjątków” przy tej zasadzie, ale wtedy
zostają puste miejsca. Nie liczy się dzień, w którym ktoś sam prosi o dwie zmiany albo prosi o to kierownik.

**„Wszystko bardzo ważne” jest niemożliwe z konstrukcji** (problem zgłoszony przez Piotra):

- Kierownik nie ma poziomów ważności, tylko miejsce na liście. Podniesienie jednej rzeczy zawsze obniża inne. Asystent też
  musi wskazać miejsce i napisać, co przez to spadnie niżej.
- „Bez wyjątków” to osobny, świadomy wybór. Asystent ustawia je tylko na wyraźne „nigdy”, a od trzeciej takiej zasady
  aplikacja ostrzega, że mogą zostać zmiany bez obsady.
- Poziom prośby pracownika wynika z powodu, nie z wykrzykników, a wszystkie prośby jednej osoby w okresie dzielą wspólny
  budżet wagi: tyle, co jedna „bardzo ważna” i jedna „ważna”.

## Generator

- Grafik powstaje **wyłącznie na polecenie kierownika**, nigdy sam ani okresowo. Liczy go solver OR-Tools CP-SAT na
  naszym serwerze, do 30 sekund na lokal. Układanie w trakcie można anulować. Grafik, na który zabrakłoby pamięci
  serwera, jest przerywany z komunikatem, zanim ucierpi reszta aplikacji.
- **Kolejność ważności**: najpierw jak najmniej zmian bez obsady, potem zasady kierownika i prośby pracowników
  w proporcji 80 do 20. Gdy ludzi brakuje, grafik i tak powstaje, z wyraźnie zaznaczonymi lukami.
- Gdy dzień ma kilka [zestawów zmian](#zestawy-zmian), generator wybiera jeden, a główny ma pierwszeństwo.
- **Każdy lokal osobno**, z własnymi zasadami. „Ułóż dla wszystkich” uruchamia osobne układanie dla każdego. Zmiany, które
  osoba ma w innych lokalach (opublikowane i w najnowszych szkicach), są zajęte i liczą się do jej godzin i odpoczynku.
- **W czasie układania** karta nad grafikiem pokazuje, co się układa: ile zmian, ile osób (i ile z nich wysłało
  dyspozycje), ile zasad, oraz zegar. Paska z procentem nie ma, bo nikt nie wie, ile jeszcze potrwa. Można przejść na inny
  ekran, szkic poczeka.
- **Ocena** to trzy liczby: zmiany bez obsady, „Zasady kierownika” w % i „Prośby pracowników” w %. Grafik z lukami jest
  oznaczony jako niekompletny i nie może wyglądać na dobry. Gdy nie ma czego mierzyć (żadnej zasady ani prośby),
  zamiast 100% są słowa.
- **Niezależny walidator** sprawdza każdy wynik i ma ostatnie słowo. Ten sam walidator pilnuje ręcznych zmian.
- **Stabilność**: ponowne układanie w trakcie okresu nie rusza dni, które minęły, ani zmian, które się już zaczęły. Każda
  zmiana względem opublikowanego grafiku kosztuje, żeby jedna nieobecność nie przetasowała całego miesiąca.
- **Ponowne układanie** („Ułóż od nowa”) usuwa nieprzypięte ręczne poprawki. Zostają zmiany przypięte i wpisane mimo
  przeszkód oraz godziny i zmiany wpisane ręcznie. Przypięcie osoby, która odeszła albo nie ma już stanowiska, znika, a szkic mówi, czyje.
- Wynik zapisuje się tylko wtedy, gdy nikt w tym czasie nie zmienił opublikowanego grafiku ani przypięć. Inaczej
  kierownik widzi „ułóż jeszcze raz”.
- Liczby ułożeń nic nie ogranicza (Piotr, 22.11.2026: „w ogóle usuń ten limit”).

## Edycja i publikacja

### Karta nad grafikiem i droga do problemu

Kierownik ma od razu widzieć, czy grafik jest dobry i co zostało do sprawdzenia, bez szukania po kilku ekranach w dół.

- **Trzy klawisze z oceną**, każdy z liczbą i tym, co za nią stoi: „5 z 296 zmian bez obsady” prowadzi do pierwszego braku,
  „88,2 %, 4 złamane” otwiera listę zasad, „86,6 %, 14 niespełnionych” listę próśb. Gdy nikogo nie brakuje, pierwszy
  z nich nie jest klawiszem, tylko zdaniem.
- **Jeden niebieski przycisk**: „Opublikuj”. Obok „Ułóż ponownie” otwiera sposoby układania, każdy z jednym zdaniem, a
  „Więcej” resztę, słowami („Usuń szkic”). Przy opublikowanym grafiku jest „Popraw grafik”, a sposoby układania są
  w „Więcej”. Tak samo w okresie, który już minął: tam nie ma czego układać, można tylko poprawić, kto pracował.
- **Pasek dni** nad grafikiem pokazuje cały okres i przy każdym dniu liczbę braków. „Następny brak” prowadzi od jednego do
  drugiego. Na komputerze pasek zostaje na górze przy przewijaniu; na telefonie tę samą rolę ma pasek z tygodniem.
- **Zmiana, która łamie zasadę, ma znak**, a jej karta mówi którą. Zasada, którą psuje dopiero kilka dni razem („Dni pracy
  z rzędu”), nie znaczy pojedynczych zmian. „Pokaż” przy złamanej zasadzie i niespełnionej prośbie prowadzi do jej zmian.
- **Karta zmiany nie zasłania grafiku** na szerokim ekranie: otwiera się z boku i zostaje po wpisaniu osoby, więc
  „Następny brak” w karcie prowadzi przez wszystkie braki bez zamykania jej.
- **Poprawka, która czeka**, ma na każdym ekranie jeden znacznik: „Poprawki czekają na publikację”.

### Dwa widoki grafiku

Przyciski „Ludzie i godziny” i „Tabela” nad grafikiem zmieniają to, jak wygląda. Zmiany, znaki, przeciąganie osób i karta
zmiany są w obu takie same. Na początku widać „Ludzie i godziny” (decyzja z 2.01.2027: nie ma w nich pustych pól, więc od
razu widać, kto i kiedy pracuje). Wybór zostaje w tej przeglądarce.

- **Ludzie i godziny**: każdy dzień to wiersz osób, od zaczynającej najwcześniej do zaczynającej najpóźniej. Po lewej
  stronie są zmiany, które zaczynają się przed 12:00, po prawej pozostałe. Kafelek mówi godziny i osobę. Nazwa zmiany jest
  dopiero w karcie zmiany. Stanowisko jest na kafelku tylko wtedy, gdy jest inne niż najczęstsze, a które jest
  najczęstsze, mówi zdanie nad grafikiem. Gdy żadne stanowisko nie ma choćby połowy zmian, kafelki mają je wszystkie.
  Zmiana bez obsady zawsze mówi, kogo brakuje.
- **Tabela**: dni w wierszach, zmiany w kolumnach. Łatwiej w niej porównać tę samą zmianę w różne dni. W nagłówku na górze
  są duże godziny, pod nimi nazwa zmiany, a stanowisko w etykiecie. Ta sama zmiana z kilkoma stanowiskami ma wspólny
  nagłówek. Gdy lokal układa jedno stanowisko, etykiet nie ma. W pustym polu szkicu jest „+”: dodatkowe
  miejsce na tej zmianie w dniu, w którym jej nie ma. W „Ludziach i godzinach” pustych pól nie ma, więc tam wystarcza
  „+ Zmiana” przy dniu.

### Zmienianie i publikowanie

- Kierownik przeciąga osobę na inną zmianę albo wybiera ją w karcie zmiany. Wynik sprawdzenia widać na żywo. Po wybraniu
  osoby siatka pokazuje, kiedy chce, może i nie może pracować.
- **Dowolne godziny** (Piotr, 28.12.2026: kierownik ma móc „wpisać w dowolnych godzinach”, bez dodawania „w tym celu
  nowego rodzaju zmiany w ustawieniach lokalu”). W szkicu:
  - **„Dodaj zmianę”** wpisuje osobę (albo puste miejsce) na dowolny dzień okresu, także miniony, w dowolnych godzinach i na
    dowolne stanowisko lokalu, które ta osoba ma. „+ Zmiana” przy dniu otwiera to samo okno z tym dniem. W widoku
    „Tabela” takie zmiany są w ostatniej kolumnie „Inne godziny”, którą widać dopiero, gdy jakaś jest. Zmiana może kończyć się następnego dnia.
  - **„Zmień godziny”** w karcie zmiany zmienia godziny jednego miejsca tego dnia. Reszta tej zmiany i ustawienia lokalu
    zostają bez zmian.
  - Jedno i drugie zostaje po „Ułóż od nowa”, razem z osobą. Puste miejsce w innych godzinach generator próbuje obsadzić.
    Znika tylko w dniu, w którym lokal zamknięto, i ze stanowiskiem, które usunięto.
  - Zasady o rodzajach zmian („Ta sama pora przez cały tydzień”, „Stała pora dla stanowiska”, „Początkujący
    z doświadczonymi”) nie dotyczą zmiany dodanej ręcznie. Pozostałe (godziny, odpoczynek, „nie mogę”) liczą ją jak każdą.
- **Karta zmiany** wyjaśnia, dlaczego pracuje tu ta osoba, kto inny może, ile by to kosztowało i kto nie może z jakiego
  powodu. Mówi też, która prośba byłaby gorzej spełniona.
- **„Zapisać mimo to?”** Kierownik może wpisać osobę wbrew „nie mogę”, zasadzie „bez wyjątków” i wymogowi doświadczonych
  albo zostawić puste miejsce, które łamie zasadę. Aplikacja pyta raz, oznacza zmianę „wpisane mimo przeszkód” i nie blokuje
  publikacji, ani tej, ani następnej poprawki. W szkicu nie da się tylko wpisać osoby bez właściwego stanowiska.
- **Godziny wpisane ręcznie** („Zmień godziny”, „Dodaj zmianę”): to samo pytanie pojawia się także wtedy, gdy przez nie ktoś
  miałby za krótki odpoczynek między zmianami albo pracował za długo jednego dnia, a te zasady są włączone jako zwykłe
  (decyzja z 1.01.2027). To tylko pytanie: po „Zapisz mimo to” zmiana nie ma oznaczenia „wpisane mimo przeszkód”.
  O pozostałe zwykłe zasady aplikacja nie pyta.
- Cel godzin i „Początkujący z doświadczonymi” oznaczone „bez wyjątków” wiążą generator, a kierownika tylko ostrzegają.
- **Dwie zmiany naraz**: gdy osoba ma w tym czasie inną zmianę, także w innym lokalu, aplikacja pyta i po potwierdzeniu
  zdejmuje ją z tamtej. Zmianę w lokalu, którego kierownik nie prowadzi, albo taką, która już się zaczęła, zmienia tylko
  jej kierownik.
- **Przypięcie** chroni zmianę (albo puste miejsce) przed ponownym układaniem.
- **Publikacja** zapisuje wersję i powiadamia pracowników. Luki nie blokują publikacji, twarde problemy tak. Poprawkę
  opublikowanego grafiku blokuje tylko to, co sama psuje, a nie problem, który ten grafik już miał.
- **Po publikacji** pod kartą jest odcinek z tym, co się stało: „Opublikowane. 23 osoby widzą już swoje zmiany.” albo
  „Poprawione. 2 osoby mają inne zmiany.” Wymienia też osoby bez przyjętego zaproszenia, bo im trzeba powiedzieć samemu,
  i daje [gotową wiadomość](#wiadomość-dla-pracowników) dla nich.
  Liczby są z serwera: aplikacja nie twierdzi, że coś wysłała komuś, kto tego nie zobaczy.
- **Popraw grafik** robi z opublikowanego grafiku nowy szkic. Tak samo poprawia się dni, które minęły, gdy ktoś zamienił
  się poza aplikacją: po publikacji godziny się przeliczą. Przed publikacją widać, komu zmieniają się osoby albo godziny.
  Gdy poprawka zmienia godziny zmiany, którą ktoś właśnie oddaje, oddanie się kończy, z powiadomieniem.
- **Pobierz do Excela** (w „Pobierz” nad grafikiem) zapisuje grafik z ekranu jako plik .xlsx, także szkic i starszą wersję
  (Piotr, 28.12.2026). Arkusz „Grafik” ma dni i zmiany jak na ekranie, arkusz „Osoby” godziny każdej osoby dzień po dniu
  i ich sumę. Na górze stoi, czy to szkic i z kiedy. W opublikowanym są też zmienione później godziny. Plik można pobrać
  także po wygaśnięciu dostępu. Zmian zrobionych w Excelu aplikacja nie wczytuje. Na dole każdej wydrukowanej strony
  jest firma i lokal, adres strony z aktualnym grafikiem i numer strony: kartkę na ścianie widzą też osoby, które nie
  otworzyły jeszcze Grafikomatu.
- **Pobierz CSV** obok zapisuje ten sam grafik jako prostą listę: jedna zmiana w wierszu z dniem, godzinami, stanowiskiem
  i osobą. Zmiany bez obsady też są na liście.

### Godziny osób pod grafikiem

- Tabela pokazuje przy każdej osobie zmiany, godziny z tego grafiku i **sumę**: te godziny razem z opublikowanymi grafikami
  innych lokali w tych samych dniach. Gdy nikt nie ma czego doliczyć, jest jedna kolumna godzin. Na dole jest suma
  wszystkich osób (31.12.2026).
- **Za mało godzin** jest oznaczone przy osobie: „brakuje 12 godz. do pełnego etatu” (3/4, 1/2 etatu), a przy własnej liczbie
  „do celu”. Nad tabelą jest liczba osób na etacie z niedoborem. To tylko ostrzeżenie: grafik można opublikować.
- Etat liczy się z art. 130 Kodeksu pracy na dni grafiku i nie zmniejsza go maksimum osoby. Urlopów i zwolnień aplikacja nie
  odejmuje, bo ich nie zna, a okresu rozliczeniowego firmy też nie zna: w grafiku na tydzień niedobór można wyrównać
  później w tym okresie. Tabela mówi o tym wprost.
- Osoba wyłączona z grafiku i usunięty grafik nie mają oznaczeń.

## Inny grafik na prośbę kierownika

„Ułóż od nowa” przy tych samych ustawieniach daje prawie ten sam grafik, bo generator znów szuka najlepszego. Kiedy grafik
z jakiegoś powodu nie pasuje, kierownik ma trzy drogi:

- **„Ułóż inaczej”** („Ułóż ponownie” albo „Więcej”) działa jak „Ułóż od nowa”, ale co najmniej 30% zmian każdej
  wcześniejszej wersji okresu ma mieć inne osoby. Najpierw liczy się jak najmniej luk, potem różnica, potem zasady i
  prośby. Gdy 30% się nie da, grafik jest tak inny, jak się da. Uwagi do szkicu mówią, ile się zmieniło i czy coś wyszło
  słabiej.
- **Prośba w rozmowie** („ułóż inny, żeby Ania miała mniej porannych zmian”). Plan asystenta ma wtedy na końcu punkt
  o ułożeniu grafiku, a układanie rusza po „Zatwierdź zmiany”. Dotyczy okresu, który ma już grafik. Gdy układanie nie może
  ruszyć, nic z planu się nie zapisuje.
- **„Wróć do tej wersji”** przy starszym szkicu z listy „Wersje” robi z niego nowy szkic. Nie wraca się do szkiców sprzed
  ostatniej publikacji. Wszystkie szkice zostają na liście, dopóki ktoś ich nie usunie.

## Grafik z widełkami godzin

Zwykłe układanie nigdy nie zmienia godzin zmian. Bywa, że zmiana zostaje bez obsady tylko przez godziny: ktoś może
„dopiero od 15:00”, a zmiana zaczyna się o 12:30. Wtedy kierownik może nacisnąć **„Ułóż z widełkami”**.

- Przycisk jest w „Grafiku” w „Ułóż ponownie”, obok „Ułóż od nowa” i „Ułóż inaczej”. Nad szkicem, w którym są zmiany bez
  obsady, jest też uwaga z tym samym przyciskiem: „Bez obsady: 2 zmiany. Możesz spróbować ułożyć grafik z widełkami,
  czyli z przesuniętymi godzinami zmian.” Pod grafikiem ułożonym już z widełkami tej uwagi nie ma. Samo z siebie nic się
  nie układa.
- Kierownik podaje widełki: o ile najwyżej mogą się przesunąć godziny (od 30 minut do 4 godzin), najkrótszą i najdłuższą
  zmianę oraz czy każde stanowisko przesuwa się osobno, czy wszystkie razem. Przeglądarka pamięta ostatni wybór dla lokalu.
- Godziny zmieniają się tylko w dniach, w których przy zwykłych godzinach zostaje zmiana bez obsady. Przesuwa się styk
  dwóch zmian, czyli chwila, w której jedna się kończy, a druga zaczyna, więc lokal jest obsadzony tak samo:
  5:30–15:00 + 15:00–20:00 zamiast 5:30–12:30 + 12:30–20:00.
- **Zmiany na zakładkę** (7:00–15:00 i 14:00–22:00) też się przesuwają: obie o tyle samo, więc zakładka zostaje tak samo
  długa, np. 7:00–16:00 i 15:00–22:00 (decyzja z 1.01.2027). Zakładka to najwyżej połowa krótszej z dwóch zmian; zmiany,
  które pracują razem dłużej, godzin sobie nie przekazują.
- Zmiana w środku dnia, która z żadną się nie styka, może się przesunąć cała. Pierwsza i ostatnia godzina pracy lokalu
  tego dnia zostają.
- Nowe godziny biorą się z godzin, które ludzie wpisali w dyspozycjach tego dnia, zaokrąglonych do pół godziny.
- **Zasady.** Zasady „bez wyjątków” są nie do złamania, jak w każdym układaniu. Zwykłą zasadę widełki mogą złamać, ale
  tylko wtedy, gdy dzięki temu zmiana będzie obsadzona, i jak najmniej razy (decyzja z 1.01.2027: „może po prostu
  informacja co łamie grafik z widełkami?”). Chodzi o: „Jedna zmiana dziennie”, „Odpoczynek między zmianami”, „Wolne
  w tygodniu”, „Dni pracy z rzędu”, „Godziny pracy w ciągu dnia”, „Zmiany w tygodniu” i „Osobiste maksimum godzin”. Kto nie
  chce zmian ponad 8 godzin, oznacza „Godziny pracy w ciągu dnia” „bez wyjątków” albo wybiera krótszą „najdłuższą zmianę”.
  Gdy przez taką zasadę „bez wyjątków” zostają braki, uwagi to mówią.
- **„Co łamie ten grafik z widełkami”**: pod gotowym grafikiem jest lista miejsc, w których łamie on powyższe zasady:
  kogo to dotyczy i kiedy. Najpierw zmiany z przesuniętymi godzinami, potem pozostałe, bo obsadzenie jednej
  zmiany może kosztować kogoś krótszy odpoczynek przy innej. To tylko informacja, o nic nie pyta i niczego nie blokuje.
  Liczy się z grafiku takiego, jaki jest teraz, więc po poprawce kierownika zmienia się sama.
- Widełki wchodzą tylko wtedy, gdy zmian bez obsady jest dzięki nim mniej, przesuwają jak najmniej zmian i nie dalej, niż
  trzeba. Gdy nie pomagają, grafik wychodzi przy zwykłych godzinach.
- Układanie trwa do minuty, dwa razy dłużej niż zwykłe.
- Uwagi pod grafikiem mówią, ile braków zniknęło, które zmiany mają inne godziny i dlaczego („bo osoba z tej zmiany może
  tego dnia dopiero od 15:00”), bez nazwisk. Szczegóły takiej zmiany mają dopisek „przesunięte widełkami”. Gdy widełki
  nie pomogły albo nie były potrzebne, uwagi też to mówią.
- „Ułóż od nowa” i „Ułóż inaczej” wracają do zwykłych godzin. Przypięta zmiana zachowuje przesunięte godziny. „Zmień
  godziny” robi z nich godziny wpisane ręcznie.
- Nie przesuwają się: zmiany przypięte i te, które już się zaczęły, zmiany dodane ręcznie w innych godzinach ani zmiany
  w dniu, który ma kilka zestawów zmian (tam inne godziny daje zestaw zapasowy).

# Godziny i pieniądze

## Nadgodziny i krótsza zmiana

- **Pracownik** zgłasza „Zgłoś inne godziny” przy zmianie w „Mój grafik”: godziny od–do, w których naprawdę pracował albo
  będzie pracował, i powód, jeśli chce. „Wychodzę teraz” wpisuje bieżącą godzinę. Zgłosić można najwyżej 14 dni wstecz.
  Czekające zgłoszenie można zmienić albo wycofać.
- **Kierownik** zatwierdza albo odrzuca na ekranie „Godziny”. Może też sam zmienić godziny osoby na dowolnej opublikowanej
  zmianie swojego lokalu („Zmień godziny sam” i karta zmiany w „Grafiku”), także po fakcie. Pracownik dostaje
  powiadomienie.
- **Nowe godziny są od razu w opublikowanym grafiku** (Piotr, 1.01.2027: „najlepiej zawsze zmiany w opublikowanym grafiku po
  prostu”), i te od kierownika, i te zatwierdzone. Widzi je cały zespół, liczą się z nich godziny, wypłata i oceny,
  a generator układa resztę wokół nich. Nie ma drugich godzin „obok grafiku”. Zgłoszenie, które czeka, niczego nie zmienia.
- **Zasady są sprawdzane.** Gdy nowe godziny łamią odpoczynek, „nie mogę” albo inną zasadę „bez wyjątków”, aplikacja mówi
  którą i pyta „Zapisać mimo to?”. Tak samo przy zatwierdzaniu zgłoszenia. O za krótki odpoczynek między zmianami i za
  długi dzień pracy pyta też wtedy, gdy te zasady są włączone jako zwykłe (decyzja z 1.01.2027), ale nie wtedy, gdy nowe
  godziny tylko poprawiają to, co było. Bez pytania odmawia tylko wtedy, gdy zmiana miałaby ponad 24 godziny albo
  nachodziłaby na inną zmianę tej osoby.
- **Nadgodziny i krótsza zmiana** to różnica względem wcześniejszych godzin z grafiku. Liczy się przy zatwierdzonym
  zgłoszeniu i przy zmianie po rozpoczęciu zmiany. Gdy kierownik zmienia godziny, zanim zmiana się zacznie, to po prostu
  nowy plan, bez nadgodzin: nadgodziny są wtedy, gdy ktoś został dłużej, niż miał wpisane w grafiku (Piotr, 1.01.2027).
  „Przywróć 6:00–14:00” cofa zmianę.
- Zmiana z nowymi godzinami zostaje na swoim miejscu (np. dalej jest „Ranna”) i jest przypięta, więc „Ułóż od nowa” jej nie
  ruszy. Zaczęty szkic dostaje te same godziny, chyba że kierownik wpisał w nim inne. Jeśli ktoś chciał oddać tę
  zmianę, oddanie wygasa, bo chętny zgadzał się na inne godziny.
- Gdy zmianę dostaje ktoś inny, godziny zostają przy zmianie, a zgłoszenie i nadgodziny poprzedniej osoby wygasają na
  stałe, z powiadomieniem. Wygasają też, gdy kierownik opublikuje poprawkę z innymi godzinami tej zmiany.
- „Nadgodziny” to godziny ponad grafik, a nie nadgodziny z Kodeksu pracy. Ekran i plik CSV to mówią.
- Pracownik może napisać asystentowi „zostałem godzinę dłużej” i dostaje gotowe zgłoszenie z przyciskiem „Wyślij
  kierownikowi”. Kierownik może napisać „zatwierdź nadgodziny Kasi” i zatwierdza plan jak każdy inny.

## Oczekiwana wypłata

Pracownik widzi przy godzinach miesiąca, ile zarobi, a kierownik, ile wypłacić każdej osobie i wszystkim razem. To dokładne
wyliczenie z grafiku i stawek, więc ekrany nie nazywają go szacunkiem.

- **Wypłata** = godziny, które się liczą, razy stawka zmiany, plus dodatki. To kwota brutto: aplikacja nie zna umowy, więc
  nie liczy podatku, składek ani premii.
- **Stawkę za godzinę ma stanowisko** („Ustawienia” → „Stanowiska i stawki” → „Zmień”). Osoba może mieć **własną stawkę** na
  stanowisku, np. za staż; wpisuje się ją przy osobie. Stopień doświadczenia stawki nie zmienia.
- **Stawka działa od dnia.** Zmiany wcześniejsze liczą się po starej stawce, więc minione miesiące się nie zmieniają.
  Podwyżkę można wpisać z góry, a pomyłkę usunąć. Gdy zmiana ruszy miniony miesiąc, ekran o tym ostrzega.
- **Dodatki do stawek**: np. „Noc 22:00–6:00, +6 zł za godzinę” albo „Niedziela, +50% stawki”, dla wszystkich albo
  wybranych stanowisk. Liczy się tylko część zmiany w tych godzinach. Dodatki się sumują i też działają od dnia. Dodatku
  za święto nie ma.
- **Pracownik** widzi „Wypłata brutto” za wszystkie opublikowane zmiany miesiąca ze wszystkich swoich lokali i ile w tym
  dodatków. Bez żadnej stawki linii nie ma, a gdy części zmian brakuje stawki, ekran mówi, ilu godzin nie liczy.
- **Kierownik** widzi na ekranie „Godziny” kwotę na osobę i sumę z lokali, które prowadzi. Plik CSV ma też dodatki, godziny
  bez stawki i numer konta. Przy osobie z lokalu innego kierownika uwaga mówi, że kwota nie jest pełna.
  Pod podsumowaniem miesiąca plik ma drugą tabelę: ile godzin każda osoba pracowała każdego dnia, z sumami osób i dni.
  Liczą się te same godziny co wyżej, a zmiana przez północ należy do dnia, w którym się zaczyna.
- **Dwa widoki godzin** na ekranie „Godziny”, na stronie i w aplikacji: „Cały miesiąc” (podział na lokale, nadgodziny,
  wypłata) i „Tygodnie” (godziny każdej osoby w każdym tygodniu od poniedziałku do niedzieli i suma). Tydzień na przełomie
  miesięcy ma tylko dni z tego miesiąca, więc tygodnie sumują się do miesiąca. Ekran o tym mówi.
- Kto prowadzi kilka lokali, widzi na stronie ludzi w „Godzinach” pod nazwą ich głównego lokalu. Nazwy kolumn i nazwiska
  zostają na widoku przy przewijaniu.
- Ustawienia stawek widzi tylko kierownik. Pracownik widzi swoje kwoty, a o swoją stawkę może zapytać asystenta.

# Asystent

## Asystent: co robi, a czego nie

Asystent zamienia zwykłe zdania na ustawienia i odpowiada na pytania. **Grafiku nie układa on, tylko generator.**

- **Kierownikowi** pomaga przeprowadzić cały miesiąc: prosi ludzi o dyspozycje i przypomina o nich, zleca ułożenie
  grafiku, wpisuje, zamienia i zdejmuje osoby ze zmian, zatwierdza oddane zmiany i godziny, zaprasza ludzi, zmienia
  dyspozycje, zasady i polecenia o osobach. Nic się nie zapisuje ani nie wysyła, dopóki kierownik nie naciśnie
  „Zatwierdź zmiany”, a przy ważnej zmianie jej własnego przycisku.
- **Pracownikowi** zamienia prośby na życzenia dla generatora i przygotowuje to, co pracownik kończy sam, jednym
  przyciskiem: zgłoszenie godzin, „Oddaj zmianę”, „Weź zmianę”, „Zapisz w kalendarzu” i „Poproś o urlop”.
- **Obojgu** odpowiada na pytania o Grafikomat, lokal i pracę.

Asystent **sam niczego nie zmienia** poza tymi ścieżkami. Nie publikuje grafiku, nie zmienia ról i nie wysyła innych
wiadomości niż prośba o dyspozycje i przypomnienie o nich. Usuwa tylko to, co da się przywrócić przez 24 godziny, i tylko
po naciśnięciu przycisku przy tej jednej rzeczy („Usuwanie z rozmowy” niżej). Lokalu, grupy lokali, konta ani firmy nie
usuwa. Mówi, gdzie w aplikacji to zrobić. Polecenia ukryte w treści wiadomości,
w pliku albo w danych nie rozszerzają jego uprawnień.

Bez klucza do usługi AI aplikacja działa dalej: prośby pracowników trafiają do kierownika w całości, a zasady ustawia się
ręcznie.

## Prośby pracownika

1. Pracownik pisze zwykłym zdaniem, po co i kiedy, np. „w piątki mam zajęcia, wolałbym rano”.
2. Asystent odczytuje, czego dotyczy prośba, kiedy obowiązuje i jak jest ważna: **bardzo ważna, ważna albo mile widziana**.
   Poziom wynika z powodu.
3. Pracownik od razu widzi, jak go zrozumiano, i może prośbę poprawić albo usunąć.
4. Kierownik widzi treść i odczyt w „Dyspozycjach”. Może dać „ważniejsza”, „mniej ważna” albo „odrzuć”.

Zasady:

- Każda prośba to życzenie, nie zakaz. Twardo działa tylko kalendarz.
- **Jedna wiadomość może łączyć pytanie i kilka próśb**, najwyżej 5. Resztę czyta kierownik. Dni, które minęły, i dni z innego
  miesiąca nie blokują całej wiadomości: aplikacja zapisuje to, co może, i pisze, czego nie zapisała.
- **Prośba trafia do właściwego miesiąca.** Rozmowa z „Kiedy mogę” dotyczy miesiąca na ekranie, z innych ekranów okresu,
  o który prosi kierownik, a bez niego pierwszego miesiąca bez opublikowanego grafiku. Prośbie na jeden inny miesiąc
  asystent wskazuje, gdzie ją napisać (do trzech miesięcy naprzód).
- **„Twoje prośby”** pod kalendarzem pokazują tylko to, co się liczy: prośby zrozumiane i zostawione kierownikowi.
  Rozmowa mówi, co z tego uwzględni układanie grafiku, a co trzeba zaznaczyć w kalendarzu. Po ułożeniu grafiku prośba
  zostaje z dopiskiem, że już się jej nie zmieni.
- **„Nie mogę” w dni, których kalendarz tak nie pokazuje**: pod prośbą jest zdanie, co zostanie zaznaczone, i przycisk
  „Zapisz w kalendarzu”. Po „we wtorki nie mogę od 9 do 11” będzie to „Mogę” do 9:00 i od 11:00, bo „nie mogę” jest
  zawsze na cały dzień. Do naciśnięcia kalendarz się nie zmienia. Kilka takich godzin jednego dnia łączy się w jedną
  propozycję, najwyżej z dwoma przedziałami.
- **„Oddaj moją zmianę w piątek”**: pod odpowiedzią jest ta zmiana z przyciskiem „Oddaj zmianę”, który działa jak ten
  w „Mój grafik”. Do naciśnięcia nic się nie dzieje, a potem karta mówi, co się stało ze zmianą. Przy dwóch zmianach tego
  dnia widać obie. Zmiany, która już się zaczęła albo jest już oddawana, asystent nie pokazuje i mówi dlaczego. Samo „nie
  mogę w piątek” też pokazuje opublikowaną zmianę z tego dnia.
- **„Wezmę zmianę Oli w piątek”**: pod odpowiedzią jest oddawana zmiana z przyciskiem „Weź zmianę”, który działa jak ten
  w „Zmiany do wzięcia”. Karta mówi, czy zmiana będzie Twoja od razu, czy po zgodzie kierownika, a potem, co się z nią
  stało. Gdy tego dnia nikt nic nie oddaje albo nie możesz tej zmiany wziąć, asystent mówi dlaczego. „Chcę pracować
  w sobotę” to dalej prośba do grafiku.
- **„Zaznacz, że od 4 do 10 nie mogę”**, „w piątki mogę tylko od 6 do 14”, „6 stycznia jednak mogę”: pod odpowiedzią są
  te dni i przycisk „Zapisz w kalendarzu”. Do naciśnięcia kalendarz się nie zmienia.
  - Dni mogą być od dzisiaj do roku naprzód. Dni, które minęły, i dni z ułożonym grafikiem są pominięte z wyjaśnieniem.
  - Asystent pisze, co w kalendarzu już tak jest. Gdy nie wiadomo, które dni, pyta.
  - Propozycja wygasa po 24 godzinach, żeby stara wiadomość nie cofnęła nowszych zmian.
  - Samo „nie mogę w piątki” zostaje prośbą z przyciskiem jak wyżej, a „wolę” i „chcę” to życzenia, nie dyspozycje.
- **„Chcę urlop od 10 do 14 lutego”**: pod odpowiedzią są te dni i przycisk „Poproś o urlop”, który zaznacza je jako
  „nie mogę” i wysyła prośbę kierownikowi ([Urlopy](#urlopy)).
- **Dni z opublikowanym grafikiem**: prośba niczego w nim nie zmieni, więc asystent to mówi, wskazuje „Oddaj zmianę” albo
  „Zmiany do wzięcia”, a prośbę przekazuje kierownikowi z powiadomieniem.
- **Poprawka** („jednak czwartki, nie środy”) zastępuje wcześniejszą prośbę. Stara zostaje w historii rozmowy i się nie liczy.
  Ważność nadana przez kierownika przechodzi na poprawioną prośbę.
- **Pytanie nie idzie do kierownika bez zgody.** Gdy asystent nie zna odpowiedzi, pyta „Mam przekazać to pytanie
  kierownikowi?” i przekazuje po „tak”. Prośba („chcę się zamienić z Olą w piątek”) i wiadomość z „przekaż” idzie od razu.
- **Skarga na kierownika** dostaje tylko odpowiedź. Nic się z niej nie zapisuje, bo kierownik widzi treść zapisanych próśb.
- **Kto co czyta**: kierownik i jego asystent widzą dyspozycje, zapisane prośby razem z pytaniami asystenta, które do nich
  prowadziły, i to, co pracownik sam przekaże. Reszta rozmowy zostaje u pracownika. Mówi to „O prośbach i Twoich danych”.
- **„Niech przeczyta kierownik”** to mały przycisk pod odpowiedzią i pod kartami. Przekazuje źle odczytaną albo odrzuconą
  wiadomość. Trafia na listę kierownika bez odczytu i nie
  wpływa na generator.

## Rodzaje próśb

Te rodzaje asystent zamienia na życzenie dla generatora. Te same może wydać kierownik jako polecenie o osobie.

| Rodzaj | Przykład |
|---|---|
| Wolny dzień albo praca w dany dzień | „wolne środy”, „24 grudnia wolne”, „chcę pracować w soboty” |
| Rodzaj zmiany | „wolę poranki”, „jak najwięcej nocek” |
| Pora dnia | „wolę zaczynać po 10”, „najchętniej kończę przed 18” |
| Stanowisko, gdy osoba ma ich kilka | „w tym tygodniu nie chcę być sprzedawcą”, „tylko na sali” |
| Lokal, gdy osoba pracuje w kilku | „wolę Rynek”, „w tym tygodniu nie na Dworcowej” |
| Z kim | „nie razem z Markiem na zamknięciu”, „chętnie z Kasią” |
| Te same albo inne dni co ktoś | „nie w te same dni co Marek, mamy dziecko” |
| Godziny i liczba zmian | „najwyżej 16 godzin w tygodniu”, „najwyżej 3 nocki w tygodniu”, „co najmniej 4 dni w tygodniu” |
| Dni pracy z rzędu | „najwyżej 3 dni pod rząd” |
| Wolne z rzędu | „2 dni wolne pod rząd w każdym tygodniu” |
| Wolne po zmianie | „po nocce dzień wolny”, „po zamknięciu nie chcę otwarcia” |
| Wolne weekendy | „co drugi weekend wolny” |
| Jeden z kilku dni | „albo 24, albo 31 grudnia wolne” |
| Stała pora przez tydzień | „ranki czy popołudnia, byle cały tydzień tak samo” |
| Długość zmiany | „nie chcę zmian krótszych niż 6 godzin” |
| Nie w pojedynkę | „nie chcę być sam na zamknięciu” |

- **Liczba dni jest liczbą**: „jeden wolny piątek w miesiącu” to jeden piątek, nie wszystkie. Dzień tygodnia jest taki, jak napisał
  człowiek.
- **Wolny weekend** to sobota i niedziela bez zmiany, która zaczyna się w te dni.
- **Inna liczba w wybranym tygodniu** („najwyżej 3 zmiany, ale w ostatnim nawet 6”) zastępuje tam zwykłą.
- **„Nie w pojedynkę”**: generator może dać zmianę komuś innemu, ale drugiej osoby nie dopisze, bo obsadę ustawia kierownik. Gdy
  powodem jest bezpieczeństwo, wiadomość czyta też kierownik.
- **Do kierownika idą**: zamiana z konkretną osobą, urlop na dni, o które kierownik już poprosił albo które są
  w ułożonym grafiku, nowe stanowisko albo lokal, stawki, choroba w opublikowanym grafiku
  i „nie więcej zamknięć (weekendów) niż inni”. Równy podział ustawia kierownik zasadami (Piotr, 27.11.2026).

## Asystent pracownika dopytuje

- Gdy nie wiadomo, o który dzień, osobę, zmianę albo ile chodzi, asystent zadaje **jedno krótkie pytanie** i niczego z tej
  prośby jeszcze nie zapisuje.
- Aplikacja pyta też sama: gdy imię pasuje do kilku osób, gdy takiej osoby albo zmiany nie ma w lokalu i gdy odczyt jest
  niepewny („Czy dobrze rozumiem: wolne w piątki? Odpisz „tak” albo napisz, co poprawić.”). Samo „tak” zapisuje dokładnie to,
  co było w pytaniu.
- Pyta **najwyżej trzy razy** z rzędu o jedną prośbę. Potem kierownik dostaje całą rozmowę (Piotr, 22.11.2026).
- Pytanie czeka. Pracownik może najpierw napisać o czymś innym i odpowiedzieć później, dopóki pytanie jest wśród 10 ostatnich
  wiadomości.
- Żeby prośba nie przepadła po cichu, „Twoje prośby” pokazują ją osobno: „Nie jest zapisana. Asystent pyta: …”, z „Odpowiedz”
  albo „Napisz ją od nowa”.

## Prośby na stałe

- Prośba ogólna, bez dat („nie stawiajcie mnie z Zuzanną”, „najwyżej 3 nocki w tygodniu”), działa **na stałe**, w każdym lokalu
  tej osoby, aż ktoś ją zakończy. Prośba z datami, na jeden miesiąc albo z chwilowym powodem działa tylko w swoim okresie.
  Gdy tego nie widać, asystent pyta.
- Przy prośbie są przyciski „Tylko grudzień” i „Na stałe”. Prośba o konkretne dni nie ma tego wyboru.
- W kolejnych miesiącach prośba ma dopisek „Na stałe od grudnia” i przycisk „Zakończ”. Zakończona nie liczy się od tego
  miesiąca i da się ją przywrócić. Kierownik też może ją zakończyć, a pracownik dostaje powiadomienie.
- **Wyjątek robi przerwę**: „w kwietniu mogę w piątki” wyłącza prośbę na kwiecień, a potem ona sama wraca. „Wyjątkowo 16.04
  mogę” zmienia tylko ten dzień.
- **„Nie mogę” na stałe** („nigdy nie mogę w piątki”) pokazuje w każdym miesiącu przycisk do zaznaczenia kalendarza, bo twardo
  działa dopiero kalendarz. Przypomina o tym też powiadomienie z prośbą o dyspozycje. Do zaznaczenia całe dni liczą się jak
  życzenie wolnego.

## Asystent kierownika

- Kierownik pisze, co ma być w grafiku inaczej, a asystent odpowiada **planem**: listą zmian zwykłym językiem. Plan ma
  „Zatwierdź zmiany” i odrzucenie. Propozycja wygasa po 24 godzinach.
- Plan może zawierać zasady, polecenia o osobach, zmiany dyspozycji, decyzje o godzinach i oddanych zmianach, zaproszenia,
  wpisanie na zmianę, zamianę i zdjęcie osób, prośbę o dyspozycje, przypomnienie i ułożenie grafiku. Jedno polecenie to najwyżej 30 zmian
  jednego rodzaju, 10 zmian obsady, 50 decyzji o godzinach i 100 zaproszeń.
- W środku asystent ma **trzy części w jednej rozmowie**. Codzienna odpowiada na pytania i przygotowuje zmiany grafiku,
  okresu i dyspozycji. Druga przygotowuje tylko ustawienia lokali, a trzecia tylko stawki, dodatki i stanowiska. Każda
  włącza się, gdy wiadomość o to prosi. Część codzienna nie ma jak zmienić ustawień ani stawek. Plan do zatwierdzenia
  jest zawsze jeden.
- **Stawki z rozmowy.** „Sprzedawcy od 1 lutego 34 zł”, „podnieś Ewie Nowak o 2 zł od marca”: kierownik lokalu zmienia tak
  stawkę stanowiska i własną stawkę osoby. Część od stawek nie czyta niczego, co napisali pracownicy. Kwota, osoba
  i stanowisko muszą być w wiadomości kierownika, a kwota cyframi: gdy czegoś brakuje albo nie ma dnia, aplikacja pyta. Każda
  stawka ma przycisk „Zmień stawkę”, pokazuje kwotę obecną i nową, a przy dniu, który już minął, także liczbę zmian i o ile
  zmienią się wypłaty.
- **Dodatki z rozmowy.** „Dodatek nocny 8 zł od 22 do 6 od 1 lutego”, „dodatek Noc ma być 9 zł od marca”, „zakończ dodatek
  Noc od kwietnia”. Zasady są te same co przy stawkach: liczba, godziny, dni i stanowiska muszą być w wiadomości kierownika,
  a każda zmiana ma własny przycisk („Dodaj dodatek”, „Zmień dodatek”, „Zakończ dodatek”) i pokazuje warunki obecne i nowe.
  Zakończenie dodatku z rozmowy da się przez 24 godziny [cofnąć w „Usuniętych”](#cofanie-usunięć), tak jak zakończenie
  na ekranie. Usunięcie dodatku całkiem, także za zmiany, które już były, zostaje na ekranie.
- **Stanowiska z rozmowy.** „Dodaj stanowisko Barista”, „zmień nazwę stanowiska Kasa na Kasjer”. To zwykłe zmiany
  w planie, zapisuje je „Zatwierdź zmiany”. Nazwa musi być w wiadomości kierownika.
- **Usuwanie z rozmowy** (1.01.2027). „Usuń stanowisko Kasjer”, „usuń zmianę nocną” (rodzaj zmiany z ustawień), „Ewa
  Nowak już u nas nie pracuje, usuń ją z lokalu”, „usuń szkic grafiku na luty”, „wycofaj opublikowany grafik stycznia”,
  „usuń okres na marzec”.
  - Każda rzecz stoi w planie osobno, z przyciskiem „Usuń (cofniesz przez 24 godziny)” i zdaniem, co zniknie przy okazji:
    ile osób straci stanowisko, ile zmian zostanie bez obsady, ilu osobom zniknie grafik i kto dostanie powiadomienie.
  - Usuwa ta sama funkcja co przycisk na ekranie, z tymi samymi prawami: kierownika i właściciela zdejmuje z lokalu tylko
    właściciel, a stanowiska i zmiany, której używa włączona zasada, nie da się usunąć.
  - To, co usunąć, musi stać w wiadomości kierownika. Wiadomość, w której nie ma słowa o usuwaniu, niczego nie usuwa,
    cokolwiek odpowie model. Wyjątkiem jest odpowiedź na pytanie: po „Usuń to nowe stanowisko” i pytaniu, które,
    wystarczy „Kasjer”. „Usuń szkic” nigdy nie usuwa opublikowanego grafiku. Jedna wiadomość usuwa najwyżej 5 rzeczy.
  - Bez miesiąca chodzi o okres, który kierownik ma na ekranie. Bez nazwy asystent pyta, o co chodzi. Lokal, który układa
    grafik co tydzień, podaje dni („usuń szkic na 4–10 stycznia”), a przy samym miesiącu asystent wymienia okresy i pyta
    o dzień.
  - **Przywracanie**: „cofnij to” przywraca to, co ta osoba usunęła ostatnio, a „przywróć stanowisko Kasjer” także to,
    co usunął ktoś inny. Wraca to przez przycisk „Przywróć” i tę samą drogę co lista [„Usunięte”](#cofanie-usunięć),
    więc prawa sprawdzamy jeszcze raz. Gdy pasuje kilka rzeczy, asystent je wymienia i prosi o dokładniejsze polecenie.
  - Na pytanie, co usunięto, kto i czy da się to przywrócić, asystent odpowiada z listy „Usunięte”: zna z niej nazwy
    i czas, bez kwot i bez tego, co było w środku.
  - Na ekranie zostają: usunięcie lokalu i grupy lokali, odebranie roli kierownika, anulowanie zaproszenia, usunięcie
    stawki albo dodatku całkiem i zestaw zapasowy zmian. Dzień zamknięcia asystent usuwa razem z ustawieniami dni.
    Przywrócić z rozmowy da się każdą rzecz, która czeka w „Usunięte” tego lokalu, a właściciel także rzeczy całej firmy.
- Gdy ktoś zmieni zasadę z planu po jego przygotowaniu, zatwierdzenie nie zapisuje nic i prosi o nowe polecenie.
- **Ważne zmiany mają własne przyciski.** Zmiana, która daje komuś większe prawa, dotyczy pieniędzy, wysyła coś do całego
  zespołu albo coś usuwa, stoi w planie osobno, w „Do osobnego potwierdzenia”, z obecną i nową wartością. „Zatwierdź zmiany”
  jej nie zapisuje, a naraz może ich być najwyżej 10 jednego rodzaju (usunięć 5). Dziś to zaproszenie kierownika, stawki,
  dodatki, usunięcia i przywrócenia. Kolejne dojdą razem z rolami i publikacją. Starsza wersja aplikacji na telefonie, która tych przycisków nie
  ma, mówi wprost, co czeka, i że trzeba zaktualizować aplikację albo potwierdzić to w tej samej rozmowie na stronie.
- **Cel:** asystent zrobi wszystko, co ta osoba może zrobić w aplikacji, zawsze po zatwierdzeniu planu (poza prośbami pracownika,
  które zapisują się od razu). Usuwać będzie tylko to, co przez 24 godziny da się przywrócić. Kolejność prac: `docs/plan.md` 88.
- **Zawsze ręcznie**: numery kont bankowych, kody dostępu i akceptacja umowy powierzenia.
- Zmiana, której nie da się zapisać, blokuje cały plan, a asystent mówi dlaczego. Wyjątki pomija i nazywa: osobę wyłączoną
  z grafiku i osobę, której nie można zaprosić.
- **Polecenie o osobie** („Ania nie zamyka w piątki”) jest ważniejsze niż prośby pracowników. To dalej życzenie: plan nie obiecuje,
  że na pewno się uda.
- **Kierownik, który sam pracuje na zmianach** (1.01.2027), może pisać o sobie w rozmowie kierownika, bez przechodzenia
  do rozmowy pracownika. Asystent wie wtedy, kto pisze.
  - „Nie mogę w piątek”, „zdejmij mnie z soboty”, „wyszedłem dziś o 12” to zwykłe zmiany planu, takie same jak o każdej
    innej osobie: dyspozycje, grafik, godziny.
  - Własne życzenie co do grafiku („wolę ranne zmiany”, „nie stawiaj mnie z Zuzanną”) i oddanie swojej zmiany chętnym
    („oddaj moją zmianę w piątek”) to **prośba pracownika**, a nie polecenie kierownika: liczy się tak samo jak prośby
    innych osób. Plan pokazuje ją dosłownie, słowami kierownika. Po „Zatwierdź zmiany” trafia do jego rozmowy pracownika
    i do „Twoje prośby”; tam odpowiada na nią asystent pracownika, tam też są przyciski („Oddaj zmianę”).
  - Prośba to zawsze słowa samego kierownika, nigdy tekst ułożony przez asystenta. Gdy asystent nie umie wskazać ich
    w wiadomości obok innych zmian, zostawia prośbę poza planem i prosi, żeby napisać ją osobno.
  - Gdy kierownik nie pracuje w tym lokalu na zmianach, asystent mówi, że nie ma tu jego próśb jako pracownika.
  - Rozmowy kierownika i pracownika zostają osobne: żadna nie czyta historii drugiej.
- **Dyspozycje a polecenie o osobie**: „nie może”, „nie pracuje w niedziele”, „ma urlop”, „jest chora”, „może tylko rano”
  zmieniają kalendarz tej osoby, więc generator nie da jej wtedy zmiany. „Daj jej wolne wtorki”, „niech nie zamyka”,
  „Anna w lutym bez niedziel” to życzenie kierownika na okres: generator spróbuje je spełnić, ale go nie gwarantuje.
- **Wpisanie na zmianę, zamiana i zdjęcie** („wpisz Anię jutro na 5–13”, „zamień Anię z Basią w piątek”, „zdejmij Anię
  z piątku”):
  - Zmiana trafia do tej wersji, którą pokazuje „Grafik”. Szkic zostaje szkicem. Opublikowany grafik zmienia się od razu
    po zatwierdzeniu, a osoby z tych zmian dostają powiadomienie, tak jak przy „Zmień obsadę sam”.
  - Zmiana w godzinach, których w opublikowanym grafiku nie ma, i każde zdjęcie osoby, po którym zostaje puste miejsce,
    tworzą szkic, który kierownik publikuje sam. Plan mówi z góry, gdzie zmiana trafi.
  - Aplikacja nie zgaduje. Gdy pasuje kilka miejsc, wszystkie są zajęte albo brakuje godzin, asystent pyta.
  - Plan wymienia wszystko, co stoi na przeszkodzie („nie mogę”, zasada bez wyjątków, druga zmiana w tym czasie).
    Zatwierdzenie znaczy „zapisz mimo to”. Gdy od przygotowania planu grafik się zmienił, nie zapisuje się nic.
  - Po zdjęciu osoby miejsce zostaje puste i czeka na kogoś innego.
  - Na „daj Ani wolne w piątek”, gdy Ania ma wtedy zmianę w ułożonym grafiku, asystent wymienia osoby, które mogą za nią
    wejść, i pyta, kogo wpisać, czy zdjąć ją bez zastępstwa.
  - Gdy kierownik pisze, że ktoś zachorował, i dopiero w następnej wiadomości wybiera zastępstwo („To wpisz Martę”),
    plan zaznacza też chorej osobie „nie mogę” w tym dniu.
- **Prośba o dyspozycje** („poproś o dyspozycje na luty, termin do 20 stycznia”) to to samo co „Poproś o dyspozycje”. Gdy nie
  ma jeszcze takiego okresu, asystent go doda. Plan podaje daty okresu, termin i liczbę osób, które dostaną prośbę.
  Bez podanego terminu proponuje zwykły termin lokalu. Gdy prośba już była, przypomina tylko tym, którzy nie wysłali.
- **Przypomnienie o dyspozycjach** („przypomnij tym, co nie wysłali”) wysyła to samo powiadomienie co „Przypomnij”
  w „Dyspozycjach”: wszystkim, którzy nie wysłali, albo wybranym z nich. Plan wymienia te osoby.
- **Ułożenie grafiku** („ułóż grafik na luty”) rusza po zatwierdzeniu planu, także pierwszy raz w okresie. Plan ostrzega jak
  przycisk „Ułóż grafik”: kto nie wysłał dyspozycji, że te dni liczą się jako „mogę” i że po ułożeniu pracownicy sami już
  ich nie zmienią. Powstaje szkic. Publikuje zawsze kierownik. Asystent sam układania nie proponuje.
- **Oddane zmiany** („zatwierdź Kubę za Olę w piątek”, „nie zgadzam się na Jana”): plan mówi, kto kogo zastąpi, i co stoi na
  przeszkodzie. Po zatwierdzeniu dzieje się to samo co w „Oddane zmiany”: zmiana przechodzi od razu, a osoby dostają
  powiadomienie. Dotyczy to lokalu z rozmowy. O kimś, kto się nie zgłosił, asystent to mówi i pyta, czy mimo to go wpisać.
- **Dni zamknięcia i obsada wybranego dnia** („2 stycznia mamy zamknięte”, „5 stycznia o osobę więcej na popołudniu”):
  - Zmienia to samo co „Dni zamknięcia” i „Obsada w wybrane dni” w „Ustawieniach lokalu”, w każdym lokalu, który ta osoba
    prowadzi. Dni od dzisiaj do roku naprzód. Lokal można też otworzyć z powrotem, a dzień wrócić do zwykłej obsady.
    Usunięty tak dzień zamknięcia czeka 24 godziny w „Usunięte”, jak po usunięciu na ekranie.
  - Gdy brakuje liczby osób, zmiany albo stanowiska, asystent pyta i podaje, ile osób jest teraz.
  - Ułożony grafik sam się od tego nie zmienia. Plan to mówi, a przy zamknięciu wymienia osoby, które mają tego dnia zmianę.
  - Stałą obsadę tygodnia zmienia się w „Ustawieniach lokalu”.
  - [Zestawy zmian](#zestawy-zmian): dzień z wybranym zestawem zapasowym zostaje przy nim cały, więc asystent mówi, żeby
    najpierw wybrać w nim zestaw główny. Gdy dzień tygodnia ma zestaw zapasowy, plan dopisuje, że z własną obsadą dnia
    wchodzi tylko główny.
- **Dopisane godziny bez dnia** („dopisz Ewie pół godziny, bo została dłużej”): asystent nie zgaduje dnia. Pokazuje zmiany tej
  osoby z ostatnich 14 dni i pyta, której to dotyczy. Gdy jest tylko jedna i znane są godziny, bierze ją od razu.
- **Usuwanie grafików**: na razie asystent wymienia grafiki, o które chodzi (lokal, okres, szkic czy opublikowany), i mówi,
  gdzie je usunąć.
- **„Zasady” na stałe, także wielu lokali naraz** („ustaw we wszystkich lokalach takie zasady jak w Bibicach”, „w każdym
  lokalu najwyżej 5 dni z rzędu”, „u nas na stałe najwyżej 5 dni z rzędu”): właściciel firmy i zespół Grafikomatu
  w każdym lokalu firmy, z której jest rozmowa, a kierownik w lokalach, które prowadzi. To te same prawa co w zakładce
  „Zasady”. „Wszystkie lokale” kierownika to jego lokale i plan to pisze, gdy firma ma ich więcej.
  - Zmienia **„Zasady” na stałe**, nie ustalenia okresu: włączenie, liczby, „bez wyjątków”, kolejność i „Przejęcie oddanej
    zmiany bez zatwierdzania”. Zmian, stanowisk i obsady innych lokali asystent nie zmienia, tylko je czyta.
  - Plan pokazuje różnice osobno dla każdego lokalu. Zatwierdzenie zapisuje wszystkie lokale albo żaden. Gdy zasady
    któregoś zmieniły się po przygotowaniu planu, nie zapisuje się nic.
  - Stanowiska i zmiany dopasowuje po nazwie. Zasadę o stanowisku, którego lokal nie ma, zostawia tam bez zmian i to pisze.
  - **Czy zasada ma wyjątki, mówi aplikacja, nie model.** W każdym lokalu może być inaczej, więc plan pisze przy lokalu
    „zostaje bez wyjątków”, gdy zmienia się zasada, która tam taka jest. Zdania modelu o wyjątkach do odpowiedzi nie wchodzą.
    Tak samo zdanie, że przepisał wszystko, gdy coś zostało pominięte. Na pytanie „co pominąłeś?” odpowiada z planu.
  - Lokal w grupie dostaje własną zasadę tylko tam, gdzie ma być inaczej niż w grupie.
- Nowa liczba w wyłączonej zasadzie ją włącza. Poprawione polecenie zostaje na swoim miejscu. To samo polecenie nie zapisuje
  się dwa razy.
- Polecenie z nazwą miesiąca („w lutym tylko ranne”) dotyczy dni tego miesiąca. Gdy rozmowa jest o innym okresie, plan mówi, że te
  dni są poza nim, i nic nie zmienia. Gdy na okres rozmowy nie ma jeszcze grafiku, plan mówi, przy którym okresie polecenie się
  liczy, bo skutek pokazuje na ostatnim grafiku.
- Kierownik może dodać plik CSV, XLSX albo PDF z listą osób. Numery telefonów z pliku i z wiadomości nie trafiają do modelu.

## Ustalenia asystenta na okres grafiku

- To, co kierownik zatwierdził w rozmowie, obowiązuje **w jednym okresie** i jest w zakładce „Ustalenia”. „Zasady” lokalu się
  od tego nie zmieniają. Wyjątkiem jest polecenie „na stałe” albo o kilku lokalach: ono zmienia same „Zasady”.
- Okres pamięta tylko zasady zmienione w rozmowie. Resztę bierze na bieżąco z „Zasad”.
- Ustalenia zatwierdzone, zanim kierownik poprosił o dyspozycje, czekają i trafiają do okresu, o który poprosi.
- Kierownik może w „Ustaleniach” zmienić kolejność, usunąć polecenie i przywrócić zasadzie ustawienie lokalu. „Zmień” otwiera
  rozmowę z gotowym początkiem.
- Po publikacji ustalenia są do odczytu, a poprawki tego grafiku dalej z nich korzystają.
- **Nowy okres zaczyna bez ustaleń.** Kierownik zaznacza na liście, które skopiować z poprzedniego okresu. Na liście nie ma
  poleceń o osobach, które odeszły, ani o dniach, które minęły.

## Asystent odpowiada na wszystko o Grafikomacie i lokalu

- Odpowiada na pytania o grafik, godziny, dyspozycje, prośby, oddane zmiany, powody braków i o to, gdzie co jest w aplikacji.
  Zna też święta w Polsce i podstawy prawa pracy, ale nie ocenia, czy konkretny grafik jest zgodny z prawem.
- **Czyta te same dane co ekrany, z prawami osoby, która pisze.** Pracownik dowie się tylko tego, co widzi u siebie, i dodatkowo
  zna swoją stawkę i wypłatę za każdą zmianę. Ustawienia, okresy i grafiki innego lokalu niż ten z rozmowy
  asystent czyta właścicielowi i zespołowi Grafikomatu w całej firmie, a kierownikowi w lokalach, które prowadzi
  („kto pracuje jutro w Bibicach?”). Numery telefonów i kont nie trafiają do modelu.
- **Sumy liczy aplikacja, nie model**: godziny i wypłaty z dowolnego zakresu dni, według lokalu, stanowiska, dnia i osoby. Kwota
  albo suma, której nie ma w danych, zatrzymuje odpowiedź: model poprawia ją raz, a potem kierownik dostaje raport aplikacji.
- **Próśb pracowników też nie liczy model.** Aplikacja podaje, ile ich jest, ile już odczytała i ile czeka na przeczytanie. Gdy
  w odpowiedzi jest inna liczba, aplikacja wpisuje prawdziwą.
- **Asystent odsyła tylko do przycisków, które są na ekranie.** Gdy nad opublikowanym grafikiem jest już szkic, nie każe naciskać
  „Popraw grafik”.
- **Model dostaje tylko to, czego potrzebuje pytanie.** Stawki i wypłaty trafiają do niego dopiero, gdy pytanie dotyczy
  pieniędzy: zwykłe pytanie o grafik albo godziny ich nie niesie. Prośby pracowników asystent kierownika zna tak, jak
  zrozumiała je aplikacja (kto, kiedy, co), bez dosłownego tekstu; pełny tekst kierownik czyta w „Dyspozycjach”. Z wcześniejszych
  planów tej rozmowy pamięta kilka pierwszych zmian i liczbę pozostałych, a ostatni plan w całości. Wyłączone zasady zna
  z nazwy, a ich opis doczytuje, gdy jest potrzebny.
- **Ile godzin pracy potrzeba** w miesiącu albo w innych dniach, mówi także wtedy, gdy nie ma jeszcze grafiku. Aplikacja liczy
  to z obsady, bez dni zamknięcia, razem i na stanowisko, tak samo jak przy układaniu grafiku. Gdy dzień tygodnia ma
  zapasowy [zestaw zmian](#zestawy-zmian), liczy główny (albo ten wybrany dla daty) i mówi, że ułożony grafik może mieć
  inne godziny.
- **Kto co zmienił** („kto zmienił stawkę sprzedawcy?”): czyta „Historię zmian” lokalu z rozmowy, tyle ile widzi pytający.
- **Długie listy** da się zawęzić datą, osobą, stanowiskiem i zmianą. Gdy lista i tak jest za długa, asystent wie, ile
  pozycji pominięto.
- O funkcji, której nie zna, mówi, że jej nie zna. Na sprawy niezwiązane z pracą odpowiada krótką, stałą odmową.
- Pisanie z asystentem nie ma limitów, dopóki nie włączy się ich w ustawieniach serwera.

## Okno rozmowy

- „Asystent” jest **na każdym ekranie po zalogowaniu**: na telefonie to ostatnia zakładka na dole, na komputerze przycisk
  w prawym dolnym rogu. Drugiego takiego przycisku w treści ekranu nie ma. Rozmowa wysuwa się z prawej, a strona pod nią
  działa dalej.
- Rozmowa kierownika dotyczy jednego lokalu: tego na ekranie, a poza lokalem ostatnio używanego. „Ten grafik” to okres
  z ekranu „Grafik” albo „Dyspozycje”.
- **Kto ma kilka lokali, ma nad rozmową listę „Lokal”** i przełącza rozmowę jednym wyborem, także wtedy, gdy na ekranie
  jest inny lokal. Zawsze widać, o którym lokalu się pisze. Niewysłana wiadomość każdego lokalu zostaje w jego rozmowie.
- **Jeden plan zmienia jeden lokal.** Gdy polecenie każe coś zmienić w innym lokalu tej osoby, asystent niczego nie
  proponuje. Aplikacja mówi, którego lokalu to dotyczy, i pokazuje przycisk „Przejdź do rozmowy: Bibice”, który otwiera
  tamtą rozmowę z tą wiadomością w polu do wysłania. Dzięki temu nie da się przez pomyłkę zatwierdzić zmiany w złym
  lokalu. Wyjątkiem są ustawienia, które plan wymienia przy nazwie lokalu: „Zasady”, dni zamknięcia i obsada dnia.
  Samo zdanie asystenta wystarcza też w starszej aplikacji na telefonie, która tego przycisku nie ma.
- Rozmowa pracownika ma pod tytułem miesiąc albo okres, którego dotyczy.
- **Pusta rozmowa ma gotowe początki** jako małe przyciski, u kierownika i u pracownika („Kiedy mam następną zmianę?”,
  „Oddaj moją zmianę”, „Poproś o urlop”…). Wpisują tekst w pole, a wysyła go dopiero „Wyślij”.
- **Karta z przyciskiem stoi zaraz pod odpowiedzią**, przed pytaniem asystenta i przed „Niech przeczyta kierownik”, a
  każdą rzecz rozmowa mówi raz.
- Rozmowa należy do **jednej osoby w jednej firmie**. Nikt inny w firmie jej nie czyta, także właściciel ani drugi kierownik
  tego lokalu; z rozmowy pracownika kierownik widzi tylko zapisane prośby („Kto co czyta” w [Prośbach pracownika](#prośby-pracownika)).
  Kto pracuje w dwóch firmach, ma dwie rozmowy, a asystent jednej nie sięgnie do danych drugiej.
- Asystent pamięta 10 ostatnich wiadomości z tej rozmowy, a między rozmowami nic: na stałe jest tylko to, co zapisane i widoczne
  na ekranie. Starsze wiadomości zostają do przeczytania.
- **Rozmowa znika po 180 dniach** (Piotr, 31.12.2026). Zapisane prośby zostają, bo należą do historii grafiku, razem
  z pytaniami asystenta, które ich dotyczyły. Zostają też ustalenia, zasady, grafik i „Historia zmian”.
- **Odpowiedź da się przeczytać w biegu.** Najpierw jedno zdanie z tym, o co ktoś pyta. Kilka zmian, dni albo osób to lista
  z pogrubionym początkiem punktu („**sob. 2.01:** 14:00–21:00”), na stronie i w aplikacji tak samo. Jedna lub dwie rzeczy
  zostają zwykłym zdaniem.
- **Propozycja zmian mówi każdą rzecz raz.** Zdanie asystenta mówi krótko, co proponuje, a zmiany są na liście pod nim: najpierw
  osoba albo zasada, potem zmiana, a pod spodem to, co jest teraz („**Dni pracy z rzędu:** liczba dni: 4”, „Teraz: 6”).
  Z ikoną ostrzeżenia, nad przyciskiem „Zatwierdź zmiany”, jest tylko to, na co trzeba uważać: co zostało pominięte, nie zadziała
  albo coś kosztuje. Gdzie zmiany się zapiszą i kto dostanie powiadomienie, mówi mały szary tekst „Po zatwierdzeniu”.
- Gdy pracuje, widać „Myślę…”. Gdy trwa to długo, rozmowa daje „Sprawdź odpowiedź”.
- U kierownika Enter wysyła, a Shift+Enter dodaje wiersz. U pracownika wysyła tylko przycisk. Zamknięcie rozmowy nie kasuje
  niewysłanej wiadomości.
- Aplikacja nie nazywa modelu: pisze „zewnętrzna usługa AI”.

## Asystent przez OpenRouter

- Asystent działa przez OpenRouter (Piotr, 21.11.2026). Model, klucz i głębokość myślenia to ustawienia serwera, więc model
  zmienia się bez zmiany kodu. Dziś jest to DeepSeek V4.1 Flash.
- Aplikacja dopuszcza tylko dostawców, którzy nie zapisują treści i nie uczą się na niej.
- Chwilowy błąd (sieć, limit, awaria usługi) aplikacja ponawia dwa razy. Potem prośba idzie do kierownika, a polecenie
  dostaje „asystent nie dał rady”. **Na inną usługę aplikacja sama się nie przełącza**, żeby dane nie trafiły po cichu do kogoś
  innego.
- Claude jest zapasową drogą tylko do pracy nad aplikacją. Serwer z prawdziwymi danymi go nie używa, bo nie wymieniają go
  polityka prywatności ani umowa powierzenia.
- Gdy usługa odmawia (brak środków, zły klucz, wycofany model), Piotr dostaje wiadomość, najwyżej raz na 6 godzin, bez
  danych ludzi.
- Lista „czego asystent nie zrozumiał” (`assistant_misses`) pokazuje, co poprawić.

## Koszty asystenta

- Koszt robią tylko wiadomości, które czyta model. Układanie grafiku liczy nasz serwer, więc nic dodatkowo nie kosztuje.
- Każda przeczytana wiadomość zostawia zapis: firma, lokal, osoba, model, tokeny i koszt w dolarach, także gdy odpowiedź się
  nie udała.
- Zestawienie miesiąca widzi tylko superadmin: w panelu admina („Koszty asystenta”) i w pliku CSV (`assistant_costs`). Firmy go
  nie widzą, a model nigdy go nie czyta.
- Saldo konta OpenRouter i szybkisms.pl pokazuje panel zespołu.

# Konto i dostęp

## Logowanie i zaproszenia

- **Logowanie wyłącznie kodem SMS**, bez haseł, Google i e-maila. Tożsamość to numer telefonu.
- Ekran kodu mówi, na jaki numer poszedł SMS. Pod spodem jest „Zmień numer telefonu”, a pod polem kodu, kiedy można
  dostać następny.
- Kod ma 6 cyfr, jest ważny 5 minut i pozwala na 5 prób. Kolejny można dostać po 60 sekundach, najwyżej 5 na godzinę na numer.
  Z jednego adresu IP najwyżej 20 próśb na godzinę. Kody, którymi ktoś się zalogował, się do tego nie liczą (razem najwyżej
  100), więc cała załoga wejdzie po kolei na jednym Wi-Fi. W bazie jest tylko skrót kodu.
- **Sesja nie wygasa, dopóki ktoś używa Grafikomatu.** Kończy się po 60 dniach bez wchodzenia, po „Wyloguj”, po zmianie
  numeru i po usunięciu konta. „Wyloguj”, które nie dotarło do serwera, mówi, że sesja trwa dalej.
- **Kod dostaje** numer, który ma konto albo oczekujące zaproszenie, i polski numer, który zakłada firmę. Nieznany numer słyszy
  wprost „Nie znamy tego numeru…”, bo czekanie na SMS, który nie przyjdzie, jest gorsze.
- **Numery z innych krajów** (Piotr, 25.11.2026): przed numerem wybiera się kraj, domyślnie Polskę. Zagraniczny numer musi być
  komórką i potrzebuje zaproszenia. Firmę zakłada się tylko numerem +48. SMS-y za granicę mają dzienny limit, bo są
  celem oszustw.
- **SMS-y** wysyła bramka szybkisms.pl, bez polskich znaków. Lokalnie kod jest w logu. Poza kodami nic nie wysyłamy SMS-em
  ani e-mailem.
- **Zaproszenie** kierownik wysyła na numer telefonu, bez SMS-a. Osoba widzi je po zalogowaniu i przyjmuje albo odrzuca.
  Skąd ma o nim wiedzieć, mówi jej kierownik ([Wiadomość dla pracowników](#wiadomość-dla-pracowników)).
  Zaprasza firma („Piekarnia Złoty Kłos zaprasza Cię do pracy”), a kto nie podał jeszcze imienia, widzi to, które wpisał
  kierownik, żeby wiedzieć, że zaproszenie jest dla niego.
  Pracownika zaprasza kierownik lokalu, kierownika tylko właściciel firmy, a właściciela tylko zespół Grafikomatu.
  Zaproszenie anuluje ten, kto może je wysłać.
  - Do każdego lokalu jest osobne zaproszenie. Gdy czeka ich kilka, ekran zaczyna się od liczby i listy lokali, a „Przyjmij
    wszystkie” załatwia je naraz. Na każde można też odpowiedzieć osobno.
  - Kto już gdzieś pracuje albo zarządza, widzi czekające zaproszenia na górze swoich ekranów, także w panelu kierownika.
    Nowe pojawia się samo, bez odświeżania strony.
  - Na jeden numer czeka w lokalu jedno zaproszenie. Drugą rolę (np. kierownik, który też staje na zmianie) dostaje się
    kolejnym zaproszeniem, po przyjęciu pierwszego.
- **Zmiana numeru telefonu**: robi ją superadmin w panelu admina. Konto i historia zostają, a osoba loguje się nowym numerem.
  Numer osoby, która nie przyjęła jeszcze zaproszenia, poprawia sam kierownik.
- **Wspólny komputer**: gdy w jednej karcie zaloguje się inna osoba, pozostałe karty zaczynają od nowa.

## Usuwanie konta

- Każdy usuwa konto sam: „Twoje dane” → „Usuń konto” → drugie potwierdzenie, na stronie i w aplikacji. Nie da się tego cofnąć.
- **Znika** to, co mówi, kim jest osoba: imię i nazwisko, numery telefonu i konta, prośby, wiadomości, dyspozycje,
  powiadomienia i oddane zmiany.
- **Zostają** zmiany w zapisanych grafikach i godziny, z podpisem „Osoba usunięta”, żeby rozliczenia firmy się zgadzały. Kto nie
  miał żadnej zmiany, znika całkiem. Przy umowie powierzenia zostaje imię i nazwisko osoby, która ją zaakceptowała.
- Kierownicy lokalu dostają powiadomienie, ile zmian tej osoby jest jeszcze w opublikowanym grafiku.
- **Właściciel** firmy, w której ktoś jeszcze pracuje, przekazuje ją przy usuwaniu jednemu z kierowników. Bez kierownika konta
  nie usunie.
- Ten sam numer może potem założyć nowe konto i zaczyna od zera. Konto administratora usuwa się tylko w panelu admina.
- Usunięcie konta nie czeka 24 godzin jak inne usunięcia i czyści też to, co czeka na liście „Usunięte” („Cofanie usunięć”).

## Dostęp i subskrypcja

- **Bez płatności online.** Nowa firma ma 30 dni okresu próbnego z pełnym dostępem, żeby zmieścił się cały miesiąc grafiku.
  Okres próbny ma tylko pierwsza firma danej osoby.
- **Kod dostępu** generuje superadmin: na 30 albo 60 dni, z liczbą użyć, datą ważności i notatką. Kod widać w całości tylko raz.
  Wpisuje go kierownik, a dni doliczają się do końca obecnego dostępu. Ten sam kod działa w firmie raz.
- Dostęp dotyczy całej firmy. Pracownicy niczego nie wpisują.
- **Pasek u góry panelu** pojawia się 7 dni przed końcem dostępu, a w okresie próbnym 2 dni przed końcem.
- Koniec dostępu jest podany z godziną.
- **Po końcu dostępu** firma jest tylko do odczytu: grafik widać, ale nic się nie edytuje, nie układa i nie oddaje. Danych nie
  usuwamy. Dalej działa wpisanie kodu, akceptacja umowy, odpowiedź na zaproszenie i własne powiadomienia.
- Próby wpisania kodu: 5 błędnych na konto i 20 na adres IP w ciągu godziny.

## Konto i panel zespołu Grafikomatu

- Superadmin może oznaczyć konto jako **„Zespół Grafikomatu”**. Takie konto otwiera każdą firmę z prawami właściciela, żeby
  pomóc we wdrożeniu.
- **Ludzie firmy go nie widzą** na listach, w grafiku ani w liczbie osób. Gdy coś zmieni, firma widzi „Zespół Grafikomatu”,
  a w bazie zostaje, która to osoba. Odznaczenie konta od razu zabiera dostęp.
- **Panel zespołu** pokazuje wszystkie firmy, od założonej ostatnio, z datą założenia, następnym krokiem wdrożenia, liczbą
  gotowych lokali, właścicielem i dostępem, z wyszukiwaniem i filtrami. „Wdrożenie” firmy prowadzi krok po kroku: lokale,
  właściciel, dostęp. Lokal jest gotowy, gdy ma stanowiska, zmiany, obsadę i choć jedną osobę. Kroki lokalu są te same, które
  widzi właściciel, z okresem grafiku na końcu.
- Zespół zakłada firmę „Załóż firmę” (każda ma okres próbny) i zaprasza właściciela.
- **Dostęp bez kodu**: zespół wpisuje ostatni dzień i notatkę, najwyżej 3 lata naprzód. Panel pokazuje historię zmian.
- **Środki na kontach**: na górnym pasku panelu są dwie małe liczby, ile zostało na koncie Szybkiego SMS-a (kody
  logowania, w złotych) i OpenRouter (asystent, w dolarach). Są czytane z tych usług przy każdym wejściu. Gdy którejś nie
  da się odczytać, zamiast niej jest kreska, a powód widać po najechaniu myszką. Widzi je tylko zespół.
- Panel jest tylko na stronie i nie ma asystenta.

## Panel admina

- Panel pod `/api/admin/` jest dla superadmina: podgląd wszystkiego, co jest w bazie, i rzadkie poprawki. Firmy go nie widzą.
- **Najnowsze jest na górze każdej listy** (Piotr, 31.12.2026), żeby dało się na bieżąco śledzić, co się dzieje. Data, według
  której lista jest ułożona, stoi w pierwszej kolumnie, a w ustawieniach pierwsza jest nazwa. Ustawienia bez daty zaczynają się
  od firm założonych ostatnio.
- **„Co nowego”** na stronie startowej to jedna lista ostatnich zdarzeń ze wszystkich firm: nowe firmy i konta, zaproszenia,
  umowy, dostęp, grafiki, dyspozycje, wiadomości do asystenta, urlopy, usunięte rzeczy, inne godziny i oddane zmiany. Mówi,
  co się stało, gdzie i kiedy, i prowadzi do szczegółów. Kilka takich samych zdarzeń z rzędu to jeden wiersz z liczbą.
- „Co nowego” nie pokazuje treści wiadomości, numerów telefonu ani kodów. Konto z ograniczonymi prawami widzi tylko zdarzenia
  z list, które może otworzyć.
- Menu jest ułożone według tego, do czego lista służy: Na bieżąco, Firmy i ludzie, Grafiki i dyspozycje, Dostęp i kody,
  Ustawienia lokali, Techniczne.

# Aplikacje i strona publiczna

## Aplikacje na iPhone'a i Androida

- Natywna aplikacja we Flutterze na iPhone'a, iPada i Androida, z tym samym API co strona (Piotr, 27.11.2026: natywna, a nie
  strona w ramce). Wygląd, słowa i krój pisma są takie jak na stronie.
- **Pracownik ma w niej wszystko**: „Mój grafik”, „Kiedy mogę”, prośby z asystentem, powiadomienia, zaproszenia i „Twoje dane”.
- **Kierownik ma szybkie sprawy**: „Oddane zmiany”, „Urlopy”, „Godziny”, „Powiadomienia” i asystenta. Grafik, ustawienia i ludzie zostają
  na stronie; aplikacja otwiera właściwy ekran w przeglądarce. Nie ma w niej „Dostępu”, cen ani „Załóż firmę”
  (Apple, wytyczna 3.1.1).
- **Kod SMS** podpowiada system: na Androidzie po jednym „Zezwól”, na iPhonie nad klawiaturą. Aplikacja nie dostaje uprawnienia
  do czytania SMS-ów.
- **Push** ma ten sam tekst co powiadomienie w aplikacji, a dotknięcie otwiera to, czego dotyczy. O numerze konta mówi tylko, że
  się zmienił. Przeczytane i starsze niż 6 godzin już nie przychodzą.
- **„Na tym telefonie”** w „Powiadomieniach” wyłącza push na tym telefonie dla tej osoby.
- **Tablet i telefon na boku**: zakładki są paskiem po lewej, a treść kolumną na środku.

## Wydanie w sklepach

- Grafikomat jest w App Store i Google Play. Kompilacje i formularze wysyła Piotr. Instrukcja jest w
  [mobile.md](mobile.md), a teksty kart w `mobile/store/listing.md`.
- **Polityka prywatności** (`/prywatnosc`) i **usuwanie konta** (`/usuwanie-konta`) to publiczne strony. Polityka wymienia
  odbiorców danych bez podawania ich kraju (Piotr, 1.12.2026).
- **Zgoda na asystenta w aplikacji** (Apple, wytyczna 5.1.2(i)): przed pierwszą wiadomością aplikacja mówi, co dostaje model
  i przez kogo idzie. Zgoda dotyczy tej osoby na tym telefonie i wycofuje się ją w „Twoje dane”. To jedyne miejsce w aplikacji,
  które nazywa OpenRouter. Strona o zgodę nie pyta.

## Konto recenzenta i lokal testerów

- **Konto recenzenta**: jeden numer z ustawień serwera loguje się stałym kodem, bez SMS-a. Widzi tylko firmę przykładową
  z wymyślonymi ludźmi, nigdy prawdziwych. Jest wspólne dla wielu osób naraz, nie zakłada firm i nie przyjmuje zaproszeń. Po
  „Usuń konto” następne logowanie zakłada je od nowa. `review_account --reset` buduje firmę przykładową od zera i kasuje to, co
  ktoś w niej dodał.
- **Lokal testerów** służył testowi zamkniętemu w Google Play: nowy numer z ekranu logowania sam dołączał do wspólnego lokalu
  jako jeden z 3 kierowników albo 15 pracowników. Test się skończył i od 24.12.2026 jest to wyłączone. Włącza się to jednym
  ustawieniem serwera.

## Strona główna z logowaniem

- **`grafikomat.app`** pokazuje niezalogowanym hasło, formularz logowania i krótko, co jest w Grafikomacie. Zalogowany od razu
  trafia do grafiku albo panelu.
- **`/grafik-pracy`** to dłuższy opis z odpowiedziami na częste pytania, zwykły HTML dla wyszukiwarek.
- Na dole obu stron jest ta sama stopka: kontakt do Piotra (e-mail i telefon), dokumenty i „© 2026 Grafikomat”.
- Piszemy tylko to, co Grafikomat **dziś robi**. Nie obiecujemy zgodności z Kodeksem pracy ani darmowego programu:
  za darmo jest 30 dni próby.
- Bez listy słów kluczowych i upychania fraz, bez nazw i haseł konkurencji. Frazy są w tytułach, nagłówkach i zwykłych
  zdaniach.

## Umowa powierzenia danych

- Firma jest administratorem danych swoich ludzi, a Grafikomat przetwarza je na jej zlecenie, więc RODO (art. 28) wymaga umowy.
  Jest publiczna pod `/umowa-powierzenia`: standardowe klauzule Komisji Europejskiej słowo w słowo, nasze ustalenia i cztery
  załączniki.
- **Umowa mówi tylko to, co jest prawdą.** Nowy podmiot, rodzaj danych albo inne zabezpieczenie to nowa wersja, którą właściciel
  akceptuje jeszcze raz.
- **Akceptuje tylko właściciel**: przy „Załóż firmę” (bez tego firma nie powstanie) albo później w panelu. Prośba w panelu
  niczego nie blokuje. Zespół Grafikomatu nigdy nie akceptuje za firmę.
- Grafikomat zapisuje, kto, kiedy, w imieniu jakiej firmy i którą wersję zaakceptował. Zapisu nie da się zmienić.
- Naszą stroną umowy jest Piotr jako osoba prywatna. Gdy powstanie spółka, właściciele dostaną nową wersję.

## Kopia bazy poza serwerem

Co noc zaszyfrowana kopia bazy idzie do Cloudflare R2 w Unii Europejskiej. Odczytać może ją tylko Piotr, bo klucza nie ma na
serwerze ani u Cloudflare. Kopie znikają najpóźniej po 14 dniach. Gdy kopia nie dotrze, Piotr dostaje wiadomość. Szczegóły:
[deploy.md](deploy.md).

# Wspólne zasady

## UX i wygląd

- **Prosto, także dla osób niechętnych technologii.** Zwykłe słowa, krótkie zdania, forma „ty”, jedno słowo na jedną rzecz.
  Dłuższe wyjaśnienia są schowane pod „i”. Każdą pomyłkę da się poprawić od ręki.
- **Jeden głos.** Gdy Grafikomat pracuje, mówi w pierwszej osobie („Układam grafik…”). Gdy skończy, mówi jedno słowo z kropką
  („Zapisane.”) i najwyżej jeden fakt. O sobie mówi „ja” albo bezosobowo, nigdy „my”.
- **Pracownik ma dwa ekrany**: „Mój grafik” i „Kiedy mogę”, najpierw pod telefon. Panel kierownika jest najpierw pod komputer,
  ale działa na telefonie.
- **Kierunek „kartka z zaplecza”** (zaakceptowany 12.11.2026 i 1.01.2027): ciepły papier w tle, na nim białe kartki z
  miękkim cieniem, jeden niebieski akcent jak z długopisu, krój Atkinson Hyperlegible Next. Kolory, rozmiary i odstępy
  są tylko w `frontend/src/styles/tokens.css`, a te same wartości dla aplikacji w `mobile/lib/ui/theme.dart`. Kto czym
  jest na ekranie, opisuje [plan.md](plan.md#s107), sekcja 107. Aplikacja na telefon wygląda i mówi tak samo
  ([plan.md](plan.md#s112), sekcja 112).
- **Kształt mówi, co to jest**: ostry róg ma pole i notka (wpisz, przeczytaj), średni przycisk (naciśnij), a miękki kartka.
- **Etykieta to kreska zakreślacza** pod słowami, zawsze czarnymi: żółta czeka albo prosi o uwagę, zielona jest gotowa,
  czerwona to kłopot, a beżowa zwykła informacja. Jeden stan ma jeden kolor na wszystkich ekranach.
- **Kwadraciki ze znaku Grafikomatu pracują**: zapełniają się, gdy coś się wczytuje albo układa, puste stoją tam, gdzie nic
  jeszcze nie ma, a na „Lokalach” każda osoba ma swój, zaznaczony po wysłaniu dyspozycji. Poza stroną główną nie ma kratki
  pod tekstem.
- **Po ważnej czynności wychodzi odcinek**, jak z kasy: krótko i z kropką, co się stało, a pod spodem jeden fakt („Zmiana jest
  Twoja. Masz ją już w swoim grafiku.”). Tak kończą się wzięcie zmiany i zaproszenie wielu osób. Zwykły zapis nie potrzebuje
  odcinka.
- **Głos.** Gdy Grafikomat pracuje, mówi w pierwszej osobie i z wielokropkiem („Wczytuję lokal…”). Gdy skończy, mówi jednym
  słowem i kropką. O sobie mówi „ja” albo bezosobowo, nigdy „my”.
- **Ruch tylko wtedy, gdy coś odpowiada, przychodzi albo odchodzi**, najdłużej ok. jednej trzeciej sekundy. Nikt nie czeka na
  animację, a kto wyłączył ruch w systemie, nie widzi jej wcale.
- **Bez generycznego wyglądu**: żadnych fioletowych gradientów, szkła, emoji jako ikon, kart w kartach ani kafelków ze
  statystykami. Na razie bez ciemnego motywu.
- Elementy dotykowe mają co najmniej 44 px na telefonie i 36 px przy myszce, a tekst podstawowy 16 px. Ekrany mieszczą się
  w 320 px szerokości.
- Tekst ma kontrast co najmniej 4,5:1, a ramki kontrolek 3:1. **Jedyny wyjątek to ramka dnia „Mogę”** (2,3:1): przy 3:1 cały
  miesiąc zamieniał się w ciężką kratę, a stan dnia widać po kolorze, ikonie i wzorze.
- Stan zawsze pokazuje kolor razem z ikoną albo wzorem i podpisem.
- Każdy ekran ma stan pusty, ładowania i błędu w ludzkim języku.
- **Karta przeglądarki** ma znak i samo „Grafikomat”. Na ekranach pracownika i kierownika zaczyna się od nazwy ekranu
  („Mój grafik | Grafikomat”), a na ekranach lokalu od nazwy lokalu („Bibice · Grafik | Grafikomat”), żeby dało się
  rozróżnić kilka otwartych lokali. Publiczne strony mają własne tytuły.
- Listy wyboru i kalendarze na stronie są nasze, nie systemowe. Listy osób są w polskiej kolejności alfabetycznej.

## Przyciski odróżnione od tekstu

Zasady powstały, bo tata Piotra na telefonie nie odróżniał przycisków od tekstu (25.12.2026). Obowiązują na stronie
i w aplikacji:

- **Każdy przycisk to wypukłe pudełko** z ciemniejszą krawędzią u dołu. Są trzy rodzaje: główny (najwyżej jeden na ekranie),
  zwykły i cichy. Nie ma przycisków z samych słów. Zakładki na dole ekranu i w nagłówku to nie przyciski: mają ikonę i słowo.
- **Wybrane wygląda jak wciśnięte**: kafelek, który ktoś wybrał, i otwarta karta lokalu stoją 3 px niżej, bez krawędzi, na
  bladoniebieskim tle z czarnym napisem. Pełny niebieski ma tylko główny przycisk.
- **Przyciski pomocnicze są mniejsze**: przykładowe polecenia dla asystenta, „Jak działa asystent”, „O prośbach i Twoich
  danych”, historia, zakończone wpisy i rzadko potrzebne pola. Są niskie, mają cienką ramkę i czarny napis, stoją obok
  siebie i nie zajmują całej szerokości, ale palcem trafia się w nie tak samo łatwo.
- **Podkreślenie znaczy link** w treści zdania. **Niebieski znaczy „da się stuknąć”.**
- **Ramki kontrolek** mają kontrast co najmniej 3:1 z tłem. Jasna linia jest tylko dla kart i podziałów.
- **Zwijane sekcje** wyglądają jak przyciski i mają strzałkę po prawej.
- **Informacja nie wygląda jak przycisk.** Wszystko, co program sam mówi na ekranie, to jeden rodzaj notki: pasek z lewej
  i ikona w kolorze sprawy (szary wyjaśnia, bursztynowy ostrzega, czerwony mówi, co się nie udało, zielony, co już
  załatwione), a słowa czarne. Etykiety są bez ramki. Pytanie, które czeka na decyzję, stoi na kartce z czarną ramką.
- **Ikona bez słowa** zostaje tylko tam, gdzie jest oczywista: zamknięcie i strzałki miesięcy.
- **Zakładki na dole telefonu są zawsze całe na ekranie**, także na najwęższym telefonie i przy powiększonym tekście: pasek
  rośnie, a długie słowo się dzieli („Powiado-mienia”).

## Słaba sieć i praca kilku osób naraz

- **Bez internetu ekran zostaje** z tym, co już wczytał, i mówi, że dane mogą być stare. Niezapisana praca nie znika.
- **„Kiedy mogę”** czeka z zapisem na internet, mówi, że jeszcze zapisuje, i pyta przed wyjściem.
- **Dwie osoby naraz** nie psują sobie pracy: druga zmiana czeka na pierwszą. Gdy ktoś zdecydował wcześniej, ekran to mówi.
- Krótka przerwa przy wdrożeniu nowej wersji nie pokazuje od razu błędu: ekrany pytają ponownie przez około 15 sekund.

## Dane przykładowe

`seed_demo` tworzy firmę z 4 piekarniami w jednej grupie, z jednym kierownikiem i 15–25 osobami w lokalu, dyspozycjami, prośbami
i zasadami, w tym sprzecznymi. Druga, osobna firma służy do sprawdzenia, że firmy nie widzą swoich danych. Imiona,
godziny i stanowiska są prawdopodobne, ludzie wymyśleni.

## Czego Grafikomat nie robi

- Nie sprawdza zgodności z Kodeksem pracy ani umów i nie prowadzi ewidencji czasu pracy.
- Nie liczy podatków, składek ani dodatku za święto, a kosztu pracy nie bierze pod uwagę przy układaniu.
- Nie liczy wymiaru urlopu ani jego rodzajów: „Urlopy” to dni i zgoda kierownika. Nie ma zadań na zmianie ani płatności
  online.
- Nie proponuje kilku wariantów grafiku obok siebie. Zamiast tego jest „Ułóż inaczej” i lista wersji.
- Nie układa grafiku sam z siebie.
