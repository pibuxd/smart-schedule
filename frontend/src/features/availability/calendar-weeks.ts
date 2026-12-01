import { addDays, parseDate, toIsoDate, weekdayIndex } from '../../lib/dates'

/**
 * Monday-first weeks covering the period; `null` = a day outside the period. Weeks that end before `from` are left
 * out (see `firstShownDay`).
 */
export function calendarWeeks(start: string, end: string, from = start): (string | null)[][] {
  const first = parseDate(start)
  const last = parseDate(end)
  const weeks: (string | null)[][] = []
  let day = addDays(first, -weekdayIndex(first))
  while (day <= last) {
    const week: (string | null)[] = []
    for (let i = 0; i < 7; i++) {
      week.push(day >= first && day <= last ? toIsoDate(day) : null)
      day = addDays(day, 1)
    }
    if (week.some((date) => date !== null && date >= from)) weeks.push(week)
  }
  return weeks
}

/**
 * Where the month's calendar starts (Piotr, 30.11.2026: from the first day the manager collects availability for,
 * else from today): the week of the first day that can still be marked, so weeks that have passed or whose schedule is
 * already arranged do not fill the screen. A month with nothing left to mark starts at today's week when today is in
 * it, else it shows whole.
 */
export function firstShownDay(start: string, end: string, locked: Set<string>, today: string): string {
  for (let day = parseDate(start); day <= parseDate(end); day = addDays(day, 1)) {
    const date = toIsoDate(day)
    if (!locked.has(date)) return date
  }
  return today >= start && today <= end ? today : start
}

/** The first day the calendar shows: the Monday of `from`'s week, or the month's first day. */
export function firstGridDay(start: string, from: string): string {
  const day = parseDate(from)
  const monday = toIsoDate(addDays(day, -weekdayIndex(day)))
  return monday < start ? start : monday
}
