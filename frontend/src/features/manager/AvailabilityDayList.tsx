import { useState } from 'react'

import type { AvailabilityGridOut, GridEmployeeOut } from '../../api/generated/model'
import { Card } from '../../components/ui/card'
import { CardTitle } from '../../components/ui/heading'
import { cn } from '../../lib/cn'
import { toIsoDate } from '../../lib/dates'
import { StateIcon } from '../availability/StateIcon'
import { countCannot, hoursOf, stateOf, type GridState } from './availability-days'
import { AnswerTag, PersonName, SavedMark } from './AvailabilityGrid'
import { firstDay } from './day-strip'
import { DayStrip } from './DayStrip'

/** The best candidates first: who wants to work that day, then who can, then who has not said, then who cannot. */
const GROUPS: { state: GridState; title: string; note?: string }[] = [
  { state: 'prefer', title: 'Chętnie' },
  { state: 'neutral', title: 'Może' },
  { state: 'unknown', title: 'Nie wysłano', note: 'Liczy się jak „mogę”.' },
  { state: 'cannot', title: 'Nie może' },
]

/**
 * "Kto kiedy może" on a phone: one day and who can work then, where a table of a month showed three days at once. The
 * strip above it chooses the day and carries a red number on hard ones. A person opens with their whole month
 * (`onChange`, as in `AvailabilityGrid`).
 */
export function AvailabilityDayList({
  data,
  savedId,
  onChange,
  today,
}: {
  data: AvailabilityGridOut
  savedId?: string
  onChange?: (employee: GridEmployeeOut, day?: string) => void
  today: Date
}) {
  const days = countCannot(data).map(({ date, cannot, hard }) => ({ date, holes: hard ? cannot : 0 }))
  const [picked, setPicked] = useState<string | null>(null)
  const date = picked ?? firstDay(days, toIsoDate(today), false)
  const people = data.employees.map((employee) => {
    const day = employee.days.find((d) => d.date === date)
    return { employee, day, state: stateOf(employee, day) }
  })
  return (
    <div className="grid gap-4">
      <DayStrip
        days={days}
        selected={date}
        onSelect={setPicked}
        counts={{ words: 'nie może', short: 'nie może' }}
        // Stays in view while the people scroll, as on "Grafik"; a phone lying on its side has no room for that.
        className="sticky top-0 z-20 -mx-4 bg-paper px-4 pt-[calc(8px+env(safe-area-inset-top))] pb-1 [@media(max-height:500px)]:static"
      />
      {GROUPS.map(({ state, title, note }) => {
        const rows = people.filter((person) => person.state === state)
        if (rows.length === 0) return null
        return (
          <section key={state} className="grid gap-1.5">
            <div className="flex flex-wrap items-center gap-x-2">
              <span aria-hidden="true" className={cn('grid size-7 place-items-center rounded-sm border-2', `avail-${state}`)}>
                {state !== 'unknown' && <StateIcon state={state} size={16} />}
              </span>
              <CardTitle as="h3">{`${title} (${rows.length})`}</CardTitle>
              {note && <span className="text-sm text-ink-muted">{note}</span>}
            </div>
            <Card as="ul" kind="list">
              {rows.map(({ employee, day }) => (
                <li
                  key={employee.id}
                  className="relative flex min-h-(--touch) flex-wrap items-center justify-between gap-x-3 border-t border-grid px-3 py-1.5 first:border-t-0"
                >
                  <span className="min-w-0">
                    <PersonName employee={employee} onOpen={onChange && (() => onChange(employee, date))} />
                    {employee.positions.length > 0 && (
                      <span className="block text-sm text-ink-muted">{employee.positions.join(', ')}</span>
                    )}
                  </span>
                  <span className="grid justify-items-end text-sm">
                    {day && hoursOf(day) && <b>{hoursOf(day)}</b>}
                    {day?.late && <span>po terminie</span>}
                    {/* Under "Nie wysłano" the heading has said it already. */}
                    {(state !== 'unknown' || employee.invited) && <AnswerTag employee={employee} />}
                    {employee.id === savedId && <SavedMark />}
                  </span>
                </li>
              ))}
            </Card>
          </section>
        )
      })}
    </div>
  )
}
