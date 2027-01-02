import { Hourglass } from 'lucide-react'

import type { MyShiftOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Note } from '../../components/ui/status'
import { dayTitle, shortTime, weekdayShort } from '../../lib/dates'
import { type CoworkerGroup, groupTitle } from './coworkers'
import { offerText, stillMine } from './give-away'
import { differenceText } from './hours'

// Parts of a shift of "Mój grafik", the same on the nearest one, in "Kolejne dni" and in "Minione zmiany".

/** "2" over "wt", read out as the whole date. */
export function DateCell({ date }: { date: Date }) {
  return (
    <span className="block w-13 shrink-0 text-center leading-tight">
      <span className="sr-only">{dayTitle(date)}</span>
      <b aria-hidden="true" className="block text-xl font-extrabold">
        {date.getDate()}
      </b>
      <span aria-hidden="true" className="block text-xs font-semibold text-ink-muted">
        {weekdayShort(date)}
      </span>
    </span>
  )
}

/** Under a shift: its hours before a change (overtime, a shorter shift), and my report waiting for the manager. */
export function HoursNote({ shift }: { shift: MyShiftOut }) {
  if (!shift.changed_from && !shift.report) return null
  return (
    <span className="grid text-sm font-normal text-ink-muted">
      {shift.changed_from && (
        <span>
          Wcześniej {shortTime(shift.changed_from.start_time)}–{shortTime(shift.changed_from.end_time)},{' '}
          {differenceText(shift.changed_from.difference_minutes)} ({shift.changed_from.by_manager ? 'od kierownika' : 'zatwierdzone'})
        </span>
      )}
      {shift.report && (
        <span className="font-semibold text-prefer-not">
          Zgłoszone {shortTime(shift.report.start_time)}–{shortTime(shift.report.end_time)}: czeka na kierownika
        </span>
      )}
    </span>
  )
}

export const NOBODY_ELSE = 'Na tej zmianie nie ma nikogo więcej.'

/** Everyone on the shift with me (Piotr, 30.11.2026: he wanted to see all of them), in groups by how long. */
export function CoworkerList({ groups }: { groups: CoworkerGroup[] }) {
  if (groups.length === 0) return <p className="m-0 text-sm text-ink-muted">{NOBODY_ELSE}</p>
  return (
    <div className="grid gap-3 text-sm">
      {groups.map((group) => (
        <section key={group.title} className="grid gap-1">
          <h3 className="m-0 text-xs font-semibold text-ink-muted">{groupTitle(group)}</h3>
          <ul className="m-0 grid list-none gap-1 p-0">
            {group.people.map((person, i) => (
              <li key={i}>
                {person.name} <span className="text-ink-muted">· {person.position_name}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}

/** "Oddaj tę zmianę", or how the giving away goes and a way to keep the shift after all. */
export function GiveAway({ shift, onGive }: { shift: MyShiftOut; onGive: (shift: MyShiftOut) => void }) {
  if (!shift.offer_status) {
    return (
      <Button variant="secondary" size="normal" wide onClick={() => onGive(shift)}>
        Oddaj tę zmianę
      </Button>
    )
  }
  return (
    <div className="grid gap-2">
      <Note tone="warn" icon={Hourglass} className="text-sm">
        <p className="m-0 font-semibold">{offerText(shift)}</p>
        <p className="m-0">{stillMine(Boolean(shift.handover_at_once) && shift.offer_status !== 'claimed')}</p>
      </Note>
      <Button variant="secondary" size="normal" wide onClick={() => onGive(shift)}>
        Jednak nie oddaję
      </Button>
    </div>
  )
}

/** Other hours than the schedule says: to report, or a report that can still be changed or taken back. */
export function ReportHours({ shift, onReport }: { shift: MyShiftOut; onReport: (shift: MyShiftOut) => void }) {
  return (
    <Button variant="secondary" size="normal" wide onClick={() => onReport(shift)}>
      {shift.report ? 'Zmień albo wycofaj zgłoszone godziny' : 'Zgłoś inne godziny'}
    </Button>
  )
}
