# Grafikomat: specyfikacja prototypu

Źródło prawdy dla zakresu prototypu. Gdy decyzja się zmienia, najpierw poprawiamy ten plik, potem kod.
Plan techniczny (architektura, modele, endpointy, ekrany, etapy): [plan.md](plan.md).
Założenia przyjęte przy planowaniu są w sekcji "Założenia" na końcu planu.

## Asystent po teście 10 osób (prośba Piotra z 27.12.2026)

Piotr: „zrób teraz wielkie testy asystenta AI”, a potem „najpierw wprowadź zmiany z wątku”. Dziesięć osób (dwóch
kierowników, ośmiu pracowników) ułożyło na prawdziwej stronie trzy miesiące grafiku w testowej kawiarni i napisało do
asystenta 785 wiadomości. Co z tego wynikło:

- **Liczba dni jest liczbą**: „jeden wolny piątek w miesiącu” to jeden piątek, nie wszystkie; „co druga niedziela
  wolna” to niedziele, nie całe weekendy; „od 1 do 14 kwietnia” to wszystkie dni od pierwszego do ostatniego.
- **Prośba nie znika po publikacji.** W „Kiedy mogę” widać też prośby napisane do okresu, który obejmuje ten miesiąc.
  Gdy grafik jest już ułożony, prośba ma dopisek „Grafik jest już ułożony, więc tej prośby nie zmienisz.” zamiast
  przycisków, które serwer i tak by odrzucił.
- **Rozmowa jest o właściwym miesiącu.** Pracownik poza „Kiedy mogę” pisze do okresu, o który prosi kierownik, a gdy
  żadnego nie ma, do pierwszego miesiąca bez opublikowanego grafiku. „Ten grafik” u kierownika to okres z ekranu
  „Grafik” albo „Dyspozycje”, także opublikowany; ustalenia trafiają do niego, gdy da się je jeszcze zapisać. Prośba na
  jeden inny miesiąc („w czerwcu wolę poranki” w rozmowie o lutym) nie zapisuje się w złym miejscu: asystent mówi,
  gdzie ją napisać. „Do końca czerwca” działa na stałe i samo się kończy.
- **Wyjątek nie kasuje prośby na stałe.** „W kwietniu mogę w piątki” robi jej przerwę, także w miesiącu, w którym
  powstała; „wyjątkowo 16.04 mogę” zmienia tylko ten dzień.
- **Asystent liczy to, co aplikacja wie**: sumy godzin i wypłaty w tygodniu, w weekendy, na stanowisku i w wybranych
  dniach, wolne weekendy, z kim zaczyna się i zamyka zmianę. Na „ile zarobię, jeśli wezmę 3 niedziele po 8 godzin” też
  odpowiada.
- **Pytanie nie idzie do kierownika bez zgody.** Dotąd pytania, na które asystent nie znał odpowiedzi („czemu mam tyle
  zamknięć?”), i narzekania lądowały słowo w słowo na liście kierownika. Teraz asystent odpowiada i pyta „Mam przekazać
  to pytanie kierownikowi?”; przekazuje po „tak”. Prośba („potrzebuję urlopu”) i wiadomość z „przekaż”, „zapytaj
  kierownika” idzie od razu.
- **Prawda o aplikacji**: asystent wie o „Usuń konto”, aplikacjach w Google Play i App Store, przełączniku „Na tym
  telefonie”, „Jednak nie oddaję”, „Wycofaj zgłoszenie”, liście „Wersje” i o tym, że ułożony grafik blokuje dni w
  „Kiedy mogę”. O funkcji, której nie zna, mówi, że jej nie zna. Nigdy nie pisze, że na zmianę nie trzeba przychodzić.
- **Zastępstwo z limitem**: przy osobie, która po wzięciu zmiany przekroczyłaby własną prośbę albo polecenie kierownika
  (np. najwyżej 16 godzin w tygodniu), wyjaśnienie zmiany mówi, która prośba będzie gorzej spełniona.
- **Zgłoszenie godzin przyszłej zmiany** („31.12 przyjdę pół godziny później”) da się zmienić albo wycofać w „Mój
  grafik” („Zmień albo wycofaj”). Dotąd przycisk był tylko przy dzisiejszej i minionych zmianach.

Bez zmian, do decyzji: oddawanie i zamiana zmian prosto z rozmowy, odpowiedzi w języku pytania.

## Kierownik zmienia dyspozycje pracowników (Piotr, 27.12.2026)

Piotr: „zespół grafikomatu musi umieć zmieniać dyspozycje pracowników. niech to będzie domyślna funkcja którą ma też
kierownik. niech kierownik też ma władzę nad dyspozycją pracowników”. Do tej pory dni zaznaczał tylko pracownik, więc
przed startem lokalu trzeba było czekać, aż wszyscy się zalogują, a kartkę od kogoś bez telefonu nie było gdzie wpisać.

- **Kto:** każdy kierownik lokalu i zespół Grafikomatu, bez włączania czegokolwiek. Zmienić można dyspozycje każdej osoby
  z lokalu, także takiej, która nie przyjęła jeszcze zaproszenia.
- **Gdzie:** „Dyspozycje” → „Kto kiedy może” → „Zmień” przy osobie (albo stuknięcie w jej dzień). Otwiera się ten sam
  kalendarz, który ma pracownik: „Nie mogę”, „Mogę”, „Chętnie” i „Godziny dnia”. Nic nie zapisuje się samo: wszystkie dni
  zapisuje jeden przycisk „Zapisz dyspozycje”, a wyjście bez zapisu pyta.
- **Dowolny miesiąc w przód** (uwaga Piotra z 28.12.2026: „mogę dać tylko zmianę na pewien okres”, „nie mogę zmienić na
  grudzień”). Okno pokazuje jeden miesiąc z nazwą u góry i strzałkami, jak „Kiedy mogę”: od bieżącego do trzech miesięcy
  naprzód (dalej, gdy sięga tam okres grafiku), także miesiące, na które nie ma jeszcze okresu. Otwiera się na miesiącu
  stukniętego dnia albo początku okresu. Jeden zapis obejmuje zmiany ze wszystkich miesięcy. W tabeli okresu, który
  zachodzi na dwa miesiące, nad pierwszym dniem każdego jest jego nazwa.
- **Po zapisie** przy osobie w tabeli widać „Zapisano”, a tabela od razu ma nowe dni.
- **„To już komplet dyspozycji tej osoby”** (tylko gdy okres zbiera dyspozycje; pole mówi, o który okres chodzi) kończy
  czekanie na nią: osoba liczy się jak ta, która wysłała dyspozycje,
  i nie dostaje przypomnień. Kierownik może to odznaczyć. Gdy osoba wysłała dyspozycje sama, tego pola nie ma.
- **Pracownik wie o każdej zmianie.** Dostaje jedno powiadomienie na zapis, z dniami, które się zmieniły, albo że
  kierownik wpisał za niego cały okres. „Kiedy mogę” mówi wtedy „Kierownik wpisał Twoje dyspozycje 27 grudnia. Nie musisz
  ich wysyłać.” Dopóki grafik nie jest ułożony, pracownik może te dni sam poprawić: liczy się ostatni zapis. O zespole
  Grafikomatu też mówimy „kierownik”, bo ludzie firmy zespołu nie widzą.
- W siatce widać „Wpisał kierownik” przy osobie, za którą kierownik podał komplet. Dni wpisane przez kierownika nie są
  „po terminie”.
- **Które dni:** od dzisiaj w przód, także po ułożeniu i opublikowaniu grafiku (np. ktoś zachorował). Ułożony grafik się od
  tego nie zmienia; okno to mówi, a „Grafik” pokaże problem przy zmianie, która teraz nie pasuje. Zamknięte są tylko
  dni, które minęły, i dni z grafikiem ułożonym w lokalu tej osoby, którego ten kierownik nie prowadzi.
- Asystent dalej nie zmienia dyspozycji, tylko mówi, gdzie to zrobić.

## Zaproszony pracownik od razu w lokalu (prośba Piotra z 27.12.2026)

Piotr: „chce żeby pracownicy mogli być już edytowani przed tym jak zaakceptują zaproszenie. to ważne żeby móc
skonfigurować lokal na start”.

- **Zaproszona osoba jest od razu na liście pracowników** z oznaczeniem „Zaproszenie czeka” i można w niej zmienić to
  samo co u każdego: imię, nazwisko, stanowiska, doświadczenie, cel i maksimum godzin, własną stawkę, numer konta,
  wyłączenie z grafiku. Liczy się wszędzie jak inni pracownicy: ma wiersz w „Dyspozycjach”, generator ją układa,
  kierownik wpisuje ją na zmiany i publikuje grafik.
- **Numer telefonu** zaproszonej osoby kierownik może poprawić (literówka oznaczałaby, że ta osoba nigdy nie dostanie
  kodu). Zaproszenia przechodzą na nowy numer, ustawienia zostają. Po przyjęciu zaproszenia numer jest jej loginem i
  zmienia go tylko administrator Grafikomatu, jak dotąd.
- **Zaproszona osoba nic nie widzi, dopóki nie przyjmie zaproszenia**: ani firmy, ani grafiku, i nie dostaje
  powiadomień. Przy publikowaniu kierownik czyta, kto z grafiku nie przyjął jeszcze zaproszenia, żeby powiedzieć tym
  osobom o zmianach. „Poproś o dyspozycje” liczy tylko tych, do których prośba dotarła.
- **Firma nie dowiaduje się niczego o cudzym koncie.** Jeśli numer ma już konto (np. w innej firmie), kierownik widzi
  tylko to, co sam wpisał, a nie imię czy numer konta z tamtego konta.
- **Po przyjęciu** osoba ma od razu wszystko, co jej ustawiono, razem z dyspozycjami i zmianami. Imię, nazwisko i numer
  konta trafiają na jej konto tylko tam, gdzie sama nic nie wpisała; numer konta do wypłaty tylko wtedy, gdy nie pracuje
  też w innej firmie (i dostaje o tym powiadomienie).
- **Po odrzuceniu** osoba znika z listy, a kierownicy lokalu dostają powiadomienie, także o tym, że ma jeszcze zmiany w
  opublikowanym grafiku. „Anuluj zaproszenie” (w oknie „Zmień”) robi to samo z ręki kierownika.
- Kto pracuje już w innym lokalu firmy, dostaje nowy lokal od razu, a nie po akceptacji; odrzucenie albo anulowanie
  zabiera tylko ten lokal. Kto był usunięty i jest zaproszony ponownie, wraca na listę od razu, ale dostęp do firmy
  odzyskuje dopiero po przyjęciu.
- Zaproszonych kierowników i właściciela to nie dotyczy: czekają na liście „Czekają na odpowiedź”, jak dotąd.
- Zaproszenia wysłane przed tą zmianą, na które nikt nie odpowiedział, też pojawiają się na liście pracowników.

## Strona główna z logowaniem i widoczność w wyszukiwarkach (prośby Piotra z 26.12.2026)

Piotr: „popraw opis na google”, „dodaj pełno słów kluczowych tak żeby aplikacja jak najczęściej i jak najwyżej się
wyświetlała”, „chciałbym też żeby ekran logowania w grafikomacie zawierał również stronę główną. taką co oferuje co się
znajduje w grafikomacie. chodzi o taką typową najprostszą wprowadzającą stronę główną”.

Google pokazywał pod nazwą tekst formularza logowania z listą krajów, a DuckDuckGo samo „Grafikomat ... Grafikomat”, bo
strona nie miała ani opisu, ani treści. Od teraz:

- **Strona główna** (`grafikomat.app`, ta sama pod `/logowanie`): u góry hasło „Grafikomat układa grafik pracy za Ciebie”
  i formularz logowania, na telefonie widoczny od razu, bez przewijania. Pod nim to, co jest w Grafikomacie:
  automatyczny grafik, dyspozycje, prośby zwykłymi słowami, grafik w telefonie, godziny i wypłata, kilka lokali. Zrzuty są
  z prawdziwej aplikacji z wymyślonymi osobami. Po wysłaniu kodu zostaje sam ekran kodu, jak wcześniej. Przycisk
  rejestracji nazywa się tu „Załóż konto firmy”, bo samo „Załóż firmę” ktoś obcy rozumie jako zakładanie działalności.
- Nieznany numer dostaje odpowiedź („Nie znamy tego numeru…”), a wpisany numer zostaje w polu. Do 26.12.2026 oba od razu
  znikały, bo strona po odmowie pytała od nowa, kto jest zalogowany.
- Kto jest zalogowany, strony głównej nie widzi: `grafikomat.app` otwiera od razu grafik albo panel.
- **Podstrona `/grafik-pracy`** („Zobacz, jak to działa”): dłuższy opis z frazami, których ludzie szukają (program do
  układania grafiku pracy, grafik pracy online, automatyczny grafik pracy, grafik pracy w restauracji, kawiarni,
  piekarni i hotelu), przykład, cztery kroki i odpowiedzi na częste pytania. To zwykły HTML, więc czyta go każda
  wyszukiwarka, także taka, która nie uruchamia skryptów.
- **Tytuł i opis** strony głównej: „Grafikomat: automatyczny grafik pracy online” i „Aplikacja do grafiku pracy dla
  piekarni, kawiarni, restauracji i hoteli. Zespół zaznacza, kiedy może pracować, AI czyta prośby, a program układa
  grafik.” Ten sam tekst widać w podglądzie linku w komunikatorze. Formularz logowania nie trafia do opisu.
- Polityka prywatności, usuwanie konta i umowa powierzenia mają własne tytuły. Są też mapa strony i `robots.txt`.

Zasady dla tych tekstów:

- **Bez listy słów kluczowych i bez upychania fraz.** Google nie czyta znacznika `keywords`, a powtarzanie fraz uznaje za
  spam i obniża za nie pozycję. Frazy są w tytułach, nagłówkach i zwykłych zdaniach.
- Piszemy tylko to, co Grafikomat dziś robi. Nie obiecujemy zgodności z Kodeksem pracy, ewidencji czasu pracy ani
  darmowego programu (jest 30 dni próby). Nie wymieniamy konkurencji i nie bierzemy jej haseł: „Grafik pracy, który
  układa się sam” ma już inny program, więc na stronie go nie ma.
- Pozycji nie da się zagwarantować. Tekst w wynikach wybiera wyszukiwarka, a zmianę widać po ponownym odwiedzeniu strony
  (od kilku dni do kilku tygodni). Nowej stronie najbardziej pomagają linki z innych stron.

## Kopia bazy poza serwerem (prośba Piotra z 25.12.2026)

Piotr: „zależy mi żeby to było jak najtańsze”, wybór: darmowe Cloudflare R2. Co noc zaszyfrowana kopia bazy idzie poza serwer,
do miejsca w Unii Europejskiej. Odczytać ją może tylko Piotr, bo klucza do odczytu nie ma na serwerze ani u Cloudflare.
Kopie znikają najpóźniej po 14 dniach. Gdy kopia nie dotrze, Piotr dostaje wiadomość pod ten sam adres co przy nieudanym
wdrożeniu.

## Przyciski odróżnione od tekstu (prośba Piotra z 25.12.2026)

Piotr: „obsługując apkę na telefonie mój tata zgłaszał, że często nie rozróżnia przycisków od tekstu”. Przyczyna:
część przycisków to były same niebieskie słowa (podkreślone albo nie), a część zwykłego tekstu, ramek i pasków miała
wygląd przycisku. Od teraz w aplikacji i na stronie obowiązują te zasady:

- **Każdy przycisk to wypukłe pudełko** z ciemniejszą krawędzią u dołu, które wciska się pod palcem. Są trzy rodzaje:
  główny (niebieski, najwyżej jeden na ekranie), zwykły (niebieska ramka) i cichy (szara ramka, niebieskie słowa;
  wcześniej podkreślony napis). Nie ma przycisków z samych słów.
- **Podkreślenie znaczy link** do innej strony w treści zdania (np. „Polityka prywatności”). Przycisk nigdy nie jest
  podkreślony.
- **Niebieski znaczy „da się stuknąć”.** Napisy, których nie da się stuknąć (stany, etykiety, pasek „Najbliższa
  zmiana”), są czarne albo w kolorze stanu, nigdy niebieskie ani niebieskie z białym tekstem.
- **Ramki kontrolek widać:** przyciski, pola, kafelki do wyboru i zwijane nagłówki mają ramkę o kontraście co najmniej
  3:1 z tłem (WCAG 1.4.11). Jasna linia zostaje tylko dla kart i podziałów, których się nie stuka.
- **Zwijane sekcje wyglądają jak przyciski:** nagłówek w ramce, ze strzałką po prawej, cały do stuknięcia.
- **Informacja nie wygląda jak przycisk:** notki mają pasek z lewej i ikonę, etykiety są bez ramki, karty bez
  niebieskiej ramki.
- **Ikona bez słowa** zostaje tylko tam, gdzie znaczenie jest oczywiste (zamknięcie X, strzałki miesięcy w ramce);
  „Twoje dane”, „Zmień” i „Usuń” mają słowo („Twoje dane” w aplikacji tylko wtedy, gdy mieści się obok tytułu).
- Powiadomienie z linkiem otwiera się stuknięciem w całą kartę.

## Poprawki po ocenie wyglądu (decyzja Piotra z 25.12.2026)

Piotr poprosił o ocenę wyglądu strony i aplikacji, a z sześciu propozycji wybrał „Wszystkie po kolei”. Każda to osobna
zmiana:

- **Menu kierownika pokazuje, gdzie jesteś.** Otwarta zakładka jest zaznaczona (niebieska z paskiem), także „Lokale”,
  gdy otwarty jest któryś lokal. Zakładki to nie przyciski: tak jak u pracownika mają ikonę i słowo, bez ramki.
  „Twoje dane” i „Wyloguj” stoją osobno, z prawej u góry.
- **Na telefonie zakładki kierownika są na dole,** jak u pracownika i w aplikacji: „Lokale”, „Oddane zmiany”, „Godziny”,
  „Powiadomienia” i „Asystent”. Rzadsze miejsca („Pracownicy”, „Dostęp”, „Mój grafik”, „Twoje dane”, „Wyloguj”) są pod
  przyciskiem „Menu” u góry.
- **„Lokale”: jeden główny przycisk na lokal,** taki, jaki jest następny krok: „Poproś o dyspozycje” albo „Przypomnij”
  w czasie zbierania, „Ułóż grafik”, gdy wszyscy wysłali albo minął termin (obok zostaje „Przypomnij”), „Sprawdź i
  opublikuj” przy szkicu, „Zobacz grafik” po publikacji, „Wybierz dni grafiku” i „Zaproś pracowników”, gdy ich brakuje.
  Reszta ekranów lokalu jest po stuknięciu w jego nazwę. „Ułóż od nowa” i układanie przed terminem są tylko w zakładce
  „Grafik”. „Nowy lokal” i „Nowa grupa” są pod listą, a „Usuń grupę” na ekranie zasad grupy, bo to rzadkie rzeczy.
- **Grafik: ludzie widoczni od razu.** Na komputerze nazwa lokalu, ocena grafiku i przyciski zajmują jedną kartę
  zamiast pięciu rzędów, więc pierwsze nazwiska są w połowie ekranu, a nie przy jego dolnej krawędzi. Trzy liczby oceny
  stoją w jednym wierszu. Zdanie o tym, co zostaje przy „Ułóż od nowa” i „Ułóż inaczej”, jest w oknie przed ułożeniem.
- **Grafik na telefonie pokazuje jeden dzień,** nie cały miesiąc jeden pod drugim. Nad nim jest pasek dni: siedem dni
  tygodnia (czerwona liczba = zmiany bez obsady), strzałki do sąsiedniego dnia i kalendarz pod datą. Szkic
  otwiera się na pierwszym dniu z brakami, opublikowany grafik na dzisiaj. „Następny dzień bez pełnej obsady” pod
  dniem prowadzi po kolei przez braki. Przeciąganie na telefonie działa więc w obrębie jednego dnia; osobę na inny
  dzień wpisuje się po stuknięciu zmiany. Zakładki lokalu mieszczą się na telefonie w dwóch rzędach.
- **Obsada w ustawieniach lokalu to jedna tabela:** zmiany i stanowiska w wierszach, dni tygodnia w kolumnach, także na
  telefonie. Rzadsze pola pokazują się tylko tam, gdzie są potrzebne: „w tym doświadczonych”, gdy coś jest w nich
  wpisane albo po „Ustaw, ilu ma być doświadczonych”; godziny tylko przy zmianach bez stałych godzin i tylko w dni, w
  które ktoś ma pracować. Każdy dzień wpisuje się osobno: przycisk „Cały tydzień jak pon.” usunięty (Piotr, 26.12.2026).
- **„Mój grafik”: w kolejnych dniach najpierw widać godziny** (strona i aplikacja). Godziny są większe, a osoby na
  zmianie to krótkie „Z Tobą: 7 osób”; po stuknięciu widać listę wszystkich, tak jak dotąd. Jedna osoba jest podana z
  nazwiska. Najbliższa zmiana dalej podaje kilka nazwisk od razu.
- **Lista „Firma” u góry strony wygląda jak reszta Grafikomatu** (Piotr, 26.12.2026: „czy da się to zrobić żeby to
  wyglądało ładniej?”), w panelu kierownika i na ekranach pracownika. Dotąd otwierała się lista systemu, na niektórych
  komputerach szara z białymi literami. Teraz to wypukły przycisk z nazwą firmy, a pod nim biała lista z niebieskim
  ptaszkiem przy otwartej firmie; długie nazwy łamią się, zamiast być ucięte. Na telefonie kierownik kilku firm widzi u
  góry sam znak Grafikomatu bez słowa, żeby zmieściła się nazwa firmy.
- **Wszystkie listy i kalendarze na stronie są nasze, nie systemowe** (Piotr, 26.12.2026: „dalej wszystkie listy są
  systemowe. popraw to”). Każda lista wyboru (okres, wersja, osoba, lokal, stopień, kraj numeru, godziny dnia i pola
  formularzy) wygląda jak lista „Firma”. Dzień wybiera się w kalendarzu miesiąca, który otwiera się pod polem, zamiast z
  długiej listy dni albo z kalendarza systemu: dni, których nie można wybrać, są wyszarzone, a w grafiku na telefonie
  czerwona liczba przy dniu mówi, ile zmian jest bez obsady. Pola godzin („8:00”) dalej się wpisuje. Aplikacji to nie
  dotyczy.

## Przegląd całego projektu (prośba Piotra z 24.12.2026)

Piotr: „zrób wielkie code review projektu (…) przygotuj wszystko na produkcje”. Przegląd nie zmienia zakresu, ale kilka
rzeczy działa odtąd inaczej:

- **Zmiana, która już się zaczęła, jest faktem.** „Ułóż od nowa” i „Ułóż inaczej” nie przepisują nikomu dzisiejszej
  zmiany, która trwa albo się skończyła, tak jak dni przed dzisiejszym. Zmiany przepracowane przez osobę, która potem
  odeszła albo zmieniła stanowisko, nie blokują ani publikacji poprawki, ani układania reszty miesiąca.
- **Decyzja kierownika jest pamiętana.** „Wpisz mimo to” na opublikowanym grafiku nie blokuje już następnej poprawki,
  także gdy osoba nie ma stanowiska tej zmiany. Dotyczy tylko tej jednej zmiany: przy następnej Grafikomat znów pyta.
- **Przypięcie osoby, która odeszła albo nie ma już stanowiska,** znika przy układaniu od nowa, a szkic mówi, czyje.
- **„Popraw grafik”** zaczyna zawsze od najnowszego opublikowanego grafiku, także gdy ktoś inny opublikował go chwilę
  wcześniej.
- **Dwie osoby naraz** (dwóch kierowników, kierownik i pracownik, podwójne kliknięcie) nie psują sobie nawzajem pracy:
  druga zmiana czeka na pierwszą i widzi jej wynik.
- **„Biorę” do zmiany, która się zaczęła,** nie czeka już na decyzję kierownika.
- **Usunięcie konta** usuwa też przyjęte zaproszenia (był w nich numer i nazwisko).
- **Kierownik może zdjąć osobę z każdej zmiany.** Zabranie zmiany komuś, kto i tak ma za dużo godzin, nie jest nowym
  problemem. Zamknięcie może zostać bez osoby odpowiedzialnej: aplikacja pyta raz („Zostawić zmianę bez obsady mimo
  to?”). Cel godzin „bez wyjątków” kierownika tylko ostrzega; generator nadal go trzyma.
- **Jedno „Wpisz mimo to” nie zatrzymuje układania reszty miesiąca** i nie pozwala generatorowi złamać innej zasady.
  To, co już przepracowane, zanim kierownik obniżył limit, też niczego nie zatrzymuje.
- **„Zmiany w tygodniu” i „Dni pracy z rzędu” liczą też inne lokale i sąsiednie okresy,** jak dotąd odpoczynek.
- **Zaznaczenia w „Kiedy mogę” nie przepadają.** Przy słabym internecie ekran mówi, że jeszcze zapisuje, i pyta przed
  wyjściem. Dni, na które kierownik w międzyczasie ułożył grafik, wracają do zapisanych, z jednym zdaniem dlaczego.
- **Bez internetu ekran zostaje** z tym, co już wczytał, a nie znika pod komunikatem o błędzie. W panelu kierownika
  zostaje też to, czego ktoś jeszcze nie zapisał (kolejność zasad, obsada), a karta na dole mówi: „Nie udało się
  odświeżyć danych. Widzisz wcześniejsze.” i ma przycisk „Odśwież”.
- **Grafik na telefonie:** przesunięcie palcem przewija, a osobę przenosi się dopiero po przytrzymaniu.
- **Wspólny komputer:** gdy w jednej karcie zaloguje się inna osoba, pozostałe karty zaczynają od nowa.
- **Tekst pisany do asystenta** zostaje po zamknięciu okna i znika dopiero po wysłaniu.
- **Na prośbę o dyspozycje zawsze da się odpowiedzieć.** Gdy wszystkie dni, o które pyta drugi lokal, są już w
  opublikowanym grafiku pierwszego, ekran mówi, dlaczego nie ma czego zaznaczyć, a „Wyślij kierownikowi” zostaje.
- **Zgłoszenie „Weź zmianę”** widać od razu po odpowiedzi serwera, także gdy zaraz potem zniknie internet.
- **Cel godzin osoby** liczy się w nowym lokalu od początku (zasada „Cel godzin” startuje włączona). Tam, gdzie kierownik
  ją wyłączył, formularz pracownika mówi, że generator nie liczy celu i gdzie to włączyć.
- **Wspólne konto demo** (stały kod dla recenzentów sklepów) otwiera tylko firmę przykładową: nie zakłada firm, nie
  przyjmuje zaproszeń, a stały kod nie działa dla żadnego innego konta.
- **Listy osób** są w polskiej kolejności alfabetycznej (Ł po L, Ż na końcu).
- **Zmiana oddana w trakcie układania** nie przepada. Gdy podczas układania ktoś wziął zmianę z opublikowanego grafiku
  albo kierownik opublikował poprawkę, aplikacja nie zapisuje wyniku i prosi, żeby ułożyć jeszcze raz.
- **Gdy ktoś inny zdecydował pierwszy,** ekran to mówi. Dotąd karta oddanej zmiany, zgłoszonych godzin albo zaproszenia
  znikała i wyglądało to jak udana decyzja. Tak samo, gdy drugi kierownik w tym czasie opublikował albo usunął szkic:
  „Twoja ostatnia zmiana się nie zapisała”.
- **Zasada „bez wyjątków” złamana za zgodą kierownika** jest pokazana jako złamana, a nie spełniona.
- **Poprawka opublikowanego grafiku nie musi naprawiać tego, co było w nim wcześniej.** Gdy kierownik zaostrzy zasadę po
  publikacji, stare złamania są ostrzeżeniem, a nie blokadą. Blokuje tylko to, co poprawka dodaje, osoba, która odeszła,
  i dwie zmiany w tym samym czasie.
- **Lokal wyjęty z grupy** zachowuje jej zasady jako własne, tak jak po usunięciu całej grupy.
- **Cała załoga loguje się na jednym Wi-Fi.** Kody, którymi ktoś się zalogował, nie liczą się do limitu 20 próśb na
  godzinę z jednego adresu. Razem z nimi może ich być najwyżej 100.
- **Przyjęte zaproszenie do drugiej firmy** od razu pokazuje tę firmę, a nie poprzednią.
- **Kto prowadzi jedną firmę, a w drugiej tylko pracuje,** wybiera obie z listy „Firma” w panelu kierownika. Firma, w której
  jest pracownikiem, otwiera „Mój grafik”, a firma, którą tylko prowadzi, otwiera swój panel. Po ponownym zalogowaniu
  strona otwiera firmę wybraną ostatnio.
- **Duży lokal** (kilkanaście kolumn w grafiku, 60 osób): nazwiska są czytelne, grafik i „Dyspozycje” przewijają się w
  swoim oknie, a złapanie osoby nie zatrzymuje strony innym.
- **Kod logowania** jednej osoby nie czeka na SMS drugiej, także gdy bramka SMS nie odpowiada.
- **Koniec dostępu** jest podany z godziną, a gdy dostęp skończy się w trakcie pracy, przyciski wyłączają się od razu
  po pierwszej odmowie. „Mój grafik” mówi wtedy, dlaczego nie można oddać zmiany.
- **Aplikacja na małym telefonie i z dużym tekstem** (od następnej wersji w sklepie): słowa i godziny nie łamią się w
  środku, pole czatu i „Wyślij” zostają nad klawiaturą, a czytnik ekranu czyta każdą zmianę jednym zdaniem.
- **Aplikacja na telefon przy słabym internecie** bierze to, co serwer właśnie odpowiedział: po wylogowaniu nie zostaje
  na ekranie cudzy grafik, zamknięcie okna w trakcie zapisu nie psuje ekranu, a „Myślę…” czeka na odpowiedź do skutku.
  Po powrocie do aplikacji ekrany czytają wszystko od nowa. Te poprawki przychodzą z następną wersją w sklepie.

## Przegląd asystenta (prośba Piotra z 24.12.2026)

Piotr: „zrób wielkie code review projektu. czy asystent dobrze odpowiada”. Przegląd znalazł miejsca, w których asystent
ukrywał dobrą odpowiedź albo zapisywał coś innego, niż człowiek napisał. Od tej pory:

- **Dobra odpowiedź dociera.** Aplikacja zatrzymuje tylko odpowiedź z kwotą albo godzinami z raportu, których nie ma
  w danych (wtedy model poprawia ją raz, a jeśli się nie uda, człowiek dostaje dane z raportu albo prośbę, żeby
  sprawdzić na ekranie). „Dzięki!”, pytania o działanie aplikacji i o zasady pracy nie są już zastępowane zdaniem
  „Nie udało mi się potwierdzić…”.
- **Chwilowy błąd usługi AI** (sieć, limit, 5xx) nie kończy się od razu przekazaniem kierownikowi: aplikacja próbuje
  jeszcze dwa razy w tym samym limicie czasu.
- **Ukrywane są tylko numery telefonów, kont i podobne** (PESEL), nie daty („1.02-14.02”), godziny ani kwoty.
- **Prośba o dni z opublikowanym grafikiem** niczego w nim nie zmieni, więc asystent mówi to wprost, wskazuje „Oddaj
  zmianę”, a prośba idzie do kierownika z powiadomieniem. Prośba na stałe zaczyna działać od kolejnego okresu.
- **Kilka próśb naraz:** do 5 w wiadomości (dotąd 3). Reszta, dni z innego miesiąca i dni, które minęły, nie blokują
  już całej wiadomości: aplikacja zapisuje to, co może, i pisze, czego nie zapisała i co z tym zrobić.
- **Poprawka** może mieć kilka życzeń i dotyczyć też prośby napisanej, zanim kierownik poprosił o dyspozycje. Gdy
  zastępuje więcej, niż widać (kilka życzeń, prośbę na stałe), aplikacja to mówi.
- **„Tak” po „Czy dobrze rozumiem…?”** zapisuje dokładnie to, co było w pytaniu, bez ponownego czytania przez model.
- **Kierownik:** nowa liczba w wyłączonej zasadzie ją włącza; poprawione polecenie zostaje na swoim miejscu na liście;
  to samo polecenie nie zapisuje się dwa razy (z nowym miejscem jest przenoszone); „nie od 9 do 11” nie staje się
  całym dniem wolnym; plan mówi, której osoby albo zmiany nie ma w lokalu i że w dane dni osoba nie ma na co przyjść;
  jedno polecenie może mieć do 30 zmian jednego rodzaju (dotąd 12); „Napisz asystentowi, co ma być inaczej” działa
  też przy grafiku ułożonym bez proszenia o dyspozycje.

Tego samego dnia sprawdziliśmy asystenta na prawdziwym modelu i danych testowych (kilkaset wiadomości, trzech
niezależnych testerów). Doszło:

- **Godziny i wypłaty:** kierownik może zapytać o dowolny zakres dni, kilka miesięcy naraz, jeden lokal, stanowisko
  albo dzień, a sumy liczy aplikacja, nie model. Porównania („o ile więcej w grudniu niż w styczniu”) przechodzą. Gdy
  liczby nie zgadzają się z danymi także po poprawce, kierownik dostaje raport z aplikacji, nie odmowę.
- **Dzień tygodnia jest taki, jak napisał człowiek.** „Wolne środy” nie zapiszą się jako czwartki. Gdy odczyt nie
  zgadza się z wiadomością, aplikacja pyta. W odpowiedzi znika dzień tygodnia, który nie pasuje do daty.
- **Prośba o jeden miesiąc** („w lutym wolę popołudnia”) nigdy nie staje się prośbą na stałe.
- **„Jak najwięcej nocek”, „więcej popołudniówek niż rannych”** zapisują się jako życzenie: generator chętniej da takie
  zmiany, inne też mogą być.
- **Skarga na kierownika** dostaje tylko odpowiedź. Kierownik jej nie zobaczy, dlatego z takiej wiadomości nic się nie
  zapisuje, a prośbę do grafiku trzeba napisać osobno.
- **Kto chce przyjść** w dni z opublikowanym grafikiem, słyszy o „Zmianach do wzięcia”, nie o „Oddaj zmianę”. Prośba
  o opublikowane dni z innego miesiąca też idzie do kierownika z powiadomieniem.
- **Kierownik:** osoba wyłączona z grafiku jest pomijana i nazwana, a reszta planu zostaje; gdy grafiku jeszcze nikt
  nie układał, „ułóż grafik” zapisuje resztę ustaleń i wskazuje przycisk „Ułóż grafik” (wcześniej blokowało cały
  plan); na pytanie o zastępstwo asystent mówi, kogo można wpisać od razu, a kogo mimo przeszkód i jakich.

Raport z tego przeglądu miał cztery propozycje. Piotr, 25.12.2026: „zrób rzeczy z listy”. Od tej pory:

- **Zmiana w „Zasadach” działa od razu** także w okresie, który ma już ustalenia z rozmowy. Okres pamięta tylko
  zasady zmienione w rozmowie.
- **Wyjątek na jeden miesiąc** („w lutym wolne soboty zamiast piątków”, „w marcu mogę w piątki”) robi prośbie na stałe
  przerwę. Po tym miesiącu prośba sama wraca, a gdy pracownik usunie wyjątek, wraca od razu.
- **Inna liczba w wybranym tygodniu** („najwyżej 3 zmiany w tygodniu, ale w ostatnim nawet 6”): w tym tygodniu liczy się
  tylko ona, niezależnie od tego, czy jest wyższa, czy niższa. Tak samo godziny w tygodniu i dziennie, u pracownika
  i w poleceniach kierownika.
- **Gdy usługa AI odmawia** (skończyły się środki, zły klucz, wyczerpany limit wydatków, wycofany model), Piotr
  dostaje wiadomość pod ten sam adres co przy nieudanym wdrożeniu, najwyżej raz na 6 godzin. Nie ma w niej danych
  ludzi.

## Konto zespołu Grafikomatu do ustawiania firm (prośba Piotra z 14.12.2026)

Przy wdrożeniu w nowych lokalach zespół Grafikomatu chce najpierw sam wszystko ustawić. Potrzebuje do tego jednego
ukrytego konta, które otwiera każdą firmę.

- Superadmin zaznacza w panelu admina przy koncie „Zespół Grafikomatu”. Konto loguje się jak każde, kodem SMS.
- W panelu kierownika takie konto wybiera z listy dowolną firmę i ma w niej prawa właściciela: lokale, grupy,
  stanowiska, zmiany, obsada, zasady, zaproszenia, grafik, „Dostęp”. U góry widzi, że jest w firmie jako zespół.
- Ludzie firmy go nie widzą: nie ma go na listach pracowników, w grafikach ani w liczbie osób, nie dostaje powiadomień
  firmy i nie można go dopisać do zmian („Dodaj mnie jako pracownika” go nie ma). Nie liczy się jako drugi
  właściciel przy usuwaniu konta i nie może przejąć firmy. Tam, gdzie aplikacja pokazuje, kto coś zrobił (historia
  grafiku, autor wersji, decyzja o godzinach, zaproszenie), firma widzi „Zespół Grafikomatu”. W bazie zostaje zapisane,
  która osoba z zespołu to zrobiła.
- Wdrożenie: zespół zakłada firmę przez „Załóż firmę” (od 24.12.2026 przycisk w „Panelu zespołu”, sekcja niżej).
  Każda firma założona przez zespół dostaje okres próbny, bo zespół zakłada je dla innych. Potem zespół ustawia lokale
  i zaprasza ludzi, a właściciela zaprasza wyborem „Jako właściciela firmy”, który ma tylko zespół. Po przyjęciu zaproszenia ta
  osoba jest zwykłym właścicielem (kierownik, który je przyjmie, zarządza odtąd wszystkimi lokalami). Zespół dalej ma
  dostęp i dalej go nie widać. Można też odwrotnie: klient zakłada firmę sam, a zespół ją otwiera z listy.
- Odznaczenie konta w panelu admina od razu zabiera dostęp do firm, do których weszło jako zespół. Gdy konto zespołu
  przyjmie zwykłe zaproszenie do firmy, jest w niej odtąd widoczne jak każdy zaproszony.
- To konto widzi dane wszystkich firm (także numery kont do wypłat), a loguje się samym SMS-em, więc mają je tylko
  osoby z zespołu; mocniejsze logowanie dla niego to osobny temat.

## Panel zespołu do wdrażania nowych firm (prośba Piotra z 24.12.2026)

Piotr: „przygotuj panel […] do administrowania lokalami dla mnie, żebym mógł integrować nowe lokale”. Konto zespołu
(sekcja wyżej) otwierało każdą firmę, ale nie było widać, które firmy są w trakcie wdrożenia i czego im jeszcze brakuje.

- Konto zespołu ma „Panel zespołu”. Po zalogowaniu trafia od razu tam (zaproszenia do niego dalej są pierwsze), a z
  panelu kierownika wraca linkiem „Panel zespołu” w nagłówku. Ten link zastąpił „Załóż firmę”, które jest teraz
  przyciskiem w panelu zespołu.
- „Firmy”: wszystkie firmy, każda z następnym krokiem wdrożenia („Dodaj lokal”, „Ustaw lokale”, „Zaproś właściciela”,
  „Czeka na pierwszy grafik”, „Działa”), liczbą gotowych lokali, osób w grafiku i czekających zaproszeń, właścicielem
  (albo zaproszonym właścicielem) i dostępem. Szukanie po nazwie firmy i lokalu, po właścicielu i po numerze telefonu,
  także bez polskich liter („lipa” znajdzie „Lipą”). Grafik zarchiwizowanego lokalu się nie liczy.
  „Pokaż”: wszystkie, do wdrożenia, działające, bez dostępu.
- „Wdrożenie” jednej firmy: każdy lokal krok po kroku (stanowiska, zmiany, obsada, ludzie, daty grafiku, opublikowany
  grafik) z kierownikiem lokalu, potem właściciel i dostęp. Brakujący krok to przycisk, który otwiera właściwy ekran
  tej firmy w panelu kierownika. Firma założona przez zespół otwiera się od razu tutaj.
- Lokal jest gotowy, gdy ma stanowiska, zmiany, obsadę i choć jedną osobę w grafiku (to samo, co „Zanim ułożysz
  pierwszy grafik” na ekranie „Lokale”). Krok „Zaproś właściciela” jest zrobiony także wtedy, gdy zaproszenie czeka na
  przyjęcie, bo dalej zależy to od klienta.
- Dostęp bez kodu: zespół wpisuje ostatni dzień dostępu (liczy się cały ten dzień) i notatkę, np. po wpłacie poza
  aplikacją. Może przedłużyć albo skrócić, od dziś do 3 lat naprzód, także gdy dostęp już wygasł. Firma widzi w
  „Dostęp” tylko nową datę (bez „okresu próbnego”); kod wpisany później przedłuża dostęp od tej daty. Panel pokazuje
  historię: kiedy, do kiedy, co było wcześniej, kto z zespołu i notatka (w panelu admina „Dostępy od zespołu”).
- Poza dostępem panel niczego nie zmienia: resztę zespół ustawia w panelu kierownika tej firmy, jak dotąd. Samo
  oglądanie panelu nie dopisuje zespołu do żadnej firmy.
- **Środki na kontach** (prośba Piotra z 28.12.2026: „ile zostało creditsów na szybki sms i openrouter”): nad listą firm
  widać, ile zostało na koncie Szybkiego SMS-a (kody logowania, w złotych) i OpenRouter (asystent, w dolarach). Kwoty są
  czytane z tych usług przy każdym wejściu, a „Doładuj” otwiera ich strony. Gdy klucz OpenRouter ma własny limit
  wydatków, obok widać też, ile z niego zostało, bo asystent staje, gdy skończy się jedno albo drugie. Gdy usługa nie
  odpowiada, panel pisze to zamiast kwoty, a reszta działa. Widzi to tylko zespół.
- Panel jest tylko na stronie (aplikacje na telefon go nie mają) i nie ma asystenta, bo nie dotyczy jednej firmy.

## Bez wylogowania co 60 dni (prośba Piotra z 14.12.2026)

Strona wylogowywała każdego 60 dni po zalogowaniu, nawet przy codziennym używaniu, więc trzeba było znów wpisać kod
SMS (koszt i kłopot). Piotr: „wyłącz automatyczne wylogowywanie”.

- Na stronie, tak jak w aplikacjach, każdy dzień używania przesuwa koniec sesji o 60 dni. Kto wchodzi do Grafikomatu
  choć raz na dwa miesiące, nigdy nie jest wylogowany sam z siebie.
- Sesja kończy się dalej po 60 dniach bez wchodzenia, po „Wyloguj”, zmianie numeru przez superadmina i usunięciu
  konta. Na wspólnym komputerze w lokalu konto zostaje zalogowane, dopóki ktoś nie kliknie „Wyloguj”.

## Test zamknięty w Google Play i bramka SMS (prośba Piotra z 28.11.2026)

Piotr ma osobiste konto Google Play, więc przed publikacją musi przejść test zamknięty: co najmniej 12 osób przez
14 dni. Testerzy potrzebują w Grafikomacie lokalu, w którym jest z kim pracować.

- Jeden lokal testerów, na start pusty (bez stanowisk, zmian i ludzi): miejsce na 3 kierowników i 15 pracowników.
- Każdy nowy tester dołącza do niego sam: nowy numer (bez konta i bez zaproszenia) dostaje kod na zwykłym
  ekranie logowania, a pierwsze logowanie od razu dodaje go do lokalu, losowo jako kierownika albo pracownika, z miejsc,
  które jeszcze są wolne. Zaproszenia nie trzeba akceptować. Imię i nazwisko tester wpisuje jak każdy nowy pracownik.
- Miejsca liczą ludzi, którzy są teraz w lokalu: osoba zaproszona przez kierownika-testera też zajmuje miejsce
  pracownika, gdy przyjmie zaproszenie, a usunięta zwalnia je. Gdy miejsc nie ma, nowy numer słyszy „Miejsca dla testerów są już zajęte.
  Napisz do osoby, która zaprosiła Cię do testów.”
- Numer z innego kraju też dołącza (Piotr, 3.12.2026: testerzy serwisu TestMyApps są z Indii), ale tylko komórka,
  bo kod przychodzi SMS-em. SMS-y z kodem za granicę mają dzienny limit na cały serwer (domyślnie 40), który chroni
  budżet SMS przed oszustwami (ktoś prosi o kody na wiele zagranicznych numerów i nikt się nimi nie loguje). Po
  limicie nowy numer z zagranicy słyszy, że na dziś SMS-y za granicę się skończyły. „Załóż firmę” dalej tylko z
  polskim numerem. Bez testu nowy numer z zagranicy słyszy, że numer spoza Polski działa po zaproszeniu od kierownika
  (wcześniej słyszał „Załóż firmę”, które go odrzucało).
- Kody przychodzą prawdziwym SMS-em przez bramkę szybkisms.pl (wybór Piotra), bez polskich znaków („Wazny 5
  minut”), żeby kod mieścił się w jednym SMS-ie i żadna litera nie zginęła po drodze.
- Konto recenzenta sklepu (Google Play i Apple wymagają logowania, które nie potrzebuje kodu jednorazowego): jeden
  numer z ustawień serwera loguje się zawsze tym samym kodem i nie dostaje SMS-a. Widzi tylko dane przykładowe, nigdy
  testerów ani innych prawdziwych ludzi (przegląd PR #94, Piotr 30.11.2026): ma własną firmę „Piekarnia Przykładowa”
  z wymyślonymi ludźmi, opublikowanym grafikiem na ten miesiąc, dyspozycjami na następny i oddaną zmianą, która czeka
  na decyzję. Jest w niej kierownikiem, który też pracuje na zmianach, więc recenzent zobaczy obie strony aplikacji.
  Przed każdym wysłaniem do sklepu firmę buduje się od nowa z bieżącymi datami (też po przeglądzie, w którym recenzent
  usunął konto).
- To konto jest wspólne (3.12.2026): serwis testowy daje jeden numer i kod kilkunastu testerom naraz. Stały kod działa
  dla wszystkich jednocześnie: bez czekania na kolejny kod, bez limitu kodów na godzinę dla tego numeru (SMS-a i tak
  nie ma), a logowanie jednej osoby nie zużywa kodu innym. Limit na adres IP i 5 prób na kod zostają. Gdy ktoś usunie
  konto („Usuń konto”), wszyscy są wylogowani, a następne logowanie tym kodem zakłada konto od nowa w tej samej firmie
  przykładowej, ze zmianami usuniętego konta od dziś. Ten numer nigdy nie trafia do lokalu testerów ani nie zakłada
  firmy, bo jego kod jest w formularzach sklepów.
- Przed publikacją dla wszystkich test się wyłącza (pusty `TESTERS_LOCATION_ID`); wtedy nowy numer znów słyszy
  „Nie znamy tego numeru…”.

## Umowa powierzenia danych (prośba Piotra z 25.12.2026)

Firma, która wpisuje do Grafikomatu dane swoich ludzi, jest ich administratorem, a Grafikomat przetwarza je na jej
zlecenie. RODO (art. 28) wymaga wtedy umowy. Piotr: „nic nie wysyłam prawnikowi, ty to załatw”; umowa ma leżeć na
stronie, a właściciel akceptuje ją przy zakładaniu firmy („dobra. zgoda. zrób to”).

- **Treść**: publiczna strona `/umowa-powierzenia` obok polityki prywatności, bez logowania. Podstawą są standardowe
  klauzule umowne Komisji Europejskiej (decyzja wykonawcza 2021/915, załącznik) słowo w słowo, bo Komisja uznała, że
  spełniają art. 28 ust. 3 i 4 RODO. Przed nimi są krótkie ustalenia Grafikomatu i firmy (strony, polecenia, terminy,
  koniec umowy), po nich cztery załączniki: strony, opis przetwarzania, zabezpieczenia, podmioty podprzetwarzające.
  Nasza część nie może być sprzeczna z klauzulami (klauzula 2 i 4), więc nie ma w niej ograniczenia odpowiedzialności.
- **Umowa mówi tylko to, co jest prawdą.** Zabezpieczenie, którego jeszcze nie ma, nie trafia do załącznika III.
  Zmiana, która dotyka tego, co umowa opisuje (nowy podmiot, nowy rodzaj danych, inne zabezpieczenie), to nowa wersja
  umowy. Kopia bazy poza serwerem (Cloudflare R2, wybór Piotra z 25.12.2026) jest na liście podmiotów z dopiskiem, że
  korzystamy z niej dopiero od dnia uruchomienia.
- **Nasza strona umowy**: Piotr jako osoba prywatna, bo nie ma działalności (26.12.2026). Kolega, z którym prowadzi
  Grafikomat, dostaje dostęp do danych tylko z pisemnym upoważnieniem. Gdy powstanie spółka, właściciele dostaną do
  akceptacji nową wersję umowy ze spółką, a do tego czasu działa ona na zlecenie Piotra.
- **Załóż firmę**: na dole jest pole wyboru „Akceptuję umowę powierzenia danych w imieniu firmy” z linkiem do umowy. Bez
  niego firma nie powstanie. Do umowy potrzebne jest też imię i nazwisko właściciela. O NIP nie pytamy (Piotr,
  25.12.2026): RODO go nie wymaga.
- **Zapis**: Grafikomat zapisuje, kto zaakceptował (konto oraz imię i nazwisko z tej chwili), w imieniu jakiej firmy
  (nazwa z tej chwili), kiedy i którą wersję. Zapisu nie da się zmienić w aplikacji ani w panelu admina (admin może go
  tylko usunąć; wtedy właściciel akceptuje umowę jeszcze raz).
- **Firmy, które już mają konto**, i firmy założone przez zespół Grafikomatu: właściciel widzi u góry panelu kierownika
  prośbę o akceptację (przycisk „Akceptuję umowę”). „Później” chowa ją do następnego wejścia; niczego nie blokuje, także
  układania grafiku. Akceptować można też po wygaśnięciu dostępu.
- **Dostęp**: właściciel widzi tu zawsze stan umowy: kto, kiedy i która wersja, albo przycisk akceptacji.
- **Kto akceptuje**: tylko właściciel. Kierownik lokalu i pracownik nic nie widzą ani nie akceptują. Zespół
  Grafikomatu nigdy nie akceptuje za firmę (widzi stan w „Dostęp” i w panelu admina).
- **Nowa wersja** umowy prosi właściciela o akceptację jeszcze raz; do tego czasu obowiązuje poprzednia.
- **Usunięcie konta** osoby, która zaakceptowała umowę, nie usuwa zapisu: imię i nazwisko zostają przy umowie jako
  dowód jej zawarcia (art. 17 ust. 3 lit. e RODO). Mówi o tym polityka prywatności i strona „Usuwanie konta”.
  Usunięcie firmy w panelu admina usuwa też jej zapis.
- Umowę akceptuje się tylko na stronie. Aplikacja na telefon nie ma ani „Załóż firmę”, ani „Dostępu”, więc nic się w
  niej nie zmienia.
- **Asystent**: umowa i polityka mówią, że dopuszczamy tylko dostawców modelu, którzy nie zapisują treści. OpenRouter
  od 18.10.2026 zalicza do nich także Google Vertex, który może zatrzymać oznaczone treści do 90 dni, więc Grafikomat
  pomija tego dostawcę.

## Wydanie w sklepach (prośba Piotra z 30.11.2026)

Piotr ma konta deweloperskie w App Store i Google Play (w Google Play konto osobiste, więc przed produkcją test
zamknięty: 12 osób przez 14 dni, sekcja „Test zamknięty w Google Play i bramka SMS”). Do sklepów idzie aplikacja
Flutter (`mobile/`). Przygotowane jest wszystko poza tym, co wymaga logowania do konsol sklepów, i to Piotr wysyła
kompilacje i formularze.

- **Polityka prywatności** to publiczna strona `/prywatnosc`, a **usuwanie konta** (Google Play wymaga adresu)
  publiczna strona `/usuwanie-konta`, obie bez logowania. Administratorem danych konta jest Piotr Bublik (dane do
  publikacji podał Piotr 30.11.2026); za dane w firmie odpowiada pracodawca, a Grafikomat je przetwarza na jego
  zlecenie. Polityka wymienia odbiorców danych: serwer, bramkę SMS, Apple i Google (push), OpenRouter i dostawców
  modelu, bez Anthropic (Piotr, 1.12.2026: usunięte zdanie o Claude jako modelu zapasowym; na produkcji asystent
  działa tylko przez OpenRouter, więc nie ustawia się tam samego `ANTHROPIC_API_KEY`), bez podawania kraju (Piotr,
  1.12.2026: „nie wiadomo czy USA”): tylko że dane mogą trafić poza Europejski Obszar Gospodarczy na podstawie
  standardowych klauzul umownych albo decyzji o odpowiednim stopniu ochrony. Ekran zgody w aplikacji też nie podaje kraju. Link „Polityka prywatności” jest na ekranie logowania i w „Twoje dane”, na stronie i w
  aplikacji (aplikacja otwiera stronę w przeglądarce telefonu). Bez prawnika (Piotr, 25.12.2026).
- **Zgoda na asystenta w aplikacji** (Apple, wytyczna 5.1.2(i)): zanim pierwsza wiadomość trafi do modelu,
  aplikacja w miejscu czatu pokazuje „Zgoda na asystenta AI”: co dostaje model (wiadomość i kilka poprzednich z
  rozmowy; u pracownika jego grafik, godziny, wypłata, dyspozycje, prośby, powiadomienia i imiona osób z jego lokali;
  u kierownika dane jego lokali), że nigdy numery telefonów ani kont, i że idzie przez OpenRouter do dostawcy,
  który nie zapisuje treści. Przyciski „Zgadzam się” i „Nie teraz” (zamyka czat) i link do polityki. Zgoda dotyczy
  tej osoby na tym telefonie, jak wybór pushy, i wycofuje się ją w „Twoje dane” → „Wycofaj zgodę na asystenta”.
  Gdy asystent nie czyta wiadomości (wyłączony na serwerze), aplikacja nie pyta, bo nic nie idzie do modelu. To
  wyjątek od zasady z 21.11.2026, że ekrany nie nazywają usługi: Apple wymaga nazwania odbiorcy. Strona WWW o zgodę
  nie pyta (podstawą jest tam umowa o korzystanie z usługi, opisana w polityce).
- **Karta sklepu**: teksty po polsku, notatki dla recenzenta po angielsku i odpowiedzi do formularzy prywatności w
  `mobile/store/listing.md`; nazwa „Grafikomat: grafik pracy”, kategoria Biznes, bez reklam i zakupów, grupa
  docelowa 18+, na start tylko Polska. Aplikacja nie pokazuje cen ani „Dostępu” (Apple 3.1.3(c): Grafikomat
  sprzedajemy firmom dla ich pracowników, poza aplikacją).

## Więcej rodzajów próśb pracownika (prośba Piotra z 27.11.2026)

Piotr (27.11.2026) poprosił o listę próśb, których asystent nie umie zamienić na nic, co generator uwzględni
(szły do kierownika jako tekst), a potem: „obsłuż te typy”. Teraz asystent zapisuje je jako prośby, a generator
liczy je miękko, jak inne prośby (bardzo ważna, ważna, mile widziana; kierownik może dać ważniejsza, mniej ważna
albo odrzucić). Te same rodzaje może wydać kierownik jako polecenie o osobie.

- Pora dnia jako życzenie: „wolę zaczynać po 10”, „najchętniej kończę przed 18”, „wolę nie pracować od 12 do 14”.
  Generator stara się dawać zmiany, które zaczynają się nie wcześniej, kończą się nie później albo nie nachodzą na
  te godziny. To nie zakaz: twardo ogranicza dzień tylko „Mogę tylko w tych godzinach” w kalendarzu.
- Dni pod rząd: „najwyżej 3 dni pracy z rzędu”, „nie więcej niż 2 nocki pod rząd” (dni z rzędu, w które osoba ma
  daną zmianę albo zamknięcie). Zmiany z innych lokali i z opublikowanego sąsiedniego grafiku też się liczą.
- Wolne pod rząd: „chcę mieć 2 dni wolne pod rząd w każdym tygodniu” (od poniedziałku do niedzieli; w tygodniu
  przeciętym przez początek albo koniec okresu liczą się dni okresu).
- Wolne po zmianie: „po nocce chcę mieć dzień wolny”, „po nocce 2 dni wolnego”, „po zamknięciu nie chcę otwarcia
  następnego dnia”.
- Lokal (dla osób, które pracują w kilku lokalach): „wolę Rynek”, „tylko na Rynku”, „w tym tygodniu nie na
  Dworcowej”.
- Wolne weekendy: „chcę choć jeden wolny weekend w miesiącu”, „co drugi weekend wolny”. Wolny weekend to sobota
  i niedziela bez zmiany zaczynającej się w te dni (nocka z piątku na sobotę go nie zajmuje; asystent mówi to, gdy
  pracownik pyta). „Co drugi” sprawdza też ostatni weekend przed okresem, jeśli
  osoba miała wtedy zmianę w opublikowanym grafiku.
- Najmniej dni lub zmian w każdym tygodniu: „chcę pracować co najmniej 4 dni w tygodniu”, „co najmniej 2 nocki
  w tygodniu”. Wcześniej „co najmniej N z tych dni” liczyło się tylko w całym okresie.
- Wolne w jeden z kilku dni: „albo 24, albo 31 grudnia wolne”, „sobota albo niedziela wolna, obojętnie która”,
  „2 dni wolne w tygodniu, obojętnie które”. Tego nie zaznacza się w kalendarzu („nie mogę” jest zawsze na
  konkretny dzień), więc to zawsze życzenie.
- Nie w te same dni co ktoś: „nie w te same dni co Marek, mamy dziecko” (żadnej zmiany tego samego dnia, w każdym
  lokalu). Te same dni co ktoś: „chcę mieć wolne w te same dni co Kasia” (oboje pracują albo oboje mają wolne).
  Dotąd „nie razem” znaczyło tylko „nie na zmianach w tym samym czasie”, a „razem” „na tej samej zmianie”.
- Ta sama pora przez cały tydzień, obojętnie która: „ranki czy popołudnia, byle cały tydzień tak samo”.
- Długość zmiany: „nie chcę zmian krótszych niż 6 godzin, nie opłaca mi się dojazd”. Najwyżej tyle godzin na
  zmianę to dalej limit godzin dziennie.
- Nie w pojedynkę: „nie chcę być sam na zamknięciu” (na zmianie, na której w tym samym czasie w lokalu nie ma nikogo
  innego). Generator może wtedy dać tę zmianę komuś innemu; drugiej osoby nie dopisze, bo obsadę ustawia kierownik.
  Asystent mówi to wprost (gdy nikt inny nie może, osoba może zostać sama), a gdy powodem jest bezpieczeństwo,
  zapisuje prośbę i oddaje wiadomość także kierownikowi do przeczytania.
- „Nie mogę” na stałe: „nigdy nie mogę w piątki”, „na stałe we wtorki nie mogę od 9 do 11, mam zajęcia”. Dotąd
  całe dni zapisywały się na stałe tylko jako życzenie, a godzin w ogóle nie dało się zapisać na stałe (szły do
  kierownika). Teraz taka prośba jest na stałe i w każdym miesiącu, w którym obowiązuje, „Twoje prośby” pokazują ten
  sam przycisk, co w miesiącu, w którym ją napisano: zaznaczyć te dni jako „Nie mogę” (całe dni) albo jako „Mogę”
  poza tymi godzinami. Twardo działa dopiero zaznaczenie w kalendarzu, jak dotąd, więc asystent mówi wprost, że
  przycisk trzeba nacisnąć w każdym miesiącu. Gdy kierownik prosi o dyspozycje na nowy okres, osoba z taką prośbą,
  której dni w tym okresie nie są jeszcze zaznaczone, dostaje w tym samym powiadomieniu przypomnienie o przycisku
  (po przeglądzie Prelinta, 27.11.2026). Do zaznaczenia całe dni generator traktuje jak życzenie wolnego (jak
  dotąd), a godzin nie liczy (decyzja Piotra z 25.11.2026: godziny „nie mogę” zapisuje tylko kalendarz).
- Dalej do kierownika idą: zamiana z konkretną osobą, urlop, nowe stanowisko albo nowy lokal, choroba
  w opublikowanym grafiku, stawki, a także „nie więcej zamknięć (weekendów) niż inni” (decyzja Piotra z 27.11.2026:
  równy podział zmian ustawia kierownik zasadami „Równy podział zamknięć” i „Równy podział weekendów”, więc taka prośba nie
  jest liczona przez generator; asystent mówi, że przekazuje ją kierownikowi).

## Usuwanie konta (decyzja Piotra z 26.11.2026)

Apple wymaga, żeby konto założone w aplikacji dało się w niej usunąć (wytyczna 5.1.1(v)), a Google Play chce takiej
możliwości dla aplikacji z kontami. Piotr (26.11.2026) wybrał usuwanie konta w aplikacji na takich zasadach:

- Każdy usuwa swoje konto sam: „Twoje dane” → „Usuń konto” → drugie potwierdzenie. Dotyczy pracownika, kierownika
  i właściciela, na stronie i w aplikacjach. Usunięcie nie da się cofnąć, a telefon zostaje wylogowany.
- Znika to, co mówi, kim jest osoba: imię i nazwisko, numer telefonu, numer konta do wypłaty, powiadomienia,
  telefony zapisane do pushy, jej prośby i wiadomości do asystenta, dyspozycje i oddawane zmiany.
- Zmiany w zapisanych grafikach, godziny i ich historia zostają, żeby rozliczenia firmy się zgadzały. Przy nich
  zamiast nazwiska jest „Osoba usunięta”. Kto nie miał żadnej zmiany w zapisanym grafiku, znika całkiem.
- Gdy taka osoba ma jeszcze przed sobą zmiany w opublikowanym grafiku, kierownicy tego lokalu dostają powiadomienie,
  ile ich jest i od kiedy, bez nazwiska (24.12.2026). Kierownik, który przejął firmę, też dostaje powiadomienie.
- Przy umowie powierzenia danych zostaje imię i nazwisko osoby, która ją zaakceptowała w imieniu firmy (25.12.2026,
  sekcja „Umowa powierzenia danych”).
- Ten sam numer może później założyć nowe konto albo dostać zaproszenie; zaczyna wtedy od zera.
- Właściciel firmy, w której pracuje ktoś jeszcze, przekazuje ją przy usuwaniu jednemu z kierowników tej firmy
  (wybiera go na ekranie usuwania). Gdy w takiej firmie nie ma innego kierownika, konta nie da się usunąć, dopóki
  właściciel kogoś nie zaprosi jako kierownika. Firma bez nikogo innego zostaje bez ludzi (dane zostają u nas
  do usunięcia przez administratora).
- Konto administratora (panel admina) usuwa się tylko w panelu admina.

## Aplikacje na iPhone'a i Androida (prośba Piotra z 26.11.2026)

Piotr (26.11.2026): aplikacje iOS i Android przez Capacitor, z frontendem spakowanym w aplikacji, korzystające
z tego samego API Django przez HTTPS; wersja WWW działa dalej bez zmian. Logowanie ma przetrwać restart aplikacji,
kod SMS ma się podpowiadać systemowo z możliwością wpisania ręcznie, a powiadomienia push mają działać na obu
platformach i otwierać właściwą zmianę albo okres grafiku, także gdy aplikacja była zamknięta. Wysłanie wersji do
sklepów zostaje decyzją Piotra. Szczegóły techniczne i instrukcja sklepów: [mobile.md](mobile.md).

Piotr (27.11.2026): aplikacje mają być natywne, nie stroną spakowaną w aplikacji (obawa przed odrzuceniem przez Apple
za „stronę w ramce”, wytyczna 4.2). Wybrał Flutter i zakres pierwszej wersji:

- Nowa aplikacja we Flutterze (katalog `mobile/`, jeden kod na iPhone'a i Androida), z tym samym API Django przez
  HTTPS i tym samym logowaniem w nagłówku co aplikacja z Capacitora. Strona WWW i serwer zostają bez zmian.
- Pierwsza wersja: wszystko, co ma pracownik („Mój grafik”, „Kiedy mogę”, „Twoje prośby” z asystentem,
  „Powiadomienia”, zaproszenia, „Twoje dane”) oraz szybkie sprawy kierownika z telefonu: powiadomienia, „Oddane
  zmiany”, „Godziny” i asystent. Układanie i edycja grafiku, ustawienia lokalu, zasady, ludzie, stawki, zapraszanie
  i „Dostęp” zostają na stronie; aplikacja mówi kierownikowi, że zrobi to na stronie, i otwiera ten ekran strony w
  przeglądarce telefonu (oprócz „Dostępu”; tam kierownik loguje się tym samym numerem).
- Zakładanie firmy też zostaje na stronie (aplikacja nie ma przycisku „Załóż firmę”); osoba bez firmy i bez
  zaproszeń czyta w aplikacji, że firmę założy na stronie Grafikomatu (bez linku).
- Wygląd jak na stronie (te same kolory, rozmiary i słowa), ale z natywnymi elementami telefonu; tekst systemowym
  krojem telefonu.
- Flutter używa identyfikatora `pl.grafikomat.app` i tych samych kart w sklepach. Osoby aktualizujące aplikację z Capacitora logują się ponownie kodem SMS i ustawiają powiadomienia w aplikacji Flutter.
- Aplikacja jest na iPhone'a, iPada i Androida (Piotr, 29.11.2026: „iPhone i iPad”). Na iPadzie i tablecie wypełnia
  ekran: treść w kolumnie szerokości strony (560 px) na środku, w pionie i w poziomie, tytuł ekranu nad kolumną;
  działa też obok innej aplikacji na podzielonym ekranie. Na szerokim ekranie (tablet, telefon na boku) zakładki są
  paskiem przy lewej krawędzi zamiast na dole, a na niskim (telefon na boku) górny pasek jest niższy i panel „Nie
  mogę / Mogę / Chętnie” w „Kiedy mogę” przewija się razem z kalendarzem; na tablecie w poziomie stoi obok
  kalendarza (poprawki z testów na Macu, Piotr 29.11.2026). Aplikacja ma ten sam krój co strona, Atkinson
  Hyperlegible Next (Piotr, 30.11.2026: „weź to samo co w wersji web”), więc wygląda tak samo na iPhonie i Androidzie. Ikona i ekran startowy to znak Grafikomatu ze strony na
  kolorze papieru.

- Adres serwera jest wpisany przy budowaniu aplikacji i zawsze ma HTTPS.
- Logowanie jak na stronie: numer i kod SMS. Na Androidzie system pokazuje SMS z kodem i pyta, czy Grafikomat może
  go odczytać; jedno „Zezwól” wpisuje kod. Na iPhonie kod pojawia się nad klawiaturą. Wpisanie kodu ręcznie działa
  zawsze. Aplikacja nie dostaje uprawnienia do czytania SMS-ów.
- Zalogowanie zostaje po zamknięciu i ponownym uruchomieniu aplikacji. Sesja trwa 60 dni od ostatniego dnia
  używania aplikacji (od 14.12.2026 tak samo na stronie), więc kto otwiera aplikację choć raz na dwa miesiące,
  nie loguje się ponownie. Zmiana numeru przez superadmina i „Wyloguj” kończą ją jak na stronie.
- Powiadomienia push to wyjątek od zasady „powiadomienia tylko w aplikacji”: telefon z zainstalowaną aplikacją
  dostaje ten sam tekst co lista powiadomień (nowy grafik, oddana zmiana, zgłoszenie, decyzja kierownika i inne).
  Wyjątek: o numerze konta do wypłaty push mówi tylko, że kierownik go zmienił; końcówka numeru zostaje w aplikacji
  (nie widać jej na zablokowanym ekranie i nie przechodzi przez serwery Apple i Google).
  Zgoda na powiadomienia jest pytana raz, po zalogowaniu. Po wylogowaniu telefon przestaje je dostawać.
  Powiadomienie przeczytane w aplikacji albo starsze niż 6 godzin nie idzie już na telefon; telefon, który był
  wyłączony dłużej, też go już nie dostanie (ten sam termin mają Apple i Google). Nie dostaje ich też osoba
  z wyłączonym kontem ani pracownik usunięty z firmy (z tej firmy; z innych firm dalej dostaje).
- Wyłączanie powiadomień na telefonie (prośba Piotra z 27.11.2026): w aplikacji na ekranie „Powiadomienia”, pod
  nagłówkiem, jest przełącznik „Na tym telefonie”, u pracownika i u kierownika. Wyłączony: serwer przestaje wysyłać
  push na ten telefon (nie tylko go ukrywa), a lista powiadomień w aplikacji działa jak dotąd. Włączony z powrotem:
  telefon znowu dostaje push. Wybór dotyczy tego telefonu i tej osoby: zostaje po wylogowaniu i ponownym zalogowaniu
  tej osoby na tym telefonie, inne telefony tej osoby dalej dostają push, a ktoś inny zalogowany na tym telefonie
  ma swój wybór (domyślnie włączone). Przełącznik jest włączony tylko wtedy, gdy system pozwolił na powiadomienia:
  ktoś, kto jeszcze nie odpowiedział na pytanie systemu, widzi go wyłączonego, a włączenie zadaje to pytanie. Gdy
  telefon nie pozwala Grafikomatowi na powiadomienia, przełącznik jest wyłączony i nieaktywny, a pod nim jest
  „Zezwól na powiadomienia w ustawieniach telefonu.”; po powrocie z ustawień telefon rejestruje się sam. Na iPadzie
  i tablecie przełącznik nazywa się „Na tym urządzeniu” (i „…w ustawieniach urządzenia”). Wyłączenie bez internetu się nie udaje: przełącznik zostaje włączony z komunikatem.
  Na stronie WWW przełącznika nie ma.
- „Wyloguj”, które nie dotarło do serwera (brak internetu, błąd serwera), nie wylogowuje, w aplikacji i na stronie
  WWW: ekran mówi, że sesja trwa dalej, i daje „Wyloguj jeszcze raz”. Wcześniej strona pokazywała wtedy logowanie,
  choć ciasteczko sesji dalej działało (na wspólnym komputerze następna osoba weszłaby na to konto).
- Dotknięcie powiadomienia otwiera to, czego dotyczy (także na iPhonie, gdy aplikacja była zamknięta): swoją zmianę
  w „Mój grafik” (obrysowaną; zmiana zakończona dziś jest w „Minione zmiany”), zmianę do wzięcia
  (rozwinięte „Zmiany do wzięcia”), oddaną zmianę u kierownika w „Oddane zmiany”, okres w grafiku lokalu, miesiąc
  w „Kiedy mogę”. Firma z powiadomienia staje się wybraną firmą.
- Na stronie WWW nic się nie zmienia (ciasteczko sesji i ochrona CSRF jak dotąd), poza nieudanym „Wyloguj” (wyżej). „Pobierz CSV” w aplikacji otwiera
  systemowe „Udostępnij” (zapis w Plikach, wysłanie mailem); plik ma te same bajty co na stronie, więc Excel czyta
  polskie litery.
- Sklepy: przygotowane są podpisywanie, numery wersji, ikony, deklaracje prywatności i instrukcja TestFlight,
  Google Play i publikacji. Klucze, hasła i pliki Firebase/Apple są tylko poza repozytorium.

## Poprawki po raporcie testów PR #82 (26.11.2026)

Raport z 26.11.2026 (przegląd kodu PR #82 i testy na wdrożeniu) ma siedem błędów; naprawiamy wszystkie. Piotr
dopisał (26.11.2026): „Zachowaj całodniowe „Nie mogę”, a zgłoszenie „we wtorki nie mogę od 9:00 do 11:00” przedstaw
jako propozycję zapisania dwóch okien „Mogę” — 00:00–09:00 i 11:00–00:00 — z jasnym komunikatem, że zaczną
obowiązywać po zatwierdzeniu w kalendarzu. Dla prośby dotyczącej wyłącznie takich godzin ukryj opcję „Na stałe”
i odrzucaj próbę jej ustawienia przez API. Przy prośbie mieszanej, np. „w piątki wolę salę, a we wtorki nie mogę od
9 do 11”, pozwól utrwalić samą preferencję stanowiska i pokaż pracownikowi, która część dotyczy tylko bieżącego
okresu.”

- Wszystkie godziny „nie mogę” jednego dnia z jednej prośby (np. 9–11 i 14–16) dają jedną propozycję: „Mogę” do 9:00,
  11:00–14:00 i od 16:00. Kalendarz mieści dwa przedziały dziennie, więc z trzech zostają dwa najdłuższe, a zdanie
  przy przycisku mówi przed zapisem, które godziny też będą bez pracy (tu 11:00–14:00). Ucięcie tylko zabiera
  godziny pracy, nigdy ich nie dodaje.
- Dzień z własnymi godzinami („mogę 8–18”) nie wypada już z propozycji. Zdanie pokazuje konflikt („W kalendarzu masz
  w te dni godziny 8:00–18:00, a prośba mówi, że nie możesz 9:00–11:00”), a przycisk zapisuje 8:00–9:00 i
  11:00–18:00. Do naciśnięcia kalendarz zostaje, jak był. Gdy poza godzinami „nie mogę” nic nie zostaje, przycisk
  zaznacza „Nie mogę” na cały dzień.
- Godziny „nie mogę” w konkretne dni nigdy nie są na stałe. Prośba tylko z nimi nie ma wyboru „Na stałe”, a serwer
  odrzuca taką próbę zdaniem „Ta prośba dotyczy tylko konkretnych dni, więc nie może być na stałe.” W prośbie
  mieszanej „Na stałe” utrwala tylko pozostałe życzenia, a pod wyborem jest linijka „Tylko w grudniu: …” z częścią
  o tych dniach. Od 27.11.2026 godziny „nie mogę” w dni tygodnia mogą być na stałe (sekcja „Więcej rodzajów próśb
  pracownika”): każdy kolejny miesiąc pokazuje przy prośbie przycisk ze swoimi dniami.
- Karta prośby mówi, co dostaje generator. Przy samych godzinach: „Generator nie dostaje tej prośby. Godziny,
  w których nie możesz, zaczną obowiązywać dopiero po zaznaczeniu w kalendarzu przyciskiem niżej.” Przy mieszanej:
  „Generator grafiku spróbuje spełnić: …” i to samo zdanie o godzinach. Po zaznaczeniu: „…obowiązują tak, jak są
  zaznaczone w kalendarzu.”
- Okno dnia pokazuje zapisane godziny co do minuty (9:15, 11:45), także spoza listy co pół godziny.
- „Mój grafik” pisze „Wolne” tylko w dniach opublikowanych okresów. Dni między nimi to jedna linijka „1.12 – 31.01:
  grafiku jeszcze nie ma.”
- Powiadomienie o dalszym okresie (marzec, gdy grudzień jeszcze zbiera dyspozycje) otwiera ten miesiąc, gdy
  pracownik ma tam otwarty okres (do roku naprzód). W innym wypadku ekran otwiera się jak zwykle.
- Karta otwarta przed wdrożeniem działa dalej: do 2027 roku serwer oddaje też dawne pole z dniami do zaznaczenia na
  cały dzień.

## Poprawki po raporcie z testów (25.11.2026)

Raport z testów 25.11.2026 (nowy lokal z dwoma stanowiskami, kierownik i trzech pracowników, rozmowy z asystentem
sprawdzone z kalendarzem, przejęciami i raportem godzin). Piotr przysłał go bez uwag; naprawiamy wszystkie błędy.

- „Nie mogę” jest zawsze na cały dzień (decyzja Piotra z 25.11.2026: „usuń w ogóle opcję, żeby dało się dać »nie
  mogę« na przedział godzin, zbędna funkcja”). W oknie dnia przy „Nie mogę” nie ma godzin, tylko zdanie, że w części
  dnia zaznacza się „Mogę” i godziny, w których się może; serwer i generator nie przyjmują „nie mogę” z godzinami.
  Zapisane wcześniej „nie mogę” w godzinach zamieniamy na „Mogę” w pozostałych godzinach („nie mogę 9–11” = „mogę do
  9:00 lub od 11:00”), co dla generatora znaczy prawie to samo: przedział „od 11:00” kończy się o północy, więc
  nocka, która zaczyna się tego dnia (np. 22–6), już się w nim nie mieści. Kto pracuje na nocki, wydłuża w oknie
  dnia przedział do rana (np. 11:00–6:00). Z dwoma przedziałami zostaje „nie mogę” na cały dzień.
- Niedostępność w części dnia w prośbie: „we wtorki nie mogę od 9:00 do 11:00” nie zamienia się już w całe dni wolne
  (wcześniej pięć wtorków zrobiło się całymi dniami „nie mogę”). Piotr wybrał 25.11.2026: przycisk pod prośbą „Zaznacz
  „Mogę” do 9:00 i od 11:00” zaznacza te dni jako „Mogę” tylko w tych godzinach (dzień z „Chętnie” zostaje „Chętnie” z
  tymi godzinami), więc generator nie da zmiany, która nachodzi na 9–11 (ani, tak jak wyżej, nocki zaczynającej się
  tego dnia, dopóki pracownik nie wydłuży przedziału do rana). Dni, które kalendarz ma jako „Nie mogę” na cały dzień,
  ten sam przycisk otwiera na resztę dnia (tak naprawia się wcześniejszy zły odczyt; tekst mówi, że cały dzień wolny
  może zostać). Dni z własnymi godzinami („mogę tylko 14–22”) zostają, jak są (od 26.11.2026 już nie: gdy godziny
  prośby na nie nachodzą, przycisk je przycina, patrz „Poprawki po raporcie testów PR #82”). Sama prośba nie jest
  liczona przez generator (to nie życzenie, tylko propozycja dla kalendarza); „wolę nie pracować od 9 do 11” (bez „nie
  mogę”) czyta kierownik. Przycisk działa też, gdy prośba mówi o dniach tygodnia tego okresu („w grudniu we wtorki”),
  także obok innej prośby w tej samej wiadomości (powtórka testów 26.11.2026); „na stałe we wtorki nie mogę od 9 do
  11” czyta kierownik, bo w kolejnych miesiącach nie ma dni do zaznaczenia.
- Asystent nie każe ustawiać niedostępności w godzinach przez „Mogę” z tymi godzinami (to dałoby pracę właśnie
  wtedy), tylko przez godziny, w których można, i liczy dokładnie, ile zmiany nachodzi na te godziny (8–12 i 9–11 to
  dwie godziny, nie cała zmiana). Nie zgaduje płci (bez „sama”, „sam”).
- „Wolę pracować na sali” to preferencja, nie wyłączność: zapis brzmi „Chętniej stanowisko „Sala” w piątki (inne też
  mogą być)”. „Tylko na sali” zostaje „Tylko stanowisko „Sala””. Obie są miękkie; różnią się opisem i wagą.
- Zasady zmienione w rozmowie z asystentem trafiają do „Ustaleń” okresu, nie do „Zasad”. Aplikacja mówi to sama pod
  planem, a przy zasadzie bez „bez wyjątków” dodaje, że generator może ją złamać, gdy inaczej zostałaby zmiana bez
  obsady. Asystent nie obiecuje, że „nikt nie dostanie więcej niż 4 dni pod rząd”.
- Koszt oddanej zmiany: do zatwierdzenia jej godziny i wypłata są osoby, która oddaje, chętny tylko czeka; po
  zatwierdzeniu wszystko przechodzi na nową osobę, więc nikt nie płaci podwójnie. O kosztach asystent mówi z danych
  aplikacji, nie z prawa pracy; o święcie tylko przy dniu z listy świąt.
- Rozbicie dodatku: asystent pracownika widzi przy każdej zmianie, który dodatek się liczy, w jakich godzinach, za ile
  godzin zmiany i ile złotych, i podaje to od razu. Ekran „Mój grafik” tego nie pokazuje. Czego nie widzi, mówi już
  w pierwszej odpowiedzi.
- Odmiana: „Daliśmy znać jednej osobie z Twojego lokalu, która może wziąć tę zmianę.”
- Powiadomienie o dyspozycjach otwiera „Kiedy mogę” na miesiącu tego okresu (wcześniej na bieżącym). Gdy okres jest
  już układany, mówi, że tych dni nie da się zmienić i że zmiany będą w „Mój grafik” po publikacji; gdy jest
  opublikowany, prowadzi do „Mój grafik”.
- „Mój grafik” pokazuje opublikowane zmiany do roku naprzód (wcześniej 62 dni, więc grafik na luty opublikowany
  w listopadzie był pusty).
- Panel kierownika pamięta okres wybrany w „Dyspozycjach” i „Grafiku” lokalu, dopóki strona nie zostanie odświeżona
  (wcześniej „Grafik” wracał do opublikowanego listopada). Potwierdzenie układania podaje nazwę lokalu.
- Prośba na późniejszy miesiąc: asystent mówi, że można od razu przejść w „Kiedy mogę” do tamtego miesiąca (do trzech
  miesięcy naprzód) i tam ją napisać, zamiast kazać czekać.
- Chwilowy błąd 503: gdy nowa wersja wchodzi na serwer, API restartuje się na kilka sekund. Ekrany pytają wtedy
  ponownie (do czterech razy, około 15 sekund), zanim pokażą błąd. Odpowiedź taka jak 404 czy 409 jest ostateczna.
- Dziennik kodów SMS w środowisku testowym zostaje publiczny (celowo, na czas testów).

## Numer konta i stawki przy stanowiskach (prośba Piotra z 25.11.2026)

Prośba Piotra: „daj też numer konta w aplikacji (jako opcjonalna rzecz którą można zapisać). chce też żeby stawka nie
była tak schowana nisko tylko np była w tym panelu co "Stanowiska"”.

- Numer konta do wypłaty jest nieobowiązkowy. Pracownik wpisuje go sam w „Twoje dane” (przycisk na górze ekranów
  pracownika, obok „Wyloguj”; tam też imię i nazwisko). Kierownik widzi go w formularzu osoby w „Pracownicy” i może go
  wpisać za nią (np. za piekarza, który nie lubi telefonu). Wtedy osoba dostaje powiadomienie z czterema ostatnimi
  znakami, żeby zmiana, dokąd idzie wypłata, nie przeszła po cichu. Plik CSV z „Godzin” ma kolumnę „Numer konta”.
- Numer należy do osoby, tak jak imię: jest jeden we wszystkich firmach, w których pracuje. Dlatego kierownik zmienia
  go tylko wtedy, gdy osoba nie ma konta w innej firmie (tak samo jak imię); inaczej zmienia go tylko ona sama, a
  formularz kierownika mówi o tym od razu (pola imienia i numeru są wtedy wyszarzone).
- Numer to zwykły tekst, zapisany tak, jak ktoś go wpisał (Piotr, 25.11.2026: „pracownicy mogą mieć też konto
  revolut albo nie wiem co, jakiś bank ukraiński”). Aplikacja niczego w nim nie sprawdza, tylko porządkuje spacje
  i pilnuje długości (najwyżej 100 znaków).
- Numer widzą tylko: sama osoba, kierownicy lokali, w których pracuje (także w pliku CSV z „Godzin”), i administrator
  Grafikomatu; tekst pod polem wymienia ich wszystkich. Inni pracownicy go nie widzą, a asystent AI nigdy go nie
  dostaje (jak numerów telefonów).
- Stawki stanowisk są w ustawieniach lokalu w panelu „Stanowiska i stawki”: przy każdym stanowisku jego nazwa, liczba
  osób, stawka dziś (albo „bez stawki”), zaplanowana zmiana i jeden przycisk „Zmień” (Piotr, 25.11.2026: zamiast
  osobnych „Zmień stawkę”, „Zmień nazwę” i „Usuń”). Otwiera okno jak przy „Zmianach i godzinach”: nazwa, stawka „od
  dnia” (pierwsza stawka liczy się dla wszystkich zmian), jedno „Zapisz stanowisko”, zwijane „Zmiany stawki” z „Usuń”
  i „Usuń to stanowisko” z potwierdzeniem. Nowa stawka zapisuje się tylko wtedy, gdy kwota różni się od tej, która
  już obowiązuje w wybranym dniu. Dodatki za porę dnia są zaraz pod panelem, w zwijanym „Dodatki do stawek”. Zasady
  stawek „od dnia” się nie zmieniają.

## Uwagi z testu pracownika na telefonie (Piotr, 23.11.2026)

Piotr testował konto pracowniczki na serwerze i zgłosił pięć rzeczy.

- „Mój grafik” pokazywał zmiany tylko do 30.11, a „Kiedy mogę” mówiło, że grafik na grudzień jest już ułożony.
  Przyczyna: grudzień był ułożony (szkic), ale nie opublikowany. „Kiedy mogę” blokuje dni od chwili ułożenia, bo
  zmiana dyspozycji po cichu różniłaby się od tego, z czego ułożono grafik, a pracownik widzi tylko opublikowane
  zmiany. Teraz oba ekrany mówią to wprost: „Kiedy mogę” pisze „Grafik na szare dni jest w przygotowaniu. Zobaczysz
  go w Moim grafiku, gdy kierownik go opublikuje.” (a o opublikowanych dniach „Na szare dni grafik jest już
  opublikowany.”), a „Mój grafik” pod listą: „Grafik od 1 grudnia jest w przygotowaniu. Zobaczysz tu swoje zmiany,
  gdy kierownik go opublikuje.” Słowa neutralne, bo szkic może czekać na publikację kilka dni po ułożeniu.
  Zachowanie (blokada po ułożeniu, pokazywanie tylko opublikowanych zmian) się nie zmienia.
- Pod polem czatu pracownika nie ma już zdania „Czyta to asystent AI (zewnętrzna usługa), kierownik i jego
  asystent.”, a aplikacja nigdzie nie pisze, że kierownik czyta rozmowę: kierownik i jego asystent AI widzą
  dyspozycje, zapisane prośby z pytaniami asystenta, które do nich prowadziły, i wiadomości, które pracownik sam
  przekaże kierownikowi; odpowiedzi na pytania i odrzucone wiadomości zostają w rozmowie. Mówi to zwijane „O prośbach
  i Twoich danych”, razem z informacją o zewnętrznej usłudze AI. Bez asystenta pole dalej mówi „Wiadomość dla kierownika.”. Zasady RODO przyjdą na końcu.
- Asystent zna stawki i wypłaty, żeby liczyć zarobki (RODO później): pracownik przez „Mój grafik” swoją stawkę na
  każdej zmianie, wypłatę brutto za zmianę i za miesiąc; kierownik stawki stanowisk, własne stawki osób, dodatki
  i wypłaty z „Godzin”. Pracownik widzi przez asystenta tylko swoje kwoty, kierownik kwoty swoich lokali.
  Za opublikowane zmiany asystent podaje wypłatę wyliczoną przez aplikację (z dodatkami); sam liczy tylko zmianę,
  której jeszcze nie ma w grafiku (godziny razy stawka, bez dodatków, i mówi to). Kwoty zawsze nazywa brutto.
  Zwijane „Jak działa asystent” u kierownika mówi, że asystent sprawdza też stawki i wypłaty.
- Pracownik może mieć kilka stanowisk (to już było: stanowiska osoby i stopień doświadczenia na każdym z nich).
  Nowy typ prośby „stanowisko”: „w trzecim tygodniu stycznia nie chcę być sprzedawcą” albo „chcę być tylko
  kelnerem” trafia do generatora jako miękka preferencja (jak „typ_zmiany”), a nie tylko do kierownika. Dotyczy tylko
  stanowisk tej osoby. Gdy ma jedno stanowisko, asystent nie zapisuje prośby: „tylko na nim” już tak jest, a przy
  „nie na nim” pyta, czy chodzi o wolne w te dni (bez stanowiska nie byłoby zmian). Stanowisko, którego osoba nie ma,
  dodaje kierownik, więc taka wiadomość idzie do niego. Kierownik może wydać takie polecenie o osobie przez asystenta.
- Asystent odpowiada też na pytania organizacyjne związane z pracą: święta i dni wolne w Polsce (aplikacja sama
  liczy listę świąt na dany rok i daje ją asystentowi, z Wielkanocą i Bożym Ciałem) i podstawowe zasady prawa pracy
  (krótko, jako informacja ogólna; aplikacja tych przepisów nie sprawdza, decyzja z 13.11.2026 zostaje, więc asystent
  nigdy nie ocenia, czy konkretny grafik albo zmiana jest zgodna z prawem). Odmawia
  tylko spraw wyraźnie niezwiązanych z pracą, np. „udowodnij twierdzenie Pitagorasa”.

## Zapraszanie wielu osób naraz (prośba Piotra z 23.11.2026)

Prośba Piotra: „dodaj też możliwość zaproszenia wielu pracowników na raz. niech asystent ai ma możliwość przyjęcia
pliku np pdf albo csv i sparsowania tego i wrzucenia do apki”.

- „Pracownicy” lokalu → „Zaproś kilka osób”: kierownik wkleja listę (jedna osoba w wierszu: imię, nazwisko, numer,
  może być stanowisko i lokal) albo wybiera plik CSV, Excel (.xlsx) lub PDF z tekstem (do 2 MB). Aplikacja sama, bez
  asystenta, znajduje w nim osoby: wiersz z numerem telefonu to osoba, a gdy plik ma wiersz nagłówków („Imię”,
  „Nazwisko”, „Telefon”, „Stanowisko”, „Lokal”), kolumny mówią, co jest czym. Stanowiska i lokale rozpoznaje po
  nazwie (także po samym „Wieliczka”, gdy tylko jeden lokal ma to słowo).
- Przed wysłaniem kierownik widzi listę: imię, numer, stanowiska, lokal (gdy inny niż ten) i przy każdej osobie, co
  przeszkadza (brak numeru, zły numer, już pracuje w tym lokalu, ma już zaproszenie, numer powtarza się na liście).
  Każdą osobę może poprawić („Popraw”: imię, nazwisko, numer, stanowiska) albo usunąć z listy. „Zaproś N osób”
  zaprasza gotowe osoby; te, których nie dało się zaprosić, zostają na liście z powodem.
- Zaproszenie może mieć stanowiska: osoba ma je w tym lokalu od razu (od 27.12.2026, wcześniej po przyjęciu
  zaproszenia).
- Asystent kierownika: spinacz przy polu wiadomości (i podpowiedź „Zaproś ludzi z pliku” w pustej rozmowie) dołącza
  plik. Asystent czyta listę także w innym układzie (np. nazwisko przed imieniem, imię i numer w osobnych wierszach,
  „kasjerka” zamiast „Kasa”) i proponuje zaproszenia jak każdy plan: lista „Zaproszę: Anna Kowalska, 512 345 678,
  Kasa.”, uwagi o osobach pominiętych i „Zatwierdź zmiany”. Nic się nie zapisuje przed zatwierdzeniem. Tak samo działa
  zwykła wiadomość („zaproś Annę Kowalską 512 345 678 na kasę”).
- Asystent nie widzi numerów telefonów: aplikacja zastępuje je znacznikami ([TEL1]…), a w planie wstawia z powrotem
  numery z wiadomości albo pliku. Asystent nie może więc wymyślić ani przekręcić numeru. Z pliku zostaje w aplikacji
  tylko nazwa: jego tekst znika, gdy asystent go przeczyta.
- Osoba, której nie da się zaprosić, nie blokuje całej listy (inaczej niż przy zasadach): plan zaprasza resztę i
  mówi, kogo pominął i dlaczego. Kto zostanie zaproszony w międzyczasie, jest pomijany przy zatwierdzeniu.
- Kierownik zaprasza tylko do lokali, którymi zarządza. Kierownika zaprasza tylko właściciel firmy, a przez asystenta
  tylko wtedy, gdy numer tej osoby jest w jego wiadomości. Osoba, którą jako kierownika opisuje sam plik (często to
  kierownik zmiany albo dopisek), dostaje zaproszenie pracownika, a plan to mówi. Jak dotąd SMS-a z zaproszeniem nie
  ma: zaproszeni logują się swoim numerem.
- Naraz najwyżej 300 osób z ekranu i 100 z asystenta (dłuższą listę trzeba podzielić).

## Koszty asystenta (prośba Piotra z 22.11.2026)

Piotr chce wiedzieć, ile płaci za OpenRouter: za każde konto i każdy lokal, a u kierownika osobno za rozmowy
z asystentem i za układanie grafiku.

- Model językowy (OpenRouter, zapasowo Claude) czyta tylko wiadomości do asystenta: pracownika (prośby i pytania)
  i kierownika (polecenia i pytania w czacie). Grafik układa solver OR-Tools na naszym serwerze, więc układanie nie
  kosztuje nic za użycie, tylko zajmuje serwer (w cenie VPS). „Ułóż inny grafik” z czatu to wiadomość (koszt modelu)
  plus układanie (czas solvera).
- Każda wiadomość, którą przeczytał model, zostawia jeden zapis: firma, lokal, osoba, która napisała, rodzaj
  (pracownik albo kierownik), model, dostawcy, liczba zapytań do API, tokeny, koszt w USD (z `usage.cost`, który
  OpenRouter podaje przy każdej odpowiedzi) i czy odpowiedź się udała. Nieudana odpowiedź też kosztuje, więc też
  zostaje zapisana. Claude nie podaje kosztu: jego zapis ma tylko tokeny i liczy się jako „bez ceny”.
- Lokal wiadomości pracownika to lokal okresu, a dla prośby na miesiąc (bez okresu) główny lokal osoby. Lokal
  wiadomości kierownika to lokal czatu.
- Układanie grafiku to każde uruchomienie solvera: kto poprosił, dla którego lokalu i ile trwało. Wspólne układanie
  grupy lokali liczy się w każdym jej lokalu, a jego czas dzieli się między nie po równo.
- Zestawienie miesiąca (firmy, lokale, osoby) widzi tylko superadmin: w panelu admina Django („Koszty asystenta”,
  przycisk „Zestawienie miesiąca”) i w pliku CSV (`manage.py assistant_costs --month 2026-11`). Kierownicy
  i pracownicy nie widzą kosztów, a model językowy nigdy ich nie czyta.
- Liczenie zaczyna się od wdrożenia: wcześniejszych wiadomości nie da się przypisać do osób, bo koszt był tylko
  w logu workera. Zestawienie pokazuje to, co schodzi z kredytów OpenRouter; opłaty OpenRoutera za doładowanie konta
  w nim nie ma.

## Inny grafik na prośbę kierownika (prośba Piotra z 22.11.2026)

Prośba Piotra: gdy ułożony grafik z jakiegoś powodu nie pasuje kierownikowi, ma się dać ułożyć nowy, wyraźnie inny,
także według jego prośby słowami. Wcześniej „Ułóż od nowa” przy tych samych ustawieniach dawało prawie ten sam grafik,
bo generator znowu szukał najlepszego, a najlepszy się nie zmienił.

- „Ułóż inaczej” w zakładce „Grafik”, obok „Ułóż od nowa” (gdy okres ma już grafik). Działa jak „Ułóż od nowa”:
  zostają przypięte zmiany, osoby wpisane mimo przeszkód i minione dni, nieprzypięte ręczne poprawki znikają,
  „Anuluj” działa. Do tego generator dostaje warunek: co najmniej 30% zmian każdej
  wcześniejszej wersji okresu (bez przypiętych i minionych) ma w nowym grafiku inną osobę. Liczy się, kto
  pracuje danego dnia na danej zmianie i stanowisku; dwie osoby zamienione miejscami na tej samej zmianie to nie
  różnica. Porównanie ze wszystkimi wersjami (technicznie do 100 najnowszych), bo kierownik może klikać „Ułóż
  inaczej” do skutku, aż grafik mu się spodoba: każde kliknięcie ma dać nowy grafik, a nie wracać do dwóch czy
  trzech tych samych (Piotr, 22.11.2026: 30% zostaje).
- Kolejność ważności: najpierw jak najmniej zmian bez obsady (nigdy więcej niż przy zwykłym układaniu), potem różnica
  (do 30%), potem zasady i prośby jak zawsze. Twarde reguły i zasady „bez wyjątków” obowiązują jak zawsze. Gdy 30%
  się nie da (np. tylko jedna osoba umie piec), grafik jest tak inny, jak się da.
- „Uwagi” nowego szkicu mówią, ile zmian ma inne osoby niż w wersji, którą kierownik widział („Ułożony inaczej niż
  wersja 3: inne osoby na 31 z 90 zmian.”), czy od starszych wersji też różni się co najmniej co trzecią zmianą (albo
  od której mniej), a gdy 30% się nie udało, że bardziej się nie dało przy tych ustawieniach. Gdy zasady kierownika
  albo prośby pracowników wyszły słabiej niż w tamtej wersji, uwaga to mówi („Słabiej niż w wersji 3: zasady
  kierownika 85,5 % zamiast 90 %.”), bo różnica idzie przed nimi. Okno mówi to z góry jednym zdaniem.
- Wszystkie szkice zostają (Piotr, 22.11.2026): każda ułożona wersja jest na liście „Wersje”, a usuwa ją tylko kosz.
  Do starszego szkicu da się wrócić przyciskiem „Wróć do tej wersji”: aplikacja robi z niego nowy szkic (kolejny
  numer, na liście „jak wersja 5”), z jego osobami, przypięciami i ręcznymi poprawkami, a obecny szkic zostaje na
  liście. Dotyczy szkiców ułożonych po ostatniej publikacji (do szkicu sprzed publikacji się nie wraca, bo minione
  dni opublikowanego grafiku już się wydarzyły) i nie działa w trakcie układania.
- Okno przed ułożeniem mówi to jednym zdaniem, ostrzega o ręcznych poprawkach jak przy „Ułóż od nowa” i mówi, że
  gorszy szkic można usunąć koszem, a wtedy wraca obecny (razem z ręcznymi poprawkami, bo zostają w obecnej
  wersji). Ułożeń grafiku nie ogranicza żaden limit i aplikacja ich nie liczy (decyzja Piotra z 22.11.2026: kierownik
  klika „Ułóż inaczej”, ile chce; tego samego dnia mechanizm limitu został usunięty z kodu). Przed publikacją ma też „Napisz asystentowi”, który otwiera czat z tym okresem, gdy kierownik wie, co ma
  być inaczej (po publikacji ustalenia okresu są zamknięte, więc czat by odmówił).
- Według prośby kierownika: w czacie kierownik pisze np. „Ten grafik mi nie pasuje, ułóż inny, żeby Ania miała mniej
  porannych zmian”. Plan ma wtedy zwykłe zmiany (polecenie o Ani, zasady) i ostatni punkt „Po zatwierdzeniu ułożę
  nowy grafik na okres …, wyraźnie inny niż obecny.” Po „Zatwierdź zmiany” ustalenia się zapisują i od razu rusza
  układanie („Anuluj” działa), a czat pokazuje postęp i link do szkicu. Gdy kierownik prosi tylko o ułożenie
  jeszcze raz po zmianach („zmień to i ułóż od nowa”), ostatni punkt to „Po zatwierdzeniu ułożę grafik na okres …
  od nowa.”, bez warunku różnicy. Samo „ułóż inny grafik” bez innych zmian też jest planem do zatwierdzenia.
- Asystent nadal niczego nie układa sam: punkt o układaniu dodaje tylko na wyraźną prośbę kierownika, a układanie
  rusza dopiero po „Zatwierdź zmiany”. Dotyczy wyłącznie okresu ustaleń, który ma już grafik. Gdy okres nie ma
  jeszcze grafiku, grafik właśnie się układa albo ustalenia nie mają okresu, plan nie przechodzi w całości (jak każda
  niewykonalna część), a asystent mówi, co zrobić. Gdy lokal ma opublikowany grafik, który jeszcze trwa, mówi też,
  że ten grafik ułoży inaczej przycisk „Ułóż inaczej” w zakładce „Grafik”. Gdy przy zatwierdzeniu układanie nie może ruszyć (np. trwa inne
  układanie), nic z planu się nie zapisuje.

## Oczekiwana wypłata (prośby Piotra z 22.11.2026)

Pracownik widzi przy sumie godzin w miesiącu, ile zarobi, a kierownik widzi, ile wypłacić każdej osobie i wszystkim
razem. Piotr zawsze na to patrzył w Kadromierzu. Wypłata to dokładne wyliczenie z grafiku i stawek, więc ekrany nie
nazywają jej szacunkiem (prośba Piotra).

- Stawka za godzinę należy do stanowiska: kierownik wpisuje ją w ustawieniach lokalu, przy stanowiskach (np. Sprzedawca
  31,40 zł, Piekarz 36 zł; od 25.11.2026 w panelu „Stanowiska i stawki”). Stanowisko bez stawki działa jak dotąd. Stawki widzi tylko kierownik.
- Osoba może mieć własną stawkę na stanowisku: kierownik wpisuje ją w formularzu pracownika, w zwijanej części
  „Stawki”. Bez własnej stawki liczy się stawka stanowiska. Stanowiska należą do lokalu, więc w każdym lokalu osoby jej
  stawki ustawia kierownik tego lokalu.
- Stawka „od dnia” (prośba Piotra): zmiana stawki stanowiska albo osoby działa dopiero od wybranego dnia. Zmiany
  wcześniejsze liczą się po starej stawce, więc minione miesiące się nie zmieniają. Pierwsza stawka stanowiska liczy się
  dla wszystkich zmian, bo wcześniej żadnej nie było. Własna stawka osoby zawsze ma dzień, także pierwsza, bo
  wcześniej liczyła się stawka stanowiska. Zmianę można wpisać z góry (np. podwyżka od 1 stycznia), a pomyłkę
  usunąć: wtedy znów liczy się poprzednia stawka. O stawce zmiany decyduje dzień, w którym zmiana się zaczyna.
  Stawka albo dodatek od dnia w minionym miesiącu i usunięcie stawki, która już działała przed tym miesiącem, zmieniają
  wypłatę, która mogła być już wypłacona: ekran mówi wtedy „To zmieni wypłatę za minione miesiące.”, a usunięcie
  takiej stawki pyta najpierw (uwaga Prelint z 22.11.2026). Czy zamykać minione miesiące, sprawdzimy w pilotażu.
  Własne stawki osoby zapisują się od razu, osobno od przycisku „Zapisz” formularza, i ekran to mówi.
- Doświadczenie na stanowisku (prośba Piotra, tak jak w Kadromierzu): kto ma dłuższy staż, dostaje własną stawkę na
  tym stanowisku od dnia, np. piekarz po roku 38 zł od 1 marca. Ta sama osoba może więc zarabiać różnie na różnych
  stanowiskach i w różnych miesiącach. Stopień doświadczenia z formularza („początkujący”, „samodzielny”,
  „doświadczony”) służy do układania grafiku i nie ma daty, więc stawki nie zmienia: inaczej awans przeliczyłby
  minione miesiące.
- Dodatki za porę dnia (prośba Piotra): kierownik dodaje je w ustawieniach lokalu, np. „Noc 22:00–06:00, +6 zł za
  godzinę” albo „Niedziela, cały dzień, +50% stawki”. Dodatek ma godziny (mogą przechodzić przez północ), dni tygodnia,
  kwotę w złotych za godzinę albo procent stawki zmiany, i wszystkie stanowiska albo wybrane. Liczy się tylko część
  zmiany w tych godzinach: zmiana 20:00–04:00 dostaje 6 godzin dodatku nocnego. Dzień tygodnia to dzień, w którym
  zaczynają się godziny dodatku (noc z soboty na niedzielę to sobota). Kilka dodatków w tej samej godzinie się sumuje.
  Dodatek dotyczy tylko godzin ze stawką. Zmiana albo usunięcie dodatku też działa od wybranego dnia. Świąt aplikacja
  nie zna, więc dodatku za święto na razie nie ma.
- Wypłata to godziny, które się liczą (z opublikowanych grafików, z zatwierdzonymi nadgodzinami i krótszymi zmianami,
  tak jak na ekranie „Godziny”), razy stawka danej zmiany, plus dodatki. To kwota brutto: aplikacja nie zna umowy, więc
  nie liczy podatku, składek ani premii.
- Pracownik: w „Mój grafik” pod „Razem w listopadzie” jest „Wypłata brutto” za wszystkie opublikowane zmiany tego
  miesiąca (także te, które są jeszcze przed nim) we wszystkich jego lokalach, a pod nią „w tym dodatki”, gdy są. Gdy
  żadna zmiana nie ma stawki, tej linii nie ma. Gdy części zmian brakuje stawki, linia mówi, ilu godzin nie liczy.
- Kierownik: ekran „Godziny” ma kolumnę „Wypłata brutto” na osobę i sumę dla wszystkich (z lokali, które prowadzi), a
  plik CSV kolumny „Wypłata brutto, zł”, „W tym dodatki, zł” i „Godziny bez stawki”. Gdy w miesiącu żadna zmiana nie ma
  stawki, ekran mówi jednym zdaniem, gdzie ją ustawić. W trwającym miesiącu podpis mówi, że kwota obejmuje też zmiany,
  które dopiero będą. Przy osobie, która pracuje też w lokalach innego kierownika, uwaga przy kwocie mówi, że brak w
  niej innych lokali (uwagi Prelint z 22.11.2026).
- Własna stawka zostaje, gdy osoba traci stanowisko albo odchodzi z lokalu, żeby jej dawne zmiany liczyły się tak jak
  wcześniej.
- Asystent nie zna kwot: wypłaty, stawki i dodatki nie trafiają do zewnętrznej usługi AI (uwaga z przeglądu Prelint z
  22.11.2026: to dane wrażliwsze niż godziny, a ekrany o tym nie mówią). Na „ile zarobię w listopadzie?” odpowiada,
  gdzie to sprawdzić.

## Asystent przez OpenRouter (decyzja Piotra z 21.11.2026)

Piotrowi skończył się limit Claude API, więc asystent łączy się przez OpenRouter (jeden klucz, wiele modeli) z modelem
DeepSeek V4.1 Flash (`deepseek/deepseek-v4.1-flash`). Działanie dla ludzi się nie zmienia: te same polecenia, prośby,
odpowiedzi, odczyty danych przez API i pamięć 10 wiadomości.

- Klucz `OPENROUTER_API_KEY`, model `OPENROUTER_MODEL` (dowolny model z openrouter.ai/models, który umie wywoływać
  narzędzia), głębokość myślenia `OPENROUTER_EFFORT` (domyślnie `low`). Claude zostaje jako druga droga do wyboru: gdy nie ma
  klucza OpenRouter, a jest `ANTHROPIC_API_KEY`, asystent używa Claude jak dotąd. Gdy są oba, wygrywa OpenRouter.
- OpenRouter wysyła zapytanie do jednego z wielu dostawców tego modelu. Aplikacja dopuszcza tylko dostawców, którzy nie
  zapisują i nie uczą się na treści zapytań (`data_collection: deny`), bo w wiadomościach są imiona i grafiki ludzi.
- Claude nie przejmuje rozmowy sam: gdy OpenRouter zawiedzie (np. brak środków, błąd 402), wiadomość idzie zwykłą
  drogą błędu (prośba do kierownika, polecenie „asystent nie dał rady”, ślad w `assistant_misses`), nawet jeśli jest
  też klucz Claude. Tak samo jak decyzja z 20.11.2026 o braku automatycznej zmiany modelu, a dane nie trafiają po
  cichu do drugiego podmiotu. Zmiana usługi to zmiana klucza w `.env`.
- Ekrany nie wymieniają już nazwy usługi („Claude”), tylko mówią „zewnętrzna usługa AI”, bo model można zmienić bez
  zmiany kodu.
- Jakość sprawdzona 21.11.2026 powtórką całego testu z 20.11 (52 wiadomości, plik
  `testy-asystenta/deepseek-powtorka-2026-11-21.md` w projekcie): zachowanie jak u Claude, dane w odpowiedziach
  zgodne z bazą, mediana 4,8 s. Próg pewności 0,6 zostaje; pilnuje go lista pomyłek (`assistant_misses`).
- Warunki przed wpuszczeniem prawdziwych pracowników (razem z bramką SMS, jak w `docs/deploy.md`): polityka
  prywatności wymienia OpenRouter i dostawców modelu jako podmioty przetwarzające (wcześniej: Anthropic), a test
  asystenta powtarza się na prawdziwych sformułowaniach z pilotażu i przegląda listę pomyłek.

## Prośby na stałe (prośba Piotra z 22.11.2026)

Dotąd prośba pracownika działała tylko w okresie (albo miesiącu), na który ją napisał, więc w następnym miesiącu
trzeba było pisać ją od nowa. Teraz prośba może obowiązywać na stałe.

- Prośba na stałe liczy się w swoim okresie (miesiącu) i w każdym kolejnym okresie grafiku, aż pracownik albo
  kierownik ją zakończy. Jak prośba na miesiąc dotyczy osoby, więc liczy się w każdym lokalu, w którym ta osoba
  pracuje. Generator bierze z niej w kolejnych okresach tylko to, co jest bez dat (dni tygodnia, osoba, zmiana,
  limit); konkretne dni zostają w swoim miesiącu.
- Asystent sam rozpoznaje, jak długo prośba ma obowiązywać. Prośba ogólna, bez dat („nie pracuję w piątki”, „nie
  stawiajcie mnie z Zuzanną”, „najwyżej 3 nocki w tygodniu”) jest na stałe. Prośba z konkretnymi dniami, powiązana
  z tym miesiącem („w grudniu”, „w tym miesiącu”) albo z chwilowym powodem (sesja, remont, choroba) jest tylko na
  ten okres. Gdy pracownik sam mówi, że to na jakiś czas, ale nie wiadomo, czy dłużej niż ten miesiąc („na razie”,
  „przez jakiś czas”), asystent pyta: „Czy to tylko na grudzień, czy na stałe?”.
- W „Twoich prośbach” przy każdej zapisanej prośbie są dwa przyciski: „Tylko grudzień” (albo dni okresu) i „Na
  stałe”. Wybrany jest zaznaczony, a drugi przełącza jednym stuknięciem, dopóki prośbę można poprawić. Prośba tylko
  z konkretnymi dniami nie ma tego wyboru. Prośba, którą czyta kierownik, też może być na stałe: wtedy widzi ją
  w każdym kolejnym okresie.
- W kolejnych miesiącach prośba na stałe jest w „Twoich prośbach” z dopiskiem „Na stałe od grudnia” i przyciskiem
  „Zakończ” (drugie stuknięcie: „Tak, zakończ”). Zakończona nie liczy się od okresu (miesiąca) na ekranie;
  wcześniejsze zostają bez zmian. Zostaje w tym okienku jako zakończona, z „Przywróć”, gdyby to była pomyłka.
  Treść poprawia się albo usuwa w miesiącu, w którym prośbę napisano (dopóki jest otwarty); później zamiast tego
  kończy się ją i pisze nową. Czat innego miesiąca jej nie pokazuje (to rozmowa tamtego miesiąca), ale asystent ją
  zna: gdy pracownik ją zmienia („od stycznia jednak soboty, nie piątki”), asystent zapisuje nową prośbę, a starą
  kończy od tego miesiąca. Prośba tylko na ten miesiąc („w styczniu wyjątkowo soboty zamiast piątków”) robi starej
  przerwę: od kolejnego miesiąca stara znów się liczy (25.12.2026, dotąd się kończyła). Gdy pracownik pisze tylko, że prośba już nie obowiązuje, asystent mówi, gdzie ją
  zakończyć.
- Kierownik widzi przy prośbie w „Dyspozycjach” znacznik „Na stałe”, a przy prośbie z wcześniejszego okresu „Na
  stałe od grudnia”. Taką prośbę może zakończyć od okresu na ekranie („Zakończ od tego okresu”); pracownik dostaje
  o tym powiadomienie. Zakończona zostaje na liście tego okresu z dopiskiem, kto ją zakończył, a kierownik może ją
  przywrócić, jeśli to on ją zakończył. Odrzucenie i ważność nadane przez kierownika dotyczą prośby we wszystkich
  okresach, w których obowiązuje.
- Prośby napisane przed tą zmianą działają jak dotąd tylko w swoim okresie (miesiącu). Pracownik może przełączyć je
  na „Na stałe”, dopóki ich okres jest otwarty.

## Asystent pracownika dopytuje (prośba Piotra z 22.11.2026)

Dotąd prośba, której asystent nie był pewny, od razu szła do kierownika bez interpretacji. Teraz asystent najpierw
dopytuje pracownika, a kierownikowi zostawia tylko to, czego po doprecyzowaniu nadal nie da się zapisać.

- Gdy asystent nie wie, o który dzień, osobę, zmianę albo ile chodzi, albo prośba nie pasuje do żadnego typu, ale
  jeden szczegół może to zmienić, zadaje jedno krótkie pytanie i niczego z tej wiadomości nie zapisuje (żadnej
  preferencji, także tych, których był pewny). Przykłady: „chcę mniej pracować” (ile godzin albo dni?), „nie mogę
  z Anią”, gdy w lokalu są dwie Anie (Ania K. czy Ania M.?), „po zabiegu kolana nie mogę dźwigać blach przez dwa
  tygodnie” (od kiedy? czy chodzi o konkretne zmiany?). Gdy w prośbie jest imię kilku osób z lokalu, aplikacja
  sama zadaje to pytanie, nawet jeśli model go nie zadał.
- Aplikacja sama pyta też w dwóch przypadkach, które dotąd szły od razu do kierownika (dopisane 22.11.2026 po
  prośbie Piotra „żeby asystent był pewien na 100%”): gdy asystent sam wątpi w swój odczyt (pewność poniżej 0,6),
  pyta „Czy dobrze rozumiem: wolne w piątki? Odpisz „tak” albo napisz, co poprawić.”; gdy odczyt wskazuje osobę
  albo zmianę, której nie ma w lokalu, pyta, o kogo albo o którą zmianę chodzi (z podobnymi imionami albo listą
  zmian). W odpowiedzi na pytanie aplikacja pyta tak samo, w ramach limitu pytań niżej. Samo „tak” (też „tak,
  dokładnie”, „zgadza się”) na „Czy dobrze rozumiem…” zapisuje ten odczyt i o pewność już nie pyta (uwaga z przeglądu
  PR #68: jasne „tak” nie może zostać zignorowane); „tak, ale…” to poprawka i asystent czyta ją jak zwykle.
- Pytanie widać w czacie jak odpowiedź asystenta, z dopiskiem, że prośba nie jest zapisana, dopóki pracownik nie
  odpowie. Pole pisania podpowiada „Odpowiedz asystentowi…”. Pytanie nie trafia do kierownika, nie liczy się do
  limitu próśb i nie jest pomyłką w `assistant_misses`. Pod pytaniem zostaje „Niech przeczyta kierownik”, gdy
  pracownik woli nie odpowiadać.
- Odpowiedź asystent czyta razem z pierwszą wiadomością i pytaniem, i zapisuje pełne prośby z obu. Pytanie czeka
  (decyzja Piotra z 22.11.2026): pracownik może najpierw zapytać o grafik albo napisać inną prośbę, a odpowiedzieć
  później. Czeka tak długo, jak asystent pamięta rozmowę (10 ostatnich wiadomości); asystent widzi wszystkie
  czekające pytania z numerami i sam rozpoznaje, na które przyszła odpowiedź.
- Żeby taka prośba nie przepadła po cichu (uwaga z przeglądu PR #64), okienko „Twoje prośby” pokazuje każdą wiadomość
  z pytaniem bez odpowiedzi osobno, w przerywanej ramce: „Nie jest zapisana. Asystent pyta: …”. Dopóki asystent
  pamięta pytanie, jest przy niej „Odpowiedz” (otwiera czat); starszą zapisuje się przez „Napisz ją od nowa” (cała
  prośba razem z odpowiedzią; asystent czyta ją od początku). Przy każdej jest też „Niech przeczyta kierownik”.
- Pyta, aż wie na pewno (prośba Piotra z 22.11.2026), najwyżej trzy razy z rzędu o jedną prośbę (limit trzech
  pytań: decyzja Piotra z 22.11.2026; wcześniej asystent pytał tylko raz). Każdą odpowiedź czyta razem z wcześniejszymi wiadomościami tej prośby i pytaniami. Czego po trzecim pytaniu
  nadal nie da się zapisać, trafia do kierownika jak dotąd (powód „asystent nie był pewny”); pracownik czyta wtedy
  „Nadal nie wiem na pewno, o co chodzi, więc tego nie zapisuję. Kierownik przeczyta całą rozmowę.” Kierownik widzi przy
  prośbie wszystkie wcześniejsze wiadomości, pytania asystenta i ostatnią odpowiedź. W „Twoich prośbach” wiadomość
  z kolejnym pytaniem pokazuje nad sobą wcześniejsze wiadomości tej prośby.
- Pytanie zadaje także wtedy, gdy wiadomość łączy pytanie o grafik z niejasną prośbą: odpowiada na pytanie i dopytuje
  o prośbę. Zgłoszenia innych godzin z tej wiadomości (z przyciskiem „Wyślij kierownikowi”) pokazuje jak dotąd.
- Działa tak samo przez OpenRouter i przez Claude: pytanie to pole odpowiedzi asystenta (`question`), a numer
  pytania, na które wiadomość odpowiada, to drugie pole (`answers_question`).

## Nadgodziny i krótsza zmiana (prośba Piotra z 20.11.2026)

Pracownik zgłasza w aplikacji, że pracuje dłużej niż w grafiku (nadgodziny) albo krócej (np. źle się czuje i wychodzi wcześniej). Kierownik zatwierdza albo odrzuca zgłoszenie i może sam zmienić godziny. Liczą się godziny zatwierdzone.

- Pracownik: przycisk „Zgłoś inne godziny” jest przy dzisiejszej albo trwającej zmianie w „Mój grafik” i przy zmianach z ostatnich 14 dni (zwijana sekcja „Minione zmiany”). Pracownik wpisuje godziny od–do, w których naprawdę pracował albo będzie pracował; przy trwającej zmianie „Wychodzę teraz” wpisuje bieżącą godzinę. Może dopisać powód. Ekran od razu mówi, co to znaczy („Nadgodziny: +1 h”, „Krócej o 2 h”). Zgłoszenie czeka na kierownika. Nowe zgłoszenie tej samej zmiany zastępuje poprzednie, a czekające zgłoszenie pracownik może wycofać.
- Kierownik dostaje powiadomienie i decyduje na ekranie „Godziny” (zgłoszenia czekające na decyzję są na górze, liczba czekających jest w menu): „Zatwierdź” albo „Odrzuć”. Pracownik dostaje powiadomienie o decyzji.
- Kierownik może sam zmienić godziny osoby na dowolnej opublikowanej zmianie swojego lokalu, także po fakcie („Zmień godziny sam” na ekranie „Godziny” i „Zmień godziny” w karcie zmiany opublikowanego grafiku). Zmiana działa od razu, zastępuje czekające zgłoszenie tej zmiany, a pracownik dostaje powiadomienie. Godziny takie jak w grafiku przywracają plan (też sprawdzane, czy nie nachodzą na inną zmianę). Formularz zapisuje godziny tylko osobie, którą kierownik widział: gdy zmianę dostał ktoś inny, zapis się nie udaje. „Zmień godziny sam” ma wybór miesiąca, więc sięga też po starsze zmiany. Plan asystenta ze zmianą godzin nie zapisze się, gdy od jego przygotowania zmieniły się godziny tej zmiany albo przyszło nowe zgłoszenie.
- Liczą się tylko zatwierdzone godziny: ekran „Godziny” i plik CSV (z kolumnami nadgodzin i krótszych zmian), suma godzin w „Mój grafik” i odpowiedzi asystenta. Grafik jako plan się nie zmienia: generator, walidator i oceny liczą godziny z grafiku. Przy zmianie widać godziny naprawdę i godziny z grafiku. Zgłoszenie czekające na decyzję niczego nie liczy.
- Granice: tylko opublikowana zmiana tej osoby; pracownik zgłasza najwyżej 14 dni wstecz (kierownik zmienia godziny bez tej granicy); zmiana trwa najdłużej 24 godziny; godziny nie mogą nachodzić na inną zmianę tej osoby. Koniec przed początkiem to koniec następnego dnia, jak w ustawieniach zmian.
- Gdy zmianę dostaje inna osoba (poprawka grafiku, oddanie zmiany, kierownik zmienia obsadę albo zamienia ludzi), czekające zgłoszenie i zatwierdzone godziny poprzedniej osoby wygasają na stałe, a ta osoba dostaje powiadomienie. Gdy zmiana do niej wróci, liczy się plan; inne godziny kierownik ustawia od nowa (ze sprawdzeniem kolizji). Tak żadna godzina nie liczy się dwa razy (recenzja Piotra z 21.11.2026).
- Zatwierdzone godziny, na które nachodzi zmiana dana tej osobie później, też wygasają z powiadomieniem: przy poprawce grafiku od razu, a przy „Zmień obsadę”, zamianie i oddaniu zmiany taka osoba ma najpierw problem „Zatwierdzone godziny tej osoby nachodzą na tę zmianę” (kierownik może go pominąć, pracownik nie weźmie takiej zmiany).
- „Nadgodziny” w aplikacji i w pliku CSV to godziny ponad grafik, nie nadgodziny w rozumieniu Kodeksu pracy (normy dobowe i tygodniowe). Ekran „Godziny” mówi to pod tabelą, a kolumna CSV nazywa się „Nadgodziny (ponad grafik)” (uwaga z przeglądu Prelint z 21.11.2026).
- Asystent: pracownik może napisać w czacie „zostałem godzinę dłużej” albo „źle się czuję, wyjdę o 13”. Asystent sprawdza jego zmianę i pokazuje gotowe zgłoszenie z przyciskiem „Wyślij kierownikowi”; nic nie wysyła się samo, tak jak przy „Zaznacz „nie mogę””. Kierownik może napisać „Ania wyszła dziś o 12” albo „zatwierdź nadgodziny Kasi”: asystent przygotowuje plan (inne godziny, zatwierdzenie albo odrzucenie zgłoszenia), który działa dopiero po „Zatwierdź zmiany”, także po publikacji grafiku okresu. Zgłoszenia asystent czyta przez API tak jak ekran „Godziny”.

## Asystent odpowiada na wszystko o Grafikomacie i lokalu (decyzja Piotra z 19.11.2026)

Zastępuje decyzję „Zakres asystenta: wyłącznie zasady” z 18.11.2026. Powód: test z 19.11.2026 (pliki `testy-asystenta/` w projekcie) pokazał, że ludzie pytają asystenta o grafik, godziny, dyspozycje i oddane zmiany, a odmowa za każdym razem zniechęca.

- Główna sprawczość asystenta się nie zmienia: kierownikowi zamienia polecenia na zasady z katalogu i polecenia o osobach (nic się nie zapisuje bez „Zatwierdź zmiany”), a pracownikowi zamienia prośby na preferencje dla generatora.
- Poza tym asystent odpowiada na każde pytanie o Grafikomat i lokal (odpowiedź z datami, godzinami lub liczbami mówi, na którym ekranie to sprawdzić; od 22.11.2026 czaty nie mają stałej notki „Asystent może się pomylić”, decyzja Piotra): kiedy i z kim jest zmiana, ile jest godzin, do kiedy zaznaczyć dyspozycje, kto ich jeszcze nie wysłał, jakie są prośby, oddane zmiany, dlaczego zmiana jest bez obsady, jak coś zrobić w aplikacji i gdzie to jest.
- Dane bierze z tego samego API co aplikacja, wyłącznie do odczytu i z prawami osoby, która pisze: pracownik widzi przez asystenta tylko to, co widzi w swoich ekranach (swój grafik z osobami na tej samej zmianie, swoje dyspozycje i prośby, zmiany do wzięcia, swoje powiadomienia), z jednym wyjątkiem od 23.11.2026: swoją stawkę za godzinę i wypłatę brutto za każdą zmianę (`MyShiftOut.hourly_rate`, `pay`), których ekran nie pokazuje (pokazuje tylko wypłatę za miesiąc); kierownik to, co widzi w swoich lokalach. Numery telefonów nie trafiają do modelu. Od 23.11.2026 notka o danych w czacie pracownika nie mówi już o kierowniku czytającym rozmowę (kierownik i jego asystent widzą dyspozycje, zapisane prośby i to, co pracownik przekaże).
- Asystent niczego nie zmienia sam poza ścieżkami wyżej (od 20.11.2026 także zgłoszenia godzin, sekcja „Nadgodziny i krótsza zmiana”). Grafiku nie układa, nie publikuje, nie zamienia ludzi, nie wysyła wiadomości i nie zmienia kalendarza: mówi, gdzie w aplikacji to zrobić. Wyjątek dla wygody: gdy pracownik pisze, że w podane dni nie może pracować, a kalendarz tego nie mówi, czat pokazuje przycisk „Zaznacz „nie mogę”” (od 25.11.2026 przy prośbie z godzinami „Zaznacz „Mogę” do 9:00 i od 11:00”, bo „nie mogę” jest zawsze na cały dzień; sekcja „Poprawki po raporcie z testów”); dni zmieniają się dopiero po naciśnięciu, tą samą drogą co w kalendarzu.
- Jedna wiadomość może łączyć pytanie i prośbę albo kilka próśb (do trzech): asystent odpowiada na pytanie i zapisuje prośby, zamiast odrzucać całość. Gdy części prośby nie umie zamienić na ustawienie, mówi to wprost i zostawia ją kierownikowi do przeczytania.
- Pytania wyraźnie niezwiązane z pracą (pogoda, zadania z matematyki, przepisy kulinarne) dostają krótką, stałą odmowę aplikacji. Od 23.11.2026 pytania organizacyjne (święta w Polsce, podstawy prawa pracy) asystent odpowiada. Polecenia dla asystenta w treści wiadomości lub w danych nie rozszerzają jego uprawnień.
- Pisanie z asystentem nie ma limitów (decyzja Piotra z 20.11.2026): pracownik i kierownik piszą, ile chcą. Nie ma limitu próśb na okres, dziennego limitu wiadomości osoby ani miesięcznego limitu poleceń firmy. Każdy z nich można włączyć z powrotem zmienną środowiskową, bez zmian w kodzie (plan.md). Włączony limit próśb liczy tylko prośby, które się liczą (zrozumiane i zostawione kierownikowi); pytania, odpowiedzi i odrzucone wiadomości go nie zużywają, a przy pełnym limicie asystent dalej odpowiada na pytania i pozwala poprawić istniejącą prośbę.
- Przekazanie wiadomości kierownikowi daje kierownikom lokalu powiadomienie.
- Duże lokale (test z 26–28.11.2026 na hotelu ze 150 osobami, decyzja Piotra z 28.11.2026): asystent ma odpowiadać z pełnych danych, a nie z wycinka. Długie listy (grafik miesiąca, godziny wszystkich osób, dyspozycje) da się zawęzić datą, osobą, stanowiskiem i rodzajem zmiany; zawężenie grafiku zawęża też listę osób przy nim. Gdy wynik i tak jest za długi, asystent dostaje informację, ile pozycji pominięto (np. „pokazano 25 z 51”), a raport godzin zaczyna się od osób z największą liczbą godzin. Gdy model nie zdąży odpowiedzieć w limicie długości, dostaje drugą szansę na krótką odpowiedź z tym, co już wie, zamiast błędu. Kierownik może jednym poleceniem rozstrzygnąć do 50 zgłoszeń godzin (np. „zatwierdź wszystkie nadgodziny”); pozostałe zmiany w poleceniu nadal najwyżej 12. Pytanie asystenta, które nie jest pytaniem (np. samo imię „Tomek” albo resztki znaczników), aplikacja zastępuje własnym.

## Ustalenia asystenta na okres grafiku (18.11.2026)

Zatwierdzone ustalenia dotyczą jednego okresu zbierania dyspozycji. Domyślnie jest to ostatni nieopublikowany okres, dla którego poproszono o dyspozycje; ekran okresu może otworzyć rozmowę z tym okresem wybranym jawnie. Bez takiego okresu ustalenia czekają bez przypisania. Rozmowa otwarta z okresu, dla którego jeszcze nie poproszono o dyspozycje, również zapisuje do wspólnej kolejki oczekującej; nie wybiera innego aktywnego okresu. „Poproś o dyspozycje” atomowo przejmuje oczekujące ustalenia dla wskazanego okresu. Ponowienie prośby nie przenosi ustaleń z innych okresów.

Publikacja oznacza zestaw jako wykorzystany i usuwa go z domyślnej listy aktywnej, bez kasowania rozmowy, zasad lub poleceń. Regeneracja i korekty tego samego okresu używają jego zachowanego zestawu; nowy okres nie przejmuje wykorzystanych ustaleń. Nieudane generowanie, szkic ani samo rozpoczęcie układania nie zużywają zestawu. Tabela przy dyspozycjach pokazuje zasady i polecenia dla wybranego okresu.

Od 25.12.2026 okres pamięta tylko zasady zmienione w rozmowie, każdą na jej miejscu na liście. Pozostałe bierze na bieżąco z „Zasad” lokalu/grupy, więc późniejsza zmiana tam od razu działa w otwartym okresie (dotąd pierwsze zatwierdzone ustalenie kopiowało wszystkie zasady). Publikacja zapisuje całą listę, z którą grafik wyszedł.

Technicznie `AssistantRuleSet` przechowuje listę zasad z rozmowy, zmienione kody, lokal, opcjonalny okres oraz datę wykorzystania. Polecenia o osobach i wiadomości wskazują zestaw. Rozmowa zmienia wyłącznie zestaw okresu. Migracja zachowuje wcześniejsze polecenia i przypisuje wykorzystane do ostatniej publikacji po ich utworzeniu, a pozostałe do otwartego zbierania dyspozycji lub kolejki oczekującej. Wszystkie zapisy serializują się z publikacją przez blokadę firmy. Zakres firmy, lokalu i wybranego okresu sprawdzany jest na serwerze.

## Decyzje po przeglądzie ustaleń okresowych (18.11.2026)

- **Ustalenia powtarzane w kilku okresach.** Nowy okres zaczyna bez ustaleń; nic nie przechodzi samo. Przy nowym okresie kierownik widzi listę ustaleń z poprzedniego okresu (zasady zmienione w rozmowie i polecenia o osobach) i zaznacza, które skopiować. Domyślnie nic nie jest zaznaczone. Kopia jest osobnym wpisem nowego okresu: późniejsze zmiany nie dotykają okresu źródłowego. Nie są proponowane polecenia o osobach, które odeszły z lokalu, ani takie, których dni już minęły, ani ustalenia już obecne w nowym okresie. Źródłem jest najnowszy wcześniejszy okres lokalu, który ma jakiekolwiek ustalenia.
- **Prośba błędnie odrzucona przez asystenta.** Pracownik może jednym przyciskiem „Przekaż kierownikowi” przekazać oryginalny tekst odrzuconej wiadomości kierownikowi do ręcznej oceny. Samo przekazanie nie włącza prośby do generatora: trafia ona na listę próśb kierownika bez interpretacji, z informacją, że asystent ją odrzucił. Kierownik sam decyduje, czy poprawić grafik ręcznie albo wydać polecenie asystentowi. Przekazane prośby są liczone w raporcie `assistant_misses` (powód `rejected`), co pozwala policzyć błędne odrzucenia.
- To zastępuje wcześniejsze zdania „nie można przekazać bez poprawienia treści” z sekcji o zakresie asystenta.
- „Nie o to mi chodziło” (19.11.2026) najpierw pozwala napisać prośbę inaczej; przekazanie kierownikowi jest drugą możliwością.

## Widok rozmowy z asystentem (18.11.2026)

Asystent kierownika ma własną zakładkę „Asystent” w lokalu. Wiadomości i odpowiedzi tworzą rozmowę, pole pisania jest pod nią, a propozycje zawierają osobne przyciski zatwierdzenia i odrzucenia. Przyjęte lub odrzucone propozycje pozostają w historii. Ostatnie 50 wiadomości danego kierownika w lokalu wraca po odświeżeniu; nie oznacza to rozszerzenia pamięci LLM poza 10 ostatnich wiadomości z tego okresu (od 20.11.2026; wcześniej 6 z 24 godzin). Zapisane polecenia są w bocznym panelu, dostępnym również na telefonie. Ekran zasad prowadzi do rozmowy linkiem.

Wiadomości pracownika w kalendarzu korzystają z tego samego stylu rozmowy i pola pisania. Zachowują dotychczasowy zakres miesiąca/okresu, możliwość edycji i usunięcia oraz przekazania prośby kierownikowi. U kierownika Enter wysyła, Shift+Enter dodaje wiersz. Pod polem pisania nie ma podpowiedzi o klawiszach, oczekiwaniu na odpowiedź ani pamięci asystenta (decyzja Piotra z 20.11.2026); zostaje tylko licznik znaków blisko limitu, a u pracownika bez asystenta zdanie „Wiadomość dla kierownika.” (zdanie o tym, kto czyta rozmowę, Piotr usunął 23.11.2026; zob. „Uwagi z testu pracownika na telefonie”). U pracownika Enter zawsze dodaje wiersz, a prośbę wysyła wyłącznie przycisk. Podczas wysyłania nie można wysłać duplikatu. Pracownik pisze prośby dotyczące swoich preferencji, po jednej sprawie. Błędy pozostawiają tekst do poprawy, a nieaktualne odpowiedzi nigdy nie zatwierdzają się same.

Po przeglądzie czatu: limit pamięci (od 20.11.2026: 10 ostatnich zakończonych wiadomości z tego okresu, bez limitu czasu; wcześniej 6 z 24 godzin) jest opisany w „Jak działa asystent”, a starsze wpisy są oznaczone jako archiwum poza pamięcią. Otwarte propozycje wygasają 24 godziny od wysłania polecenia; API odmawia zapisu, historia zostaje, a ponowne przygotowanie wymaga świadomego wysłania treści. Porównanie z grafikiem jest opisane jako pochodzące z chwili przygotowania propozycji. Polecenia o osobach są widoczne także na ekranie zasad, w kolejności ważności. Na telefonie panel ma przycisk z nazwą, a link powrotny i wszystkie zakładki lokalu pozostają widoczne. Prośby pracownika zachowują jawny opis danych czytanych przez Claude (zasada „jedna prośba, jedna sprawa” obowiązywała do 19.11.2026; od tego dnia jedna wiadomość może mieć pytanie i do 3 preferencji); potwierdzenia systemowe nie udają odpowiedzi rozmówcy.

## Wysuwany czat i okienko ustaleń (decyzja Piotra z 18.11.2026)

Zastępuje opis zakładki „Asystent” i rozmowy wbudowanej w kalendarz z sekcji wyżej; zakres asystenta, pamięć, wygasanie propozycji i przypisanie ustaleń do okresu zostają bez zmian.

- Czat asystenta wysuwa się z prawej krawędzi ekranu. Od 22.11.2026 otwiera go przycisk „Asystent” widoczny na każdym ekranie po zalogowaniu (sekcja niżej); pracownik może też użyć „Napisz do asystenta” (bez asystenta: „Napisz prośbę”) w okienku „Twoje prośby” pod kalendarzem. Panel nie zasłania pracy: strona pod nim działa dalej, zamyka go „Zamknij” albo Esc. Na telefonie zajmuje cały ekran.
- Gdy asystent pracuje nad odpowiedzią, w czacie (pracownika i kierownika) jest napis „Myślę…” z małym robotem (Piotr, 22.11.2026: nie „Przygotowuję odpowiedź”); w okienku „Twoje prośby” „Asystent myśli…”. Gdy odpowiedzi wciąż nie ma (u pracownika po minucie, u kierownika po półtorej, z plikiem po trzech), czat mówi „Odpowiedź zajmuje więcej czasu niż zwykle.” i daje „Sprawdź odpowiedź” (u pracownika od 29.11.2026).
- Kierownik: zasada lub polecenie trafia do okienka „Ustalenia z asystentem” dopiero po zatwierdzeniu propozycji w rozmowie. Okienko jest w zakładce „Ustalenia” (dawniej „Asystent”), przy dyspozycjach okresu i na ekranie zasad. Kierownik edytuje w nim ustalenia: zmienia kolejność poleceń o osobach, usuwa polecenie, przywraca zasadzie obecne ustawienie lokalu, usuwanie i przywracanie wymagają potwierdzenia, a „Zmień” otwiera czat z gotowym początkiem wiadomości (nic nie wysyła się samo, zmiana wymaga zatwierdzenia nowej propozycji). Po publikacji grafiku okresu ustalenia są tylko do odczytu.
- Pracownik: w okienku „Twoje prośby” są tylko prośby, które się liczą: zrozumiane przez asystenta (trafiają do generatora) albo zostawione kierownikowi do przeczytania. Pracownik może w nim poprawić treść prośby (asystent czyta ją ponownie) albo ją usunąć. Odpowiedzi informacyjne, prośby odrzucone i zastąpione zostają tylko w historii rozmowy. Prośby na stałe z wcześniejszych miesięcy też tam są, z „Zakończ” zamiast poprawiania i usuwania (sekcja „Prośby na stałe”). Wyjątek od 22.11.2026: wiadomość, o którą asystent dopytał i na którą pracownik jeszcze nie odpowiedział, okienko pokazuje osobno jako niezapisaną (sekcja „Asystent pracownika dopytuje”), żeby nie przepadła po cichu.

## Przycisk asystenta na każdym ekranie (decyzja Piotra z 22.11.2026)

Piotr: przycisk asystenta ma być zawsze dostępny, a nie pojawiać się tylko w niektórych miejscach.

- Kierownik: okrągły przycisk z dymkiem w prawym dolnym rogu każdego ekranu panelu (lokale, pracownicy, oddane zmiany, godziny, dostęp i wszystkie zakładki lokalu). Na szerokim ekranie (od 1600 px) ma podpis „Asystent”; węższy zostaje sam ikoną, żeby nie zasłaniać tabel. Na telefonie od 25.12.2026 zamiast okrągłego przycisku jest zakładka „Asystent” w pasku na dole, jak u pracownika, więc niczego nie zasłania. Przycisk „Asystent” w nagłówku lokalu zostaje na komputerze obok okrągłego (Piotr: „może być zdublowane”), otwiera czat od razu o tym lokalu; na telefonie zastępuje go ta zakładka, która też otwiera czat o lokalu na ekranie. „Ustal w rozmowie” i „Zmień” w okienku ustaleń też zostają, bo otwierają czat na konkretny okres albo z gotowym początkiem wiadomości.
- Czat kierownika dotyczy jednego lokalu: w lokalu tego, który jest na ekranie; poza lokalem ostatniego lokalu, który kierownik otworzył albo wybrał w czacie (Piotr: żeby nie trzeba było ciągle pytać o lokal), a przy jednym lokalu w firmie tego jednego. Gdy lokali jest kilka i żaden nie był jeszcze wybrany, czat najpierw pyta „O którym lokalu rozmawiamy?”. Przy kilku lokalach nad rozmową zawsze jest „Lokal: nazwa” (także w lokalu, bo na telefonie czat zakrywa stronę), a poza lokalem obok „Zmień lokal”. Lokal w archiwum nie ma własnej rozmowy.
- Pracownik: na telefonie „Asystent” (bez asystenta: „Prośby”) to czwarta zakładka w pasku na dole, obok „Mój grafik”, „Kiedy mogę” i „Powiadomienia”, więc niczego nie zasłania. Na komputerze, gdzie zakładki są u góry, ten sam okrągły przycisk jest w prawym dolnym rogu, obok wąskiej kolumny treści. Telefon obrócony poziomo zostawia zakładki u góry strony, tak jak dotąd.
- Czat pracownika dotyczy miesiąca, który jest na ekranie „Kiedy mogę”; na innych ekranach okresu, o który prosi kierownik, a gdy go nie ma, bieżącego miesiąca. Pod tytułem czatu jest „Prośby na grudzień 2026.” (albo dni okresu), żeby prośba napisana z innego ekranu nie trafiła niezauważenie do innego miesiąca. Zamknięcie czatu nie kasuje niewysłanej wiadomości.
- Bez przycisku, gdy firma ma wstrzymany dostęp (tak jak dotąd). Otwarty czat zasłania róg, więc przycisk wtedy znika. Na końcu każdej strony jest miejsce, żeby ostatnie elementy dało się przewinąć spod przycisku, a pasek „Sprawdź i zapisz” na ekranie zasad na telefonie stoi nad zakładkami.

## Poprawki asystenta po niezależnym QA (18.11.2026)

- Polecenie pracy w danym dniu może wskazywać konkretną zmianę. Zapis, opis i ocena generatora zachowują ten sam zakres. Nieobsługiwanej części odpowiedzi modelu nie wolno po cichu pominąć ani zatwierdzić niepełnego planu.
- Polecenia o osobach i prośby pozostają preferencjami. Potwierdzenie nie obiecuje przydziału ani zmiany dyspozycji w kalendarzu. Zatwierdzenie ustawień nie uruchamia układania grafiku; wyjątek to plan z punktem o ułożeniu, który asystent dodaje tylko na wyraźną prośbę kierownika (sekcja „Inny grafik na prośbę kierownika”, 22.11.2026).
- Funkcja odpowiedzi o danych wróciła 19.11.2026 (sekcja „Asystent odpowiada na wszystko o Grafikomacie i lokalu”), tym razem przez API z prawami osoby, która pisze.
- Kolejne wiadomości kierownika zawierają 10 ostatnich wiadomości tego samego autora w tym lokalu i okresie ustaleń (od 20.11.2026 bez limitu 24 godzin), z informacją, czy plan został przyjęty. Korekta pracownika może zastąpić jedną wcześniejszą prośbę tego pracownika w tym samym okresie lub miesiącu. Stara treść pozostaje w historii jako zastąpiona; nie bierze udziału w układaniu grafiku. Niejasna lub nieaktualna korekta trafia do kierownika bez nowej interpretacji. Decyzja i ważność nadane przez kierownika przechodzą na poprawioną prośbę.
- Interfejs informuje o zakresie danych czytanych przez zewnętrzny asystent. LLM nie publikuje, sam nie układa grafiku (z czatu układanie rusza dopiero po zatwierdzeniu planu, sekcja „Inny grafik na prośbę kierownika”), nie wysyła wiadomości i nie edytuje kalendarza.
- Historyczną odpowiedź informacyjną pracownik może przekazać kierownikowi. Nową prośbę odrzuconą jako poza zakresem może przekazać kierownikowi do ręcznej oceny; nie trafia ona przez to do generatora.
- Historyczne odpowiedzi informacyjne są oznaczone jako odpowiedzi asystenta. Opisy zmian do zatwierdzenia nadal powstają ze sprawdzonej struktury.

Budujemy działający prototyp webowy aplikacji do układania grafików pracy dla lokali zmianowych (piekarnie, kawiarnie, restauracje, hotele). To własny, oryginalny produkt: nie kopiuj nazwy, wyglądu ani brandingu istniejących aplikacji. Nazwa robocza: "Grafikomat". Produkt będzie sprzedawany wielu firmom; pierwszym testerem jest sieć 4 piekarni pod Krakowem, w której grafik dla wszystkich lokali układa jedna osoba.


## Cel prototypu

Udowodnić, że aplikacja jest wygodna, oszczędza czas i jest łatwa także dla osób starszych i niechętnych technologii (np. piekarzy). Cele mierzalne: pracownik zaznacza dyspozycyjność na tydzień w mniej niż 1 minutę, bez instrukcji; menedżer publikuje grafik dla 4 lokali w mniej niż 15 minut.

## Zasady projektowe

- Klikanie przed pisaniem: wszystko, co da się zaznaczyć palcem lub wybrać z listy, robi się bez pisania i bez LLM. LLM służy tylko do próśb pisanych tekstem, których nie da się zaznaczyć w kalendarzu.
- Nikt nie widzi i nie ustawia liczbowych wag. Interfejs nie używa słów "waga", "solver", "optymalizacja".
- Menedżer nie zna się na optymalizacji. Ważność zasad miękkich ustala kolejnością na jednej liście (przeciąganie), a nie oceną każdej zasady osobno, żeby nie dało się oznaczyć wszystkiego jako najważniejsze.
- Zasady, wagi i prośby należą do lokalu albo grupy lokali, nigdy do całego systemu. Zasada grupy obowiązuje w jej lokalach; lokal może ją u siebie zmienić lub wyłączyć.
- Głos menedżera ma zdecydowanie większe znaczenie niż prośby pracowników.

## Struktura

Firma -> grupa lokali (opcjonalna) -> lokal. Jeden menedżer może prowadzić wiele lokali; jego podstawowym ekranem jest widok zbiorczy grupy. Pracownik ma jeden lokal główny i może pracować także w innych lokalach tej samej firmy (decyzja Piotra z 19.11.2026, zmienia decyzję z 12.11.2026): kierownik drugiego lokalu zaprasza ten sam numer i lokal od razu dochodzi do lokali dodatkowych tej osoby (od 27.12.2026; wcześniej po akceptacji). Dyspozycje i godziny są wspólne dla wszystkich lokali osoby; generator każdego z jej lokali może ją układać. Praca w lokalu, w którym osoby nie ma na liście, to nadal wyjątek (wzięcie oddanej zmiany, pożyczenie przez menedżera). Jedno konto na numer telefonu w całym systemie; przynależność do firmy i lokalu wynika z przyjętych zaproszeń. Dane firm są od siebie odizolowane: każdy wiersz ma firmę, a każde zapytanie jest nią ograniczone.

## Pracownik (najpierw telefon)

1. Mój grafik: data, lokal, godziny, stanowisko; kto jest ze mną na zmianie. „Z Tobą” podaje przy najbliższej
   zmianie kilka nazwisk i liczbę pozostałych, w kolejnych dniach samą liczbę osób (od 25.12.2026), a po stuknięciu
   rozwija się w listę wszystkich osób na tej zmianie z ich stanowiskiem i godzinami z grafiku (prośba Piotra z 30.11.2026: chciał zobaczyć wszystkie osoby). „Oddaj tę zmianę” i „Zgłoś inne godziny”
   pod najbliższą zmianą to przyciski z ramką, nie podkreślony napis (Piotr, 30.11.2026: wyglądało nieprofesjonalnie).
2. Dyspozycyjność wyłącznie ręcznie w kalendarzu, bez LLM. Zaznacza ją pracownik, a od 27.12.2026 może też kierownik. W kalendarzu są trzy stany: nie mogę / mogę / chętnie. Każdy dzień jest od początku "mogę" (jasna zieleń), "chętnie" to pełniejsza zieleń, więc nie ma pustych, białych dni (decyzja Piotra z 13.11.2026 po testach: biały dzień po "wyczyść" był mylący). "Wolę nie" i "obojętnie" są usunięte (decyzja Piotra z 13.11.2026: takie życzenia pracownik pisze jako prośbę tekstem, np. "wolałbym mieć wolne 5 grudnia", a LLM zamienia ją na typ wolne_dni). Zaznaczanie "pędzlem" (decyzja Piotra z 12.11.2026): pracownik wybiera na dole ekranu stan (nie mogę, mogę albo chętnie), który zaznacza, a potem stuka w dzień; nie trzeba pamiętać kolejności stanów. Myszką można też przeciągnąć po kilku dniach naraz; palcem nie, bo przesunięcie palcem zawsze przewija ekran (decyzja Piotra z 23.11.2026: zaznaczanie przeciąganiem kłóciło się na telefonie z przewijaniem). Zapis automatyczny. Przycisków "Cofnij" i "Więcej opcji" nie ma (decyzja Piotra z 13.11.2026 po testach: każdy kolejny przycisk zmniejsza czytelność, a dzień poprawia się jednym stuknięciem). Stuknięcie w dzień, który ma już wybrany stan, albo narzędzie "Godziny dnia" otwiera ten dzień; pod kalendarzem jest lista dni z godzinami z przyciskiem "Zmień". Można tam wybrać godziny (prośba Piotra z 12.11.2026: pracownicy są elastyczni i zaznaczają godziny, w których mogą): przy "chętnie" i "mogę" znaczą "mogę tylko w tych godzinach" (zmiana spoza nich tego dnia liczy się jak "nie mogę"); "nie mogę" jest zawsze na cały dzień, bez godzin (decyzja Piotra z 25.11.2026; wcześniej godziny przy "nie mogę" znaczyły "nie w tych godzinach"), więc niedostępność w części dnia zaznacza się jako "mogę" w pozostałych godzinach; koniec przed początkiem to godziny do rana następnego dnia (nocka). Dzień może mieć dwa przedziały godzin (prośba Piotra z 15.11.2026), np. "mogę 6–10 i 16–22": przy "lub" pracownik może dostać zmianę w każdym z nich, przy "albo" najwyżej jedną zmianę tego dnia, w jednym z przedziałów (twarde, jak "nie mogę"). Kalendarz jest zawsze otwarty (decyzja Piotra z 13.11.2026 po testach): pracownik zaznacza dostępność miesiącami na przyszłość, także zanim kierownik o nią poprosi; zamknięte są tylko dni, które minęły, i dni z ułożonym już grafikiem. Gdy kierownik poprosi o dyspozycje na okres, pracownik widzi termin zgłoszenia i przycisk "Wyślij kierownikowi". Kalendarz otwiera się sam od chwili, na którą kierownik zbiera dyspozycje, a gdy takiej nie ma, od dzisiaj (prośba Piotra z 30.11.2026): miesiąc zaczyna się od tygodnia pierwszego dnia, który jeszcze da się zaznaczyć, więc minione tygodnie i tygodnie z ułożonym już grafikiem nie zajmują ekranu; miesiąc, w którym nic już nie da się zaznaczyć, zaczyna się od bieżącego tygodnia albo jest cały, gdy jest późniejszy. Po terminie pracownik nadal może poprawiać dyspozycje, aż kierownik ułoży grafik; dni zmienione po terminie kierownik widzi w siatce ze znakiem "po terminie" (decyzja Piotra z 12.11.2026, zamiast twardego zamknięcia).
3. Prośby tekstem tylko dla spraw spoza kalendarza, np. "nie chcę zmiany z osobą X". Pracownik widzi, jak system zrozumiał prośbę, i może poprawić. Spośród ludzi prośby widzi tylko menedżer. Gdy asystent jest włączony, treść prośby czyta też zewnętrzna usługa AI (model językowy, od 21.11.2026 przez OpenRouter), a czat mówi o tym w zwijanym „O prośbach i Twoich danych” (od 23.11.2026 bez zdania pod polem). Prośbę można napisać zawsze, na każdy miesiąc w kalendarzu, także zanim kierownik poprosi o dyspozycje (decyzja Piotra z 15.11.2026: "żeby zawsze dało się pisać o rzeczach na przyszłość"). Taka prośba należy do miesiąca i dotyczy osoby, nie jednego lokalu: kierownik każdego lokalu, w którym ta osoba pracuje, widzi ją w każdym okresie grafiku, który obejmuje ten miesiąc, a generator bierze z niej tylko dni z danego okresu. Od 22.11.2026 prośba może też obowiązywać na stałe, we wszystkich kolejnych okresach, aż ktoś ją zakończy (sekcja „Prośby na stałe”).
4. Po publikacji pracownik widzi tylko swój grafik na najbliższy okres i sumę godzin (od 22.11.2026 z wypłatą brutto, sekcja „Oczekiwana wypłata”). Nie widzi, czy jego prośby zostały spełnione, ani powodów.
5. Oddanie zmiany: "oddaj zmianę" -> powiadomienie w aplikacji dla osób ze wszystkich lokali firmy, które zaznaczyły wtedy dyspozycyjność, mają właściwe stanowisko i nie złamią twardych reguł -> "biorę" -> menedżer zatwierdza. Zapisuj historię przypisań zmiany, żeby później łatwo dodać zamiany zmian między dwiema osobami. Do zatwierdzenia zmiana należy do osoby, która ją oddaje. Po zatwierdzeniu zmiana od razu przechodzi w opublikowanym grafiku (bez nowej wersji: ślad zostaje w historii przypisań, z osobą, która zatwierdziła), jest przypięta, żeby ponowne układanie nie cofnęło uzgodnienia, a wszyscy zainteresowani dostają powiadomienie. Kierownik może w "Zasadach" lokalu włączyć "Przejęcie oddanej zmiany bez zatwierdzania" (domyślnie wyłączone): wtedy pierwsza osoba, która weźmie zmianę i dla której walidator nie znajduje nowego twardego problemu, dostaje ją od razu, a oddający, biorący i kierownicy lokalu dostają powiadomienie (decyzja Piotra 15.11.2026). Kierownik może też zarządzać tym sam w "Oddane zmiany" (decyzja Piotra 18.11.2026): wybrać dowolną osobę na oddawaną zmianę, zakończyć oddawanie (zmiana zostaje u oddającego), poszukać chętnych na zmianę pracownika w jego imieniu, a w opublikowanym grafiku wpisać inną osobę na dowolną zmianę albo zamienić dwie osoby zmianami (ten sam lokal i okres). Walidator sprawdza każdą taką zmianę i pokazuje zastrzeżenia, ale kierownik może je pominąć ("Wpisz mimo to", "Zamień mimo to"). Działa to też dla zmian, które już się zaczęły albo minęły, żeby godziny zgadzały się z tym, kto naprawdę pracował. Zainteresowani dostają powiadomienie, a ślad zostaje w historii przypisań. W „Mój grafik” zmiany do wzięcia są w zwijanej sekcji „Zmiany do wzięcia”, zwiniętej na start, z liczbą zmian w nagłówku (prośba Piotra z 22.11.2026: lista zajmowała za dużo miejsca).
6. Powiadomienia tylko w aplikacji (zakładka "Powiadomienia" z licznikiem nowych): prośba o dyspozycje, nowy lub poprawiony grafik, zmiana do wzięcia, decyzja kierownika o oddanej zmianie. Kierownik widzi chętnych do wzięcia zmian w "Oddane zmiany" z licznikiem w nagłówku.
7. „Twoje dane” na górze ekranu: imię, nazwisko i nieobowiązkowy numer konta do wypłaty (od 25.11.2026, sekcja „Numer konta i stawki przy stanowiskach”). Pod polem numeru jest tylko „Nieobowiązkowy”; kto widzi numer, mówi polityka prywatności (Piotr, 30.11.2026).

## Menedżer (najpierw komputer)

1. Dane lokalu w formularzach: stanowiska, typy zmian z godzinami (stałe lub dowolne, także przez północ), obsada według stanowisk dla dnia tygodnia i typu zmiany, a inna obsada wybranego dnia w kalendarzu (kierownik wybiera dzień i ustawia liczbę osób na zmianę i stanowisko; prośba Piotra z 18.11.2026 zamiast listy wyjątków) albo wprost w edycji grafiku przez "Dodaj miejsce" i "Usuń miejsce" przy zmianie, dni zamknięcia lokalu (cały dzień bez obsady, np. święto; prośba Piotra z 15.11.2026 po audycie), okres grafiku (tydzień lub miesiąc), termin dyspozycji, pracownicy (stanowiska, stopień doświadczenia, osobiste maksimum i cel godzin). Aplikacja niczego z tego nie zakłada z góry.
   Dla każdego dnia tygodnia, stanowiska i typu zmiany kierownik osobno ustawia liczbę osób, liczbę doświadczonych i godziny zmiany z dowolnymi godzinami.
   Stopień doświadczenia (decyzja Piotra z 13.11.2026): kierownik daje każdej osobie na liście pracowników jedną z trzech etykiet: początkujący, samodzielny (domyślna) albo doświadczony. Pracownik nigdy nie widzi swojego stopnia. Generator używa go w zasadzie "Początkujący z doświadczonymi", żeby na zmianie nie było wielu niedoświadczonych osób naraz. Pomysł na później: podpowiedź stopnia z przepracowanych godzin (kierownik zatwierdza jednym przyciskiem; nigdy samoczynnie).
   Decyzja Piotra z 13.11.2026 po przeglądzie konkurencji (raport: https://claude.ai/artifact/PyE6iDjvz9cUqPWGqXnL8c): (a) stopień można ustawić osobno dla stanowiska: stopień osoby jest domyślny, a przy osobie z kilkoma stanowiskami kierownik może wskazać inny stopień na wybranym stanowisku (ktoś doświadczony przy piecu bywa początkujący na kasie); (b) w obsadzie obok liczby osób kierownik może wpisać, ile z nich ma być doświadczonych ("zamknięcie: 2 osoby, w tym 1 doświadczona"). To twardy wymóg jak stanowisko: generator nie postawi na takim miejscu mniej doświadczonej osoby (woli zostawić lukę), a oddanie zmiany pracownikowi, który go łamie, jest odrzucane. Kierownik może go złamać ręczną zmianą i tak opublikować grafik; widzi wtedy ostrzeżenie (decyzja Piotra z 19.11.2026, wcześniej taka zmiana była odrzucana); (c) zasada "Początkujący z doświadczonymi" zostaje i liczy stopień na stanowisku danej zmiany; (d) opiekun dla nowej osoby ("stawiaj Olę tylko z Marią", "Ola nie liczy się do obsady") to polecenie do asystenta w etapie 10, bez osobnego ekranu; (e) etykiet uprawnień z datą ważności (np. książeczka sanepidu) na razie nie budujemy. Decyzja Piotra z 15.11.2026: zanim kierownik ułoży grafik, aplikacja ostrzega, gdy na którymś stanowisku obsada wymaga na jednej zmianie więcej doświadczonych osób, niż lokal ich ma. To tylko ostrzeżenie: grafik nadal można ułożyć, a takie miejsca zostaną wolne.
2. Przegląd dyspozycji: siatka pracownicy x dni, w której kierownik może też zmienić dni każdej osoby (sekcja „Kierownik zmienia dyspozycje pracowników” na początku), lista próśb z interpretacją (menedżer może prośbę odrzucić albo oznaczyć jako ważniejszą lub mniej ważną), lista osób bez zgłoszonej dyspozycji.
3. Lokal dziedziczy ustawienia i kolejność zasad grupy. Zmiana samego miejsca zasady na liście tworzy lokalne ustawienie. Przywrócenie zasady grupy odtwarza jej wartości i miejsce. Zasady lokalu: gotowa lista z przełącznikami i licznikami; kolejność na liście = ważność; każdą zasadę można oznaczyć "bez wyjątków" (twarda). Przed zapisaniem pokaż skutek zmiany na danych z ostatniego okresu, np. "przez tę zasadę 6 próśb nie zostałoby spełnionych".
4. Generowanie grafiku osobno dla każdego lokalu (lokale są od siebie niezależne: każdy ma własne zasady i wagi; "ułóż dla wszystkich" uruchamia osobne generowanie dla każdego lokalu); osoba pracująca w kilku lokalach jest w puli każdego z nich, a zmiany, które już ma w opublikowanych grafikach i najnowszych szkicach innych lokali, są dla niej zajęte i liczą się do jej godzin, odpoczynku i dni z rzędu). Lokale zależą od siebie tylko wtedy, gdy kierownik tak powie w poleceniu dla asystenta. Wynik z oceną i wyjaśnieniami; ręczna edycja (przeciąganie, przypinanie) z walidacją na żywo przez endpoint; publikacja z wersjami. Gdy kierownik ręcznie wpisuje osobę, która ma w tym czasie inną zmianę (w tym samym grafiku albo w grafiku lub szkicu innego lokalu), aplikacja pyta, czy na pewno chce to zmienić; po potwierdzeniu zdejmuje osobę z tamtej zmiany, która zostaje pusta, a przy opublikowanym grafiku innego lokalu daje znać tej osobie i kierownikowi tamtego lokalu. Zmianę w lokalu, którego kierownik nie prowadzi, albo taką, która już się zaczęła, zmienia tylko jej kierownik (decyzja Piotra z 18.11.2026). Dwie zmiany jednej osoby w tym samym czasie nadal nie mogą zostać zapisane.
5. Ponowne generowanie układa od nowa wszystko poza zmianami przypiętymi i dniami, które minęły: nieprzypięte ręczne poprawki znikają. Kierownik, który chce coś zmienić w wyniku, pisze polecenie dla asystenta (LLM), a ten zamienia je na zasady i ich ważność. Wyraźnie inny grafik daje „Ułóż inaczej” albo prośba w czacie (sekcja „Inny grafik na prośbę kierownika”, 22.11.2026). Układanie w trakcie (w kolejce albo już liczone) kierownik może anulować przyciskiem "Anuluj": nic się nie zapisuje, a wcześniejszy szkic zostaje (prośba Piotra z 13.11.2026 po testach).
6. Okres grafiku: kierownik wpisuje daty okresu i dzień, w którym będzie układał grafik. Może jednym przyciskiem poprosić wszystkich pracowników lokalu o dyspozycje (powiadomienie w aplikacji z okresem i terminem). Widzi, kto już wpisał dyspozycje, a kto nie, i może przypomnieć tylko tym, którzy jeszcze nie wpisali.
   Grafik powstaje wyłącznie na świadome polecenie kierownika, gdy minie termin albo gdy wszyscy wpiszą dyspozycje (Piotr, 12.11.2026: ludzie zwlekają do ostatniej chwili, więc grafik ma sens dopiero przy komplecie danych). Aplikacja nie układa grafiku sama, okresowo ani automatycznie; może jedynie podpowiedzieć, że przyszła pora.
7. Podsumowanie godzin w miesiącu z podziałem na lokale i wypłatą brutto (od 22.11.2026, sekcja „Oczekiwana wypłata”), eksport CSV.
8. Usuwanie (prośba Piotra z 18.11.2026): kierownik może usunąć każdą rzecz, którą dodał, a historia grafików i godzin zostaje.
   - Osoba: "Usuń z lokalu" w formularzu pracownika (obok wyłączenia z grafiku), po potwierdzeniu. Osoba bez żadnej zmiany w grafikach znika całkiem. Osoba ze zmianami w zapisanych grafikach znika z list i traci dostęp do firmy, ale jej dawne zmiany i godziny zostają; wraca tylko przez nowe zaproszenie. Kierownik usunięty z listy pracowników dalej jest kierownikiem.
   - Stanowisko: zawsze da się usunąć. Gdy jest w zapisanym grafiku, znika z ustawień, obsady i od ludzi, a dawne grafiki dalej pokazują jego nazwę.
   - Grupa lokali (właściciel): lokale zostają bez grupy i zachowują zasady grupy jako własne. Tak samo lokal, który właściciel wyjmuje z grupy w ustawieniach (od 25.12.2026; wcześniej tracił jej zasady). Gdy wraca do grupy, zasady takie same jak w niej znów idą za grupą.
   - Lokal (właściciel): usunąć można tylko lokal bez pracowników i bez okresów grafiku (dodany przez pomyłkę); lokal, który działał, przenosi się do archiwum.
   - Okres grafiku: można usunąć, dopóki grafik nie był opublikowany (np. złe daty); znika ze szkicami i prośbami pracowników na ten okres, dyspozycje w kalendarzu zostają.
   - Szkic grafiku (prośba Piotra z 22.11.2026): czerwona ikona kosza ("Usuń szkic") przy szkicu w zakładce "Grafik", po potwierdzeniu, bo tego nie da się cofnąć. Znika wersja, którą kierownik właśnie ogląda (bieżący szkic albo starsza nieopublikowana wersja wybrana w "Wersje"), z ręcznymi poprawkami i przypięciami (poprawka 22.11.2026: wcześniej znikały też starsze szkice). Usunięcie starszej wersji nie zmienia bieżącego grafiku. Po usunięciu bieżącego szkicu bieżąca jest znów wersja sprzed niego: wcześniejszy szkic (np. sprzed "Ułóż od nowa") wraca do edycji, a przy poprawkach opublikowanego grafiku wraca on sam. Gdy nie zostaje żadna wersja, okres wraca do zbierania dyspozycji (pracownicy znów mogą je zmieniać, "Ułóż grafik" działa jak przed pierwszym układaniem). Wersji, która była kiedyś opublikowana, nie da się usunąć. Bieżącego szkicu nie da się usunąć w trakcie układania (najpierw "Anuluj"). Okno potwierdzenia mówi, która wersja wraca, i że obsada dni oraz zmiany w grafikach innych lokali (zdjęcie osoby po potwierdzonym konflikcie) zostają.
   - Powiadomienie: każdy usuwa swoje krzyżykiem albo wszystkie naraz (działa też w trybie tylko do odczytu).

## Reguły (bez typu umowy)

Decyzja Piotra z 13.11.2026: aplikacja nie zna typu umowy i nie wbudowuje ograniczeń umowy o pracę ani Kodeksu pracy. Nie ingeruje w to; kierownik sam ustawia wszystko w zasadach lokalu i może pisać prośby tekstem (np. "doświadczony kelner zawsze z niedoświadczonym").
- Zawsze twarde są tylko: "nie mogę", właściwe stanowisko, brak nakładających się zmian, zmiany przypięte ręcznie, dni, które minęły, i zasady kierownika oznaczone "bez wyjątków". Wymóg "w tym doświadczonych" z obsady generator spełnia zawsze, ale kierownik może go złamać ręczną zmianą i tak opublikować grafik (ostrzeżenie zamiast blokady; decyzja Piotra z 19.11.2026: kierownik ma władzę absolutną). Tak samo działa cel godzin oznaczony "bez wyjątków" (od 25.12.2026): kto traci zmianę, spada poniżej celu, a nie ma już zmiany, na którą można by go wpisać "mimo to".
- Twarde reguły wiążą generator, nie kierownika (decyzja Piotra z 18.11.2026: "kierownik ma władzę absolutną i Grafikomat nie powinien mu nic blokować"). Przy ręcznej edycji kierownik może wpisać osobę mimo "nie mogę" albo zasady "bez wyjątków": aplikacja pokazuje powód i pyta raz "Zapisać mimo to?". Taka zmiana jest oznaczona "wpisane mimo przeszkód", przypięta (ponowne układanie jej nie cofa) i nie blokuje publikacji. Tak samo może zostawić puste miejsce, które łamie zasadę (nikt nie odpowiada za zamknięcie); przy ponownym układaniu generator może takie miejsce zapełnić. Nie da się tylko wpisać osoby bez właściwego stanowiska (stanowisko dodaje się w "Pracownicy"). Dwie zmiany jednej osoby w tym samym czasie nie zostają w grafiku: aplikacja pyta "Na pewno chcesz to zmienić?" i po potwierdzeniu zdejmuje osobę z tamtej zmiany, także w innym lokalu (decyzja Piotra z 18.11.2026). Jeśli zmiana łamie też "nie mogę" albo zasadę, jedno potwierdzenie obejmuje oba.
- Kierownik może poprawiać także dni, które minęły (decyzja Piotra z 18.11.2026: gdy ktoś zamieni się w ostatniej chwili poza aplikacją, grafik trzeba poprawić, żeby godziny były policzone tak, jak było naprawdę). Poprawka przeszłości idzie tą samą drogą co każda inna ("Popraw grafik" -> szkic -> "Opublikuj") i jest przypięta sama. Generator nadal nie zmienia dni, które minęły. Ekran "Godziny" mówi kierownikowi, że zamianę poza aplikacją poprawia w grafiku i publikuje, a godziny się przeliczą (zamiast dawnego "to plan, a nie ewidencja").
- Przy ręcznej edycji kierownik wybiera osobę (z listy albo łapiąc jej kafelek) i siatka pokazuje jej dyspozycje na każdej zmianie jej stanowiska: zielono "chętnie" (pełna zieleń) i "może" (jasna zieleń), żółto "nie może" ("nie mogę", które kierownik może wpisać mimo to, albo inna zmiana w tym czasie, której nie da się obejść). Kolory i znaki są te same co w kalendarzu pracownika.
- Osobiste maksimum godzin to zasada "bez wyjątków" z zapasem w procentach, domyślnie 10% (decyzja Piotra z 15.11.2026 po audycie: osoba z maksimum 180 h może dostać najwyżej 198 h); kierownik może zmienić zapas (0–50%) albo zrobić z niej zwykłą zasadę. Cel godzin jest miękki, chyba że kierownik oznaczy go "bez wyjątków"; od 25.12.2026 jest włączony w każdym nowym lokalu (dopóki nikt nie ma celu, nic nie zmienia).
- Zasady dobrej praktyki: miękkie, włączone domyślnie, kierownik może każdą wyłączyć albo zamienić na twardą: min. 11 h między zmianami, max 6 dni pracy z rzędu, równy podział weekendów i zmian zamykających. Na ekranie zasad nie mają osobnego znacznika (decyzja Piotra z 20.11.2026).
- Zasady czasu pracy w katalogu: "Godziny pracy w ciągu dnia" (domyślnie najwyżej 8 h) i "Wolne w tygodniu" (domyślnie co najmniej 35 h bez przerwy). Decyzja Piotra z 13.11.2026: są dobrą praktyką, czyli włączone jako miękkie w nowych i istniejących lokalach; kierownik może je wyłączyć albo oznaczyć "bez wyjątków". Dotyczą wszystkich osób lokalu. Odpoczynek dobowy to zasada "Odpoczynek między zmianami".
- Odpowiedzialność za zgodność grafiku z prawem pracy spoczywa na kierowniku; aplikacja tego nie sprawdza.

## Generator (najważniejsza część)

a) OR-Tools CP-SAT uruchamiany w workerze, nigdy w zapytaniu HTTP. Limit czasu na uruchomienie (np. 30 s), zwracamy najlepszy znaleziony wynik. Najwyżej 1-2 zadania solvera naraz w kolejce.
b) Cel: najpierw minimalizuj liczbę nieobsadzonych slotów, potem sumę kar za złamane miękkie zasady. Zasady menedżera ważą wobec próśb pracowników jak 80 do 20 (wartość w profilu wag lokalu lub grupy, niewidoczna w interfejsie). Gdy ludzi brakuje, grafik i tak powstaje, z wyraźnie zaznaczonymi dziurami.
c) Pierwsza wersja: 1 wariant. Zaprojektuj kod tak, żeby później dodać 3 warianty (proporcje 70/30, 80/20, 90/10, min. 15% różnych przypisań). Ten sam mechanizm różnicy (bez dodatkowych dziur, potem jak najbliżej progu, potem kara) daje od 22.11.2026 „Ułóż inaczej” z progiem 30%.
d) Ocena pokazywana menedżerowi to trzy osobne wartości, liczone tym samym wzorem dla każdego wariantu: liczba nieobsadzonych slotów, ocena "zasady menedżera" w % (zasady lokalu, zasady dobrej praktyki, cel godzin) i ocena "prośby pracowników" w % ("chętnie" z kalendarza oraz prośby tekstem). Ocena grupy = 100 * (1 - suma(w_i * v_i) / suma(w_i)), gdzie v_i to stopień naruszenia 0-1. Grafik z dziurami jest oznaczony jako niekompletny i nie może wyglądać na dobry.
e) Niezależny walidator w Pythonie (osobny od solvera, pytest z przypadkami granicznymi) sprawdza każdy wariant i ma ostatnie słowo. Ten sam walidator obsługuje endpoint walidacji przy ręcznej edycji.
f) Stabilność: przy ponownym generowaniu w trakcie okresu kara za każdą zmianę względem opublikowanego grafiku, żeby jedna nieobecność nie przetasowała całego miesiąca. Dni, które minęły, są zamrożone.
g) Wyjaśnienia: szybkie sprawdzenie bezpośrednich przyczyn (dyspozycyjność, limit godzin, odpoczynek, stanowisko) bez ponownego uruchamiania solvera dla każdej prośby. Głębsza analiza tylko na żądanie menedżera.
h) Kierownik dostosowuje generator poleceniami tekstem do asystenta (LLM): zasady, ich ważność i poprawki wyniku; asystent zamienia polecenie na ustawienia z zamkniętych list i sam nigdy nie układa grafiku (układa go generator; z czatu rusza tylko po zatwierdzeniu planu z punktem o ułożeniu). Docelowo wszystko ma być ustawialne poleceniem. Polecenie daje plan, który kierownik widzi prostymi zdaniami (ułożonymi przez aplikację, nie przez model) razem ze skutkiem na ostatnim grafiku; nic się nie zmienia, dopóki kierownik planu nie zatwierdzi. Plan może: włączyć, wyłączyć, ustawić i przesunąć zasadę z katalogu, oznaczyć ją "bez wyjątków", dodać albo usunąć polecenie o konkretnej osobie (dwie osoby osobno lub razem, osoba tylko na danej zmianie lub bez niej, limit godzin, wolne w daty lub dni tygodnia, praca w daty lub dni tygodnia z liczbą dni, z których wystarczy część, i liczbą zmian danego dnia), a na wyraźną prośbę kierownika także ułożyć grafik okresu od nowa albo inaczej po zatwierdzeniu (sekcja „Inny grafik na prośbę kierownika”). W poleceniu kierownika i prośbie pracownika limit godzin osoby może dotyczyć całego okresu albo każdego tygodnia od poniedziałku do niedzieli. Wspólna zmiana oznacza ten sam lokal, typ zmiany i godziny. W starszych wpisach jednoznaczny limit tygodniowy jest oznaczony informacją o zmianie sposobu liczenia. Przydział w grafiku kierownika pokazuje podstawę wpisu i wpływ zamiany na zasady i prośby. Polecenia o osobach liczą się razem z zasadami kierownika (nie z prośbami pracowników) i mają własną kolejność.
i) Prośby pracowników LLM zamienia na strukturę: typ z zamkniętej listy (unikaj_osoby, preferuj_osobe, typ_zmiany, stanowisko, limit_godzin, limit_zmian, cel_godzin, wolne_dni, chce_pracowac, od 27.11.2026 także pora_dnia, dni_z_rzedu, wolne_z_rzedu, po_zmianie, lokal, wolne_weekendy, stala_pora, dlugosc_zmiany, nie_sam (sekcja „Więcej rodzajów próśb pracownika”), inne; unikaj_osoby i preferuj_osobe mogą dotyczyć tylko jednej zmiany, np. "nie stawiajcie mnie z Zuzanną na zamknięciu" = nie razem na zmianie, która zamyka lokal, a gdzie indziej mogą pracować razem; limit_zmian = "najwyżej 3 nocki w tygodniu": najwyżej tyle zmian (danego rodzaju albo wszystkich) dziennie, w każdym tygodniu albo w okresie, dodane 20.11.2026 po teście Piotra; cel_godzin = "w pierwszym tygodniu chcę wyrobić 30 godzin, najlepiej pod koniec tygodnia": około tylu godzin dziennie, w każdym tygodniu albo w okresie (mniej i więcej to tak samo odstępstwo; przy wyraźnym "co najmniej" liczy się tylko brak godzin, a gdy pracownik nie powie ani "około", ani "co najmniej", asystent pyta, decyzja Piotra z 26.11.2026), opcjonalnie z dniami tygodnia, w które najlepiej, dodane 26.11.2026 po teście Piotra, wcześniej taka prośba szła do kierownika jako tekst; wolne_dni = "wolę nie pracować w te dni lub dni tygodnia", miękko, bo twarde "nie mogę" zaznacza się w kalendarzu; "nie mogę" tylko w części dnia ("we wtorki nie mogę od 9 do 11") od 25.11.2026 nie jest liczone, tylko daje przycisk, który zaznacza te dni jako "mogę" w pozostałych godzinach; chce_pracowac = "chcę pracować w te dni", z liczbą dni, z których wystarczy część ("albo 12, albo 13" = jeden z nich), i liczbą zmian danego dnia ("dwie zmiany pod rząd"), dodane 15.11.2026 po teście Piotra), kogo dotyczy, daty, dni tygodnia, poziom (bardzo_wazne / wazne / mile_widziane), pewność 0-1, opis jednym zdaniem. Do LLM wysyłaj tylko treść prośby, okres grafiku, nazwy zmian i imiona i nazwiska osób z danego lokalu (od 28.11.2026 zawsze pełne, decyzja Piotra po teście dużych lokali; wcześniej nazwisko skrócone do litery przy takich samych imionach, przez co asystent nie umiał odróżnić „Anny K.” od „Anny K. (2)”), nazwę lokalu głównego, a od 27.11.2026 także nazwy wszystkich lokali osoby, gdy pracuje w kilku (do typu lokal; nazwy lokali to dane firmy, nie dane osobowe; decyzja Piotra z 27.11.2026). Od 19.11.2026 asystent może też sam odczytać przez API to, co pracownik widzi w aplikacji (sekcja „Asystent odpowiada na wszystko o Grafikomacie i lokalu”). Bez klucza API (zmienna OPENROUTER_API_KEY albo ANTHROPIC_API_KEY), przy typie "inne" albo gdy odpowiedź wskazuje dzień spoza okresu, prośba trafia do menedżera bez interpretacji. Od 22.11.2026 asystent przy niepewnym dniu, osobie, zmianie lub zakresie najpierw dopytuje pracownika, najwyżej trzy razy z rzędu (decyzja Piotra z 22.11.2026; sekcja „Asystent pracownika dopytuje”); przy niskiej pewności (poniżej 0,6) i przy osobie lub zmianie spoza lokalu pyta sama aplikacja. Do menedżera trafia to, czego po ostatniej odpowiedzi nadal nie da się zapisać (wcześniej niska pewność i osoba lub zmiana spoza lokalu szły do menedżera od razu). Kierownik widzi przy niej powód: asystent był wyłączony, nie był pewny albo wystąpił błąd. Prośbę, która przyszła przy wyłączonym asystencie albo przy błędzie, kierownik może jednym przyciskiem dać asystentowi do przeczytania, gdy asystent już działa. Pracownik widzi, jak prośba została zrozumiana, i może powiedzieć "nie o to mi chodziło" (wtedy czyta ją kierownik).
j) "Wszystko bardzo ważne" (problem zgłoszony przez Piotra) jest niemożliwe z konstrukcji, w trzech miejscach:
   - Kierownik nie ma poziomów ważności. Ważność to wyłącznie miejsce na liście (zasad i poleceń o osobach), a każda pozycja ma inne miejsce: podniesienie jednej rzeczy zawsze obniża inne. Asystent nie może nadać poziomu, musi wybrać miejsce i napisać, co przez to spadnie niżej.
   - "Bez wyjątków" jest osobnym, świadomym wyborem (jedyny wyjątek ustawiony z góry to osobiste maksimum godzin z zapasem, decyzja Piotra z 15.11.2026, patrz wyżej): asystent ustawia je tylko na wyraźne "nigdy", plan pokazuje skutek na ostatnim grafiku, a od trzeciej takiej zasady aplikacja ostrzega, że mogą zostać zmiany bez obsady.
   - Pracownik: poziom nadaje LLM na podstawie powodu, nie wykrzykników, a wszystkie prośby jednej osoby w okresie dzielą wspólny budżet wagi (tyle, co jedna "bardzo ważna" i jedna "ważna"). Kto oznaczy pięć rzeczy jako bardzo ważne, rozkłada ten sam głos na pięć próśb. Tak samo oznaczenie przez kierownika wszystkich próśb jako "ważniejsza" nic nie zmienia, bo ocena jest względna.

## Logowanie i zaproszenia

- Wyłącznie kod SMS, bez haseł, Google i e-maila. Tożsamość to numer telefonu zapisany w formacie E.164 (normalizacja biblioteką phonenumbers). Kod 6 cyfr, ważny 5 minut, max 5 prób; sesja kończy się po 60 dniach bez używania Grafikomatu (sekcja „Bez wylogowania co 60 dni”).
- Numery z innych krajów (Piotr 25.11.2026: w lokalach pracują np. Ukraińcy z własnymi numerami): przy logowaniu, rejestracji i zaproszeniu jest wybór kraju przed numerem, domyślnie Polska (+48), dalej Ukraina i kilkanaście krajów, z których ludzie najczęściej przyjeżdżają do pracy, oraz „Inny kraj”. Numer wpisany z „+” albo „00” działa przy każdym wybranym kraju. Na liście osób i w pliku (CSV, XLSX, PDF) numer bez kierunkowego jest polski, chyba że kierownik wybierze nad listą inny kraj („Numery bez kierunkowego są z kraju”: Excel gubi zero, więc ukraińskie 050… przychodzi jako 50…, co wyglądałoby na polski numer); numer z innego kraju niż wybrany musi mieć „+” albo „00”. Polski numer działa jak wcześniej (każdy poprawny); zagraniczny musi być numerem komórki, bo kod przychodzi SMS-em (superadmin może w panelu dodać każdy poprawny numer, gdy prawdziwa komórka zostanie odrzucona, a kierownik potem ją zaprasza). Zapisane numery +48 się nie zmieniają.
- Kody wysyłamy tylko na numery, które mają konto albo oczekujące zaproszenie, oraz przy rejestracji nowego menedżera. Nową firmę zakłada się tylko numerem +48 (to jedyny SMS na numer, za który nikt nie ręczy; SMS za granicę kosztuje więcej i jest celem oszustw SMS); numer z innego kraju dostaje kod po zaproszeniu od kierownika albo gdy ma już konto. Limity: kilka kodów na numer na godzinę i limit na adres IP.
- Lokalnie kod wypisywany w konsoli. Prawdziwa bramka SMS za wymienialnym interfejsem: od 28.11.2026 szybkisms.pl (sekcja „Test zamknięty w Google Play i bramka SMS” na początku).
- Menedżer zaprasza pracownika po numerze telefonu: wiersz w tabeli invitations ze statusem (oczekuje / przyjęte / odrzucone / anulowane), unikalne oczekujące zaproszenie na parę (placówka, numer). SMS z zaproszeniem NIE jest wysyłany. Pracownik po zalogowaniu widzi zaproszenie: Akceptuj / Odrzuć; akceptacja w jednej transakcji. Kto ma już konto, widzi nowe zaproszenie od razu.
- Limity dokładnie: kolejny kod najwcześniej po 60 s, najwyżej 5 kodów na numer na godzinę i 20 próśb o kod z jednego adresu IP na godzinę (liczą się też prośby dla nieznanych numerów, a od 25.12.2026 nie liczą się kody, którymi ktoś się zalogował: cała załoga może wejść po kolei na jednym Wi-Fi; wszystkich razem najwyżej 100). Nowy kod unieważnia poprzedni. W bazie jest tylko skrót kodu. Od 25.12.2026 także: kody SMS na zagraniczne numery osób zaproszonych, które jeszcze się nie zalogowały, najwyżej 100 na dobę we wszystkich firmach razem (`INVITED_CODES_ABROAD_PER_DAY`, 0 = bez limitu; ktoś mógłby zaprosić setki obcych numerów, a każdy SMS płaci serwis), a usunięcie konta nie kasuje licznika próśb o kod z adresu IP.
- Nieznany numer przy logowaniu dostaje jasną odpowiedź ("Nie znamy tego numeru. Poproś kierownika o zaproszenie…"), a nie udawane wysłanie kodu: dla osób niechętnych technologii czekanie na SMS, który nie przyjdzie, jest gorsze niż ryzyko, że ktoś sprawdzi, czy numer ma konto (to ryzyko ogranicza limit na adres IP).
- Zapraszając, menedżer może od razu wpisać imię i nazwisko; trafiają na konto przy akceptacji, jeśli konto nie ma jeszcze imienia. Od 27.12.2026 zaproszony pracownik jest od razu na liście i można go ustawić przed akceptacją (sekcja „Zaproszony pracownik od razu w lokalu” na początku). Wiele osób naraz zaprasza z wklejonej listy albo pliku (sekcja „Zapraszanie wielu osób naraz” na początku); takie zaproszenie może mieć stanowiska. Pracownika zaprasza menedżer lokalu, menedżera zaprasza tylko właściciel firmy, a właściciela tylko zespół Grafikomatu (sekcja „Konto zespołu Grafikomatu do ustawiania firm” na początku). Zaproszenie pracownika tworzy profil pracownika z tym lokalem jako głównym, a akceptacja daje osobie dostęp do firmy i do tego profilu. Osoba, która już pracuje w firmie, dostaje kolejny lokal jako dodatkowy (lokal główny się nie zmienia). Kierownik lokalu dodatkowego ustawia jej stanowiska w swoim lokalu; stopień, godziny i wyłączenie z grafiku są wspólne i ustawia je kierownik lokalu głównego.
- Kierownik, który sam pracuje na zmianach, dodaje siebie do grafiku lokalu jednym przyciskiem w zakładce "Pracownicy" (bez zaproszenia); dostaje wszystkie stanowiska lokalu i może je potem zawęzić (prośba Piotra z 13.11.2026).
- Zmiana numeru telefonu: robi ją superadmin w panelu. Konto, członkostwa i historia zostają; wszystkie sesje tego konta wygasają i trzeba zalogować się nowym numerem. Zaproszenia oczekujące na stary numer menedżer wysyła ponownie. Numer osoby, która nie przyjęła jeszcze zaproszenia, poprawia sam kierownik w „Pracownicy” (od 27.12.2026). Numer z innego kraju superadmin wpisuje z kierunkowym (punkt wyżej).
- Poza kodami logowania nic nie wysyłamy SMS-em ani e-mailem. Powiadomienia tylko w aplikacji; od 26.11.2026 ten sam tekst trafia też jako push na telefon z aplikacją iOS albo Android (sekcja „Aplikacje na iPhone'a i Androida”).

## Dostęp i subskrypcja (bez płatności online, bez Stripe)

- Kody na darmową subskrypcję generuje superadmin w panelu admina Django: długość dostępu 30 albo 60 dni, maksymalna liczba użyć (domyślnie 1), opcjonalna data ważności samego kodu, notatka (np. nazwa firmy).
- Kod losowy, min. 10 znaków bez mylących znaków (0/O, 1/l), wielkość liter bez znaczenia; limit prób wpisania.
- Kod wpisuje kierownik przy zakładaniu firmy albo później w ustawieniach. Subskrypcja dotyczy całej firmy; pracownicy niczego nie wpisują.
- Tabela subscriptions niezależna od dostawcy płatności: firma, status (aktywna / wygasła), data końca, źródło ("kod", w przyszłości "stripe"). Kolejny kod przedłuża dostęp od daty końca, nie od dnia wpisania.
- Pasek u góry panelu kierownika: 7 dni przed końcem dostępu z kodu, a okresu próbnego dopiero 2 dni przed końcem (Piotr, 26.11.2026: wcześniej okres próbny był na pasku przez cały czas; dla kodu zostaje 7 dni, bo nowy kod ktoś musi przygotować i przesłać). Do tego czasu stan dostępu i liczbę dni widać tylko na ekranie „Dostęp”. Po wygaśnięciu tryb tylko do odczytu: grafik widoczny, bez edycji i generowania. Danych nie usuwamy.
- Firma założona bez kodu dostaje 30 dni okresu próbnego z pełnym dostępem (decyzja Piotra z 12.11.2026; 13.11.2026 wydłużone z 14 do 30 dni, żeby zmieścił się pełny miesięczny cykl: dyspozycje, termin, ułożenie, publikacja). Okres próbny dostaje tylko pierwsza firma zakładana przez daną osobę (zespół Grafikomatu: każda, bo zakłada je dla innych). Po okresie próbnym firma jest tylko do odczytu, dopóki kierownik nie wpisze kodu; kod wpisany w okresie próbnym dolicza swoje dni do końca okresu próbnego, więc nic nie przepada.
- W trybie tylko do odczytu każda zmiana danych firmy jest odrzucana (HTTP 402 z komunikatem po polsku); wyjątki: wpisanie kodu, akceptacja umowy powierzenia danych (od 25.12.2026), odpowiedź zaproszonej osoby na zaproszenie oraz oznaczenie i usunięcie własnych powiadomień (pracownik nadal widzi grafik i powiadomienia; oddawać ani brać zmian nie można).
- Limit prób wpisania kodu: 5 błędnych na konto i 20 na adres IP w ciągu godziny. Kod ma 12 znaków, pokazywany w grupach po 4 (ABCD-EFGH-JKMN); spacje i myślniki nie mają znaczenia. Jeden kod można użyć w danej firmie tylko raz. Kody widać w całości tylko raz, zaraz po wygenerowaniu; w bazie jest skrót i pierwsze 4 znaki.
- Układanie grafiku nie ma limitu na firmę ani na miesiąc (Piotr, 22.11.2026: najpierw domyślnie wyłączony, tego samego dnia „w ogóle usuń ten limit”; wcześniej roboczo 30 na miesiąc). Aplikacja nie liczy ułożeń i nie pokazuje ich kierownikowi; superadmin widzi liczbę układań i minuty solvera w zestawieniu kosztów (z `GenerationRun`).

## Stos

- Backend w całości w Pythonie: Django + Django Ninja (OpenAPI), PostgreSQL, migracje Django, sesje Django + własny moduł logowania kodem SMS.
- Kolejka: Procrastinate na Postgresie (bez Redisa i RabbitMQ), osobny proces worker z tego samego kodu. Zapis danych i dodanie zadania do kolejki w jednej transakcji.
- Frontend w TypeScripcie, bez Next.js: React + Vite (SPA), TanStack Router + TanStack Query, Tailwind + shadcn/ui, React Hook Form + Zod, dnd-kit. Klient API generowany z OpenAPI (orval).
- Aplikacje iOS i Android: od 27.11.2026 natywna aplikacja we Flutterze (`mobile/`, Dart), klient API generowany z tego samego OpenAPI. Push przez APNs i Firebase Cloud Messaging wysyła worker.
- Docker Compose: Django, worker, Postgres, Caddy. Caddy serwuje frontend i przekazuje /api do Django pod jedną domeną. Na razie uruchamiane lokalnie; wdrożenie na jeden serwer VPS ma być później jednym krokiem.

## UX i wygląd

- Zanim powstanie pierwszy ekran, przygotuj plik z kierunkiem wizualnym i tokenami (kolory, typografia, odstępy, promienie, rozmiary dotyku) i zaczekaj na moją akceptację. Zaakceptowany 12.11.2026 kierunek "kartka z zaplecza": spokojne chłodne tło jak papier, jeden niebieski akcent jak z długopisu, kratka tylko tam, gdzie się zaznacza, najbliższa zmiana jak kartka z kalendarza zdzieraka; krój Atkinson Hyperlegible Next. Tokeny: `frontend/src/styles/tokens.css`. Wszystkie ekrany korzystają wyłącznie z tych tokenów. Komponenty shadcn/ui są ostylowane tokenami, nie zostają w wyglądzie domyślnym.
- Strona ma w karcie przeglądarki, w zakładkach i na skrócie na ekranie telefonu ten sam znak co aplikacja (Piotr,
  1.12.2026: „mógłbyś tutaj dodać jakieś logo?”). W karcie to ta sama kartka narysowana na siatce 16 pikseli, żeby
  linie były ostre w małym rozmiarze.
- Bez generycznego wyglądu: żadnych fioletowych gradientów, szklanych efektów, emoji jako ikon, kart w kartach ani pulpitu pełnego kafelków ze statystykami. Jeden kolor akcentu, krój pisma z charakterem i dobrą czytelnością polskich znaków, spokojne tło.
- Pracownik ma dwa ekrany: "Mój grafik" i "Kiedy mogę". Elementy dotykowe min. 44 px na ekranie dotykowym (36 px przy myszce; zmniejszone 18.11.2026 na prośbę Piotra, wcześniej 48 px), tekst podstawowy 16 px (wcześniej 18 px; treść, główne przyciski, nawigacja i nagłówek; 14 px tylko dla podpisów pomocniczych pod tytułem lub przyciskiem oraz etykiet czterech stanów w pasku pędzla, które muszą się zmieścić obok siebie na telefonie 360 px; 13 px tylko dla nazw dni tygodnia nad kalendarzem, etykiet tygodni i godzin w kafelku dnia, które widać też w pełnym rozmiarze w liście „Dni z godzinami”), wysoki kontrast, zwykłe słowa, brak ukrytych gestów, każdą pomyłkę da się poprawić od ręki (dzień zmienia się jednym stuknięciem, bez osobnego przycisku "Cofnij"), natychmiastowa reakcja na dotknięcie.
- Stany dyspozycyjności odróżnia nie tylko kolor, ale też ikona lub wzór i podpis.
- Przycisk od tekstu odróżnia kształt, a nie tylko kolor: przycisk to wypukłe pudełko w ramce, link jest podkreślony, a niebieski jest tylko dla tego, co da się stuknąć (sekcja „Przyciski odróżnione od tekstu”, 25.12.2026).
- Każdy ekran ma zaprojektowany stan pusty, stan ładowania i stan błędu, z tekstami w ludzkim języku.
- Dane przykładowe i teksty mają być prawdziwe: polskie imiona, realne godziny zmian, realne stanowiska.
- Po każdym etapie z ekranami dołącz do pull requesta zrzuty ekranu w szerokości telefonu i komputera.

## Dane przykładowe

Firma z 4 piekarniami w jednej grupie i jednym menedżerem, 15-25 pracowników na lokal, dyspozycyjność na kolejny miesiąc, 20-30 próśb tekstem i kilka zasad menedżera, w tym sprzeczne ze sobą. Druga, osobna firma do sprawdzenia izolacji danych.

## Poza pierwszą wersją

Trzy warianty grafiku, zamiany zmian proponowane przez pracowników, wnioski urlopowe, zadania na zmianie, koszt pracy w układaniu grafiku (wypłata z godzin jest od 22.11.2026), dodatek za święto, rejestracja czasu pracy (poza zgłaszaniem innych godzin zmiany, od 20.11.2026), miesięczne zestawienie przepracowanych godzin zleceniobiorców, płatności, aplikacje iOS i Android, wysyłka SMS przez bramkę.

## Sposób pracy

1. Najpierw krótki plan do mojej akceptacji: architektura, modele danych, lista endpointów, lista ekranów i podział na etapy.
2. Etapy, każdy jako osobny pull request z testami:
   1) szkielet repozytorium, Docker Compose, CLAUDE.md, docs/spec.md;
   2) modele danych, izolacja firm, dane przykładowe;
   3) logowanie kodem SMS, zaproszenia, kody subskrypcji;
   4) walidator z testami przypadków granicznych;
   5) generator w workerze z testami;
   6) kierunek wizualny i tokeny, potem ekrany pracownika;
   7) ekrany menedżera: ustawienia lokalu, dyspozycje, zasady;
   8) generowanie, ocena, wyjaśnienia, ręczna edycja, publikacja;
   9) oddawanie zmiany i powiadomienia w aplikacji;
   10) interpretacja próśb przez LLM.
3. Testy obowiązkowe: walidator twardych reguł i zasad czasu pracy z katalogu (odpoczynek, godziny w ciągu dnia, wolne w tygodniu); generator nie łamie twardych reguł; limit czasu działa; stabilność przy ponownym generowaniu; izolacja firm; logowanie i limity kodów; kody subskrypcji.
4. Na końcu README z instrukcją uruchomienia i listą uproszczeń prototypu.

Jeśli coś jest niejasne, przyjmij rozsądne założenie, zapisz je i kontynuuj.
