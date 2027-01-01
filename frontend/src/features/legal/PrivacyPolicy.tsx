import { Link } from '@tanstack/react-router'

import { LegalList, LegalPage, LegalSection } from './LegalPage'
import { OPERATOR, POLICY_DATE } from './operator'

const linkClass = 'font-semibold text-accent underline underline-offset-4'

/**
 * "Polityka prywatności" (`/prywatnosc`): what Grafikomat keeps about people, why, who else gets it (the AI assistant
 * among them, Apple 5.1.2(i)) and how to use one's rights. Public: App Store Connect, Google Play and the apps link to
 * it (docs/spec.md, "Wydanie w sklepach"). Keep it in step with docs/mobile.md, "Prywatność".
 */
export function PrivacyPolicy() {
  return (
    <LegalPage title="Polityka prywatności" date={POLICY_DATE}>
      <p className="m-0">
        Grafikomat to strona i aplikacja na telefon do układania grafików pracy w lokalach (piekarnie, kawiarnie,
        restauracje, hotele). Tu piszemy, jakie dane o Tobie mamy, po co, komu je przekazujemy i jak możesz je
        sprawdzić albo usunąć.
      </p>

      <LegalSection id="kto" title="Kto odpowiada za Twoje dane">
        <p className="m-0">
          Grafikomat prowadzi {OPERATOR.name}, {OPERATOR.address}. Napisz na{' '}
          <a className={linkClass} href={`mailto:${OPERATOR.email}`}>
            {OPERATOR.email}
          </a>{' '}
          w każdej sprawie dotyczącej danych.
        </p>
        <LegalList>
          <li>
            Za Twoje konto (numer telefonu, logowanie, imię i nazwisko) i za działanie Grafikomatu odpowiadamy my. Jesteśmy
            wtedy administratorem danych.
          </li>
          <li>
            Grafik, dyspozycje, prośby, godziny, stawki i wypłaty w firmie, w której pracujesz, wpisuje i zarządza nimi
            ta firma. W tych sprawach administratorem jest Twój pracodawca (albo zleceniodawca), a my przetwarzamy dane
            na jego zlecenie, na podstawie{' '}
            <Link to="/umowa-powierzenia" className={linkClass}>
              umowy powierzenia danych
            </Link>
            . O swoje dane w firmie możesz pytać ją albo nas: przekażemy prośbę dalej.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="dane" title="Jakie dane mamy i po co">
        <LegalList>
          <li>
            <strong>Numer telefonu</strong>: logowanie kodem SMS i zaproszenia do pracy. Kody logowania przechowujemy
            tylko jako skrót i usuwamy po dobie.
          </li>
          <li>
            <strong>Imię i nazwisko</strong>: żeby kierownik i współpracownicy wiedzieli, kto jest na zmianie.
          </li>
          <li>
            <strong>Numer konta do wypłaty</strong> (nieobowiązkowy): widzą go tylko Twoi kierownicy i administrator
            Grafikomatu.
          </li>
          <li>
            <strong>Praca w firmie</strong>: lokale, stanowiska, doświadczenie, grafik, dyspozycje („Kiedy mogę”),
            prośby, oddawane i brane zmiany, godziny pracy, stawki i wypłaty brutto, powiadomienia.
          </li>
          <li>
            <strong>Akceptacja umowy powierzenia</strong> (tylko właściciel firmy): Twoje imię i nazwisko, data i nazwa
            firmy, jako dowód, że umowa została zawarta.
          </li>
          <li>
            <strong>Wiadomości do asystenta</strong> i jego odpowiedzi (niżej, „Asystent AI”).
          </li>
          <li>
            <strong>Telefon z aplikacją</strong>: identyfikator do powiadomień push (od Apple albo Google), rodzaj
            telefonu (iPhone albo Android) i klucz sesji, żeby nie logować się przy każdym otwarciu.
          </li>
          <li>
            <strong>Dane techniczne</strong>: adres IP przy logowaniu i w dziennikach serwera, do ochrony przed
            nadużyciami (limity prób) i szukania błędów.
          </li>
        </LegalList>
        <p className="m-0">
          Nie mamy reklam, analityki ani śledzenia. Nie sprzedajemy danych i nie używamy ich do niczego poza działaniem
          Grafikomatu. Aplikacja nie czyta Twoich SMS-ów, kontaktów, lokalizacji ani zdjęć. Na Androidzie kod z SMS-a
          wpisuje się sam tylko wtedy, gdy na to pozwolisz w okienku systemu.
        </p>
      </LegalSection>

      <LegalSection id="asystent" title="Asystent AI">
        <p className="m-0">
          Asystent to model językowy AI zewnętrznej firmy. Odpowiada na pytania o grafik i zamienia prośby na ustawienia
          grafiku. Grafik układa nasz program na naszym serwerze, nie model AI.
        </p>
        <LegalList>
          <li>
            Gdy piszesz do asystenta, model dostaje Twoją wiadomość, kilka poprzednich wiadomości z tej rozmowy i dane
            potrzebne do odpowiedzi, takie same jak widzisz w Grafikomacie. U pracownika: jego grafik, godziny, wypłata,
            dyspozycje, prośby i powiadomienia oraz imiona i nazwiska osób z jego lokali. U kierownika: dane jego lokali
            (grafik, dyspozycje i prośby pracowników, godziny, stawki, imiona i nazwiska).
          </li>
          <li>Pola telefonu i rachunku pomijamy. W treści wiadomości, plików i wynikach odczytu maskujemy rozpoznane numery. Nie wpisuj dodatkowych danych kontaktowych ani bankowych do czatu.</li>
          <li>
            Wiadomości idą przez OpenRouter, Inc. do dostawcy modelu, którego wybieramy. Dopuszczamy tylko
            dostawców, którzy nie zapisują treści zapytań i nie uczą na nich modeli.
          </li>
          <li>
            Aplikacja na telefon pyta o zgodę przed pierwszą wiadomością do asystenta. Zgodę wycofasz w „Twoje dane”.
            Bez asystenta dyspozycje zaznaczysz w „Kiedy mogę”, a grafik zobaczysz jak dotąd.
          </li>
          <li>
            Przy każdej wiadomości, którą przeczytał model, zapisujemy koszt jej obsługi, bez treści.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="odbiorcy" title="Komu przekazujemy dane">
        <p className="m-0">Tylko firmom, które pomagają nam prowadzić Grafikomat, i tylko tyle, ile potrzebują:</p>
        <LegalList>
          <li>dostawca serwera, na którym działa Grafikomat i jego baza danych;</li>
          <li>
            Cloudflare, Inc.: zaszyfrowane kopie zapasowe bazy, przechowywane w Unii Europejskiej. Klucz do ich odczytania
            mamy tylko my;
          </li>
          <li>bramka SMS szybkisms.pl: numer telefonu i treść SMS-a z kodem logowania;</li>
          <li>
            Apple (iPhone) i Google (Android): treść powiadomień push, czyli to samo, co widzisz w „Powiadomieniach”, bez
            numeru konta do wypłaty;
          </li>
          <li>OpenRouter i dostawcy modeli AI (wyżej, „Asystent AI”).</li>
        </LegalList>
        <p className="m-0">
          Część z tych firm może przetwarzać dane także poza Europejskim Obszarem Gospodarczym. Wtedy przekazujemy je
          na podstawie standardowych klauzul umownych Komisji Europejskiej albo decyzji o odpowiednim stopniu ochrony.
          Dane dostaje też Twój pracodawca: to on prowadzi grafik.
        </p>
      </LegalSection>

      <LegalSection id="podstawy" title="Na jakiej podstawie">
        <LegalList>
          <li>konto i działanie Grafikomatu: umowa o korzystanie z usługi (art. 6 ust. 1 lit. b RODO);</li>
          <li>
            dane w firmie: umowa z Twoim pracodawcą o powierzenie przetwarzania (art. 28 RODO); podstawę wybiera
            pracodawca;
          </li>
          <li>ochrona przed nadużyciami, bezpieczeństwo i dowód zawarcia umowy powierzenia: nasz prawnie uzasadniony interes (art. 6 ust. 1 lit. f RODO);</li>
          <li>
            asystent AI: umowa o korzystanie z usługi (art. 6 ust. 1 lit. b RODO); w aplikacji na telefon asystent
            działa dopiero po Twojej zgodzie, którą możesz wycofać w każdej chwili.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="jak-dlugo" title="Jak długo">
        <LegalList>
          <li>Dane konta: dopóki masz konto.</li>
          <li>
            Grafik i godziny: dopóki firma korzysta z Grafikomatu, bo są jej potrzebne do rozliczeń. Gdy usuniesz konto,
            przy Twoich zmianach zostaje „Osoba usunięta”.
          </li>
          <li>
            Historia zmian w firmie (kto i kiedy zmienił zasady, stawki, grafik i role, a także co i kogo usunął): tak
            długo jak grafik i godziny. Gdy usuniesz konto, Twoje imię i nazwisko znikają też stąd.
          </li>
          <li>
            Rozmowa z asystentem: 180 dni. Prośby i ustalenia, które z niej powstały, zostają tak długo jak grafik, a przy
            prośbie także pytania asystenta o nią. Gdy usuniesz konto, rozmowa znika od razu.
          </li>
          <li>Kody logowania: do doby. Kopie zapasowe bazy: najdłużej 14 dni.</li>
          <li>
            To, co kierownik usunie w panelu, na przykład grafik, okres z prośbami albo osobę z listy lokalu razem z jej
            dyspozycjami i prośbami, czeka jeszcze 24 godziny, żeby dało się to przywrócić. Potem znika. Gdy usuniesz
            konto, Twoje prośby i dyspozycje znikają stamtąd od razu.
          </li>
          <li>Akceptacja umowy powierzenia: dopóki mamy dane firmy, także po usunięciu Twojego konta.</li>
          <li>
            Dane firmy, której dostęp wygasł, zostają, żeby mogła wrócić do swoich grafików. Usuwamy je na prośbę
            firmy.
          </li>
        </LegalList>
      </LegalSection>

      <LegalSection id="prawa" title="Twoje prawa">
        <p className="m-0">
          Możesz zobaczyć swoje dane, poprawić je, usunąć, ograniczyć ich przetwarzanie, przenieść je, sprzeciwić się
          przetwarzaniu i wycofać zgodę na asystenta w aplikacji. Imię, nazwisko i numer konta zmienisz sam w „Twoje dane”. W innych
          sprawach napisz na {OPERATOR.email}; odpowiemy w ciągu miesiąca. Możesz też złożyć skargę do Prezesa Urzędu
          Ochrony Danych Osobowych (ul. Stawki 2, 00-193 Warszawa).
        </p>
      </LegalSection>

      <LegalSection id="usuwanie" title="Usuwanie konta">
        <p className="m-0">
          Konto usuniesz sam w aplikacji albo na stronie: „Twoje dane” → „Usuń konto”. Co znika, a co zostaje, opisuje
          strona{' '}
          <Link to="/usuwanie-konta" className={linkClass}>
            Usuwanie konta
          </Link>
          .
        </p>
      </LegalSection>

      <LegalSection id="bezpieczenstwo" title="Bezpieczeństwo">
        <p className="m-0">
          Wszystko idzie szyfrowanym połączeniem (HTTPS). Logowanie jest tylko kodem SMS, bez haseł. Aplikacja trzyma
          klucz sesji w bezpiecznym schowku telefonu (Pęk kluczy na iPhonie, Keystore na Androidzie). Każda firma widzi
          tylko swoje dane.
        </p>
      </LegalSection>

      <LegalSection id="zmiany" title="Zmiany tej polityki">
        <p className="m-0">
          Gdy coś zmienimy, nowa wersja pojawi się na tej stronie z nową datą. Grafikomat jest narzędziem do pracy i nie
          jest przeznaczony dla dzieci.
        </p>
      </LegalSection>
    </LegalPage>
  )
}
