import type { EmployeeOut, JobHoursOut } from '../../api/generated/model'
import { monthInText } from '../../lib/dates'

export type JobSize = 100 | 75 | 50

const JOBS: Record<JobSize, { label: string; field: 'full' | 'three_quarters' | 'half' }> = {
  100: { label: 'pełny etat', field: 'full' },
  75: { label: '3/4 etatu', field: 'three_quarters' },
  50: { label: '1/2 etatu', field: 'half' },
}

/** The target as the form holds it: nothing, a job of some size or the manager's own number (as typed). */
export type Target = { kind: 'none' } | { kind: 'job'; size: JobSize } | { kind: 'own'; hours: string }

export const numberOf = (text: string) => (text.trim() === '' ? null : Number(text))

export function targetOf(e: EmployeeOut): Target {
  if (e.target_fte) return { kind: 'job', size: e.target_fte }
  return e.target_hours_month ? { kind: 'own', hours: String(e.target_hours_month) } : { kind: 'none' }
}

/** What to send for a changed target: only the kind that is set now, or null for the one that was cleared. */
export function targetChange(e: EmployeeOut, target: Target): { target_hours_month?: number | null; target_fte?: JobSize | null } {
  const size = target.kind === 'job' ? target.size : null
  const hours = target.kind === 'own' ? numberOf(target.hours) : null
  const change: ReturnType<typeof targetChange> = {}
  if (size !== (e.target_fte ?? null)) change.target_fte = size
  if (hours !== e.target_hours_month) change.target_hours_month = hours
  return change
}

/** "cel: 3/4 etatu, najwyżej 140 godz. w miesiącu" */
export function hoursWords(e: EmployeeOut): string {
  const most = e.max_hours_month ? `najwyżej ${e.max_hours_month} godz. w miesiącu` : ''
  if (e.target_fte) return [`cel: ${JOBS[e.target_fte].label}`, most].filter(Boolean).join(', ')
  if (e.target_hours_month) {
    return most ? `cel ${e.target_hours_month} godz., ${most}` : `cel ${e.target_hours_month} godz. w miesiącu`
  }
  return most || 'bez limitu godzin'
}

const SHOWN_MONTHS = 3

/** "Styczeń 152 godz., luty 160 godz., marzec 176 godz.": the hours of such a job, never above the person's maximum. */
export function jobWords(months: JobHoursOut[], size: JobSize, max: number | null): string {
  let lowered = false
  const parts = months.slice(0, SHOWN_MONTHS).map((row) => {
    const hours = row[JOBS[size].field]
    lowered ||= max !== null && max < hours
    const name = monthInText(`${row.year}-${String(row.month).padStart(2, '0')}`).split(' ')[0]
    return `${name} ${String(max === null ? hours : Math.min(hours, max)).replace('.', ',')} godz.`
  })
  if (parts.length === 0) return ''
  const list = parts.join(', ')
  return `${list[0]!.toUpperCase()}${list.slice(1)}${lowered ? ' Cel nie przekracza maksimum tej osoby.' : ''}`
}
