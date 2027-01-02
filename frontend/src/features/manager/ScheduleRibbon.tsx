import { ArrowDown } from 'lucide-react'
import { useRef, type KeyboardEvent } from 'react'

import { buttonLook, SMALL_BUTTON } from '../../components/ui/button-look'
import { cn } from '../../lib/cn'
import { dayAndMonth, monthName, parseDate, weekdayIndex, weekdayShort } from '../../lib/dates'
import type { StripDay } from './day-strip'
import { countWords, periodTitle } from './words'

/** Two letters fit a tile 24 px wide. */
const TWO_LETTERS = ['pn', 'wt', 'śr', 'cz', 'pt', 'sb', 'nd']

const MOVES: Record<string, (at: number, count: number) => number> = {
  ArrowRight: (at, count) => Math.min(at + 1, count - 1),
  ArrowLeft: (at) => Math.max(at - 1, 0),
  Home: () => 0,
  End: (_, count) => count - 1,
}

/**
 * All days of the schedule above its table on a computer, with the number of shifts without a person on each: where
 * something is missing is seen without scrolling through the month. A day leads to its row, "Następny brak" from one empty
 * shift to the next. Stays at the top of the window while the table scrolls. A phone has `DayStrip` instead.
 */
export function ScheduleRibbon({
  days,
  selected,
  today,
  onDay,
  onNextHole,
  className,
}: {
  days: StripDay[]
  /** The day gone to last; the keyboard comes in here. */
  selected: string
  today: string
  onDay: (date: string) => void
  onNextHole: () => void
  className?: string
}) {
  const tiles = useRef<HTMLDivElement>(null)
  const holes = days.reduce((sum, day) => sum + day.holes, 0)
  const first = days[0].date
  const last = days[days.length - 1].date
  const oneMonth = first.slice(0, 7) === last.slice(0, 7)

  // One stop of the Tab key, as in a toolbar: twenty-eight of them would stand between the card and the table.
  const onKeyDown = (event: KeyboardEvent) => {
    const move = MOVES[event.key]
    if (!move) return
    event.preventDefault()
    const all = [...(tiles.current?.querySelectorAll('button') ?? [])]
    all[move(all.indexOf(document.activeElement as HTMLButtonElement), all.length)]?.focus()
  }

  return (
    <div className={cn('items-center gap-3', className)}>
      <p className="m-0 w-20 shrink-0 text-sm leading-tight font-semibold text-ink-muted max-xl:hidden">
        {oneMonth ? monthName(first).split(' ')[0] : periodTitle(first, last)}
        <span className={cn('block', holes > 0 ? 'text-cannot' : 'font-normal')}>
          {holes > 0 ? countWords(holes, ['brak', 'braki', 'braków']) : 'bez braków'}
        </span>
      </p>
      {/* A long period that does not fit scrolls sideways here; the padding is for the numbers on the tiles. */}
      <div
        ref={tiles}
        role="toolbar"
        aria-label="Dni grafiku"
        onKeyDown={onKeyDown}
        className="-mx-1 flex min-w-0 flex-1 gap-0.5 overflow-x-auto px-1 pt-2.5 pb-1.5 xl:gap-1"
      >
        {days.map(({ date: iso, holes: missing }, i) => {
          const date = parseDate(iso)
          const weekday = weekdayIndex(date)
          return (
            <button
              key={iso}
              type="button"
              tabIndex={iso === selected ? 0 : -1}
              aria-current={iso === today ? 'date' : undefined}
              aria-label={`${weekdayShort(date)} ${dayAndMonth(date)}${missing > 0 ? `, bez obsady: ${missing}` : ''}`}
              onClick={() => onDay(iso)}
              className={cn(
                buttonLook({ variant: missing > 0 ? 'danger' : 'quiet', size: 'normal' }),
                'relative min-h-11 max-w-12 min-w-6 flex-1 flex-col gap-0 px-0 text-sm leading-tight pointer-coarse:min-w-9',
                weekday === 0 && i > 0 && 'ml-1.5 xl:ml-2.5',
                weekday >= 5 && 'bg-grid',
                missing > 0 && 'bg-cannot-soft',
                iso === today && 'border-ink',
              )}
            >
              <span className="text-xs">{TWO_LETTERS[weekday]}</span>
              <span className="font-extrabold">{date.getDate()}</span>
              {missing > 0 && (
                <span
                  aria-hidden="true"
                  className="absolute -top-2 -right-1.5 min-w-4.5 rounded-full border border-surface bg-cannot px-1 text-xs leading-4 font-semibold text-accent-ink"
                >
                  {missing}
                </span>
              )}
            </button>
          )
        })}
      </div>
      {holes > 0 && (
        <button type="button" onClick={onNextHole} className={SMALL_BUTTON}>
          Następny brak
          <ArrowDown aria-hidden="true" size={16} />
        </button>
      )}
    </div>
  )
}
