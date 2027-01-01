import { useQueryClient } from '@tanstack/react-query'
import { CalendarPlus } from 'lucide-react'

import { useClaimOffer } from '../../api/generated/marketplace/marketplace'
import type { ShiftToTakeOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayTitle, parseDate, shortTime } from '../../lib/dates'

const NOW: Record<NonNullable<ShiftToTakeOut['status']>, string> = {
  waiting: 'Zgłoszone. Kierownik musi to zatwierdzić. Dostaniesz powiadomienie. Cofniesz to w „Mój grafik”.',
  mine: 'Ta zmiana jest Twoja. Zobaczysz ją w „Mój grafik”.',
  rejected: 'Kierownik nie zgodził się na to zgłoszenie.',
  started: 'Ta zmiana już się zaczęła, więc nie można jej wziąć.',
  gone: 'Tej zmiany nie można już wziąć: ma ją inna osoba albo nikt jej już nie oddaje.',
}

/**
 * Shifts others give away that the person asked the assistant for. Nothing happens by itself: "Weź zmianę" is the
 * same as in "Zmiany do wzięcia". The card itself says what the tap does, so it does not ask again.
 */
export function ShiftsToTake({ shifts }: { shifts: ShiftToTakeOut[] }) {
  if (shifts.length === 0) return null
  return (
    <ul className="m-0 grid list-none gap-2 p-0" aria-label="Zmiany do wzięcia">
      {shifts.map((shift) => (
        <ShiftToTake key={shift.offer_id} shift={shift} />
      ))}
    </ul>
  )
}

function ShiftToTake({ shift }: { shift: ShiftToTakeOut }) {
  const queryClient = useQueryClient()
  // Pending until everything is read again, so the button does not come back for a moment.
  const claim = useClaimOffer({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  return (
    <Card as="li" className="grid gap-2">
      <span className="flex items-center gap-1.5 text-sm font-semibold text-ink-muted">
        <CalendarPlus size={16} aria-hidden="true" /> Zmiana do wzięcia
      </span>
      <p className="m-0 font-semibold">
        {dayTitle(parseDate(shift.date))}, {shortTime(shift.start_time)}–{shortTime(shift.end_time)}
      </p>
      <p className="m-0 text-sm text-ink-muted">
        {shift.position_name}, {shift.location_name}. Oddaje: {shift.offered_by_name}
      </p>
      {shift.status !== null ? (
        <p role="status" className="m-0 text-sm font-semibold text-ink-muted">
          {NOW[shift.status]}
        </p>
      ) : (
        <>
          <p className="m-0 text-sm">
            {shift.at_once
              ? 'Od razu będzie Twoja i trzeba będzie na nią przyjść.'
              : 'Zmiana będzie Twoja dopiero, gdy kierownik się zgodzi.'}
          </p>
          <div>
            <Button size="normal" disabled={claim.isPending} onClick={() => claim.mutate({ offerId: shift.offer_id })}>
              {claim.isPending ? 'Zgłaszam…' : 'Weź zmianę'}
            </Button>
          </div>
        </>
      )}
      {claim.isError && <InlineError>{errorMessage(claim.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}
