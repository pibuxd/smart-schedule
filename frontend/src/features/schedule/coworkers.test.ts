import { describe, expect, it } from 'vitest'

import type { CoworkerOut, MyShiftOut } from '../../api/generated/model'
import { coworkerGroups, coworkersText, groupTitle } from './coworkers'

const person = (name: string, start_time: string, end_time: string): CoworkerOut => ({
  name,
  position_name: 'Sprzedawca',
  start_time,
  end_time,
})

function mine(start: string, end: string, people: CoworkerOut[]): MyShiftOut {
  return {
    id: 'a1',
    date: '2027-02-01',
    start_at: `2027-02-01T${start}:00+01:00`,
    end_at: `2027-02-01T${end}:00+01:00`,
    start_time: start,
    end_time: end,
    hours: 8,
    location_name: 'Rynek',
    position_name: 'Sprzedawca',
    shift_type_name: '',
    away: false,
    coworkers: people.map((p) => p.name),
    coworker_shifts: people,
  }
}

const titles = (shift: MyShiftOut) => coworkerGroups(shift).map(groupTitle)

describe('co-workers of a shift', () => {
  it('puts first those who are there all the time, then those who leave, then those who come', () => {
    const shift = mine('13:00', '21:00', [
      person('Dawid Mazurek', '06:00', '14:00'),
      person('Ewa Bąk', '10:00', '18:00'),
      person('Adam Szczepański', '13:00', '21:00'),
      person('Ola Kos', '12:00', '22:00'), // longer than me on both sides: the whole of my shift
      person('Jan Zych', '17:00', '23:00'),
      person('Iga Wrona', '15:00', '16:30'),
    ])
    const groups = coworkerGroups(shift)
    expect(groups.map(groupTitle)).toEqual([
      'Całą zmianę z Tobą (2)',
      'Do 14:00 (1)',
      'Do 18:00 (1)',
      'Od 15:00 do 16:30 (1)',
      'Od 17:00 (1)',
    ])
    expect(groups[0].people.map((p) => p.name)).toEqual(['Adam Szczepański', 'Ola Kos'])
  })

  it('counts a shift over midnight on the right day', () => {
    const night = mine('22:00', '06:00', [
      person('Całą noc', '22:00', '06:00'),
      person('Do północy', '16:00', '00:00'),
      person('Od pierwszej', '01:00', '09:00'), // starts on the next day
      person('Nad ranem', '04:00', '05:00'),
    ])
    expect(titles(night)).toEqual(['Całą zmianę z Tobą (1)', 'Do 0:00 (1)', 'Od 1:00 (1)', 'Od 4:00 do 5:00 (1)'])
    // My morning shift and somebody who finishes the night.
    expect(titles(mine('04:00', '12:00', [person('Nocna', '20:00', '05:00')]))).toEqual(['Do 5:00 (1)'])
  })

  it('names in one sentence those of the whole shift and counts the rest', () => {
    const whole = (names: string[]) => names.map((name) => person(name, '13:00', '21:00'))
    const early = (n: number) => Array.from({ length: n }, (_, i) => person(`R${i}`, '06:00', '14:00'))
    const text = (people: CoworkerOut[]) => coworkersText(coworkerGroups(mine('13:00', '21:00', people)))
    expect(text(whole(['Anna', 'Marek']))).toBe('Anna, Marek')
    expect(text(whole(['A', 'B', 'C', 'D']))).toBe('A, B, C, D') // not "i 1 inna osoba"
    expect(text(whole(['A', 'B', 'C', 'D', 'E']))).toBe('A, B, C i 2 inne osoby')
    expect(text(whole(['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']))).toBe('A, B, C i 5 innych osób')
    expect(text([...whole(['A', 'B']), ...early(4)])).toBe('A, B i 4 osoby do 14:00')
    expect(text([...whole(['A', 'B', 'C', 'D']), ...early(4)])).toBe('A, B, C i 5 innych osób')
    expect(text(early(1))).toBe('1 osoba do 14:00')
    expect(text([...early(1), person('P', '17:00', '23:00')])).toBe('2 osoby przez część zmiany')
  })
})
