import { Check, Clock } from 'lucide-react'
import { Fragment } from 'react'

import type { AvailabilityGridOut, GridEmployeeOut } from '../../api/generated/model'
import { TableSheet } from '../../components/ui/table-sheet'
import { Tag } from '../../components/ui/tag'
import { cn } from '../../lib/cn'
import { dayTitle, monthName, parseDate, weekdayIndex, weekdayShort } from '../../lib/dates'
import { STATE_LABEL } from '../availability/marks'
import { monthOf } from '../availability/months'
import { StateIcon } from '../availability/StateIcon'
import { countCannot, dayWords, hoursOf, stateOf } from './availability-days'

/** Legend: the same colour + sign + pattern as on the employee's calendar, and what only the grid has. */
export function GridLegend() {
  const sample = 'grid size-7 place-items-center rounded-sm border-2'
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0 text-sm">
      {(['cannot', 'neutral', 'prefer'] as const).map((state) => (
        <li key={state} className="flex items-center gap-1.5">
          <span className={cn(sample, `avail-${state}`)}>
            {/* As in the cells: "Mogę" is most of them, so there it has no tick. */}
            {state !== 'neutral' && <StateIcon state={state} size={16} />}
          </span>
          {STATE_LABEL[state]}
        </li>
      ))}
      <li className="flex items-center gap-1.5">
        <span className={cn(sample, 'avail-unknown')} />
        Nie wysłano, liczy się jak „mogę”
      </li>
      <li className="flex items-center gap-1.5">
        <span className={cn(sample, 'border-line bg-surface outline-2 outline-offset-1 outline-accent')}>
          <Clock aria-hidden="true" size={16} className="text-accent" />
        </span>
        Zmienione po terminie
      </li>
      <li className="flex items-center gap-1.5">
        <span className="text-cell font-semibold">albo</span>
        najwyżej jedna zmiana w tym dniu
      </li>
    </ul>
  )
}

/** The column with the names, and the width a day gets when there is room: in a week both pairs of hours fit in a line. */
const NAMES = '11.25rem'
const dayWidth = (days: number) => (days > 14 ? '2.875rem' : '4.5rem')

/**
 * Employees × days, for a computer: a whole month fits in a window 1440 px wide, and the sheet takes the margins of the
 * page for it (`TableSheet`). The names, the days and the count of who cannot work stay in view.
 * Hours are written in the cell, so a day marked "chętnie 6–14" is not read as the whole day.
 * `onChange` opens a person's days to change them: their name, or a click on any of their days (with its date).
 * `savedId`: whose days were just saved.
 */
export function AvailabilityGrid({
  data,
  savedId,
  onChange,
}: {
  data: AvailabilityGridOut
  savedId?: string
  onChange?: (employee: GridEmployeeOut, day?: string) => void
}) {
  const counts = countCannot(data)
  const days = counts.map((day) => day.date)
  const total = data.employees.length
  // Numbers alone do not say which month they are in when the period runs over two.
  const months = [...new Set(days.map(monthOf))]
  const severalMonths = months.length > 1
  const dayHeadings = days.map((iso) => {
    const day = parseDate(iso)
    return (
      <th
        key={iso}
        scope="col"
        className={cn(
          // Never narrower than what a finger or a mouse needs, and the gaps between the cells.
          'sticky z-20 h-13 min-w-[calc(var(--touch)+2px)] border-b border-line px-0.5 py-1 text-center font-semibold',
          severalMonths ? 'top-7' : 'top-0',
          weekdayIndex(day) >= 5 ? 'bg-grid' : 'bg-surface',
        )}
      >
        <span className="block text-xs font-normal text-ink-muted">{weekdayShort(day)}</span>
        <span className="block text-base">{day.getDate()}</span>
      </th>
    )
  })
  return (
    <TableSheet width={`calc(${NAMES} + ${days.length} * ${dayWidth(days.length)})`} aria-label="Kto kiedy może">
      <table className="w-full border-separate border-spacing-0 text-sm">
        <caption className="sr-only">Dyspozycje pracowników na każdy dzień okresu</caption>
        <thead>
          <tr>
            <th
              scope="col"
              rowSpan={severalMonths ? 2 : 1}
              style={{ width: NAMES, minWidth: NAMES }}
              className="sticky top-0 left-0 z-30 border-r border-b border-line bg-surface px-3 py-2 text-left align-bottom"
            >
              Pracownik
            </th>
            {severalMonths
              ? months.map((month) => (
                  <th
                    key={month}
                    scope="colgroup"
                    colSpan={days.filter((iso) => monthOf(iso) === month).length}
                    className="sticky top-0 z-20 h-7 border-line bg-surface p-0 text-left font-semibold not-last:border-r"
                  >
                    {/* The name stays next to the people's names while its days scroll. */}
                    <span style={{ left: NAMES }} className="sticky inline-block px-1.5 whitespace-nowrap">
                      {monthName(month)}
                    </span>
                  </th>
                ))
              : dayHeadings}
          </tr>
          {severalMonths && <tr>{dayHeadings}</tr>}
          <tr>
            <th
              scope="row"
              className={cn(
                'sticky left-0 z-30 h-9 border-r border-b-2 border-r-line border-b-ink bg-surface px-3 py-1 text-left font-semibold',
                severalMonths ? 'top-20' : 'top-13',
              )}
            >
              Nie może (z {total})
            </th>
            {counts.map(({ date, cannot, hard }) => (
              <td
                key={date}
                title={`${dayTitle(parseDate(date))}: nie może ${cannot} z ${total}`}
                className={cn(
                  'sticky z-20 h-9 border-b-2 border-b-ink p-0 text-center font-semibold',
                  severalMonths ? 'top-20' : 'top-13',
                  hard ? 'bg-cannot-soft font-extrabold text-cannot' : weekdayIndex(parseDate(date)) >= 5 ? 'bg-grid' : 'bg-surface',
                )}
              >
                {cannot || <span className="text-ink-muted">–</span>}
                {hard && <span className="sr-only"> (trudny dzień)</span>}
              </td>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.employees.map((employee) => (
            <Row
              key={employee.id}
              employee={employee}
              days={days}
              saved={employee.id === savedId}
              onChange={onChange && ((day) => onChange(employee, day))}
            />
          ))}
        </tbody>
      </table>
    </TableSheet>
  )
}

/**
 * The person's name: it opens their days. Blue and underlined, as the name of a location on "Lokale". The whole cell or row
 * around it (the nearest positioned one) is what gets tapped.
 */
export function PersonName({ employee, onOpen }: { employee: GridEmployeeOut; onOpen?: () => void }) {
  if (!onOpen) return <span className="font-semibold">{employee.name}</span>
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`Zmień dyspozycje: ${employee.name}`}
      className="cursor-pointer text-left font-semibold text-accent underline underline-offset-4 after:absolute after:inset-0 after:content-['']"
    >
      {employee.name}
    </button>
  )
}

/** What is special about the person's answer, in one tag: there is none yet, or the manager wrote it in. */
export function AnswerTag({ employee }: { employee: GridEmployeeOut }) {
  if (employee.submitted_at) return employee.submitted_by_manager ? <Tag>Wpisał kierownik</Tag> : null
  return <Tag tone="wait">{employee.invited ? 'Zaproszenie czeka' : 'Nie wysłano'}</Tag>
}

export function SavedMark() {
  return (
    <span className="flex items-center gap-1 text-sm font-semibold text-prefer">
      <Check aria-hidden="true" size={16} />
      Zapisane.
    </span>
  )
}

function Row({
  employee,
  days,
  saved,
  onChange,
}: {
  employee: GridEmployeeOut
  days: string[]
  saved: boolean
  onChange?: (day?: string) => void
}) {
  const marks = new Map(employee.days.map((d) => [d.date, d]))
  return (
    <tr>
      <th
        scope="row"
        className="sticky left-0 z-10 border-r border-b border-line bg-surface px-3 py-1.5 text-left font-normal"
      >
        <PersonName employee={employee} onOpen={onChange && (() => onChange())} />
        {employee.positions.length > 0 && (
          <span className="block text-xs text-ink-muted">{employee.positions.join(', ')}</span>
        )}
        <AnswerTag employee={employee} />
        {saved && <SavedMark />}
      </th>
      {days.map((iso) => {
        const day = marks.get(iso)
        const state = stateOf(employee, day)
        const hours = day ? hoursOf(day, true) : null
        const weekend = weekdayIndex(parseDate(iso)) >= 5
        const words = dayWords(iso, state, day)
        return (
          <td
            key={iso}
            onClick={onChange && (() => onChange(iso))}
            className={cn('border-b border-line p-px', weekend && 'bg-grid', onChange && 'cursor-pointer')}
          >
            <div
              role="img"
              aria-label={words}
              title={words}
              className={cn(
                'relative grid min-h-(--touch) place-items-center content-center gap-0.5 rounded-sm border-2 py-0.5',
                `avail-${state}`,
                day?.late && 'outline-2 outline-offset-1 outline-accent',
              )}
            >
              {(state === 'cannot' || state === 'prefer') && <StateIcon state={state} size={hours ? 16 : 20} />}
              {hours && (
                <span className="text-center text-cell font-semibold">
                  {/* In a narrow day the hours break ("od" / "14", "6–10/" / "16–22"): a whole month matters more. */}
                  {hours.split('/').map((part, n) => (
                    <Fragment key={n}>
                      {n > 0 && '/'}
                      {n > 0 && <wbr />}
                      {part}
                    </Fragment>
                  ))}
                </span>
              )}
              {day?.one_shift && day.from_time_2 && <span className="text-cell font-semibold">albo</span>}
              {day?.late && (
                <Clock aria-hidden="true" size={16} className="absolute -top-1.5 -right-1.5 rounded-full bg-surface text-accent" />
              )}
            </div>
          </td>
        )
      })}
    </tr>
  )
}
