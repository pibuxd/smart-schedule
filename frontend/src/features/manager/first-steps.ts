import { useQueries, useQuery } from '@tanstack/react-query'

import type {
  LocationSummaryOut,
  LocationSummaryOutSetupMissingItem,
  PeriodOut,
  PeriodSummaryOut,
} from '../../api/generated/model'
import { getLocationPeriodsQueryOptions, type locationPeriodsResponse } from '../../api/generated/scheduling/scheduling'
import { daysUntil } from './words'

const SCREEN = {
  settings: '/kierownik/lokal/$locationId/ustawienia',
  people: '/kierownik/lokal/$locationId/pracownicy',
  availability: '/kierownik/lokal/$locationId/dyspozycje',
  schedule: '/kierownik/lokal/$locationId/grafik',
} as const
export type StepScreen = (typeof SCREEN)[keyof typeof SCREEN]

export type StepKey = LocationSummaryOutSetupMissingItem | 'period'
export type Step = {
  key: StepKey
  number: number
  title: string
  /** The button, the same words wherever this step is named (also in the team's panel). */
  action: string
  why: string
  to: StepScreen
  /** The part of the screen where the step is done (`Anchor`); none = it is the first thing there. */
  hash?: string
}

/** What a new location needs before its first schedule, in the order of `setup_missing` (docs/plan.md, section 111). */
export const STEPS: Step[] = (
  [
    { key: 'positions', title: 'Stanowiska', action: 'Dodaj stanowiska', why: 'Na przykład kelner i kucharz.', to: SCREEN.settings },
    { key: 'shift_types', title: 'Zmiany i godziny', action: 'Dodaj zmiany', why: 'Na przykład ranna, od\u00a06 do\u00a014.', to: SCREEN.settings, hash: 'zmiany' },
    { key: 'staffing', title: 'Obsada', action: 'Ustaw obsadę', why: 'Ile osób potrzeba na każdej zmianie.', to: SCREEN.settings, hash: 'obsada' },
    { key: 'employees', title: 'Pracownicy', action: 'Zaproś pracowników', why: 'Wystarczą numery telefonów.', to: SCREEN.people, hash: 'zapros' },
    { key: 'period', title: 'Okres grafiku', action: 'Wybierz okres grafiku', why: 'Dni, na które układasz grafik, i termin dyspozycji.', to: SCREEN.availability },
  ] satisfies Omit<Step, 'number'>[]
).map((step, i) => ({ ...step, number: i + 1 }))

export type StepState = 'done' | 'current' | 'later'

/** Where the location is: the state of each step and the one to do now (null when all five are done). */
export function stepsOf(location: { setup_missing: LocationSummaryOutSetupMissingItem[]; period: unknown }) {
  const missing = new Set<StepKey>([...location.setup_missing, ...(location.period ? [] : (['period'] as const))])
  const current = STEPS.find((step) => missing.has(step.key)) ?? null
  const states = STEPS.map((step): StepState => (!missing.has(step.key) ? 'done' : step === current ? 'current' : 'later'))
  return { current, states }
}

/** What comes after the five steps, until the first schedule is out. */
export function afterSteps(period: PeriodSummaryOut, today: Date): { words: string; action: string; to: StepScreen } {
  if (period.active_run_id) return { words: 'Układam pierwszy grafik…', action: 'Zobacz grafik', to: SCREEN.schedule }
  if (period.latest_version_status === 'draft') {
    return { words: 'Pierwszy grafik czeka na publikację.', action: 'Sprawdź i opublikuj', to: SCREEN.schedule }
  }
  if (period.missing.length === 0 || daysUntil(period.deadline, today) < 0) {
    return { words: 'Możesz ułożyć pierwszy grafik.', action: 'Przejdź do grafiku', to: SCREEN.schedule }
  }
  return {
    words: period.availability_requested_at
      ? `Czekasz na dyspozycje: ${period.submitted} z ${period.submitted + period.missing.length}.`
      : 'Teraz poproś pracowników o dyspozycje.',
    action: 'Zobacz dyspozycje',
    to: SCREEN.availability,
  }
}

const everPublished = (periods: PeriodOut[]) => periods.some((p) => p.status === 'published' || p.published_version_id !== null)

/** Reads the location's periods until one of them has been published, so the first steps do not come back while the page is open. */
const untilPublished = (locationId: string, enabled: boolean) =>
  getLocationPeriodsQueryOptions(locationId, {
    query: {
      enabled: (query) => enabled && !(query.state.data?.status === 200 && everPublished(query.state.data.data as PeriodOut[])),
    },
  })

const nothingPublished = (answer: locationPeriodsResponse | undefined) =>
  answer?.status === 200 && !everPublished(answer.data as PeriodOut[])

/** Whether nothing has been published in the location yet. */
export function useBeforeFirstSchedule(locationId: string, enabled = true): boolean {
  const periods = useQuery(untilPublished(locationId, enabled))
  return enabled && nothingPublished(periods.data)
}

/**
 * The locations that "Lokale" leads through the five steps in place of their usual row: no period yet, or something is
 * missing and nothing has ever been published (only then are the periods asked about). null until that is known.
 */
export function useSettingUp(locations: LocationSummaryOut[]): Set<string> | null {
  const unsure = locations.filter((l) => l.period?.status === 'collecting' && l.setup_missing.length > 0)
  const answers = useQueries({ queries: unsure.map((l) => untilPublished(l.id, true)) })
  if (answers.some((answer) => answer.isPending)) return null
  const before = unsure.filter((_, i) => nothingPublished(answers[i].data))
  return new Set([...locations.filter((l) => !l.period), ...before].map((l) => l.id))
}
