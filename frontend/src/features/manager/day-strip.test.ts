import { describe, expect, it } from 'vitest'

import { firstDay, nextHole } from './day-strip'

const days = [0, 2, 0, 1].map((holes, i) => ({ date: `2026-12-0${i + 1}`, holes }))

describe('the day a phone shows', () => {
  it('starts a draft on the first day that still needs people', () => {
    expect(firstDay(days, '2026-11-20', true)).toBe('2026-12-02')
    expect(firstDay(days, '2026-12-03', true)).toBe('2026-12-04') // the 2nd has passed
  })

  it('starts a published schedule on today, or on its first day', () => {
    expect(firstDay(days, '2026-12-03', false)).toBe('2026-12-03')
    expect(firstDay(days, '2027-01-05', false)).toBe('2026-12-01')
  })

  it('goes round the days with an empty shift', () => {
    expect(nextHole(days, '2026-12-01')).toBe('2026-12-02')
    expect(nextHole(days, '2026-12-02')).toBe('2026-12-04')
    expect(nextHole(days, '2026-12-04')).toBe('2026-12-02')
    expect(nextHole([days[0], days[1]], '2026-12-02')).toBeUndefined()
  })
})
