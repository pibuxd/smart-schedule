import type { AvailabilityGridOut, GridDayOut, GridEmployeeOut } from '../../api/generated/model'
import { addDays, compactTime, dayTitle, parseDate, toIsoDate } from '../../lib/dates'
import { STATE_LABEL, windowWords, type AvailabilityState } from '../availability/marks'

/** What one cell of "Kto kiedy może" says: a state, or nothing yet from somebody who has not sent their availability. */
export type GridState = AvailabilityState | 'unknown'

export function periodDays(start: string, end: string): string[] {
  const days = []
  for (let day = parseDate(start); day <= parseDate(end); day = addDays(day, 1)) days.push(toIsoDate(day))
  return days
}

const hhmm = (value: string | null | undefined) => (value ? value.slice(0, 5) : null)

/** Hours of a day: "6–10 lub 16–22", "do 9 lub od 11" for the label; `short` ("6–10/16–22") fits inside a cell. */
export function hoursOf(day: GridDayOut, short = false): string | null {
  const first = windowWords(hhmm(day.from_time), hhmm(day.to_time), compactTime)
  if (!first) return null
  if (!day.from_time_2 || !day.to_time_2) return first
  const second = windowWords(hhmm(day.from_time_2), hhmm(day.to_time_2), compactTime)
  return short ? `${first}/${second}` : `${first} ${day.one_shift ? 'albo' : 'lub'} ${second}`
}

/**
 * "Mogę" is also what a day says before anybody touched it. From a person who has not sent anything it is no answer, so the
 * grid shows it as unknown; days they did mark (and days the manager wrote in) say what was marked.
 */
export function stateOf(employee: GridEmployeeOut, day: GridDayOut | undefined): GridState {
  const state = day?.state ?? 'neutral'
  const answered = employee.submitted_at || day?.from_time || day?.to_time || day?.by_manager
  return state === 'neutral' && !answered ? 'unknown' : state
}

/** "piątek 5 lutego: nie mogę, zmienione po terminie" */
export function dayWords(iso: string, state: GridState, day: GridDayOut | undefined): string {
  const hours = day ? hoursOf(day) : null
  return [
    `${dayTitle(parseDate(iso))}: ${state === 'unknown' ? 'nie wysłano' : STATE_LABEL[state].toLowerCase()}${hours ? ` ${hours}` : ''}`,
    day?.late && 'zmienione po terminie',
    day?.by_manager && 'wpisane przez kierownika',
  ]
    .filter(Boolean)
    .join(', ')
}

/** From this share of people who cannot work, a day stands out as a hard one: one person in three. */
const HARD_SHARE = 1 / 3

export type DayCount = { date: string; cannot: number; hard: boolean }

/** How many people cannot work on each day of the period. */
export function countCannot({ period, employees }: AvailabilityGridOut): DayCount[] {
  const cannot = new Map<string, number>()
  for (const day of employees.flatMap((employee) => employee.days)) {
    if (day.state === 'cannot') cannot.set(day.date, (cannot.get(day.date) ?? 0) + 1)
  }
  return periodDays(period.start, period.end).map((date) => {
    const count = cannot.get(date) ?? 0
    return { date, cannot: count, hard: count > 0 && count >= employees.length * HARD_SHARE }
  })
}
