import type { DaysOut, MyShiftOut } from '../../api/generated/model'
import { addDays, dayAndMonth, hoursText, parseDate, toIsoDate, weekdayIndex } from '../../lib/dates'
import { shifts as shiftsWord } from '../manager/words'

export type Row =
  /** `total`: "5 zmian · 40 godz." of the whole week, also of its shifts that are not in the list; none without shifts. */
  | { kind: 'week'; key: string; label: string; total?: string }
  | { kind: 'shift'; key: string; shift: MyShiftOut }
  | { kind: 'off'; key: string; date: Date }
  | { kind: 'unpublished'; key: string; from: Date; to: Date }

const mondayOf = (date: Date) => toIsoDate(addDays(date, -weekdayIndex(date)))

/**
 * Everything after the first shift up to the end of the published schedule (or the last shift, if later): shifts
 * (a second one on the same day too), days off, and a line at the start of each week. A free last day of the month is
 * shown too. A day without a shift is a day off only inside a published schedule (`published`); a run of days outside
 * them is one line saying the schedule is not out yet (tests of PR #82, 26.11.2026).
 * `earlier`: shifts that are over, which count in the sum of this week.
 */
export function buildRows(
  first: MyShiftOut,
  shifts: MyShiftOut[],
  publishedUntil?: string | null,
  published?: DaysOut[],
  earlier: MyShiftOut[] = [],
): Row[] {
  const rows: Row[] = []
  const byDate = new Map<string, MyShiftOut[]>()
  for (const shift of shifts) byDate.set(shift.date, [...(byDate.get(shift.date) ?? []), shift])
  const totals = weekTotals([first, ...shifts, ...earlier])
  const lastShift = parseDate((shifts[shifts.length - 1] ?? first).date)
  const until = publishedUntil ? parseDate(publishedUntil) : lastShift
  const last = until > lastShift ? until : lastShift
  const isPublished = (iso: string) => !published || published.some((span) => span.start <= iso && iso <= span.end)
  let week = ''
  let gap: Extract<Row, { kind: 'unpublished' }> | null = null
  // The nearest shift is on the card above, so its day is here only when it has another shift.
  let day = addDays(parseDate(first.date), byDate.has(first.date) ? 0 : 1)
  while (day <= last) {
    const iso = toIsoDate(day)
    const todays = byDate.get(iso)
    if (!todays && !isPublished(iso)) {
      if (gap) gap.to = day
      else {
        gap = { kind: 'unpublished', key: `u-${iso}`, from: day, to: day }
        rows.push(gap)
      }
      day = addDays(day, 1)
      continue
    }
    gap = null
    if (mondayOf(day) !== week) {
      week = mondayOf(day)
      const label = weekLabel(parseDate(week), addDays(parseDate(week), 6))
      rows.push({ kind: 'week', key: `w-${iso}`, label, total: totals.get(week) })
    }
    if (todays) todays.forEach((shift) => rows.push({ kind: 'shift', key: shift.id, shift }))
    else rows.push({ kind: 'off', key: `o-${iso}`, date: day })
    day = addDays(day, 1)
  }
  return rows
}

/** "5 zmian · 40 godz." for each week (by its Monday) with a shift; a shift given twice counts once. */
function weekTotals(shifts: MyShiftOut[]): Map<string, string> {
  const weeks = new Map<string, MyShiftOut[]>()
  for (const shift of new Map(shifts.map((s) => [s.id, s])).values()) {
    const monday = mondayOf(parseDate(shift.date))
    weeks.set(monday, [...(weeks.get(monday) ?? []), shift])
  }
  return new Map(
    [...weeks].map(([monday, all]) => [
      monday,
      `${shiftsWord(all.length)} · ${hoursText(all.reduce((sum, shift) => sum + shift.hours, 0))}`,
    ]),
  )
}

function weekLabel(monday: Date, sunday: Date): string {
  if (monday.getMonth() === sunday.getMonth()) return `Tydzień ${monday.getDate()}–${dayAndMonth(sunday)}`
  return `Tydzień ${dayAndMonth(monday)} – ${dayAndMonth(sunday)}`
}
