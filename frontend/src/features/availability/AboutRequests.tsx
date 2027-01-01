import { Disclosure } from '../../components/ui/disclosure'

const ABOUT = 'O prośbach i Twoich danych'

/** What to write in the chat and who reads it, in short parts under headings: one long paragraph was not read. */
export function AboutRequests({ assistantReads, monthly }: { assistantReads: boolean; monthly: boolean }) {
  const parts = [
    {
      title: 'Co napisać',
      text:
        'W jednej wiadomości możesz zapytać o coś i napisać do pięciu próśb. Napisz też powód, jeśli jest ważny. ' +
        (assistantReads
          ? 'Dyspozycje zaznacz w kalendarzu albo napisz tutaj, np. „zaznacz, że 5 i 6 nie mogę”.'
          : 'Dyspozycje zaznacz w kalendarzu.'),
    },
    ...(assistantReads
      ? [
          {
            title: 'Co czyta asystent AI',
            text:
              'To zewnętrzna usługa. Czyta Twoją wiadomość, Twoje wcześniejsze prośby oraz imiona i nazwiska osób, ' +
              'nazwy zmian i nazwy Twoich lokali. Żeby odpowiedzieć, sprawdza to, co widzisz w aplikacji: Twój grafik, ' +
              'wypłatę, dyspozycje, prośby, zmiany do wzięcia i powiadomienia. Nie dostaje numerów telefonów. ' +
              'Niczego nie zmienia sam: nie układa grafiku i nie zmienia kalendarza.',
          },
        ]
      : []),
    {
      title: 'Kto to widzi',
      text: assistantReads
        ? 'Kierownik i jego asystent AI widzą Twoje dyspozycje, zapisane prośby (z pytaniami asystenta o nie) i to, co ' +
          'przekażesz kierownikowi. Reszty rozmowy nie widzą.'
        : 'Przeczyta to tylko kierownik.',
    },
    {
      title: 'Jak długo',
      text:
        (monthly
          ? 'Prośba dotyczy tego miesiąca. Kierownik weźmie ją pod uwagę, gdy będzie układać na niego grafik. '
          : 'Prośba dotyczy tego okresu. ') +
        'Prośba „Na stałe” liczy się też w kolejnych miesiącach, dopóki jej nie zakończysz w „Twoich prośbach”. ' +
        'Pytania i odpowiedzi znikają po 180 dniach.',
    },
    {
      title: 'Jak usunąć',
      text: 'Prośbę usuniesz w „Twoich prośbach”, dopóki grafik nie jest ułożony. Inną wiadomość usuniesz pod nią.',
    },
  ]
  return (
    <Disclosure helper summary={ABOUT}>
      {/* Scrolls by itself, so on a small phone the conversation above keeps its place. */}
      <div
        role="region"
        aria-label={ABOUT}
        tabIndex={0}
        className="mb-2 grid max-h-[40dvh] gap-3 overflow-y-auto overscroll-contain text-sm text-ink-muted"
      >
        {parts.map(({ title, text }) => (
          <p key={title} className="m-0">
            <b className="block text-ink">{title}</b>
            {text}
          </p>
        ))}
      </div>
    </Disclosure>
  )
}
