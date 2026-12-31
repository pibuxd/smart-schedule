import { describe, expect, it } from 'vitest'

import { clockTime, differenceSentence, differenceText, hasStarted, isTime, lengthText, minutesBetween, planSentence } from './hours'

describe('hours', () => {
  it('reads times of day', () => {
    expect(isTime('06:00')).toBe(true)
    expect(isTime('6:30')).toBe(true)
    expect(isTime('23:59')).toBe(true)
    expect(isTime('')).toBe(false)
    expect(isTime('24:00')).toBe(false)
    expect(isTime('6')).toBe(false)
  })

  it('counts a night shift into the next day', () => {
    expect(minutesBetween('06:00', '14:30')).toBe(510)
    expect(minutesBetween('22:00', '06:00')).toBe(480)
    expect(minutesBetween('06:00', '06:00')).toBe(24 * 60)
  })

  it('says how much longer or shorter in plain words', () => {
    expect(lengthText(90)).toBe('1 h 30 min')
    expect(lengthText(-120)).toBe('2 h')
    expect(lengthText(45)).toBe('45 min')
    expect(differenceText(60)).toBe('nadgodziny: +1 h')
    expect(differenceText(-150)).toBe('krócej o 2 h 30 min')
    expect(differenceText(0)).toBe('tyle samo godzin')
    expect(differenceSentence(-120)).toBe('Krócej o 2 h')
    expect(planSentence(90)).toBe('Zmiana dłuższa o 1 h 30 min.')
    expect(planSentence(-120)).toBe('Zmiana krótsza o 2 h.')
    expect(planSentence(0)).toBe('Tyle samo godzin, ile teraz.')
  })

  it('knows whether a shift has started', () => {
    const at = (hour: number, minute = 0) => new Date(2026, 10, 20, hour, minute)
    expect(hasStarted('2026-11-20', '09:00', at(8, 59))).toBe(false)
    expect(hasStarted('2026-11-20', '09:00', at(9))).toBe(true)
    expect(hasStarted('2026-11-21', '00:00', at(23))).toBe(false)
  })

  it('writes the clock time with two digits', () => {
    expect(clockTime(new Date(2026, 10, 20, 9, 5))).toBe('09:05')
    // In the location's time, whatever zone the phone is in.
    const moment = new Date('2026-11-13T10:15:00Z')
    const shift = (offset: string) => ({ start_at: `2026-11-13T06:00:00${offset}`, end_at: `2026-11-13T14:00:00${offset}` })
    expect(clockTime(moment, shift('+01:00'))).toBe('11:15')
    expect(clockTime(moment, shift('+02:00'))).toBe('12:15')
    expect(clockTime(moment, shift('Z'))).toBe('10:15')
  })
  it('follows the clock that changes during a night shift', () => {
    const october = { start_at: '2027-10-30T22:00:00+02:00', end_at: '2027-10-31T06:00:00+01:00' }
    expect(clockTime(new Date('2027-10-31T00:30:00Z'), october)).toBe('02:30') // still summer time
    expect(clockTime(new Date('2027-10-31T03:30:00Z'), october)).toBe('04:30')
    const march = { start_at: '2027-03-27T22:00:00+01:00', end_at: '2027-03-28T06:00:00+02:00' }
    expect(clockTime(new Date('2027-03-28T00:30:00Z'), march)).toBe('01:30')
    expect(clockTime(new Date('2027-03-28T02:30:00Z'), march)).toBe('04:30')
  })
})
