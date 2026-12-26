import { describe, expect, it } from 'vitest'

import { calendarWeeks, firstGridDay, firstShownDay } from '../../lib/calendar-weeks'
import { cellHours, describeMark, NEUTRAL } from './marks'

describe('availability marks', () => {
  it('describes hours in plain words, including nights', () => {
    expect(describeMark({ state: 'prefer', from: '22:00', to: '06:00' })).toBe('chętnie, tylko 22:00–06:00 (do rana)')
    expect(describeMark({ state: 'cannot', from: null, to: null })).toBe('nie mogę')
    // "Nie mogę od 9 do 11" is marked as "mogę do 9:00 lub od 11:00" ("nie mogę" is always the whole day).
    const rest = { state: 'neutral' as const, from: '00:00', to: '09:00', from2: '11:00', to2: '00:00' }
    expect(describeMark(rest)).toBe('mogę, tylko do 09:00 lub od 11:00')
    expect(cellHours(rest)).toBe('do 9/od 11')
    expect(describeMark({ state: 'prefer', from: '14:00', to: '00:00' })).toBe('chętnie, tylko od 14:00')
    expect(cellHours({ state: 'prefer', from: '14:00', to: '22:30' })).toBe('14–22:30')
    expect(cellHours(NEUTRAL)).toBeNull()
    const two = { state: 'neutral' as const, from: '06:00', to: '10:00', from2: '16:00', to2: '22:00' }
    expect(describeMark(two)).toBe('mogę, tylko 06:00–10:00 lub 16:00–22:00')
    expect(describeMark({ ...two, oneShift: true })).toBe('mogę, tylko 06:00–10:00 albo 16:00–22:00 (jedna zmiana)')
    expect(cellHours(two)).toBe('6–10/16–22')
  })

  it('lays the period out in Monday-first weeks', () => {
    const weeks = calendarWeeks('2026-12-01', '2026-12-31')
    expect(weeks).toHaveLength(5)
    expect(weeks[0][0]).toBeNull() // 1 December 2026 is a Tuesday
    expect(weeks[0][1]).toBe('2026-12-01')
    expect(weeks[4].filter(Boolean)).toEqual(['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31'])
  })

  it('starts the month at the first day that can still be marked (Piotr, 30.11.2026)', () => {
    const days = (from: string, to: string) => {
      const out = new Set<string>()
      for (let d = Number(from.slice(8)); d <= Number(to.slice(8)); d++) out.add(`${from.slice(0, 8)}${String(d).padStart(2, '0')}`)
      return out
    }
    // 30 November, nothing asked: November from today's week only (a Monday, so one row).
    const november = firstShownDay('2026-11-01', '2026-11-30', days('2026-11-01', '2026-11-29'), '2026-11-30')
    expect(november).toBe('2026-11-30')
    expect(calendarWeeks('2026-11-01', '2026-11-30', november)).toEqual([['2026-11-30', null, null, null, null, null, null]])
    // The first half of December is already arranged and the manager asks for the rest: from 15 December's week.
    const december = firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-14'), '2026-11-20')
    expect(december).toBe('2026-12-15')
    expect(firstGridDay('2026-12-01', december)).toBe('2026-12-14')
    expect(calendarWeeks('2026-12-01', '2026-12-31', december)[0][0]).toBe('2026-12-14')
    // Nothing left to mark: today's week in this month, the whole of a later month.
    expect(firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-31'), '2026-12-10')).toBe('2026-12-10')
    expect(firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-31'), '2026-11-30')).toBe('2026-12-01')
    expect(firstGridDay('2026-12-01', '2026-12-03')).toBe('2026-12-01')
    // Nothing locked: the whole month.
    expect(calendarWeeks('2027-01-01', '2027-01-31', firstShownDay('2027-01-01', '2027-01-31', new Set(), '2026-11-30'))).toHaveLength(5)
  })
})
