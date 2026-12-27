import { Check, Clock, Pencil } from 'lucide-react'

import type { AvailabilityGridOut, GridDayOut, GridEmployeeOut } from '../../api/generated/model'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { Tag } from '../../components/ui/field'
import { cn } from '../../lib/cn'
import {
  addDays,
  compactTime,
  dayTitle,
  monthName,
  parseDate,
  toIsoDate,
  weekdayIndex,
  weekdayShort,
} from '../../lib/dates'
import { STATE_LABEL, windowWords } from '../availability/marks'
import { monthOf } from '../availability/months'
import { StateIcon } from '../availability/StateIcon'

function periodDays(start: string, end: string): string[] {
  const days = []
  for (let day = parseDate(start); day <= parseDate(end); day = addDays(day, 1)) days.push(toIsoDate(day))
  return days
}

const hhmm = (value: string | null | undefined) => (value ? value.slice(0, 5) : null)

/** Hours of a day: "6–10 lub 16–22", "do 9 lub od 11" for the label; `short` ("6–10/16–22") fits inside a cell. */
function hoursOf(day: GridDayOut, short = false): string | null {
  const first = windowWords(hhmm(day.from_time), hhmm(day.to_time), compactTime)
  if (!first) return null
  if (!day.from_time_2 || !day.to_time_2) return first
  const second = windowWords(hhmm(day.from_time_2), hhmm(day.to_time_2), compactTime)
  return short ? `${first}/${second}` : `${first} ${day.one_shift ? 'albo' : 'lub'} ${second}`
}

function cellLabel(iso: string, day: GridDayOut | undefined): string {
  const title = dayTitle(parseDate(iso))
  if (!day) return `${title}: mogę`
  const hours = hoursOf(day)
  const what = STATE_LABEL[day.state].toLowerCase()
  const who = day.by_manager ? ', wpisane przez kierownika' : ''
  return `${title}: ${what}${hours ? ` ${hours}` : ''}${day.late ? ', zmienione po terminie' : ''}${who}`
}

/** Legend: the same colour + sign + pattern as on the employee's calendar, and the "after the deadline" mark. */
export function GridLegend() {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-4 gap-y-2 p-0 text-sm">
      {(['cannot', 'neutral', 'prefer'] as const).map((state) => (
        <li key={state} className="flex items-center gap-1.5">
          <span className={cn('grid size-7 place-items-center rounded-sm border-2', `avail-${state}`)}>
            <StateIcon state={state} size={16} />
          </span>
          {STATE_LABEL[state]}
        </li>
      ))}
      <li className="flex items-center gap-1.5">
        <span className="relative grid size-7 place-items-center rounded-sm border-2 border-line bg-surface outline-2 outline-offset-1 outline-accent">
          <Clock aria-hidden="true" size={14} className="text-accent" />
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

/**
 * Employees × days. The table scrolls inside its own box (a month has 31 columns, a hotel 60 people), never higher than
 * the screen; the names and the days stay in view.
 * Hours are written in the cell, so a day marked "chętnie 6–14" is not read as the whole day.
 * `onChange` opens a person's days to change them: "Zmień" by the name, or a click on any of their days (with its
 * date). `savedId`: whose days were just saved.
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
  const days = periodDays(data.period.start, data.period.end)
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
          'sticky z-20 min-w-11 border-b border-line px-0.5 py-1.5 text-center font-semibold',
          severalMonths ? 'top-7' : 'top-0',
          weekdayIndex(day) >= 5 ? 'bg-grid' : 'bg-surface',
        )}
      >
        <span className="block text-xs font-normal text-ink-muted">{weekdayShort(day)}</span>
        <span className="block text-base tabular-nums">{day.getDate()}</span>
      </th>
    )
  })
  return (
    <div className="max-h-[85dvh] overflow-auto rounded-md border border-line bg-surface" tabIndex={0} aria-label="Kto kiedy może">
      <table className="border-separate border-spacing-0 text-sm">
        <caption className="sr-only">Dyspozycje pracowników na każdy dzień okresu</caption>
        <thead>
          <tr>
            <th
              scope="col"
              rowSpan={severalMonths ? 2 : 1}
              className="sticky top-0 left-0 z-30 min-w-44 border-r md:min-w-64 border-b border-line bg-surface px-3 py-2 text-left align-bottom"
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
                    <span className="sticky left-44 inline-block px-1.5 whitespace-nowrap md:left-64">{monthName(month)}</span>
                  </th>
                ))
              : dayHeadings}
          </tr>
          {severalMonths && <tr>{dayHeadings}</tr>}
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
    </div>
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
      <th scope="row" className="sticky left-0 z-10 border-r border-b border-line bg-surface px-3 py-1.5 text-left font-normal">
        <span className="flex items-center justify-between gap-2">
          <span>
            <span className="block font-semibold">{employee.name}</span>
            <span className="flex flex-wrap items-center gap-1">
              {employee.positions.length > 0 && (
                <span className="text-xs text-ink-muted">{employee.positions.join(', ')}</span>
              )}
              {!employee.submitted_at && <Tag tone="warn">Nie wysłano</Tag>}
              {employee.submitted_by_manager && <Tag>Wpisał kierownik</Tag>}
            </span>
            {saved && (
              <span className="flex items-center gap-1 text-sm font-semibold text-prefer">
                <Check aria-hidden="true" size={16} />
                Zapisano
              </span>
            )}
          </span>
          {onChange && (
            <button
              type="button"
              onClick={() => onChange()}
              aria-label={`Zmień dyspozycje: ${employee.name}`}
              className={cn(SMALL_BUTTON, 'min-w-(--touch)')}
            >
              <Pencil aria-hidden="true" size={16} className="md:hidden" />
              <span className="max-md:hidden">Zmień</span>
            </button>
          )}
        </span>
      </th>
      {days.map((iso) => {
        const day = marks.get(iso)
        const hours = day ? hoursOf(day, true) : null
        const weekend = weekdayIndex(parseDate(iso)) >= 5
        return (
          <td
            key={iso}
            onClick={onChange && (() => onChange(iso))}
            className={cn('border-b border-line p-0.5', weekend && 'bg-grid', onChange && 'cursor-pointer')}
          >
            <div
              role="img"
              aria-label={cellLabel(iso, day)}
              title={cellLabel(iso, day)}
              className={cn(
                'relative grid min-h-11 place-items-center content-center gap-0.5 rounded-sm border-2 px-0.5',
                `avail-${day?.state ?? 'neutral'}`,
                day?.late && 'outline-2 outline-offset-1 outline-accent',
              )}
            >
              {day && day.state !== 'neutral' && <StateIcon state={day.state} size={hours ? 14 : 18} />}
              {hours && <span className="text-cell font-semibold whitespace-nowrap tabular-nums">{hours}</span>}
              {day?.one_shift && day.from_time_2 && <span className="text-cell font-semibold">albo</span>}
              {day?.late && (
                <Clock aria-hidden="true" size={12} className="absolute -top-1.5 -right-1.5 rounded-full bg-surface text-accent" />
              )}
            </div>
          </td>
        )
      })}
    </tr>
  )
}
