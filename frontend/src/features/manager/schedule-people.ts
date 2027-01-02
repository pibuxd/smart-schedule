// The view "Ludzie i godziny": a day is its people from the earliest shift to the latest, without the names of shifts.

import type { VersionShiftOut } from '../../api/generated/model'
import type { GridRow } from './schedule-grid'

/** `parts`: who starts before noon, and who starts later. */
export type PeopleDay = { date: string; parts: [VersionShiftOut[], VersionShiftOut[]] }

const NOON = '12:00'
/** From this hour on a shift is a night one in the heading. */
const NIGHT = '20:00'

/**
 * The position that goes without saying on the shifts: the one at least half of them have. Null when no position is that
 * common, and then every shift names its own.
 */
export function usualPosition(shifts: VersionShiftOut[]): { id: string; name: string } | null {
  const counts = new Map<string, number>()
  for (const { position_id: id } of shifts) counts.set(id, (counts.get(id) ?? 0) + 1)
  const [id, count] = [...counts].sort((a, b) => b[1] - a[1])[0] ?? ['', 0]
  const usual = shifts.find((s) => s.position_id === id)
  return usual && count * 2 >= shifts.length ? { id, name: usual.position_name } : null
}

/** The order depends on the hours and positions only, never on the people: whoever is moved, the places stay put. */
export function peopleDays(rows: GridRow[], usual: { id: string } | null): PeopleDay[] {
  const order = (a: VersionShiftOut, b: VersionShiftOut) =>
    a.start_time.localeCompare(b.start_time) ||
    a.end_time.localeCompare(b.end_time) ||
    Number(a.position_id === usual?.id) - Number(b.position_id === usual?.id) ||
    a.position_name.localeCompare(b.position_name, 'pl')
  return rows.map(({ date, cells }) => {
    const shifts = Object.values(cells).flat().sort(order)
    return { date, parts: [shifts.filter((s) => s.start_time < NOON), shifts.filter((s) => s.start_time >= NOON)] }
  })
}

/** The headings over the two parts of the days. */
export function partNames(days: PeopleDay[]): [string, string] {
  const night = days.some((day) => day.parts[1].some((s) => s.start_time >= NIGHT))
  return ['Rano', night ? 'Po południu i w nocy' : 'Po południu']
}

/**
 * How many people stand side by side before and after noon. Everybody, when one line can take them (`most` people, names
 * in two lines). Else the split that leaves the days lowest, with at most `room` people in a line, whose names fit in one.
 * The same for every day, so the afternoon starts in one place down the month.
 */
export function peopleColumns(days: PeopleDay[], most: number, room: number): [number, number] {
  const [morning, later] = [0, 1].map((part) => Math.max(0, ...days.map((day) => day.parts[part].length)))
  if (morning + later <= most) return [morning, later]
  let best: [number, number] = [morning && 1, later && 1]
  let lowest = Infinity
  for (let inLine = 1; inLine <= room; inLine++) {
    for (let before = 0; before <= inLine; before++) {
      const after = inLine - before
      if ((morning > 0) !== (before > 0) || (later > 0) !== (after > 0)) continue
      const lines = days.reduce(
        (sum, { parts }) => sum + Math.max(Math.ceil(parts[0].length / (before || 1)), Math.ceil(parts[1].length / (after || 1))),
        0,
      )
      if (lines < lowest) [best, lowest] = [[before, after], lines]
    }
  }
  return best
}
