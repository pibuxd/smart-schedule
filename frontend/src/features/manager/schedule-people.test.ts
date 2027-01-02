import { describe, expect, it } from 'vitest'

import type { VersionShiftOut } from '../../api/generated/model'
import { buildGrid } from './schedule-grid'
import { partNames, peopleColumns, type PeopleDay, peopleDays, usualPosition } from './schedule-people'

let count = 0
const shift = (hours: string, position = 'Sprzedawca', extra: Partial<VersionShiftOut> = {}) => {
  const [start, end] = hours.split('–')
  return {
    id: `s${++count}`, date: '2026-12-01', start_time: start, end_time: end, shift_type_id: `t${hours}`, shift_type_name: hours,
    position_id: position, position_name: position, employee_id: 'e1', employee_name: 'Ola Kos', ...extra,
  } as VersionShiftOut
}

const daysOf = (shifts: VersionShiftOut[]) => peopleDays(buildGrid(shifts, '2026-12-01', '2026-12-02').rows, usualPosition(shifts))
const words = (shifts: VersionShiftOut[]) => shifts.map((s) => `${s.start_time}–${s.end_time} ${s.position_name}`)

describe('usualPosition', () => {
  it('is the one at least half of the shifts have; otherwise every shift says its own', () => {
    const [a, b, c] = ['Sprzedawca', 'Kierowca', 'Piekarz'].map((p) => shift('06:00–14:00', p))
    expect(usualPosition([a, a, b])).toEqual({ id: 'Sprzedawca', name: 'Sprzedawca' })
    expect(usualPosition([a, b, c])).toBeNull()
    expect(usualPosition([])).toBeNull()
  })
})

describe('peopleDays', () => {
  it('puts a day in the order of hours, in two parts, a named position before the usual one', () => {
    const own = { shift_type_id: null, shift_type_name: '', own_hours: true }
    const days = daysOf([
      shift('13:30–20:00'),
      shift('06:00–14:00'),
      shift('06:00–14:00', 'Kierownik zmiany'),
      shift('06:00–12:00'),
      shift('12:00–16:00', 'Sprzedawca', own),
      shift('13:30–20:00', 'Kierownik zmiany'),
    ])
    expect(days.map((day) => day.date)).toEqual(['2026-12-01', '2026-12-02'])
    expect(words(days[0].parts[0])).toEqual(['06:00–12:00 Sprzedawca', '06:00–14:00 Kierownik zmiany', '06:00–14:00 Sprzedawca'])
    expect(words(days[0].parts[1])).toEqual(['12:00–16:00 Sprzedawca', '13:30–20:00 Kierownik zmiany', '13:30–20:00 Sprzedawca'])
    expect(days[1].parts).toEqual([[], []])
  })

  it('keeps the places where they are when people change', () => {
    const shifts = [shift('06:00–14:00'), shift('06:00–14:00'), shift('14:00–22:00')]
    const ids = (list: VersionShiftOut[]) => daysOf(list)[0].parts.flat().map((s) => s.id)
    const [first, second, third] = shifts
    expect(ids([{ ...first, employee_id: null }, { ...second, employee_name: 'Adam Bąk' }, third])).toEqual(ids(shifts))
  })
})

it('names the later part after what is in it', () => {
  expect(partNames(daysOf([shift('06:00–14:00'), shift('13:30–20:00')]))).toEqual(['Rano', 'Po południu'])
  expect(partNames(daysOf([shift('06:00–14:00'), shift('22:00–06:00')]))).toEqual(['Rano', 'Po południu i w nocy'])
})

describe('peopleColumns', () => {
  const day = (morning: number, later: number): PeopleDay => ({
    date: '2026-12-01',
    parts: [Array.from({ length: morning }, () => shift('06:00–14:00')), Array.from({ length: later }, () => shift('14:00–22:00'))],
  })

  it('puts everybody side by side when one line can take them, on the busiest day too', () => {
    expect(peopleColumns([day(3, 2), day(2, 4)], 8, 7)).toEqual([3, 4])
    expect(peopleColumns([day(4, 4)], 8, 7)).toEqual([4, 4])
  })

  it('else takes the split that leaves the days lowest, without more people in a line than that needs', () => {
    expect(peopleColumns([day(5, 6)], 8, 7)).toEqual([3, 3])
    expect(peopleColumns([day(2, 9)], 8, 7)).toEqual([1, 5])
  })

  it('gives no room to a part that nobody works in', () => {
    expect(peopleColumns([day(0, 20)], 8, 7)).toEqual([0, 7])
    expect(peopleColumns([day(20, 0)], 8, 7)).toEqual([7, 0])
    expect(peopleColumns([day(0, 0)], 8, 7)).toEqual([0, 0])
  })
})
