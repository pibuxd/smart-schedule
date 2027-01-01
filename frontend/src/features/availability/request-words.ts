import type { CannotMarkOut, MyRequestOut, WindowOut } from '../../api/generated/model'
import { shortTime } from '../../lib/dates'

/** "14.12" for "2026-12-14". */
const shortDate = (iso: string) => `${Number(iso.slice(8, 10))}.${iso.slice(5, 7)}`

/** "do 9:00 i od 11:00", "6:00–22:00": hours of a day, in words. */
function windowsWords(windows: WindowOut[]): string {
  return windows
    .map(({ start, end }) =>
      start === '00:00'
        ? `do ${shortTime(end)}`
        : end === '00:00'
          ? `od ${shortTime(start)}`
          : `${shortTime(start)}–${shortTime(end)}`,
    )
    .join(' i ')
}

/** "9:00–11:00", "od 10:00", "9:00–11:00 i 14:00–16:00"; "" for the whole day. */
function markHours(mark: CannotMarkOut): string {
  if (mark.hours?.length) return windowsWords(mark.hours)
  const from = mark.from_time ? shortTime(mark.from_time) : null
  const to = mark.to_time ? shortTime(mark.to_time) : null
  if (from && to) return `${from}–${to}`
  if (from) return `od ${from}`
  return to ? `do ${to}` : ''
}

/** A summary inside a sentence: no full stop, lower case (unless it starts with "Ty"). */
export function clause(summary: string): string {
  const text = summary.trim().replace(/\.$/, '')
  return text.startsWith('Ty ') ? text : text.charAt(0).toLowerCase() + text.slice(1)
}

/**
 * What an understood request does to the schedule. Hours somebody cannot work ("nie mogę od 9 do 11") count only as
 * marked in the calendar: with a button for them under the request (`marked`), that card says it, so this does not.
 */
export function scheduleWords(request: MyRequestOut, marked: boolean): string | null {
  const parts = request.parts ?? []
  const wishes = parts.filter((part) => !part.calendar_only)
  const later = request.lasting ? ', także w kolejnych miesiącach' : ''
  if (wishes.length === parts.length)
    return `Przy układaniu grafiku spróbuję to spełnić${later}.${marked ? '' : ' Kalendarz się nie zmienia.'}`
  const hours = marked ? '' : 'Godziny, w których nie możesz, liczą się tak, jak są w kalendarzu.'
  if (!wishes.length) return hours || null
  return `Przy układaniu grafiku spróbuję spełnić${later}: ${wishes.map((part) => clause(part.summary)).join('; ')}. ${hours}`.trim()
}

/**
 * Days the request says the person cannot work that the calendar does not show so: what differs, and what the button
 * under it will mark. "Nie mogę" is always a whole day (Piotr, 25.11.2026), so hours become "mogę" in the rest of it.
 */
export function cannotMarkWords(mark: CannotMarkOut): string {
  const hours = markHours(mark)
  const rest = windowsWords(mark.windows ?? [])
  const own = windowsWords(mark.own ?? [])
  const dropped = windowsWords(mark.dropped ?? [])
  const days = mark.days.map(shortDate).join(', ')
  const marks = rest ? `„Mogę” ${rest}` : '„Nie mogę” na cały dzień'
  const now = mark.whole_day
    ? `W kalendarzu te dni mają „Nie mogę” przez cały dzień, a prośba mówi tylko o godzinach ${hours}.`
    : own
      ? `W kalendarzu te dni mają godziny ${own}, a prośba mówi, że nie możesz ${hours}.`
      : hours
        ? 'Te godziny liczą się dopiero w kalendarzu.'
        : 'W kalendarzu te dni są nadal do pracy.'
  return [
    now,
    own && !rest ? 'Poza tymi godzinami nic nie zostaje.' : '',
    `Zaznaczę ${marks}: ${days}.`,
    dropped ? `Kalendarz mieści dwa przedziały godzin dziennie, więc ${dropped} też będzie bez pracy.` : '',
    mark.whole_day ? 'Nie możesz przez cały dzień? Zostaw tak, jak jest.' : '',
  ]
    .filter(Boolean)
    .join(' ')
}
