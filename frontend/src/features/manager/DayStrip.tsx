import { ChevronLeft, ChevronRight } from 'lucide-react'

import { SMALL_BUTTON } from '../../components/ui/button-look'
import { inputClass } from '../../components/ui/field'
import { cn } from '../../lib/cn'
import { addDays, dayAndMonth, parseDate, toIsoDate, weekdayIndex, weekdayShort } from '../../lib/dates'
import type { StripDay } from './day-strip'

/**
 * Which day of the schedule a phone shows: the week around it as tiles, arrows to the day before and after, and the
 * date itself opens the phone's own list of all days. A number on a tile = shifts without a person that day.
 */
export function DayStrip({
  days,
  selected,
  onSelect,
  className,
}: {
  days: StripDay[]
  selected: string
  onSelect: (date: string) => void
  className?: string
}) {
  const at = days.findIndex((d) => d.date === selected)
  const byDate = new Map(days.map((d) => [d.date, d]))
  const day = parseDate(selected)
  const monday = addDays(day, -weekdayIndex(day))
  const week = Array.from({ length: 7 }, (_, i) => toIsoDate(addDays(monday, i)))
  const arrow = cn(SMALL_BUTTON, 'min-w-(--touch) px-0')
  return (
    <div className={cn('grid gap-2', className)}>
      <div className="flex items-stretch gap-2">
        <button
          type="button"
          aria-label="Poprzedni dzień"
          disabled={at <= 0}
          onClick={() => onSelect(days[at - 1].date)}
          className={arrow}
        >
          <ChevronLeft aria-hidden="true" size={22} />
        </button>
        <select
          aria-label="Dzień"
          value={selected}
          onChange={(event) => onSelect(event.target.value)}
          className={cn(inputClass, 'min-w-0 flex-1 text-center font-semibold')}
        >
          {days.map(({ date, holes }) => (
            <option key={date} value={date}>
              {/* Short, because the chosen one has to fit between the arrows. */}
              {`${weekdayShort(parseDate(date))} ${dayAndMonth(parseDate(date))}${holes > 0 ? ` (braki: ${holes})` : ''}`}
            </option>
          ))}
        </select>
        <button
          type="button"
          aria-label="Następny dzień"
          disabled={at >= days.length - 1}
          onClick={() => onSelect(days[at + 1].date)}
          className={arrow}
        >
          <ChevronRight aria-hidden="true" size={22} />
        </button>
      </div>
      <div role="group" aria-label="Dni tygodnia" className="grid grid-cols-7 gap-1 pb-[3px]">
        {week.map((iso) => {
          const info = byDate.get(iso)
          const date = parseDate(iso)
          // The week may begin before the period or end after it.
          if (!info) return <span key={iso} />
          return (
            <button
              key={iso}
              type="button"
              aria-pressed={iso === selected}
              aria-label={`${weekdayShort(date)} ${dayAndMonth(date)}${info.holes > 0 ? `, bez obsady: ${info.holes}` : ''}`}
              onClick={() => onSelect(iso)}
              className={cn(
                'relative grid min-h-(--touch-main) cursor-pointer content-center justify-items-center rounded-sm border-2 leading-tight',
                iso === selected
                  ? 'border-accent bg-accent text-accent-ink'
                  : 'border-control bg-surface text-accent shadow-edge active:translate-y-[3px] active:shadow-none',
              )}
            >
              <span className="text-xs font-semibold">{weekdayShort(date)}</span>
              <span className="font-extrabold">{date.getDate()}</span>
              {info.holes > 0 && (
                <span
                  aria-hidden="true"
                  className="absolute -top-1.5 -right-1 min-w-5 rounded-full border border-surface bg-cannot px-1 text-xs leading-4.5 font-semibold text-accent-ink"
                >
                  {info.holes}
                </span>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}
