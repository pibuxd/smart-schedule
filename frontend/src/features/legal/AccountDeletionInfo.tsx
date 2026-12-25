import { Link } from '@tanstack/react-router'

import { LegalList, LegalPage, LegalSection } from './LegalPage'
import { OPERATOR, POLICY_DATE } from './operator'

const linkClass = 'font-semibold text-accent underline underline-offset-4'

/**
 * "Usuwanie konta" (`/usuwanie-konta`): the page Google Play asks for (how to delete a Grafikomat account, also
 * without the app, and what is deleted or kept). The same rules as docs/spec.md, "Usuwanie konta", and the screen
 * `DeleteAccount`.
 */
export function AccountDeletionInfo() {
  return (
    <LegalPage title="Usuwanie konta w Grafikomacie" date={POLICY_DATE}>
      <p className="m-0">
        Konto w Grafikomacie (aplikacja Grafikomat na iPhone'a i Androida oraz strona) usuniesz sam, w kilka sekund.
        Prowadzi je {OPERATOR.name}.
      </p>

      <LegalSection id="jak" title="Jak usunąć konto">
        <ol className="m-0 grid list-decimal gap-2 pl-5">
          <li>Zaloguj się w aplikacji Grafikomat albo na tej stronie swoim numerem telefonu.</li>
          <li>Otwórz „Twoje dane” (ikona osoby u góry ekranu).</li>
          <li>Wybierz „Usuń konto”, a potem „Usuń konto na zawsze”.</li>
        </ol>
        <p className="m-0">
          Nie możesz się zalogować? Napisz z prośbą o usunięcie konta na{' '}
          <a className={linkClass} href={`mailto:${OPERATOR.email}?subject=Usuni%C4%99cie%20konta`}>
            {OPERATOR.email}
          </a>{' '}
          i podaj numer telefonu konta. Usuniemy je w ciągu 14 dni i odpiszemy.
        </p>
      </LegalSection>

      <LegalSection id="co-znika" title="Co znika od razu">
        <LegalList>
          <li>imię i nazwisko, numer telefonu i numer konta do wypłaty;</li>
          <li>Twoje dyspozycje, prośby i wiadomości do asystenta;</li>
          <li>powiadomienia i telefony zapisane do powiadomień push;</li>
          <li>zmiany, które oddajesz, i zaproszenia na Twój numer.</li>
        </LegalList>
        <p className="m-0">Usunięcia nie da się cofnąć. Numer telefonu jest od razu wolny: możesz założyć nowe konto.</p>
      </LegalSection>

      <LegalSection id="co-zostaje" title="Co zostaje">
        <LegalList>
          <li>
            Zmiany w zapisanych grafikach i przepracowane godziny, bo firma potrzebuje ich do rozliczeń. Zamiast Twojego
            imienia i nazwiska jest przy nich „Osoba usunięta”. Kto nie miał żadnej zmiany, znika całkiem.
          </li>
          <li>
            Imię i nazwisko osoby, która jako właściciel firmy zaakceptowała umowę powierzenia danych. To dowód, że firma
            zawarła umowę.
          </li>
          <li>Kopie zapasowe bazy z dniami przed usunięciem, około dwóch tygodni.</li>
        </LegalList>
        <p className="m-0">
          Prowadzisz firmę, w której pracuje ktoś jeszcze? Przy usuwaniu przekażesz ją jednemu z kierowników tej firmy.
          Więcej w{' '}
          <Link to="/prywatnosc" className={linkClass}>
            polityce prywatności
          </Link>
          .
        </p>
      </LegalSection>
    </LegalPage>
  )
}
