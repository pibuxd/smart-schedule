import { useQueryClient } from '@tanstack/react-query'
import { BellRing } from 'lucide-react'
import { useState } from 'react'

import { useAskForAvailability } from '../../api/generated/scheduling/scheduling'
import type { AskAvailabilityOut, GridEmployeeOut, PeriodOut, PeriodSummaryOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { toIsoDate } from '../../lib/dates'
import { CrewMessage } from './CrewMessage'
import { shortDay } from './words'

/**
 * "Poproś o dyspozycje" (everyone) or "Przypomnij" (only those who have not finished): an in-app notice with the
 * period and the deadline. Nothing is arranged automatically; the manager arranges the schedule later, on purpose.
 */
export function AskAvailabilityButton({
  period,
  missing,
  nobodyJoined = false,
  secondary = false,
  disabled,
}: {
  period: Pick<PeriodSummaryOut, 'id' | 'start' | 'end' | 'deadline' | 'availability_requested_at'>
  missing: number
  /** Nobody has accepted the invitation: the request waits for them, so a reminder would reach no one. */
  nobodyJoined?: boolean
  /** Beside a main button of its own. */
  secondary?: boolean
  disabled?: boolean
}) {
  const ask = useAskForAvailability()
  const queryClient = useQueryClient()
  const [done, setDone] = useState<string | null>(null)
  const asked = period.availability_requested_at !== null
  const remind = asked && missing > 0
  if (asked && missing === 0) return null
  if (asked && nobodyJoined) {
    return (
      <div className="grid content-start gap-2">
        <p className="m-0 text-sm [contain:inline-size]">Prośby nikt jeszcze nie widzi: zaproszenia czekają na odpowiedź.</p>
        <CrewMessage kind="asked" period={period} />
      </div>
    )
  }

  const send = () =>
    ask.mutate(
      { periodId: period.id, data: { only_missing: remind } },
      {
        onSuccess: (response) => {
          const { notified } = response.data as AskAvailabilityOut
          setDone(
            notified
              ? `Wysłane (${notified}). Pracownicy zobaczą prośbę w „Powiadomieniach”, gdy otworzą Grafikomat.`
              : 'Prośba czeka. Zobaczą ją, gdy przyjmą zaproszenie.',
          )
          void queryClient.invalidateQueries()
        },
      },
    )

  return (
    <div className="grid content-start gap-2">
      <Button variant={remind || secondary ? 'secondary' : 'primary'} size="normal" onClick={send} disabled={disabled || ask.isPending}>
        <BellRing aria-hidden="true" size={20} />
        {remind ? `Przypomnij (${missing})` : 'Poproś o dyspozycje'}
      </Button>
      {/* The reply wraps to the button's width: a long sentence must not widen the column and squeeze the card. */}
      {(done || ask.isError) && (
        <div className="grid gap-2 [contain:inline-size]">
          {done && (
            <p role="status" className="m-0 text-sm text-ink-muted">
              {done}
            </p>
          )}
          {ask.isError && <InlineError>{errorMessage(ask.error, NETWORK_PROBLEM)}</InlineError>}
        </div>
      )}
    </div>
  )
}

/** When the manager asked and who does not see the request yet, because their invitation still waits. */
export function AskedForAvailability({ period, employees }: { period: PeriodOut; employees: GridEmployeeOut[] }) {
  if (!period.availability_requested_at) return null
  const day = shortDay(toIsoDate(new Date(period.availability_requested_at)))
  const notJoined = employees.filter((e) => e.invited)
  // Nobody got it, so it was not sent; `AskAvailabilityButton` beside it says so.
  const waits = employees.length > 0 && notJoined.length === employees.length
  const unseen = period.status === 'collecting' && !waits ? notJoined.filter((e) => !e.submitted_at) : []
  return (
    <>
      <p className="m-0 text-sm text-ink-muted">{`${waits ? 'Prośba czeka od' : 'Prośba wysłana'} ${day}.`}</p>
      {unseen.length > 0 && <CrewMessage kind="asked" names={unseen.map((e) => e.name)} period={period} />}
    </>
  )
}
