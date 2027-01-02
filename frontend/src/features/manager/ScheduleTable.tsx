import { Plus } from 'lucide-react'
import { type CSSProperties, type ReactNode, type RefObject, useRef } from 'react'

import type { VersionShiftOut } from '../../api/generated/model'
import { Tag } from '../../components/ui/tag'
import { breakable } from '../../lib/breakable'
import { cn } from '../../lib/cn'
import { shortTime } from '../../lib/dates'
import { columnGroups, type GridColumn, type GridRow } from './schedule-grid'
import { DAY_WIDTH_REM, DayColumnHeading, DayRow, type DaysOnScreen, HEADINGS } from './ScheduleDay'
import { shortDay } from './words'

/** The narrowest column that still shows a first name and the beginning of a surname; eight of them fit on the widest page. */
const COLUMN_WIDTH_REM = 8.4

/** "+" in an empty cell of the grid. */
const PLUS =
  'flex min-h-(--touch) w-full cursor-pointer items-center justify-center rounded-sm border-2 border-dashed ' +
  'border-control text-ink-muted hover:border-accent hover:text-accent disabled:opacity-50'

const columnName = (column: GridColumn) =>
  [column.shiftTypeName || 'Zmiana', column.positionName].filter(Boolean).join(' · ')

/** The usual hours of a column; the shifts added by hand have none in common. */
const columnHours = (column: GridColumn) => (column.start ? `${shortTime(column.start)}–${shortTime(column.end)}` : '')

/** The view "Tabela": days in rows, kinds of shift in columns. */
export function ScheduleTable({
  columns,
  rows,
  today,
  adding,
  onAddPlace,
  chip,
  day,
  editable,
  onAddShift,
  width,
}: DaysOnScreen & {
  columns: GridColumn[]
  rows: GridRow[]
  today: string
  /** A place is being added: no second one for a moment. */
  adding: boolean
  onAddPlace: (date: string, column: GridColumn) => void
  chip: (shift: VersionShiftOut, column: GridColumn) => ReactNode
}) {
  // A hotel has fourteen columns and more. Below this width nobody could tell the people apart ("Krzy…", "Alek…"), so
  // the grid then scrolls in its own box, where the headings and the days stay in view.
  const wide = DAY_WIDTH_REM + columns.length * COLUMN_WIDTH_REM > width
  const style = {
    '--grid-cols': `${DAY_WIDTH_REM}rem repeat(${Math.max(columns.length, 1)}, minmax(0, 1fr))`,
    '--grid-min': wide ? `calc(${DAY_WIDTH_REM}rem + ${columns.length} * ${COLUMN_WIDTH_REM}rem)` : '0px',
  } as CSSProperties
  // Then the headings and the days under them are two boxes that scroll sideways together: one box would need a
  // scroll bar of its own up and down as well, next to the page's.
  const headings = useRef<HTMLDivElement>(null)
  const body = useRef<HTMLDivElement>(null)
  const together = (from: RefObject<HTMLElement | null>, to: RefObject<HTMLElement | null>) => () => {
    if (from.current && to.current) to.current.scrollLeft = from.current.scrollLeft
  }
  // With one position in the whole schedule there is nothing to tell apart.
  const positions = new Set(columns.map((c) => c.positionId).filter(Boolean)).size > 1

  return (
    <div role="table" aria-label="Zmiany dzień po dniu" style={style}>
      <div ref={headings} role="rowgroup" onScroll={together(headings, body)} className={cn(HEADINGS, wide && 'overflow-x-auto')}>
        <div role="row" className="grid min-w-(--grid-min) grid-cols-(--grid-cols)">
          <DayColumnHeading />
          {columnGroups(columns).map((group) => (
            <div
              key={group[0].key}
              role="none"
              style={{ gridColumn: `span ${group.length}` }}
              className="grid min-w-0 grid-rows-[auto_1fr] gap-1 border-l border-grid py-2"
            >
              {/* A screen reader gets it with each position below. */}
              <span aria-hidden="true" className="grid min-w-0 content-start px-2 leading-tight">
                <span className="text-lg font-semibold whitespace-nowrap">{columnHours(group[0]) || 'Inne godziny'}</span>
                <span className="text-sm text-ink-muted wrap-break-word">
                  {group[0].start ? group[0].shiftTypeName || 'Zmiana' : 'dodane ręcznie'}
                </span>
              </span>
              <div role="none" className="grid auto-cols-fr grid-flow-col items-end">
                {group.map((column) => (
                  <span
                    key={column.key}
                    role="columnheader"
                    aria-label={[columnName(column), columnHours(column)].filter(Boolean).join(', ')}
                    className="min-w-0 px-2"
                  >
                    {positions && column.positionName && <Tag quiet>{breakable(column.positionName)}</Tag>}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
      <div
        ref={body}
        role="rowgroup"
        // A box that scrolls is scrolled with the keyboard too.
        tabIndex={wide ? 0 : undefined}
        onScroll={together(body, headings)}
        className={cn(wide && 'lg:overflow-x-auto')}
      >
        {rows.map((row, i) => (
          <DayRow
            key={row.date}
            date={row.date}
            first={i === 0}
            shown={row.date === day}
            editable={editable}
            onAddShift={onAddShift}
            className="lg:min-w-(--grid-min) lg:grid-cols-(--grid-cols)"
          >
            {columns.map((column) => {
              const cell = row.cells[column.key] ?? []
              return (
                <div
                  key={column.key}
                  role="cell"
                  className={cn('grid min-w-0 content-start gap-1 lg:border-l lg:border-grid lg:p-1', cell.length === 0 && 'hidden lg:grid')}
                >
                  {cell.length > 0 && (
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5 lg:hidden">
                      <span className="text-lg font-semibold">{columnHours(column) || 'Inne godziny'}</span>
                      {column.start && <span className="text-sm text-ink-muted">{column.shiftTypeName || 'Zmiana'}</span>}
                      {positions && column.positionName && <Tag quiet>{column.positionName}</Tag>}
                    </span>
                  )}
                  {cell.length === 0 && editable && column.shiftTypeId && row.date >= today && (
                    <button
                      type="button"
                      disabled={adding}
                      onClick={() => onAddPlace(row.date, column)}
                      aria-label={`Dodaj miejsce: ${columnName(column)}, ${shortDay(row.date)}`}
                      className={PLUS}
                    >
                      <Plus aria-hidden="true" size={20} />
                    </button>
                  )}
                  {cell.map((shift) => chip(shift, column))}
                </div>
              )
            })}
          </DayRow>
        ))}
      </div>
    </div>
  )
}
