import type { VersionShiftOut } from '../../api/generated/model'
import { addDays, parseDate, toIsoDate } from '../../lib/dates'

/** One column of the schedule grid: a shift type on one position, with its usual hours. */
export type GridColumn = {
  key: string
  /** Empty when the shift type was deleted after the schedule was made. */
  shiftTypeId: string | null
  positionId: string
  shiftTypeName: string
  positionName: string
  start: string
  end: string
}

/** Shifts the manager added by hand, in hours of their own: one column for all of them, whatever the position. */
export const OWN_HOURS_COLUMN = 'own'

export type GridRow = { date: string; cells: Record<string, VersionShiftOut[]> }

/** Outside the location's settings: added by hand, not a shift whose type was deleted later. */
export const isOwnShift = (shift: VersionShiftOut) => shift.own_hours === true && !shift.shift_type_id

export const columnKey = (shift: VersionShiftOut) =>
  isOwnShift(shift) ? OWN_HOURS_COLUMN : `${shift.shift_type_name}|${shift.position_id}`

function mostCommon(values: string[]): string {
  const counts = new Map<string, number>()
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1)
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]?.[0] ?? ''
}

/**
 * Days of the period in rows, shift types × positions in columns (earliest shift first). The shifts added by hand come
 * last, in a column that is there only while there are any.
 */
export function buildGrid(
  shifts: VersionShiftOut[],
  start: string,
  end: string,
): { columns: GridColumn[]; rows: GridRow[] } {
  const byColumn = new Map<string, VersionShiftOut[]>()
  for (const shift of shifts) {
    const key = columnKey(shift)
    if (!byColumn.has(key)) byColumn.set(key, [])
    byColumn.get(key)!.push(shift)
  }
  const anyOwn = byColumn.delete(OWN_HOURS_COLUMN)
  const columns: GridColumn[] = [...byColumn.entries()].map(([key, list]) => ({
    key,
    shiftTypeId: list[0].shift_type_id,
    positionId: list[0].position_id,
    shiftTypeName: list[0].shift_type_name,
    positionName: list[0].position_name,
    start: mostCommon(list.map((s) => s.start_time)),
    end: mostCommon(list.map((s) => s.end_time)),
  }))
  // Night shifts (ending the next morning) start late, so ordering by the start time keeps the day's order.
  // One kind of shift stays together, so its positions can share a heading. The Excel file has the same order (`export.py`).
  columns.sort(
    (a, b) =>
      a.start.localeCompare(b.start) ||
      a.end.localeCompare(b.end) ||
      a.shiftTypeName.localeCompare(b.shiftTypeName, 'pl') ||
      a.positionName.localeCompare(b.positionName, 'pl'),
  )
  if (anyOwn) {
    columns.push({
      key: OWN_HOURS_COLUMN,
      shiftTypeId: null,
      positionId: '',
      shiftTypeName: 'Inne godziny',
      positionName: '',
      start: '',
      end: '',
    })
  }

  const rows: GridRow[] = []
  for (let day = parseDate(start); toIsoDate(day) <= end; day = addDays(day, 1)) {
    rows.push({ date: toIsoDate(day), cells: {} })
  }
  const rowByDate = new Map(rows.map((r) => [r.date, r]))
  for (const shift of shifts) {
    const row = rowByDate.get(shift.date)
    if (!row) continue
    const key = columnKey(shift)
    ;(row.cells[key] ??= []).push(shift)
  }
  return { columns, rows }
}

/** Neighbouring columns of one kind of shift in the same hours: one heading over the positions. */
export function columnGroups(columns: GridColumn[]): GridColumn[][] {
  const groups: GridColumn[][] = []
  for (const column of columns) {
    const last = groups.at(-1)
    const same = last && (['shiftTypeName', 'start', 'end'] as const).every((part) => last[0][part] === column[part])
    if (same) last.push(column)
    else groups.push([column])
  }
  return groups
}

/** The changes for dropping the person of `from` onto `to`: a swap, or a move when `to` is empty. */
export function swapChanges(from: VersionShiftOut, to: VersionShiftOut) {
  return [
    { shift_id: to.id, employee_id: from.employee_id },
    { shift_id: from.id, employee_id: to.employee_id },
  ]
}

/** "91 %" with a Polish decimal comma. */
export const percent = (value: number) => `${Math.round(value * 10) / 10}`.replace('.', ',') + '\u00a0%'
