import { shortTime } from '../../lib/dates'

/** "06:00:00" as a time field wants it. */
export const hhmm = (value: string | null | undefined) => (value ? value.slice(0, 5) : '')

/** The usual hours of a kind of shift, e.g. "6:00–14:00". */
export function shiftHours(st: { start_time: string | null; end_time: string | null }): string {
  if (!st.start_time || !st.end_time) return 'dowolne godziny'
  return `${shortTime(hhmm(st.start_time))}–${shortTime(hhmm(st.end_time))}`
}
