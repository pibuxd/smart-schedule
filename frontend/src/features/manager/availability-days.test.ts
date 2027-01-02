import { describe, expect, it } from 'vitest'

import type { GridDayOut, GridEmployeeOut } from '../../api/generated/model'
import { countCannot, dayWords, stateOf } from './availability-days'

const period = {
  id: 'p1',
  location_id: 'l1',
  location_name: 'Wieliczka',
  start: '2026-12-01',
  end: '2026-12-02',
  status: 'collecting' as const,
  deadline: '2026-11-24',
  requested_at: null,
}
const day = (fields: Partial<GridDayOut>): GridDayOut => ({
  date: '2026-12-01',
  state: 'neutral',
  from_time: null,
  to_time: null,
  late: false,
  ...fields,
})
const person = (fields: Partial<GridEmployeeOut> = {}): GridEmployeeOut => ({
  id: 'e1',
  name: 'Anna Wróbel',
  positions: [],
  submitted_at: null,
  late_days: 0,
  days: [],
  ...fields,
})

describe('a day of "Kto kiedy może"', () => {
  it('is unknown until the person sends their availability, and "mogę" after that', () => {
    expect(stateOf(person(), undefined)).toBe('unknown')
    expect(stateOf(person(), day({}))).toBe('unknown')
    expect(stateOf(person({ submitted_at: '2026-11-20T10:00:00Z' }), undefined)).toBe('neutral')
  })

  it('says what was marked also before it is sent, and what the manager wrote in', () => {
    expect(stateOf(person(), day({ state: 'cannot' }))).toBe('cannot')
    expect(stateOf(person(), day({ state: 'prefer' }))).toBe('prefer')
    expect(stateOf(person(), day({ to_time: '15:00:00' }))).toBe('neutral')
    expect(stateOf(person(), day({ by_manager: true }))).toBe('neutral')
  })

  it('has words of its own when nothing was sent', () => {
    expect(dayWords('2026-12-01', 'unknown', undefined)).toBe('wtorek 1 grudnia: nie wysłano')
  })
})

describe('the count of people who cannot work', () => {
  it('marks a day as hard from one person in three', () => {
    const cannot = [day({ state: 'cannot' })]
    const of = (total: number) =>
      countCannot({ period, employees: Array.from({ length: total }, (_, n) => person({ id: `e${n}`, days: n < 2 ? cannot : [] })) })
    expect(of(6)).toEqual([
      { date: '2026-12-01', cannot: 2, hard: true },
      { date: '2026-12-02', cannot: 0, hard: false },
    ])
    expect(of(7)[0]).toEqual({ date: '2026-12-01', cannot: 2, hard: false })
  })
})
