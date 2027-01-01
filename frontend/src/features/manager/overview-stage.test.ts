import { describe, expect, it } from 'vitest'

import type { LocationSummaryOut, PeriodSummaryOut } from '../../api/generated/model'
import { parseDate } from '../../lib/dates'
import { inOrder, overviewSentence, standingOf, type Stage, type Standing } from './overview-stage'

const today = parseDate('2027-01-15')

const period = (over: Partial<PeriodSummaryOut> = {}): PeriodSummaryOut => ({
  id: 'p1',
  start: '2027-02-01',
  end: '2027-02-28',
  status: 'collecting',
  deadline: '2027-01-25',
  availability_requested_at: '2027-01-10T10:00:00+01:00',
  submitted: 2,
  missing: ['Anna Wróbel'],
  late_days: 0,
  latest_version_id: null,
  latest_version_status: null,
  active_run_id: null,
  manual_changes: 0,
  experienced_short: [],
  ...over,
})

const location = (over: Partial<LocationSummaryOut> = {}): LocationSummaryOut => ({
  id: 'l1',
  name: 'Skawina',
  address: '',
  group_id: null,
  group_name: null,
  schedule_period: 'month',
  availability_deadline_days: 7,
  handover_without_approval: false,
  archived: false,
  employees: 3,
  pending_invitations: 0,
  setup_missing: [],
  period: period(),
  ...over,
})

const published = { status: 'published', latest_version_id: 'v1', latest_version_status: 'published' } as const
const stage = (over: Partial<LocationSummaryOut>) => standingOf(location(over), today).stage

describe('standingOf', () => {
  it('tells whose move it is', () => {
    expect(stage({})).toBe('collecting')
    expect(stage({ period: period({ availability_requested_at: null }) })).toBe('ask')
    expect(stage({ period: period({ missing: [] }) })).toBe('arrange')
    expect(stage({ period: period({ deadline: '2027-01-14' }) })).toBe('arrange')
    expect(stage({ period: period({ active_run_id: 'r1' }) })).toBe('arranging')
    expect(stage({ period: period({ status: 'draft', latest_version_status: 'draft' }) })).toBe('publish')
    expect(stage({ period: period({ ...published, latest_version_status: 'draft' }) })).toBe('publish')
    expect(stage({ period: period(published) })).toBe('published')
    expect(stage({ employees: 0, period: period({ missing: [] }) })).toBe('invite')
    expect(stage({ period: null })).toBe('setup')
    // The period chosen before the rest, and nothing published yet: the five steps go on.
    expect(standingOf(location({ setup_missing: ['staffing'] }), today, true).stage).toBe('setup')
  })

  it('asks for new dates once the last schedule is over', () => {
    expect(stage({ period: period({ ...published, start: '2026-12-01', end: '2026-12-31' }) })).toBe('plan')
  })

  it('is about the next period as soon as the current schedule is out', () => {
    const january = period({ ...published, id: 'p0', start: '2027-01-01', end: '2027-01-31' })
    const out = standingOf(location({ period: january, next_period: period() }), today)
    expect([out.stage, out.period?.id, out.other?.id]).toEqual(['collecting', 'p1', 'p0'])
    // Corrections of the current one come first.
    const corrected = { ...january, latest_version_status: 'draft' as const }
    const waiting = standingOf(location({ period: corrected, next_period: period() }), today)
    expect([waiting.stage, waiting.period?.id, waiting.other?.id]).toEqual(['publish', 'p0', 'p1'])
  })
})

describe('inOrder', () => {
  it('puts the manager\'s steps first and keeps the order of names within a stage', () => {
    const rows = (['published', 'collecting', 'arranging', 'collecting', 'arrange', 'publish', 'setup'] as Stage[]).map(
      (s, i) => ({ stage: s, id: `${s}${i}` }),
    )
    expect(inOrder(rows).map((row) => row.id)).toEqual([
      'publish5',
      // "Ułóż grafik" was pressed in one of them: it does not move.
      'arranging2',
      'arrange4',
      'setup6',
      'collecting1',
      'collecting3',
      'published0',
    ])
  })
})

describe('overviewSentence', () => {
  const row = (s: Stage, over: Partial<PeriodSummaryOut> = {}): Standing => ({ stage: s, period: period(over), other: null })

  it('counts what waits, the manager\'s steps first', () => {
    expect(overviewSentence([row('collecting'), row('publish'), row('collecting'), row('published')])).toBe(
      '1 lokal czeka na publikację, 2 zbierają dyspozycje (termin pon 25 stycznia).',
    )
    expect(overviewSentence([...Array.from({ length: 5 }, () => row('arrange')), row('ask')])).toBe(
      '5 lokali czeka na ułożenie grafiku, 1 czeka na Twoją prośbę o dyspozycje.',
    )
    expect(overviewSentence([row('setup'), row('setup'), row('plan')])).toBe(
      '1 lokal czeka na nowy okres grafiku, 2 czekają na przygotowanie.',
    )
    expect(overviewSentence([row('arranging'), row('arranging'), row('collecting')])).toBe(
      'W 2 lokalach układam grafik, 1 zbiera dyspozycje (termin pon 25 stycznia).',
    )
  })

  it('names the nearest of several deadlines', () => {
    expect(overviewSentence([row('collecting', { deadline: '2027-01-27' }), row('collecting')])).toBe(
      '2 lokale zbierają dyspozycje (najbliższy termin pon 25 stycznia).',
    )
  })

  it('says that nothing waits', () => {
    expect(overviewSentence([row('published'), row('published')])).toBe('Wszystkie grafiki są opublikowane.')
    expect(overviewSentence([])).toBe('')
  })

  it('speaks of the schedule, not of "1 lokal", when there is one location', () => {
    expect(overviewSentence([row('publish')])).toBe('Grafik w lutym czeka na publikację.')
    expect(overviewSentence([row('arrange')])).toBe('Grafik w lutym czeka na ułożenie.')
    expect(overviewSentence([row('collecting')])).toBe('Grafik w lutym czeka na dyspozycje (termin pon 25 stycznia).')
    expect(overviewSentence([row('published')])).toBe('Grafik w lutym jest opublikowany.')
    expect(overviewSentence([{ stage: 'setup', period: null, other: null }])).toBe(
      'Zanim ułożysz pierwszy grafik, przygotuj lokal.',
    )
  })
})
