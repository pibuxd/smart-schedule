import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { CardTitle } from '../../components/ui/heading'
import { LegalList, LegalPage, LegalSection } from './LegalPage'
import { agreementDate, DATA_AGREEMENT_VERSION, OPERATOR } from './operator'
import { STANDARD_CLAUSES, type ClausePart } from './standard-clauses'

const linkClass = 'font-semibold text-accent underline underline-offset-4'
const DECISION_URL = 'https://eur-lex.europa.eu/legal-content/PL/TXT/?uri=CELEX:32021D0915'

/**
 * "Umowa powierzenia przetwarzania danych" (`/umowa-powierzenia`, docs/plan.md section 66): what a company accepts so
 * that Grafikomat may keep its people's data (GDPR art. 28). Our short terms, the Commission's clauses word for word,
 * four annexes. It is a contract: every sentence has to be true about the app and the server today, and any change of
 * the text needs a new `DATA_AGREEMENT_VERSION` (a test keeps the fingerprint of the text).
 */
export function DataAgreement() {
  const version = agreementDate(DATA_AGREEMENT_VERSION)
  return (
    <LegalPage title="Umowa powierzenia przetwarzania danych" dateLabel="Wersja z" date={version}>
      <p className="m-0">
        Firma wpisuje do Grafikomatu dane swoich ludzi i to ona za nie odpowiada. My przechowujemy te dane i układamy z
        nich grafik na jej zlecenie. RODO (art. 28) wymaga na to umowy. To jest ta umowa: najpierw krótkie ustalenia,
        potem standardowe klauzule Komisji Europejskiej i cztery załączniki.
      </p>

      <LegalSection id="strony" title="1. Strony">
        <LegalList>
          <li>
            <strong>Firma</strong>: przedsiębiorca, w którego imieniu właściciel zaakceptował umowę. W klauzulach to
            „administrator”.
          </li>
          <li>
            <strong>My</strong>: {OPERATOR.name}, {OPERATOR.address}, <Email />, prowadzi Grafikomat. W klauzulach to „podmiot
            przetwarzający”.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="zawarcie" title="2. Jak zawiera się umowę">
        <LegalList>
          <li>
            Umowę akceptuje właściciel firmy w Grafikomacie: na ekranie „Załóż firmę” albo w panelu kierownika.
            Akceptując, potwierdza, że może ją zawrzeć w imieniu firmy.
          </li>
          <li>
            To forma elektroniczna (art. 28 ust. 9 RODO). Zastępuje podpisy w załączniku I. Zapisujemy nazwę firmy, imię i
            nazwisko osoby, która zaakceptowała umowę, czas i wersję. Właściciel widzi je w panelu kierownika, w
            „Dostęp”.
          </li>
          <li>
            Umowa obowiązuje od akceptacji, dopóki mamy dane firmy. Obejmuje też dane wpisane wcześniej, także przez zespół
            Grafikomatu na prośbę firmy. Jest bezpłatna.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="polecenia" title="3. Co firma nam poleca">
        <p className="m-0">
          Poleceniem jest to, co firma ustawia i klika w Grafikomacie, oraz to, co właściciel napisze na <Email />. Zawierając
          umowę, firma od razu poleca nam:
        </p>
        <LegalList>
          <li>
            pokazywać ludziom ich dane, grafik i to, z kim pracują, oraz pozwalać im samym poprawiać imię, nazwisko i numer
            konta do wypłaty;
          </li>
          <li>
            pozwalać każdemu samemu usunąć konto. Zmiany i godziny zostają wtedy w grafikach firmy pod nazwą „Osoba
            usunięta”, a reszta danych tej osoby znika (
            <Link to="/usuwanie-konta" className={linkClass}>
              co znika, a co zostaje
            </Link>
            );
          </li>
          <li>
            korzystać z podmiotów z załącznika IV, także gdy przetwarzają dane poza Europejskim Obszarem Gospodarczym, na
            podstawie wskazanej przy każdym z nich;
          </li>
          <li>
            dać zespołowi Grafikomatu dostęp do danych firmy, gdy trzeba ją ustawić, pomóc jej albo naprawić błąd. Zespołu nie
            widać na liście ludzi, ale zmiany, które zrobi w grafiku i godzinach, są w historii podpisane „Zespół
            Grafikomatu”.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="firma" title="4. Za co odpowiada firma">
        <LegalList>
          <li>Ma podstawę prawną, żeby używać tych danych, i mówi o tym swoim ludziom (art. 13 i 14 RODO).</li>
          <li>
            Wpisuje tylko to, co jest potrzebne do grafiku i rozliczeń. Nie wpisuje numerów PESEL, informacji o zdrowiu ani
            powodów nieobecności.
          </li>
          <li>Daje dostęp tylko osobom, które powinny go mieć, i odbiera go, gdy przestają u niej pracować.</li>
          <li>
            Sprawdza i publikuje grafik. Program tylko go proponuje, a decyzję zawsze podejmuje kierownik.
          </li>
          <li>
            Prowadzi własną ewidencję czasu pracy i dokumentację płacową. Grafikomat ich nie zastępuje.
          </li>
          <li>Decyduje, czy potrzebuje oceny skutków dla ochrony danych. Pomożemy jej opisem tego, jak działa Grafikomat.</li>
        </LegalList>
      </LegalSection>

      <LegalSection id="terminy" title="5. Terminy">
        <LegalList>
          <li>
            <strong>Prośba osoby o jej dane</strong>, która trafi do nas: przekażemy ją firmie najpóźniej w ciągu 3 dni
            roboczych.
          </li>
          <li>
            <strong>Naruszenie ochrony danych</strong>: zawiadomimy właściciela niezwłocznie, najpóźniej 48 godzin po tym, jak
            się o nim dowiemy, na numer telefonu z jego konta.
          </li>
          <li>
            <strong>Nowy podmiot w załączniku IV</strong>: zawiadomimy właściciela co najmniej 14 dni wcześniej w panelu
            kierownika albo SMS-em. W tym czasie firma może się sprzeciwić. Jeśli nie znajdziemy rozwiązania bez tego podmiotu,
            może zakończyć umowę, zanim zaczniemy z niego korzystać.
          </li>
          <li>
            <strong>Audyt</strong>: na pytania odpowiadamy i pokazujemy dokumenty bez zbędnej zwłoki. Kontrolę na miejscu
            umawiamy z wyprzedzeniem 14 dni, zwykle nie częściej niż raz w roku. Można ją zrobić od razu, gdy doszło do
            naruszenia, coś wskazuje, że nie dotrzymujemy umowy, albo wymaga tego urząd. Każda strona płaci za siebie.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="koniec" title="6. Koniec umowy">
        <LegalList>
          <li>
            Firma może zakończyć umowę w każdej chwili. Właściciel pisze na <Email />, czy mamy dane usunąć, czy najpierw je
            wydać. Zanim to zrobimy, potwierdzimy prośbę pod numerem telefonu z jego konta.
          </li>
          <li>
            W ciągu 30 dni wydajemy dane w pliku (gdy firma o to prosi), usuwamy je i potwierdzamy to na piśmie. Z kopii
            zapasowych znikają same, najdłużej 3 tygodnie później. Do tego czasu są tak samo chronione.
          </li>
          <li>
            Samo wygaśnięcie płatnego dostępu albo okresu próbnego nie kończy umowy. Dane zostają do odczytu, dopóki firma nie
            poleci ich usunąć.
          </li>
          <li>
            Gdybyśmy zamykali Grafikomat, zawiadomimy właściciela co najmniej 30 dni wcześniej, żeby firma zdążyła zabrać
            dane.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="zasady" title="7. Pozostałe zasady">
        <LegalList>
          <li>
            Poniższe klauzule pochodzą z{' '}
            <a className={linkClass} href={DECISION_URL}>
              decyzji wykonawczej Komisji (UE) 2021/915
            </a>{' '}
            (Dz.U. L 199 z 7.6.2021). Wybraliśmy w nich tylko dozwolone opcje. Gdy nasze ustalenia się z nimi różnią, ważniejsze
            są klauzule.
          </li>
          <li>
            Każda strona odpowiada na zasadach RODO i prawa polskiego. Ta umowa niczego w tym nie ogranicza ani nie wyłącza.
          </li>
          <li>
            Nowa wersja umowy pojawi się na tej stronie z nową datą, a właściciel dostanie w panelu kierownika prośbę o jej
            akceptację. Do tego czasu obowiązuje poprzednia wersja.
          </li>
          <li>
            Gdy założymy spółkę, która przejmie Grafikomat, zawiadomimy o niej tak jak o nowym podmiocie w załączniku IV i
            poprosimy właściciela o akceptację umowy z tą spółką. Do tego czasu stroną tej umowy jest nadal {OPERATOR.name}, a
            spółka pracuje na nasze zlecenie, na tych samych zasadach.
          </li>
          <li>
            Umowa nie obejmuje samych kont: logowania, numeru telefonu do logowania i ochrony przed nadużyciami. Za te dane
            odpowiadamy my, a opisuje je{' '}
            <Link to="/prywatnosc" className={linkClass}>
              polityka prywatności
            </Link>
            .
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="klauzule" title="Standardowe klauzule umowne">
        {STANDARD_CLAUSES.map((section) => (
          <div key={section.title} className="grid gap-3">
            <CardTitle as="h3" className="mt-2 break-after-avoid">
              {section.name ? `${section.title}. ${section.name}` : section.title}
            </CardTitle>
            {section.clauses.map((clause) => (
              <div key={clause.title} className="grid gap-2">
                <h4 className="m-0 mt-1 break-after-avoid text-base font-semibold">
                  {clause.title}. {clause.name}
                </h4>
                {clause.parts.map((part, index) => (
                  <ClauseText key={index} part={part} />
                ))}
              </div>
            ))}
          </div>
        ))}
      </LegalSection>

      <LegalSection id="zalacznik-1" title="Załącznik I. Wykaz stron">
        <p className="m-0">
          <strong>Administrator</strong>
        </p>
        <LegalList>
          <li>Nazwa: zapisana przy akceptacji umowy.</li>
          <li>Adres: adresy lokali, które firma wpisała w Grafikomacie.</li>
          <li>
            Osoba do kontaktów: właściciel, który zaakceptował umowę (imię i nazwisko zapisane przy akceptacji, numer telefonu z
            jego konta).
          </li>
          <li>Inspektor ochrony danych: jeśli firma go wyznaczyła, podaje nam jego dane na <Email />.</li>
          <li>Podpis i data: zapis akceptacji.</li>
        </LegalList>
        <p className="m-0">
          <strong>Podmiot przetwarzający</strong>
        </p>
        <LegalList>
          <li>
            {OPERATOR.name}, {OPERATOR.address}.
          </li>
          <li>
            Osoba do kontaktów: {OPERATOR.name}, <Email />. Inspektora ochrony danych nie wyznaczyliśmy.
          </li>
          <li>Podpis i data: opublikowanie tej wersji, {version}.</li>
        </LegalList>
      </LegalSection>

      <LegalSection id="zalacznik-2" title="Załącznik II. Opis przetwarzania">
        <LegalList>
          <li>
            <strong>Czyje dane</strong>: ludzi pracujących w firmie na dowolnej umowie, jej kierowników i właścicieli oraz osób
            zaproszonych do pracy w Grafikomacie.
          </li>
          <li>
            <strong>Jakie dane</strong>: imię i nazwisko, numer telefonu, numer konta do wypłaty (nieobowiązkowy); lokale,
            stanowiska, doświadczenie, docelowa i najwyższa liczba godzin; dyspozycje („Kiedy mogę”), prośby i wiadomości do
            asystenta, polecenia kierownika o ludziach; grafik i jego historia, oddawane i brane zmiany; przepracowane godziny,
            stawki, dodatki i wypłaty brutto; powiadomienia.
          </li>
          <li>
            <strong>Dane wrażliwe</strong>: nie prosimy o nie i nie mamy na nie osobnych pól, a firma ich nie wpisuje. Gdyby ktoś
            mimo to napisał o swoim zdrowiu w prośbie do grafiku, zobaczą ją tylko jej autor, kierownicy jego lokali, właściciel i
            zespół Grafikomatu, a model AI przeczyta ją na zasadach z załącznika IV.
          </li>
          <li>
            <strong>Co robimy z danymi</strong>: przechowujemy je, porządkujemy i pokazujemy uprawnionym osobom, układamy propozycje
            grafiku programem na naszym serwerze, liczymy godziny i wypłaty, wysyłamy powiadomienia, odczytujemy wiadomości do
            asystenta modelem językowym AI, robimy kopie zapasowe, wydajemy i usuwamy dane.
          </li>
          <li>
            <strong>Po co</strong>: żeby firma mogła zbierać dyspozycje, układać i publikować grafiki, zmieniać je i rozliczać
            godziny. Nie używamy tych danych do niczego innego: nie sprzedajemy ich, nie robimy z nich reklam ani nie uczymy na
            nich modeli AI.
          </li>
          <li>
            <strong>Jak długo</strong>: przez czas trwania umowy, aż do usunięcia danych według punktu 6. Podmioty z załącznika IV
            przetwarzają dane w zakresie, który tam opisujemy, dopóki z nich korzystamy.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="zalacznik-3" title="Załącznik III. Zabezpieczenia i pomoc dla firmy">
        <LegalList>
          <li>
            <strong>Przesyłanie danych</strong>: strona i aplikacje łączą się z serwerem tylko szyfrowanym połączeniem (HTTPS, z
            nagłówkiem HSTS). Serwerem zarządzamy przez szyfrowane połączenie SSH.
          </li>
          <li>
            <strong>Logowanie</strong>: jednorazowy kod SMS, ważny 5 minut i najwyżej na 5 prób, z limitami na numer telefonu i adres
            IP. Kod trzymamy tylko jako skrót. Kto nie używa Grafikomatu przez 60 dni, loguje się od nowa.
          </li>
          <li>
            <strong>Oddzielenie firm</strong>: każda firma widzi tylko swoje dane. Pilnuje tego wspólny mechanizm w programie i testy
            automatyczne, które próbują sięgnąć po dane innej firmy.
          </li>
          <li>
            <strong>Role</strong>: pracownik widzi swoje dane i grafik swoich lokali, kierownik dane swoich lokali, właściciel całą
            firmę. Numer konta do wypłaty widzą tylko ta osoba, jej kierownicy i zespół Grafikomatu.
          </li>
          <li>
            <strong>Nasz dostęp</strong>: do serwera, bazy, panelu administracyjnego i kont „Zespół Grafikomatu” mamy dostęp tylko my i
            osoby z naszym pisemnym upoważnieniem, zobowiązane do zachowania poufności. Baza danych nie jest dostępna z internetu.
          </li>
          <li>
            <strong>Kopie zapasowe</strong>: pełna kopia bazy co noc, przechowywana około dwóch tygodni, i opisana procedura
            odtwarzania. Kopie leżą na serwerze Grafikomatu. Kopię, która trafia poza ten serwer, zawsze szyfrujemy przed
            wysłaniem, a klucz do odczytu mamy tylko my.
          </li>
          <li>
            <strong>Asystent AI</strong>: z danych, które program podaje modelowi, usuwa numery telefonów i kont, a rozpoznane numery
            w wiadomościach i plikach zasłania. Treść pliku z listą ludzi usuwa po odczytaniu.
          </li>
          <li>
            <strong>Mniej danych i na krócej</strong>: nie zbieramy numerów PESEL ani adresów, nie mamy reklam ani narzędzi do śledzenia.
            Kody logowania i zakończone sesje usuwamy co noc.
          </li>
          <li>
            <strong>Zmiany i błędy</strong>: grafik ma historię, z której wynika, kto i kiedy coś w nim zmienił. Serwer prowadzi
            dzienniki techniczne. Zmiany w programie sprawdzamy testami automatycznymi.
          </li>
          <li>
            <strong>Serwerownia</strong>: za bezpieczeństwo fizyczne odpowiada dostawca serwera z załącznika IV. Certyfikatów (np. ISO
            27001) nie mamy.
          </li>
        </LegalList>
        <p className="m-0">
          <strong>Jak pomagamy firmie</strong> (klauzule 8 i 9):
        </p>
        <LegalList>
          <li>
            Firma sama poprawia większość danych, usuwa ludzi z lokali i pobiera godziny do pliku CSV. Resztę danych osoby albo firmy
            wydajemy, poprawiamy i usuwamy na jej prośbę.
          </li>
          <li>
            Przy naruszeniu piszemy, co się stało i kiedy, czyich i jakich danych dotyczy, jakie mogą być skutki, co zrobiliśmy i co
            radzimy zrobić firmie oraz z kim się kontaktować. Czego nie wiemy od razu, dosyłamy.
          </li>
          <li>Do oceny skutków i na pytania urzędu przekazujemy opis działania Grafikomatu, zabezpieczeń i podmiotów.</li>
        </LegalList>
      </LegalSection>

      <LegalSection id="zalacznik-4" title="Załącznik IV. Podmioty podprzetwarzające">
        <LegalList>
          <li>
            <strong>awHost Andrzej Erenc</strong>, ul. Michała Ossowskiego 28A/13, 40-843 Katowice, NIP 6342761484, biuro@awhost.pl.
            Serwer, na którym działa Grafikomat, jego baza danych i kopie. Wszystkie dane z załącznika II. Miejsce: Europejski Obszar
            Gospodarczy.
          </li>
          <li>
            <strong>OpenRouter, Inc.</strong>, 169 Madison Ave #2404, New York, NY 10016, USA, openrouter.ai, i dostawcy modeli
            językowych, do których kieruje zapytania (lista: openrouter.ai/providers). Odczytanie wiadomości do asystenta: jej treść,
            kilka poprzednich wiadomości i dane z Grafikomatu potrzebne do odpowiedzi. Dopuszczamy tylko dostawców, którzy nie
            uczą na tych treściach modeli i nie przechowują ich po odpowiedzi, chyba że zatrzymać je każe prawo. Gdy nikt nie pisze do
            asystenta, nic tam nie trafia. Miejsce: USA i inne kraje, także poza Europejskim Obszarem Gospodarczym, na podstawie
            standardowych klauzul umownych Komisji (decyzja 2021/914).
          </li>
          <li>
            <strong>Google LLC</strong>, 1600 Amphitheatre Parkway, Mountain View, CA 94043, USA, i spółki z grupy Google. Powiadomienia
            na telefonach z Androidem: treść powiadomienia i identyfikator telefonu. Miejsce: także poza Europejskim Obszarem
            Gospodarczym, na podstawie decyzji o odpowiednim stopniu ochrony (Ramy ochrony danych UE–USA) albo standardowych klauzul
            umownych.
          </li>
          <li>
            <strong>Cloudflare, Inc.</strong>, 101 Townsend St, San Francisco, CA 94107, USA. Zaszyfrowane kopie zapasowe bazy, przechowywane
            w Unii Europejskiej. Korzystamy z niej dopiero od dnia, w którym uruchomimy kopie poza serwerem. Podstawa, gdyby
            dane trafiły do USA: Ramy ochrony danych UE–USA albo standardowe klauzule umowne.
          </li>
        </LegalList>
        <p className="m-0">
          Są jeszcze dwaj odbiorcy, którzy nie przetwarzają danych na zlecenie firmy. Bramka SMS szybkisms.pl wysyła kody
          logowania do kont, za które odpowiadamy my. Apple dostarcza powiadomienia na iPhone'y jako część systemu telefonu, na własnych zasadach; każdy może je
          wyłączyć w telefonie.
        </p>
      </LegalSection>
    </LegalPage>
  )
}

function Email() {
  return (
    <a className={linkClass} href={`mailto:${OPERATOR.email}`}>
      {OPERATOR.email}
    </a>
  )
}

function ClauseText({ part }: { part: ClausePart }): ReactNode {
  if (part.heading) return <h5 className="m-0 mt-1 break-after-avoid text-base font-semibold text-ink-muted">{part.heading}</h5>
  if (!part.mark) return <p className="m-0 break-inside-avoid">{part.text}</p>
  return (
    <div className="flex break-inside-avoid gap-2">
      <span className="shrink-0">{part.mark}</span>
      <div className="grid gap-2">
        <span>{part.text}</span>
        {part.points?.map((point) => (
          <div key={point.mark} className="flex gap-2">
            <span className="shrink-0">{point.mark}</span>
            <span>{point.text}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
