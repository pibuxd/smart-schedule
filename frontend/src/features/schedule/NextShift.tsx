import { Link } from '@tanstack/react-router'

import type { MyShiftOut } from '../../api/generated/model'
import { buttonLook } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { Disclosure } from '../../components/ui/disclosure'
import { CardTitle } from '../../components/ui/heading'
import { Perforation } from '../../components/ui/slip'
import { cn } from '../../lib/cn'
import { monthGenitive, parseDate, relativeDay, weekdayLong } from '../../lib/dates'
import { FOCUSED, useScrollIntoViewOnce } from '../../lib/focus'
import { coworkerGroups, coworkersText } from './coworkers'
import { DayLine } from './DayLine'
import { shiftLine, timeRange } from './hours'
import { CoworkerList, GiveAway, HoursNote, NOBODY_ELSE, ReportHours } from './ShiftParts'

/** The top of a ticket: dark, not blue, because a blue bar with white words is what a button looks like. */
function TornBar({ left, right }: { left: string; right: string }) {
  return (
    <div className="torn-edge -mx-px -mt-px flex flex-wrap justify-between gap-x-4 rounded-t-lg bg-ink px-4 pt-2 font-semibold text-accent-ink">
      <span>{left}</span>
      <span>{right}</span>
    </div>
  )
}

/** A day number to read at arm's length. */
function BigDay({ date }: { date: Date }) {
  return (
    <div className="min-w-21 text-center">
      <b className="block text-hero font-extrabold tracking-tight">{date.getDate()}</b>
      <span className="text-sm font-semibold text-ink-muted">
        {weekdayLong(date)}
        <br />
        {monthGenitive(date)}
      </span>
    </div>
  )
}

// Not `kind="list"`, which would cut the notches of the perforation off.
const TICKET = 'p-0'
/** With enlarged text the shift goes under its date instead of off the screen. */
const FACE = 'flex flex-wrap items-start gap-4 px-4 pt-3.5'

/**
 * The nearest shift, drawn like a ticket: a big day number, the hours with the line of the day, and what can be done
 * about the shift on a stub to tear off.
 */
export function NextShift({
  shift,
  today,
  focused = false,
  onGive,
  onReport,
}: {
  shift: MyShiftOut
  today: Date
  focused?: boolean
  onGive?: (shift: MyShiftOut) => void
  onReport?: (shift: MyShiftOut) => void
}) {
  const day = parseDate(shift.date)
  const scrollTo = useScrollIntoViewOnce()
  const groups = coworkerGroups(shift)
  return (
    <Card
      as="article"
      ref={focused ? scrollTo : undefined}
      aria-label="Najbliższa zmiana"
      aria-current={focused || undefined}
      className={cn(TICKET, focused && FOCUSED)}
    >
      <TornBar
        left={Date.parse(shift.start_at) <= today.getTime() ? 'Trwa Twoja zmiana' : 'Najbliższa zmiana'}
        right={relativeDay(day, today)}
      />
      <div className={FACE}>
        <BigDay date={day} />
        <div className="grid min-w-0 flex-1 basis-36 gap-0.5 wrap-anywhere">
          <div className="text-2xl font-semibold">{timeRange(shift)}</div>
          <DayLine start={shift.start_time} end={shift.end_time} hours className="my-1.5" />
          <HoursNote shift={shift} />
          <div className="font-semibold">{shiftLine(shift)}</div>
          <div className="text-sm text-ink-muted">
            {shift.location_name}
            {shift.away && ' (inny lokal)'}
          </div>
        </div>
      </div>
      {/* Under both columns: beside the date a list of names has no room. */}
      <div className="px-4 pt-3 pb-4">
        {groups.length > 0 ? (
          <Disclosure
            summary={<span className="min-w-0 py-1 wrap-anywhere">Z Tobą: {coworkersText(groups)}</span>}
            summaryClassName="text-sm font-normal"
          >
            <div className="px-3 pt-1 pb-1">
              <CoworkerList groups={groups} />
            </div>
          </Disclosure>
        ) : (
          <p className="m-0 text-sm text-ink-muted">{NOBODY_ELSE}</p>
        )}
      </div>
      {(onGive || onReport) && (
        <>
          <Perforation />
          <div className="grid gap-2 px-4 pt-3 pb-4">
            {onGive && <GiveAway shift={shift} onGive={onGive} />}
            {onReport && <ReportHours shift={shift} onReport={onReport} />}
          </div>
        </>
      )}
    </Card>
  )
}

/**
 * The same ticket without a shift on it: the first screen of a new person, who sees at once where the shift will be.
 * `state` stands beside "Dzisiaj": why there is none. The button leads to the one thing that can be done meanwhile.
 */
export function BlankTicket({
  today,
  state,
  title,
  children,
  readOnly,
}: {
  today: Date
  state: string
  title: string
  children: string
  readOnly: boolean
}) {
  return (
    <Card className={TICKET}>
      <TornBar left="Dzisiaj" right={state} />
      <div className={cn(FACE, 'pb-4.5')}>
        <BigDay date={today} />
        <div className="grid min-w-0 flex-1 basis-36 gap-1 self-center">
          <CardTitle>{title}</CardTitle>
          <p className="m-0 text-ink-muted">{children}</p>
        </div>
      </div>
      {!readOnly && (
        <>
          <Perforation />
          <div className="px-4 pt-3 pb-4">
            <Link to="/kiedy-moge" className={cn(buttonLook({ wide: true }), 'text-center no-underline')}>
              Zaznacz, kiedy możesz pracować
            </Link>
          </div>
        </>
      )}
    </Card>
  )
}
