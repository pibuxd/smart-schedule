import { describe, expect, it } from 'vitest'

import type { PeriodSummaryOut } from '../../api/generated/model'
import { afterSteps, STEPS, stepsOf } from './first-steps'

const TODAY = new Date(2027, 0, 10)
const period: PeriodSummaryOut = {
  id: 'p1',
  start: '2027-02-01',
  end: '2027-02-28',
  status: 'collecting',
  deadline: '2027-01-25',
  availability_requested_at: null,
  submitted: 2,
  missing: ['Anna Wróbel'],
  late_days: 0,
  latest_version_id: null,
  latest_version_status: null,
  active_run_id: null,
  manual_changes: 0,
  experienced_short: [],
}

describe('stepsOf', () => {
  it('goes through the steps in order, whatever was done first', () => {
    expect(STEPS.map((step) => step.number)).toEqual([1, 2, 3, 4, 5])
    const invitedFirst = stepsOf({ setup_missing: ['positions', 'shift_types', 'staffing'], period: null })
    expect(invitedFirst.current?.key).toBe('positions')
    expect(invitedFirst.states).toEqual(['current', 'later', 'later', 'done', 'later'])
  })

  it('ends with the period', () => {
    expect(stepsOf({ setup_missing: [], period: null }).current?.key).toBe('period')
    expect(stepsOf({ setup_missing: [], period })).toEqual({ current: null, states: Array(5).fill('done') })
  })
})

describe('afterSteps', () => {
  const words = (change: Partial<PeriodSummaryOut>) => afterSteps({ ...period, ...change }, TODAY).words

  it('says what is next until the first schedule is out', () => {
    expect(words({})).toBe('Teraz poproś pracowników o dyspozycje.')
    expect(words({ availability_requested_at: '2027-01-08T10:00:00Z' })).toBe('Czekasz na dyspozycje: 2 z 3.')
    expect(words({ missing: [] })).toBe('Możesz ułożyć pierwszy grafik.')
    expect(words({ deadline: '2027-01-09' })).toBe('Możesz ułożyć pierwszy grafik.')
    expect(words({ active_run_id: 'r1' })).toBe('Układam pierwszy grafik…')
    expect(words({ latest_version_status: 'draft' })).toBe('Pierwszy grafik czeka na publikację.')
  })
})
