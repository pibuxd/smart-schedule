import { CalendarDays } from 'lucide-react'

import type { AvailabilityPeriodOut } from '../../api/generated/model'
import { Note } from '../../components/ui/status'
import { dayAndMonth, parseDate, periodWords, toIsoDate, weekdayGenitive } from '../../lib/dates'

/** What the manager is waiting for, or that the answer is already there. Nothing before the manager asks. */
export function PeriodNote({
  period,
  readOnly,
  today,
  onlyAnswer,
  sentAt,
  byManager,
}: {
  period: AvailabilityPeriodOut | null
  readOnly: boolean
  today: Date
  /** The asked days are all arranged in another of my locations: there is nothing to mark, only to answer. */
  onlyAnswer: boolean
  sentAt?: string | null
  /** The manager answered for me. */
  byManager: boolean
}) {
  if (readOnly) {
    return (
      <Note className="text-sm">
        Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz. Grafik nadal widać.
      </Note>
    )
  }
  if (!period) return null
  const when = periodWords(period.start, period.end)
  const deadline = parseDate(period.deadline)
  const late = toIsoDate(today) > period.deadline
  const deadlineWords = (
    <b>
      {weekdayGenitive(deadline)} {dayAndMonth(deadline)}
    </b>
  )
  if (sentAt) {
    const sentOn = dayAndMonth(new Date(sentAt))
    return (
      <Note tone="done" className="text-sm">
        {byManager ? `Kierownik wpisał Twoje dyspozycje ${sentOn}. Nie musisz ich wysyłać.` : `Wysłane ${sentOn}.`}{' '}
        {onlyAnswer ? (
          'Grafik na dni z tego ekranu jest już ułożony.'
        ) : late || byManager ? (
          'Dopóki kierownik nie ułoży grafiku, możesz jeszcze coś zmienić.'
        ) : (
          <>Do {deadlineWords} możesz jeszcze coś zmienić.</>
        )}
      </Note>
    )
  }
  return (
    <Note icon={CalendarDays} className="text-sm">
      {onlyAnswer ? (
        `Kierownik pyta, kiedy możesz pracować ${when}, ale grafik na dni z tego ekranu jest już ułożony. Wyślij odpowiedź bez zaznaczania.`
      ) : late ? (
        `Termin minął ${dayAndMonth(deadline)}, ale do ułożenia grafiku możesz jeszcze zmieniać dni ${when}.`
      ) : (
        // One sentence: the deadline is what the person needs.
        <>
          Zaznacz, kiedy możesz pracować {when}, do {deadlineWords}.
        </>
      )}
    </Note>
  )
}
