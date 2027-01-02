import { cn } from '../../lib/cn'
import { minutesOfDay } from './hours'

const DAY = 24 * 60
/** The hours with a thin mark: they cut the day into four parts. */
const MARKS = [6, 12, 18]

/**
 * The line of the day ("kreska doby"): 24 hours from the left to the right with the hours of a shift filled in, so a
 * morning shift lies on the left and an evening one on the right before any digit is read (docs/spec.md "Mój grafik").
 * A shift over midnight goes to the right end and comes back at the left one, cut straight at midnight. Always in ink:
 * blue is for what can be tapped, green and red for availability. The hours stand beside it in words, so a screen reader
 * skips it. `hours` writes 6, 12 and 18 under it.
 */
export function DayLine({
  start,
  end,
  hours = false,
  className,
}: {
  start: string
  end: string
  hours?: boolean
  className?: string
}) {
  const from = minutesOfDay(start)
  const to = minutesOfDay(end)
  const night = to <= from
  const at = (minutes: number) => `${(minutes / DAY) * 100}%`
  const part = (first: number, last: number, corners: string) =>
    last > first && (
      <span
        className={cn('absolute inset-y-0 bg-ink', corners)}
        style={{ left: at(first), width: at(last - first) }}
      />
    )
  return (
    <span aria-hidden="true" className={cn('grid min-w-10 gap-1.5', className)}>
      <span className="relative my-[3px] block h-2 rounded-full bg-grid">
        {MARKS.map((hour) => (
          <span key={hour} className="absolute -inset-y-[3px] w-px bg-control" style={{ left: at(hour * 60) }} />
        ))}
        {part(from, night ? DAY : to, night ? 'rounded-l-full' : 'rounded-full')}
        {night && part(0, to, 'rounded-r-full')}
      </span>
      {hours && (
        <span className="relative block h-[1em] text-cell text-ink-muted">
          {MARKS.map((hour) => (
            <span key={hour} className="absolute -translate-x-1/2" style={{ left: at(hour * 60) }}>
              {hour}
            </span>
          ))}
        </span>
      )}
    </span>
  )
}
