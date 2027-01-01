import { describe, expect, it } from 'vitest'

import type { MyShiftOut } from '../../api/generated/model'
import { buildRows } from './rows'

function shift(date: string, id = date): MyShiftOut {
  return {
    id,
    date,
    start_at: `${date}T06:00:00+01:00`,
    end_at: `${date}T14:00:00+01:00`,
    start_time: '06:00',
    end_time: '14:00',
    hours: 8,
    location_name: 'Wieliczka – Rynek',
    position_name: 'Sprzedawca',
    shift_type_name: 'Ranna',
    away: false,
    coworkers: [],
  }
}

describe('Mój grafik list', () => {
  it('shows days off between shifts and a line at each new week', () => {
    const rows = buildRows(shift('2026-11-13'), [shift('2026-11-14'), shift('2026-11-16')])
    expect(rows.map((r) => r.kind)).toEqual(['week', 'shift', 'off', 'week', 'shift'])
    expect(rows[3]).toMatchObject({ label: 'Tydzień 16–22 listopada' })
  })

  it('sums up each week, with the nearest shift and those that are over', () => {
    const rows = buildRows(
      shift('2026-11-13'),
      [shift('2026-11-14'), { ...shift('2026-11-16'), hours: 7.5 }],
      '2026-11-24',
      undefined,
      [shift('2026-11-12'), shift('2026-11-13'), shift('2026-11-02')], // one given twice, one of an earlier week
    )
    const weeks = rows.flatMap((row) => (row.kind === 'week' ? [`${row.label}: ${row.total ?? 'bez zmian'}`] : []))
    expect(weeks).toEqual([
      'Tydzień 9–15 listopada: 3 zmiany · 24 godz.',
      'Tydzień 16–22 listopada: 1 zmiana · 7,5 godz.',
      'Tydzień 23–29 listopada: bez zmian',
    ])
  })

  it('goes on to the end of the published schedule, so a free last day is shown', () => {
    const rows = buildRows(shift('2026-12-29'), [shift('2026-12-30')], '2026-12-31')
    expect(rows.map((r) => r.kind)).toEqual(['week', 'shift', 'off'])
    expect(buildRows(shift('2026-12-30'), [], '2026-12-31').map((r) => r.kind)).toEqual(['week', 'off'])
  })

  it('calls a day off only a day of a published schedule', () => {
    // Tests of PR #82 (26.11.2026): with November and February published, December and January looked free.
    const published = [
      { start: '2026-11-26', end: '2026-11-30' },
      { start: '2027-02-01', end: '2027-02-28' },
    ]
    const rows = buildRows(shift('2026-11-30'), [shift('2027-02-01')], '2027-02-02', published)
    expect(rows.map((r) => r.kind)).toEqual(['unpublished', 'week', 'shift', 'off'])
    expect(rows[0]).toMatchObject({ from: new Date(2026, 11, 1), to: new Date(2027, 0, 31) })
    expect(rows[1]).toMatchObject({ label: 'Tydzień 1–7 lutego' })
  })

  it('lists the second shift of the day of the nearest shift', () => {
    // Two shifts in one day ("lub: mogę w obu"): the card shows the first one, so the list must show the other.
    const evening = { ...shift('2026-11-13', 'evening'), start_time: '18:00', end_time: '22:00' }
    const rows = buildRows(shift('2026-11-13'), [evening, shift('2026-11-14')], '2026-11-15')
    expect(rows.map((r) => r.kind)).toEqual(['week', 'shift', 'shift', 'off'])
    expect(rows[1]).toMatchObject({ shift: { id: 'evening' } })
    // The nearest shift itself is on the card, never in the list, also on a day outside my locations' schedules.
    const free = buildRows(shift('2026-11-13'), [], '2026-11-14', [{ start: '2026-11-14', end: '2026-11-30' }])
    expect(free.map((r) => r.kind)).toEqual(['week', 'off'])
  })
})
