import { describe, expect, it } from 'vitest'

import type { VersionOut } from '../../api/generated/model'
import { verdict } from './verdict'

const base = {
  id: 'v1',
  status: 'draft',
  editable: true,
  history: [{ id: 'v1' }],
  scores: { holes: 0, hard_violations: 0, unscored_requests: 0 },
  rules: [],
  unmet_requests: [],
  hard_problems: [],
} as unknown as VersionOut

const make = (patch: Record<string, unknown>) => ({ ...base, ...patch, scores: { ...base.scores, ...(patch.scores ?? {}) } }) as VersionOut

describe('verdict', () => {
  it('praises a schedule with nothing to check', () => {
    expect(verdict(base)).toBe('Wszystkie zmiany obsadzone, zasady i prośby spełnione.')
  })

  it('puts holes and hard problems first', () => {
    expect(verdict(make({ scores: { holes: 2 } }))).toContain('2 zmiany bez obsady')
    expect(verdict(make({ scores: { holes: 2 }, hard_problems: ['Ewa ma dwie zmiany.'] }))).toContain('łamie zasady bez wyjątków')
    // Kept by the manager on purpose (fewer experienced people): not a reason to hold the schedule back.
    expect(verdict(make({ scores: { hard_violations: 1 }, accepted_problems: ['Ma być doświadczona osoba.'] })))
      .toBe('Wszystkie zmiany obsadzone, zasady i prośby spełnione.')
  })

  it('says "ją" about one empty shift', () => {
    expect(verdict(make({ scores: { holes: 1 } }))).toBe('Brakuje ludzi: 1 zmiana bez obsady. Sprawdź ją w tabeli poniżej.')
  })

  it('tells what to do about a broken rule in a draft, a published schedule and an older version', () => {
    const broken = { hard_problems: ['Ewa ma dwie zmiany.'] }
    expect(verdict(make(broken))).toBe('Ten grafik łamie zasady bez wyjątków. Popraw go, zanim go opublikujesz.')
    // It is published already, so nothing about publishing it.
    const published = { ...broken, status: 'published', editable: false }
    expect(verdict(make(published))).toBe('Ten grafik łamie zasady bez wyjątków. Wybierz „Popraw grafik”, żeby to zmienić.')
    // While a newer draft is open there is no such button.
    expect(verdict(make({ ...published, history: [{ id: 'v2' }, { id: 'v1' }] }))).toBe('Ten grafik łamie zasady bez wyjątków.')
    expect(verdict(make({ ...broken, status: 'superseded', editable: false }))).toBe('Ten grafik łamie zasady bez wyjątków.')
  })

  it('counts what is left to look at', () => {
    const data = make({
      rules: [
        { hard: false, broken: 1 },
        { hard: false, broken: 0 },
      ],
      unmet_requests: [{ kind: 'text' }, { kind: 'unscored' }],
      scores: { unscored_requests: 1 },
    })
    expect(verdict(data)).toBe('Wszystkie zmiany obsadzone. Do sprawdzenia: 3 rzeczy, opisane niżej.')
  })

  it('does not call a rule the manager overruled "spełniona"', () => {
    const data = make({ rules: [{ hard: true, broken: 1, percent: 87.5 }, { hard: true, broken: 0, percent: 95 }] })
    expect(verdict(data)).toBe('Wszystkie zmiany obsadzone. Do sprawdzenia: 1 rzecz, opisana niżej.')
  })

  it('does not call a partly kept rule "spełniona"', () => {
    const data = make({ rules: [{ hard: false, broken: 0, percent: 95 }, { hard: false, broken: 0, percent: null }] })
    expect(verdict(data)).toBe('Wszystkie zmiany obsadzone. Do sprawdzenia: 1 rzecz, opisana niżej.')
  })

  it('counts every unmet request, not only the listed ones', () => {
    const data = make({ unmet_requests: [{ kind: 'text' }, { kind: 'instruction' }], unmet_request_count: 31 })
    expect(verdict(data)).toBe('Wszystkie zmiany obsadzone. Do sprawdzenia: 32 rzeczy, opisane niżej.')
  })
})
