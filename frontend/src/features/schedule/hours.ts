import { shortTime } from '../../lib/dates'

// The hours of a shift, also changed ones (overtime, leaving early): small helpers shared by the employee's and the
// manager's screens.

const TIME = /^([01]?\d|2[0-3]):([0-5]\d)$/

/** "06:00" / "6:00" is a time of day; "" or "25:00" is not. */
export function isTime(value: string): boolean {
  return TIME.test(value.trim())
}

/** "06:30" -> 390 */
export function minutesOfDay(value: string): number {
  const [, h, m] = TIME.exec(value.trim()) ?? []
  return Number(h) * 60 + Number(m)
}

/** Minutes from `start` to `end` (wall-clock times); an end before the start is the next day, as in the shift settings. */
export function minutesBetween(start: string, end: string): number {
  const diff = minutesOfDay(end) - minutesOfDay(start)
  return diff > 0 ? diff : diff + 24 * 60
}

/** "6:00–14:00" */
export function timeRange(shift: { start_time: string; end_time: string }): string {
  return `${shortTime(shift.start_time)}–${shortTime(shift.end_time)}`
}

/** "Sprzedawca, ranna" */
export function shiftLine(shift: { position_name: string; shift_type_name?: string | null }): string {
  return shift.shift_type_name ? `${shift.position_name}, ${shift.shift_type_name.toLowerCase()}` : shift.position_name
}

/** 90 -> "1 h 30 min", 120 -> "2 h", 45 -> "45 min" (the sign is dropped). */
export function lengthText(minutes: number): string {
  const all = Math.abs(Math.round(minutes))
  const hours = Math.floor(all / 60)
  const rest = all % 60
  if (hours && rest) return `${hours} h ${rest} min`
  return hours ? `${hours} h` : `${rest} min`
}

/** +60 -> "nadgodziny: +1 h", -120 -> "krócej o 2 h", 0 -> "tyle samo godzin". */
export function differenceText(minutes: number): string {
  if (minutes > 0) return `nadgodziny: +${lengthText(minutes)}`
  if (minutes < 0) return `krócej o ${lengthText(minutes)}`
  return 'tyle samo godzin'
}

/** The same with a capital letter, for a line of its own. */
export function differenceSentence(minutes: number): string {
  const text = differenceText(minutes)
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** The new length of a shift that has not started: a new plan, so no word of overtime. */
export function planSentence(minutes: number): string {
  if (minutes === 0) return 'Tyle samo godzin, ile teraz.'
  return `Zmiana ${minutes > 0 ? 'dłuższa' : 'krótsza'} o ${lengthText(minutes)}.`
}

const pad = (value: number) => String(value).padStart(2, '0')

/** Minutes east of UTC written at the end of an ISO time ("…+01:00" → 60, "…Z" → 0), or null without one. */
function offsetMinutes(iso: string): number | null {
  if (/z$/i.test(iso)) return 0
  const match = /([+-])(\d{2}):?(\d{2})$/.exec(iso)
  if (!match) return null
  return (match[1] === '-' ? -1 : 1) * (Number(match[2]) * 60 + Number(match[3]))
}

/** In the EU the clocks change at 1:00 UTC: the first such moment after the start of a shift, in milliseconds. */
function clockChange(startIso: string): number {
  const change = new Date(startIso)
  change.setUTCHours(1, 0, 0, 0)
  return change.getTime() > Date.parse(startIso) ? change.getTime() : change.getTime() + 24 * 3_600_000
}

/** Whether a shift of this day and wall-clock start has begun, by the clock of the device. */
export function hasStarted(date: string, startTime: string, now = new Date()): boolean {
  const [year, month, day] = date.split('-').map(Number)
  return new Date(year, month - 1, day, 0, minutesOfDay(startTime)).getTime() <= now.getTime()
}

/**
 * The wall-clock time of a moment, "HH:MM" ("Wychodzę teraz"). With `shift`, whose times carry the location's offset,
 * it is the location's clock, whatever zone the phone is in; else the phone's. A night shift may begin in summer time
 * and end in winter time: then the end's offset counts from the change on.
 */
export function clockTime(date: Date, shift?: { start_at: string; end_at: string }): string {
  let offset = shift ? offsetMinutes(shift.start_at) : null
  if (shift && offset !== offsetMinutes(shift.end_at) && date.getTime() >= clockChange(shift.start_at)) {
    offset = offsetMinutes(shift.end_at)
  }
  if (offset === null) return `${pad(date.getHours())}:${pad(date.getMinutes())}`
  const there = new Date(date.getTime() + offset * 60_000)
  return `${pad(there.getUTCHours())}:${pad(there.getUTCMinutes())}`
}
