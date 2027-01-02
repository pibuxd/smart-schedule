import { useEffect, useState } from 'react'

import type { GenerationRunOut, LocationOut, LocationSummaryOut, PeriodOut, PeriodSummaryOut } from '../../api/generated/model'
import { addDays, parseDate, toIsoDate } from '../../lib/dates'
import type { ArrangeTarget } from './ArrangeSchedule'
import { daysUntil } from './words'

/** The period the manager most likely wants: the current or next one, else the latest. */
export function pickPeriod(periods: PeriodOut[], today: Date): PeriodOut | undefined {
  const iso = toIsoDate(today)
  const upcoming = periods.filter((p) => p.end >= iso).sort((a, b) => a.start.localeCompare(b.start))
  return upcoming[0] ?? [...periods].sort((a, b) => b.start.localeCompare(a.start))[0]
}

// The period the manager last picked in each location, so "Dyspozycje" and "Grafik" open on the same one (until the
// page is reloaded): after choosing December in "Dyspozycje", "Grafik" must not fall back to the published November.
const chosenPeriods = new Map<string, string>()

/** Picks the period before the location's tabs are open: a link from "Lokale" leads to the one its row is about. */
export const choosePeriod = (locationId: string, periodId: string) => void chosenPeriods.set(locationId, periodId)

/** The period picked in this location's tabs (null = none yet, use `pickPeriod`) and how to pick one. */
export function useChosenPeriod(locationId: string): [string | null, (periodId: string) => void] {
  const [, rerender] = useState(0)
  const choose = (periodId: string) => {
    choosePeriod(locationId, periodId)
    rerender((n) => n + 1)
  }
  return [chosenPeriods.get(locationId) ?? null, choose]
}

type RunPeriod = Pick<PeriodOut, 'id' | 'active_run_id' | 'latest_version_id'>

// The last arranging started or seen for each period (until the page is reloaded), with the newest version at that
// time. A failed run is not the period's active run any more, so without this the reason would vanish with the
// progress line, or never show when the run fails at once (e.g. no staffing yet).
const lastRuns = new Map<string, { runId: string; version: string | null }>()

/** Notes the runs an "Ułóż grafik" started for these periods. */
export function noteRuns(runs: GenerationRunOut[], periods: RunPeriod[]) {
  for (const run of runs) {
    for (const period of periods.filter((p) => run.period_ids.includes(p.id))) {
      lastRuns.set(period.id, { runId: run.id, version: period.latest_version_id })
    }
  }
}

/** The period's last run that is over and gave no new version; null while one is going on. For `RunFailure`. */
export function useEndedRun(period: RunPeriod | null | undefined): string | null {
  const { id, active_run_id: active, latest_version_id: version } = period ?? {}
  useEffect(() => {
    if (id && active) lastRuns.set(id, { runId: active, version: version ?? null })
  }, [id, active, version])
  const last = id && !active ? lastRuns.get(id) : undefined
  return last && last.version === version ? last.runId : null
}

/** Dates for a new period: right after the last one, a month or a week long as the location is set up. */
export function nextPeriodDates(location: LocationOut, periods: PeriodOut[], today: Date) {
  const last = [...periods].sort((a, b) => b.end.localeCompare(a.end))[0]
  let start = last ? addDays(parseDate(last.end), 1) : addDays(today, 1)
  let end: Date
  if (location.schedule_period === 'week') {
    if (!last) start = addDays(start, (7 - ((start.getDay() + 6) % 7)) % 7) // next Monday
    end = addDays(start, 6)
  } else {
    if (!last) start = new Date(start.getFullYear(), start.getMonth() + 1, 1)
    end = new Date(start.getFullYear(), start.getMonth() + 1, 0)
  }
  const deadline = addDays(start, -location.availability_deadline_days)
  return { start: toIsoDate(start), end: toIsoDate(end), deadline: toIsoDate(deadline) }
}

/** What the "Ułóż grafik" sheet needs to know about one period of a location, on the location's own screens. */
export function periodTarget(period: PeriodOut, locationName: string, today: Date): ArrangeTarget {
  return {
    periodId: period.id,
    locationId: period.location_id,
    locationName,
    missing: period.missing_availability,
    deadlinePassed: daysUntil(period.deadline, today) < 0,
    manualChanges: period.manual_changes,
    hasVersion: period.latest_version_id !== null,
    published: period.status === 'published',
    experiencedShort: period.experienced_short,
  }
}

/** The same from the overview, where a location comes with two periods at most. */
export function arrangeTarget(location: LocationSummaryOut, period: PeriodSummaryOut, today: Date): ArrangeTarget {
  return {
    periodId: period.id,
    locationId: location.id,
    locationName: location.name,
    missing: period.missing.length,
    deadlinePassed: daysUntil(period.deadline, today) < 0,
    manualChanges: period.manual_changes,
    hasVersion: period.latest_version_id !== null,
    experiencedShort: period.experienced_short,
  }
}
