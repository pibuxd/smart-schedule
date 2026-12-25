import { describe, expect, it } from 'vitest'

import { accessWords, dayWords } from './words'

const TODAY = new Date(2026, 11, 25)

describe('team panel words', () => {
  it('adds the year only when it is not this year', () => {
    expect(dayWords('2026-12-31', TODAY)).toBe('31 grudnia')
    expect(dayWords('2027-01-02', TODAY)).toBe('2 stycznia 2027')
  })

  it('says where access stands', () => {
    const none = { kind: 'none', ends_at: null, read_only: true, days_left: 0 } as const
    expect(accessWords(none, TODAY)).toBe('Bez dostępu')
    const ends_at = '2027-01-12T10:00:00+01:00'
    expect(accessWords({ kind: 'trial', ends_at, read_only: false, days_left: 18 }, TODAY)).toBe(
      'Okres próbny do 12 stycznia 2027',
    )
    expect(accessWords({ kind: 'code', ends_at: '2026-12-03T10:00:00+01:00', read_only: true, days_left: 0 }, TODAY)).toBe(
      'Dostęp minął 3 grudnia',
    )
  })
})
