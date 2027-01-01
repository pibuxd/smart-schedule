import type { RuleResultOut, VersionShiftOut } from '../../api/generated/model'
import type { GridColumn, GridRow } from './schedule-grid'

/** Something on the lists under the schedule that a button leads from: the shifts it is about, and its sentence. */
export type Lead = { shiftIds: string[]; text: string }

/** All shifts in the order the grid shows them: day by day, in a day column by column. */
export const inGridOrder = ({ columns, rows }: { columns: GridColumn[]; rows: GridRow[] }): VersionShiftOut[] =>
  rows.flatMap((row) => columns.flatMap((column) => row.cells[column.key] ?? []))

/**
 * The next shift without a person, from the day on screen on; after the last one from the beginning again. `from`: the
 * shift shown last (it may have a person by now), so that pressing again goes on to the next one of the same day.
 */
export function nextHole(shifts: VersionShiftOut[], day: string, from: string | null): VersionShiftOut | undefined {
  const last = shifts.findIndex((s) => s.id === from && s.date === day)
  const start = last >= 0 ? last + 1 : shifts.findIndex((s) => s.date >= day)
  return [...shifts.slice(Math.max(start, 0)), ...shifts.slice(0, Math.max(start, 0))].find((s) => !s.employee_id)
}

/** Which rules each shift breaks, in words; `together`: only with other shifts of that person, so none of them is marked. */
export type Breach = { text: string; together: boolean }

export function breachesByShift(rules: RuleResultOut[]): Map<string, Breach[]> {
  const found = new Map<string, Breach[]>()
  for (const rule of rules) {
    for (const { text, shift_ids: ids = [], together = false } of rule.breaches ?? []) {
      for (const id of ids) found.set(id, [...(found.get(id) ?? []), { text: `${rule.label}: ${text}`, together }])
    }
  }
  return found
}

/** Opens a fold (`Section` with an `id`) from a button elsewhere and goes there. */
export function openFold(id: string) {
  const fold = document.getElementById(id)
  if (!fold) return
  if (fold instanceof HTMLDetailsElement) fold.open = true
  goTo(fold.querySelector<HTMLElement>('summary') ?? fold, 'start')
}

/** Brings an element into view and gives it the focus, so the keyboard and a screen reader go on from there. */
export function goTo(element: HTMLElement | null | undefined, block: ScrollLogicalPosition = 'center') {
  element?.scrollIntoView?.({ block, inline: 'nearest' })
  element?.focus({ preventScroll: true })
}
