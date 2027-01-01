import type { DaysOut, MyShiftOut } from '../../api/generated/model'
import { Disclosure } from '../../components/ui/disclosure'
import { SectionTitle } from '../../components/ui/heading'
import { Tag } from '../../components/ui/tag'
import { cn } from '../../lib/cn'
import { dayAndMonth, dayTitle, parseDate, toIsoDate, weekdayShort } from '../../lib/dates'
import { FOCUSED, useScrollIntoViewOnce } from '../../lib/focus'
import { coworkerGroups } from './coworkers'
import { DayLine } from './DayLine'
import { shiftLine, timeRange } from './hours'
import { buildRows, type Row } from './rows'
import { CoworkerList, DateCell, GiveAway, HoursNote, ReportHours } from './ShiftParts'

/**
 * "Kolejne dni": a raised row for each shift, which opens to who works with me and what can be done about it, and a thin
 * strip for each day off, because there is nothing to tap in it. A week fits on one screen of a phone.
 */
export function UpcomingList({
  first,
  shifts,
  earlier,
  publishedUntil,
  published,
  focusDay,
  onGive,
  onReport,
}: {
  first: MyShiftOut
  shifts: MyShiftOut[]
  /** Shifts that are over: they count in the hours of this week. */
  earlier: MyShiftOut[]
  publishedUntil?: string | null
  published?: DaysOut[]
  focusDay?: string
  onGive?: (shift: MyShiftOut) => void
  /** What the button about other hours does for this shift, if it has one now. */
  onReport: (shift: MyShiftOut) => ((shift: MyShiftOut) => void) | undefined
}) {
  const rows = buildRows(first, shifts, publishedUntil, published, earlier)
  const scrollTo = useScrollIntoViewOnce()
  // The first day on or after the one a notification is about (its shift, or a day off).
  const focusKey = focusDay
    ? rows.find((row) => {
        if (row.kind === 'week') return false
        const last = row.kind === 'shift' ? row.shift.date : toIsoDate(row.kind === 'off' ? row.date : row.to)
        return last >= focusDay
      })?.key
    : undefined
  const mark = (key: string, className: string) =>
    key === focusKey
      ? { ref: scrollTo, 'aria-current': true as const, className: cn(className, FOCUSED) }
      : { className }
  return (
    <section aria-labelledby="upcoming" className="grid gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <SectionTitle id="upcoming">Kolejne dni</SectionTitle>
        {publishedUntil && (
          <span className="text-sm text-ink-muted">grafik do {dayAndMonth(parseDate(publishedUntil))}</span>
        )}
      </div>
      <ol className="m-0 grid list-none gap-2 p-0">
        {rows.map((row) =>
          row.kind === 'week' ? (
            <li
              key={row.key}
              className="flex flex-wrap justify-between gap-x-3 pt-2 text-sm font-semibold text-ink-muted first:pt-0"
            >
              <span>{row.label}</span>
              {row.total && <span>{row.total}</span>}
            </li>
          ) : row.kind === 'unpublished' ? (
            <li
              key={row.key}
              {...mark(row.key, 'rounded-sm border border-dashed border-control px-3.5 py-1.5 text-sm text-ink-muted')}
            >
              {gapText(row)}
            </li>
          ) : row.kind === 'off' ? (
            <li key={row.key} {...mark(row.key, 'flex gap-3 rounded-sm bg-day-off px-3.5 py-0.5 text-sm text-ink-muted')}>
              <span className="flex w-13 shrink-0 justify-center font-semibold whitespace-nowrap">
                <span className="sr-only">{dayTitle(row.date)}</span>
                <span aria-hidden="true">
                  {row.date.getDate()} {weekdayShort(row.date)}
                </span>
              </span>
              <span>Wolne</span>
            </li>
          ) : (
            <li key={row.key} {...mark(row.key, 'rounded-md')}>
              <ShiftRow
                shift={row.shift}
                defaultOpen={row.key === focusKey}
                onGive={onGive}
                onReport={onReport(row.shift)}
              />
            </li>
          ),
        )}
      </ol>
    </section>
  )
}

function gapText({ from, to }: Extract<Row, { kind: 'unpublished' }>): string {
  const days = from.getTime() === to.getTime() ? dayAndMonth(from) : `${dayAndMonth(from)} – ${dayAndMonth(to)}`
  return `${days}: grafiku jeszcze nie ma.`
}

function ShiftRow({
  shift,
  defaultOpen,
  onGive,
  onReport,
}: {
  shift: MyShiftOut
  defaultOpen: boolean
  onGive?: (shift: MyShiftOut) => void
  onReport?: (shift: MyShiftOut) => void
}) {
  return (
    <Disclosure
      boxed
      chevronAtEnd
      open={defaultOpen || undefined}
      summaryClassName="gap-3 py-1.5 font-normal"
      // Under the hours, where the words of the row stand; on a very narrow phone names need the whole width.
      contentClassName="grid gap-3 pt-1 min-[360px]:pl-19"
      summary={
        // With enlarged text on a narrow phone the hours go under the date instead of off the screen.
        <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
          <DateCell date={parseDate(shift.date)} />
          <span className="grid min-w-0 flex-1 basis-[min(7.5rem,52vw)] wrap-anywhere">
            <span className="flex flex-wrap items-center gap-x-3">
              {/* One width for all hours, so the lines of all days stand one under another. */}
              <b className="min-w-[10ch] text-[length:min(var(--text-lg),8vw)] font-semibold whitespace-nowrap">
                {timeRange(shift)}
              </b>
              <DayLine start={shift.start_time} end={shift.end_time} className="flex-1" />
            </span>
            <HoursNote shift={shift} />
            <span className="text-sm text-ink-muted">
              {shiftLine(shift)}
              {shift.away && `, ${shift.location_name}`}
            </span>
            {shift.offer_status && (
              <span className="mt-0.5">
                <Tag tone="wait">{shift.offer_status === 'claimed' ? 'Oddajesz: decyduje kierownik' : 'Oddajesz tę zmianę'}</Tag>
              </span>
            )}
          </span>
        </span>
      }
    >
      <CoworkerList groups={coworkerGroups(shift)} />
      {onGive && <GiveAway shift={shift} onGive={onGive} />}
      {onReport && <ReportHours shift={shift} onReport={onReport} />}
    </Disclosure>
  )
}
