import type { CoworkerOut, MyShiftOut } from '../../api/generated/model'
import { shortTime } from '../../lib/dates'
import { countWords, people } from '../manager/words'
import { minutesOfDay } from './hours'

/** People who are on a shift with me for the same part of it. */
export type CoworkerGroup = { title: string; whole: boolean; people: CoworkerOut[] }

const DAY = 24 * 60

/** Hours as minutes from midnight of the day the shift starts on; an end at or before the start is the next day. */
function span({ start_time, end_time }: { start_time: string; end_time: string }): [number, number] {
  const from = minutesOfDay(start_time)
  const to = minutesOfDay(end_time)
  return [from, to > from ? to : to + DAY]
}

/** The same for a person on the shift with me: their hours come without a date, so the day with most time together counts
 *  (somebody who starts at 1:00 on my shift 22:00–6:00 starts on the next day). */
function besideMine(person: CoworkerOut, [from, to]: [number, number]): [number, number] {
  const [start, end] = span(person)
  const together = (by: number) => Math.min(to, end + by) - Math.max(from, start + by)
  const by = [0, DAY, -DAY].reduce((best, next) => (together(next) > together(best) ? next : best))
  return [start + by, end + by]
}

/**
 * Who works with me, in groups by how long: the whole shift, until some hour, from some hour. Somebody I meet for one
 * hour at the change of shifts is not the same as somebody I work with all day.
 */
export function coworkerGroups(shift: MyShiftOut): CoworkerGroup[] {
  const mine = span(shift)
  const groups = new Map<string, CoworkerGroup & { order: [number, number] }>()
  for (const person of shift.coworker_shifts ?? []) {
    const [start, end] = besideMine(person, mine)
    const late = start > mine[0]
    const early = end < mine[1]
    const from = late ? `od ${shortTime(person.start_time)}` : ''
    const until = early ? `do ${shortTime(person.end_time)}` : ''
    const title = [from, until].filter(Boolean).join(' ')
    const group = groups.get(title)
    if (group) group.people.push(person)
    else {
      // First those of the whole shift, then those who leave earlier, then those who come later, each by the clock.
      const order: [number, number] = [late ? 2 : early ? 1 : 0, late ? start : end]
      groups.set(title, { title, whole: !title, people: [person], order })
    }
  }
  return [...groups.values()]
    .sort((a, b) => a.order[0] - b.order[0] || a.order[1] - b.order[1])
    .map(({ title, whole, people }) => ({ title, whole, people }))
}

/** "Całą zmianę z Tobą (3)", "Do 14:00 (4)", "Od 13:00 (4)" */
export function groupTitle({ title, whole, people }: CoworkerGroup): string {
  const words = whole ? 'Całą zmianę z Tobą' : title.charAt(0).toUpperCase() + title.slice(1)
  return `${words} (${people.length})`
}

const NAMED = 3
const others = (n: number) => countWords(n, ['inna osoba', 'inne osoby', 'innych osób'])

/**
 * "Adam Szczepański, Halina Olszewska i 4 osoby do 14:00": first the names of those who are there the whole shift, then
 * how many more. A few names are enough to know who is around; everyone is in the list under it.
 */
export function coworkersText(groups: CoworkerGroup[]): string {
  const whole = groups.find((group) => group.whole)?.people.map((person) => person.name) ?? []
  const part = groups.filter((group) => !group.whole)
  const met = part.reduce((sum, group) => sum + group.people.length, 0)
  // One person more than we name fits as well as "i 1 inna osoba".
  if (!met && whole.length <= NAMED + 1) return whole.join(', ')
  if (whole.length > NAMED) return `${whole.slice(0, NAMED).join(', ')} i ${others(whole.length - NAMED + met)}`
  const rest = part.length === 1 ? `${people(met)} ${part[0].title}` : `${people(met)} przez część zmiany`
  return whole.length ? `${whole.join(', ')} i ${rest}` : rest
}
