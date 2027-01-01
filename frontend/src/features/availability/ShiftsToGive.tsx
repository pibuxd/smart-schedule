import { useQueryClient } from '@tanstack/react-query'
import { CalendarX } from 'lucide-react'

import { useOfferMyShift } from '../../api/generated/marketplace/marketplace'
import type { OfferMadeOut, ShiftToGiveOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayTitle, parseDate, shortTime } from '../../lib/dates'
import { sentText, stillMine } from '../schedule/give-away'

const ENDED: Record<'claimed' | 'given' | 'started' | 'gone', string> = {
  claimed: 'Ktoś chce wziąć tę zmianę. Teraz decyduje kierownik.',
  given: 'Ktoś inny wziął tę zmianę. Nie jest już Twoja.',
  started: 'Ta zmiana już się zaczęła, więc nie można jej oddać.',
  gone: 'Grafik się zmienił i nie masz już tej zmiany.',
}

/**
 * Shifts the person asked the assistant to give away. Nothing happens by itself: "Oddaj zmianę" is the same as in
 * "Mój grafik", where it can also be taken back.
 */
export function ShiftsToGive({ shifts }: { shifts: ShiftToGiveOut[] }) {
  if (shifts.length === 0) return null
  return (
    <ul className="m-0 grid list-none gap-2 p-0" aria-label="Zmiany do oddania">
      {shifts.map((shift, i) => (
        <ShiftToGive key={i} shift={shift} />
      ))}
    </ul>
  )
}

function ShiftToGive({ shift }: { shift: ShiftToGiveOut }) {
  const queryClient = useQueryClient()
  // Pending until everything is read again, so the button does not come back for a moment.
  const offer = useOfferMyShift({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  const made = offer.data?.data as OfferMadeOut | undefined
  return (
    <Card as="li" className="grid gap-2">
      <span className="flex items-center gap-1.5 text-sm font-semibold text-ink-muted">
        <CalendarX size={16} aria-hidden="true" /> Zmiana do oddania
      </span>
      <p className="m-0 font-semibold">
        {dayTitle(parseDate(shift.date))}, {shortTime(shift.start_time)}–{shortTime(shift.end_time)}
      </p>
      <p className="m-0 text-sm text-ink-muted">
        {shift.position_name}, {shift.location_name}
      </p>
      {shift.status === 'open' ? (
        <p role="status" className="m-0 text-sm">
          {made ? sentText(made) : 'Oddajesz tę zmianę. Jeszcze nikt się nie zgłosił.'}{' '}
          <b>{stillMine(shift.at_once)}</b> Cofniesz to w „Mój grafik”.
        </p>
      ) : shift.status !== null ? (
        <p role="status" className="m-0 text-sm font-semibold text-ink-muted">
          {ENDED[shift.status]}
        </p>
      ) : (
        <>
          <p className="m-0 text-sm">
            Powiadomienie dostaną osoby, które mogą ją wziąć. <b>{stillMine(shift.at_once)}</b>
          </p>
          <div>
            <Button
              size="normal"
              disabled={offer.isPending || shift.assignment_id === null}
              onClick={() => offer.mutate({ assignmentId: shift.assignment_id! })}
            >
              {offer.isPending ? 'Oddaję…' : 'Oddaj zmianę'}
            </Button>
          </div>
        </>
      )}
      {offer.isError && <InlineError>{errorMessage(offer.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}
