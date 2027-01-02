import type { CSSProperties, ReactNode } from 'react'

import type { VersionShiftOut } from '../../api/generated/model'
import { cn } from '../../lib/cn'
import { partNames, peopleColumns, type PeopleDay } from './schedule-people'
import { DAY_WIDTH_REM, DayColumnHeading, DayRow, type DaysOnScreen, HEADINGS } from './ScheduleDay'

/** The narrowest place for somebody's hours over their name; eight of them fit on the widest page. */
const PERSON_WIDTH_REM = 8.4
/** Here most names fit in one line, which makes a day of two lines lower than one more person in a line does. */
const WHOLE_NAME_REM = 9.4
/** A small place with two people a day would stretch them over half the screen each. */
const WIDEST_PERSON_REM = 18

/** The view "Ludzie i godziny": a day is a line of people, from the earliest shift to the latest. */
export function SchedulePeople({
  days,
  chip,
  day,
  editable,
  onAddShift,
  width,
}: DaysOnScreen & {
  days: PeopleDay[]
  chip: (shift: VersionShiftOut) => ReactNode
}) {
  const room = (person: number) => Math.max(2, Math.floor((width - DAY_WIDTH_REM) / person))
  const split = peopleColumns(days, room(PERSON_WIDTH_REM), room(WHOLE_NAME_REM))
  const names = partNames(days)
  // The parts that have anybody: a night club has no morning.
  const parts = ([0, 1] as const).filter((part) => split[part] > 0)
  const line = (people: number) => `repeat(${people}, minmax(0, 1fr))`
  const people = split[0] + split[1]
  const spare = Number.isFinite(width) && width > DAY_WIDTH_REM + people * WIDEST_PERSON_REM
  const style = {
    '--grid-cols': [
      `${DAY_WIDTH_REM}rem`,
      ...parts.map((part) => (spare ? `${split[part] * WIDEST_PERSON_REM}rem` : `minmax(0, ${split[part]}fr)`)),
    ].join(' '),
  } as CSSProperties
  return (
    <div role="table" aria-label="Zmiany dzień po dniu" style={style}>
      <div role="rowgroup" className={HEADINGS}>
        <div role="row" className="grid grid-cols-(--grid-cols)">
          <DayColumnHeading />
          {parts.map((part, i) => (
            <span
              key={part}
              role="columnheader"
              className={cn('px-2 py-2 text-sm font-semibold text-ink-muted', i > 0 && 'border-l border-line')}
            >
              {names[part]}
            </span>
          ))}
        </div>
      </div>
      <div role="rowgroup">
        {days.map(({ date, parts: shifts }, i) => (
          <DayRow
            key={date}
            date={date}
            first={i === 0}
            shown={date === day}
            editable={editable}
            onAddShift={onAddShift}
            className="max-lg:gap-2 lg:grid-cols-(--grid-cols)"
          >
            {parts.map((part, n) => (
              <div
                key={part}
                role="cell"
                style={{ '--people': line(split[part]) } as CSSProperties}
                className={cn(
                  'grid min-w-0 content-start gap-2 lg:grid-cols-(--people) lg:gap-1 lg:p-1',
                  n > 0 && 'lg:border-l lg:border-line',
                  shifts[part].length === 0 && 'max-sm:hidden',
                )}
              >
                {shifts[part].map(chip)}
              </div>
            ))}
          </DayRow>
        ))}
      </div>
    </div>
  )
}
