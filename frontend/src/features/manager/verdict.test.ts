import { describe, expect, it } from 'vitest'

import type { VersionOut } from '../../api/generated/model'
import { holesScore, requestsScore, rulesScore, standing, verdict } from './verdict'

const period = { status: 'draft', end: '2026-12-31' }
const base = {
  id: 'v1',
  status: 'draft',
  editable: true,
  today: '2026-11-26',
  period,
  history: [{ id: 'v1' }],
  scores: { holes: 0, slots: 20, manager_rules: 91.256, employee_requests: 88, hard_violations: 0, unscored_requests: 0 },
  rules: [{ hard: false, broken: 0, percent: 100 }],
  unmet_requests: [],
  hard_problems: [],
} as unknown as VersionOut

const make = (patch: Record<string, unknown>) => ({ ...base, ...patch, scores: { ...base.scores, ...(patch.scores ?? {}) } }) as VersionOut

const TO_CHECK = 'Do sprawdzenia przed publikacją:'

describe('verdict', () => {
  it('praises a schedule with nothing to check, and only for what was measured', () => {
    expect(verdict(base)).toBe('Wszystko obsadzone, zasady i prośby spełnione.')
    expect(verdict(make({ scores: { requests_measured: false } }))).toBe('Wszystko obsadzone, zasady spełnione.')
    expect(verdict(make({ scores: { rules_measured: false } }))).toBe('Wszystko obsadzone, prośby spełnione.')
    expect(verdict(make({ scores: { rules_measured: false, requests_measured: false } }))).toBe('Wszystko obsadzone.')
    expect(verdict(make({ scores: { slots: 0 } }))).toBe('')
  })

  it('puts hard problems before anything else', () => {
    expect(verdict(make({ scores: { holes: 2 } }))).toBe(TO_CHECK)
    expect(verdict(make({ scores: { holes: 2 }, hard_problems: ['Ewa ma dwie zmiany.'] }))).toContain('łamie zasady bez wyjątków')
    // Kept by the manager on purpose (fewer experienced people): not a reason to hold the schedule back.
    expect(verdict(make({ scores: { hard_violations: 1 }, accepted_problems: ['Ma być doświadczona osoba.'] })))
      .toBe('Wszystko obsadzone, zasady i prośby spełnione.')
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

  it('has something to check whichever number it is about', () => {
    expect(verdict(make({ scores: { unscored_requests: 1 } }))).toBe(TO_CHECK)
    expect(verdict(make({ rules: [{ hard: false, broken: 1, percent: 80 }] }))).toBe(TO_CHECK)
    // Overruled by the manager: nothing to fix, but not kept either.
    expect(verdict(make({ rules: [{ hard: true, broken: 1, percent: 87.5 }] }))).toBe(TO_CHECK)
    expect(verdict(make({ rules: [{ hard: false, broken: 0, percent: 95 }] }))).toBe(TO_CHECK)
    expect(verdict(make({ unmet_requests: [{ kind: 'text' }] }))).toBe(TO_CHECK)
    expect(verdict(make({ unmet_requests: [{ kind: 'instruction' }] }))).toBe(TO_CHECK)
  })

  it('says nothing about publishing what cannot be published, and what to do once the period is over', () => {
    const published = { status: 'published', editable: false, scores: { holes: 3 } }
    expect(verdict(make(published))).toBe('')
    expect(verdict(make({ ...published, today: '2027-01-02' }))).toBe(
      'Ten okres już minął. Jeśli pracował ktoś inny, wybierz „Popraw grafik”, żeby godziny się zgadzały.',
    )
  })
})

describe('the keys above the schedule', () => {
  it('counts the shifts without a person and leads to them', () => {
    expect(holesScore(make({ scores: { holes: 5, slots: 296 } }))).toEqual({
      value: '5 z 296',
      label: 'zmian bez obsady',
      lead: 'Pokaż braki',
      tone: 'problem',
    })
    expect(holesScore(make({ scores: { holes: 1 } })).lead).toBe('Pokaż brak')
    const full = holesScore(base)
    expect(full).toMatchObject({ value: '20 z 20', label: 'zmian ma obsadę', tone: 'good' })
    expect(full.lead).toBeUndefined()
    expect(holesScore(make({ scores: { slots: 0 } }))).toEqual({ value: '0 zmian', label: 'w tym grafiku', tone: 'plain' })
  })

  it('says under the percentage what stands behind it', () => {
    const rules = [{ hard: false, broken: 1, percent: 80 }, { hard: true, broken: 2, percent: 90 }, { hard: false, broken: 0, percent: 95 }]
    expect(rulesScore(make({ rules }))).toMatchObject({ value: '91,3\u00a0%', lead: '2 złamane', to: 'rules' })
    expect(rulesScore(make({ rules: rules.slice(2) })).lead).toBe('1 spełniona częściowo')
    expect(rulesScore(base).lead).toBe('wszystkie spełnione')
  })

  it('leads to the orders of the manager when only they are not kept', () => {
    const unmet_requests = [{ kind: 'instruction' }, { kind: 'instruction' }]
    expect(rulesScore(make({ unmet_requests }))).toMatchObject({ lead: '2 polecenia niespełnione', to: 'orders' })
    const rules = [{ hard: false, broken: 1, percent: 80 }]
    expect(rulesScore(make({ unmet_requests, rules }))).toMatchObject({ lead: '1 złamana', to: 'rules' })
  })

  it('counts every unmet request, not only the listed ones, and not the orders among them', () => {
    const data = make({ unmet_requests: [{ kind: 'text' }, { kind: 'instruction' }], unmet_request_count: 31 })
    expect(requestsScore(data)).toMatchObject({ value: '88\u00a0%', lead: '31 niespełnionych' })
    expect(requestsScore(make({ unmet_requests: [{ kind: 'unscored' }], scores: { unscored_requests: 1 } })).lead).toBe(
      '1 do Twojej oceny',
    )
  })

  it('has no percentage where nothing was measured', () => {
    const nothing = make({ rules: [], scores: { rules_measured: false, requests_measured: false } })
    expect(rulesScore(nothing)).toMatchObject({ value: 'Bez zasad', label: 'w tym lokalu' })
    expect(requestsScore(nothing)).toMatchObject({ value: 'Bez próśb' })
    expect([rulesScore(nothing).lead, requestsScore(nothing).lead]).toEqual([undefined, undefined])
    // Rules there are, but none of them has anything to judge in this schedule.
    const rules = [{ hard: false, broken: 0, percent: null }]
    expect(rulesScore(make({ rules, scores: { rules_measured: false } }))).toMatchObject({ value: 'Zasady', lead: 'nic do oceny' })
  })
})

describe('standing', () => {
  it('says who sees the version on screen', () => {
    expect(standing(base)).toBe('Pracownicy jeszcze tego nie widzą.')
    const waiting = { ...period, status: 'published', published_version_id: 'v0', latest_version_status: 'draft' }
    expect(standing(make({ period: waiting }))).toBe('Pracownicy widzą na razie poprzedni grafik.')
    const published = { status: 'published', editable: false, published_at: '2026-11-30T10:00:00+01:00' }
    expect(standing(make(published))).toBe('Pracownicy widzą go od 30 listopada.')
    expect(standing(make({ ...published, history: [{ id: 'v2' }, { id: 'v1' }] }))).toBe(
      'Ten grafik widzą pracownicy. Poprawki są w nowszej wersji.',
    )
    expect(standing(make({ status: 'superseded', restorable: true }))).toBe('Możesz do niej wrócić.')
    expect(standing(make({ status: 'superseded', restorable: false }))).toBe('Tylko do podglądu.')
  })
})
