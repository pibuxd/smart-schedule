import { parseDate, toIsoDate } from '../../lib/dates'

/** How many months ahead of the current one the calendar reaches. */
export const MONTHS_AHEAD = 3

/** "2026-12-24" -> "2026-12" */
export const monthOf = (iso: string) => iso.slice(0, 7)

export function monthBounds(month: string): { start: string; end: string } {
  const first = parseDate(`${month}-01`)
  return { start: toIsoDate(first), end: toIsoDate(new Date(first.getFullYear(), first.getMonth() + 1, 0)) }
}
