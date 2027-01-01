import { Link } from '@tanstack/react-router'
import { Lock } from 'lucide-react'
import type { ReactNode } from 'react'

import { SMALL_BUTTON } from '../../components/ui/button-look'
import { Note } from '../../components/ui/status'
import { periodFor } from '../../lib/dates'

/** Why a day of the calendar cannot be changed. */
export type WhyClosed = 'access' | 'past' | 'preparing' | 'published' | 'leave'

const TO_SCHEDULE = (
  <Link to="/grafik" className="font-semibold text-accent underline underline-offset-4">
    Moim grafiku
  </Link>
)

/** Above the calendar: which days are closed and why, when the manager has arranged some of those on the screen. */
export function ClosedNote({
  start,
  end,
  all,
  published,
  preparing,
  readOnly,
}: {
  start: string
  end: string
  /** No day of this month can be changed any more. */
  all: boolean
  /** Some days are in a published schedule, some in one the manager is still arranging. */
  published: boolean
  preparing: boolean
  readOnly: boolean
}) {
  if (!published && !preparing) return null
  const state = [published && 'opublikowany', preparing && 'w przygotowaniu'].filter(Boolean).join(' albo ')
  return (
    <Note icon={Lock} className="text-sm">
      {all
        ? `Grafik na ${periodFor(start, end)} jest ${state}, więc tych dni już nie zmienisz.`
        : `Dni z cienką ramką są zamknięte: grafik na nie jest ${state}.`}{' '}
      {published && !readOnly ? (
        <>Zmianę oddasz w {TO_SCHEDULE}.</>
      ) : (
        preparing && <>Zobaczysz go w {TO_SCHEDULE}, gdy kierownik go opublikuje.</>
      )}
    </Note>
  )
}

const WHY: Record<WhyClosed, ReactNode> = {
  access: 'Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz.',
  past: 'Ten dzień już minął, więc go nie zmienisz.',
  preparing: 'Kierownik układa już grafik na ten dzień. Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.',
  published:
    'Grafik na ten dzień jest opublikowany. Jeśli masz wtedy zmianę, możesz ją oddać. Gdy coś Ci wypadło, skontaktuj się z kierownikiem.',
  leave: 'Na ten dzień masz urlop. Żeby go zmienić, najpierw wycofaj urlop w „Twoich urlopach” pod kalendarzem.',
}

/** The answer to a tap on a closed day: silence looked like a broken screen. */
export function ClosedAnswer({ date, why }: { date: string; why: WhyClosed }) {
  return (
    <Note
      key={date}
      role="status"
      icon={Lock}
      className="text-sm"
      action={
        why === 'published' && (
          <Link to="/grafik" search={{ dzien: date }} className={SMALL_BUTTON}>
            Zobacz „Mój grafik”
          </Link>
        )
      }
    >
      {WHY[why]}
    </Note>
  )
}
