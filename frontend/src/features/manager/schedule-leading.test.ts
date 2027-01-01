import { afterEach, describe, expect, it } from 'vitest'

import type { RuleResultOut, VersionShiftOut } from '../../api/generated/model'
import { buildGrid } from './schedule-grid'
import { breachesByShift, inGridOrder, nextHole, openFold } from './schedule-leading'

const shift = (id: string, date: string, start: string, employee: string | null = 'e1') =>
  ({
    id,
    date,
    start_time: start,
    end_time: '22:00',
    shift_type_id: start,
    shift_type_name: start,
    position_id: 'p1',
    position_name: 'Sprzedawca',
    employee_id: employee,
  }) as VersionShiftOut

describe('inGridOrder', () => {
  it('goes day by day, in a day column by column', () => {
    const shifts = [shift('c', '2026-12-02', '06:00'), shift('b', '2026-12-01', '14:00'), shift('a', '2026-12-01', '06:00')]
    expect(inGridOrder(buildGrid(shifts, '2026-12-01', '2026-12-02')).map((s) => s.id)).toEqual(['a', 'b', 'c'])
  })
})

describe('nextHole', () => {
  const shifts = [
    shift('a', '2026-12-01', '06:00'),
    shift('b', '2026-12-02', '06:00', null),
    shift('c', '2026-12-02', '14:00', null),
    shift('d', '2026-12-04', '06:00', null),
  ]
  const from = (day: string, last: string | null = null) => nextHole(shifts, day, last)?.id

  it('starts on the day on screen and goes on to the next one of the same day', () => {
    expect(from('2026-12-01')).toBe('b')
    expect(from('2026-12-02', 'b')).toBe('c')
    expect(from('2026-12-02', 'c')).toBe('d')
    // Another day was chosen since: from that day.
    expect(from('2026-12-03', 'b')).toBe('d')
  })

  it('begins again after the last one, and ends when everybody has a person', () => {
    expect(from('2026-12-04', 'd')).toBe('b')
    expect(from('2026-12-05')).toBe('b')
    expect(nextHole(shifts.slice(0, 1), '2026-12-01', null)).toBeUndefined()
  })

  it('goes on from a shift that has got a person in the meantime', () => {
    const filled = shifts.map((s) => (s.id === 'b' ? { ...s, employee_id: 'e1' } : s))
    expect(nextHole(filled, '2026-12-02', 'b')?.id).toBe('c')
  })
})

describe('breachesByShift', () => {
  it('says on each shift what it breaks, and which of it only together with others', () => {
    const rules = [
      { label: 'Odpoczynek między zmianami', breaches: [{ text: 'Ewa: 8 h.', shift_ids: ['a', 'b'] }] },
      { label: 'Cel godzin', breaches: [{ text: 'Ewa ma 80 h.', shift_ids: ['a'], together: true }] },
      { label: 'Z dawnego serwera' },
    ] as RuleResultOut[]
    const found = breachesByShift(rules)
    expect(found.get('a')).toEqual([
      { text: 'Odpoczynek między zmianami: Ewa: 8 h.', together: false },
      { text: 'Cel godzin: Ewa ma 80 h.', together: true },
    ])
    expect(found.get('b')).toHaveLength(1)
    expect(found.size).toBe(2)
  })
})

describe('openFold', () => {
  afterEach(() => document.body.replaceChildren())

  it('unfolds the list and puts the focus on its heading', () => {
    document.body.innerHTML = '<details id="zasady"><summary tabindex="0">Zasady</summary>treść</details>'
    openFold('zasady')
    expect(document.querySelector('details')!.open).toBe(true)
    expect(document.activeElement).toBe(document.querySelector('summary'))
    expect(() => openFold('nie-ma')).not.toThrow()
  })
})
