import { Plus } from 'lucide-react'
import type { CSSProperties, ReactNode } from 'react'

import { HELPER_BUTTON } from '../../components/ui/button-look'
import { cn } from '../../lib/cn'
import { parseDate, weekdayIndex } from '../../lib/dates'
import { shortDay } from './words'

/** The width of the column with the days, in both views. */
export const DAY_WIDTH_REM = 7.5

/** What both views of the schedule get: what is on screen and what its days can do. */
export type DaysOnScreen = {
  /** The day a phone shows. */
  day: string
  editable: boolean
  onAddShift: (date: string) => void
  /** The width of the box the schedule is in, in rem; unlimited until it is known. */
  width: number
}

/** The heading row: under the ribbon, in view while the days scroll. A phone has none. */
export const HEADINGS = 'sticky top-(--ribbon) z-20 hidden rounded-t-lg border-b-2 border-ink bg-surface lg:block'

/** "Dzień" over the days. */
export function DayColumnHeading() {
  return (
    <span role="columnheader" className="sticky left-0 rounded-tl-lg bg-surface px-3 py-2 text-sm font-semibold text-ink-muted">
      Dzień
    </span>
  )
}

/** One day of the schedule: its date with "Zmiana" at the left, its shifts beside it. A phone shows one such day, without the date. */
export function DayRow({
  date,
  first,
  shown,
  editable,
  onAddShift,
  className,
  style,
  children,
}: {
  date: string
  first: boolean
  /** The day a phone shows. */
  shown: boolean
  editable: boolean
  onAddShift: (date: string) => void
  className?: string
  style?: CSSProperties
  children: ReactNode
}) {
  const weekday = weekdayIndex(parseDate(date))
  return (
    <div
      role="row"
      style={style}
      className={cn(
        'grid gap-3 rounded-lg p-3 sm:max-lg:grid-cols-2 lg:gap-0 lg:rounded-none lg:border-b lg:border-line lg:p-0 lg:last:rounded-b-lg lg:last:border-b-0',
        weekday >= 5 ? 'lg:bg-grid' : 'bg-surface',
        // The month reads week by week.
        weekday === 0 && !first && 'lg:border-t-2 lg:border-t-control',
        !shown && 'max-lg:hidden',
        className,
      )}
    >
      <div
        role="rowheader"
        data-day={date}
        tabIndex={-1}
        className="sticky left-0 z-10 grid content-start justify-items-start gap-2 bg-inherit py-2.5 pr-1 pl-3 font-semibold -outline-offset-3 max-lg:hidden lg:scroll-mt-52"
      >
        {shortDay(date)}
        {/* Also on days that have passed: somebody came to help. */}
        {editable && (
          <button
            type="button"
            onClick={() => onAddShift(date)}
            aria-label={`Dodaj zmianę, ${shortDay(date)}`}
            className={cn(HELPER_BUTTON, 'gap-1 px-2')}
          >
            <Plus aria-hidden="true" size={16} />
            Zmiana
          </button>
        )}
      </div>
      {children}
    </div>
  )
}
