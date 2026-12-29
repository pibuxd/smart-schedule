import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { useCancelMyOffer, useOfferMyShift } from '../../api/generated/marketplace/marketplace'
import type { MyShiftOut, OfferMadeOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayTitle, parseDate, shortTime } from '../../lib/dates'
import { sentText, stillMine } from './give-away'

/**
 * "Oddaj zmianę": everyone who could take the shift gets a notification; the shift stays mine until the manager
 * approves someone (or, with the location's rule "bez zatwierdzania", until someone takes it). While it is being given away, "Jednak nie oddaję" takes the offer back.
 */
export function GiveAwaySheet({ shift, onClose }: { shift: MyShiftOut | null; onClose: () => void }) {
  return (
    <Sheet
      open={shift !== null}
      onOpenChange={(open) => !open && onClose()}
      title={shift?.offer_status ? 'Oddajesz tę zmianę' : 'Oddać tę zmianę?'}
      description={
        shift
          ? `${dayTitle(parseDate(shift.date))}, ${shortTime(shift.start_time)}–${shortTime(shift.end_time)}, ${shift.position_name}`
          : undefined
      }
    >
      {shift && <GiveAway key={shift.id} shift={shift} onClose={onClose} />}
    </Sheet>
  )
}

function GiveAway({ shift, onClose }: { shift: MyShiftOut; onClose: () => void }) {
  const offer = useOfferMyShift()
  const cancel = useCancelMyOffer()
  const queryClient = useQueryClient()
  const [sent, setSent] = useState<OfferMadeOut | null>(null)
  const refresh = () => void queryClient.invalidateQueries()

  if (sent !== null) {
    return (
      <div className="grid gap-4">
        <p role="status" className="m-0">
          {sentText(sent)}
        </p>
        <p className="m-0 font-semibold">{stillMine(Boolean(sent.at_once))}</p>
        <Button wide onClick={onClose}>
          Rozumiem
        </Button>
      </div>
    )
  }

  if (shift.offer_id) {
    return (
      <div className="grid gap-4">
        <p className="m-0">
          {shift.offer_status === 'claimed'
            ? 'Ktoś chce wziąć tę zmianę. Teraz decyduje kierownik.'
            : shift.handover_at_once
              ? 'Jeszcze nikt jej nie wziął.'
              : 'Jeszcze nikt się nie zgłosił.'}
        </p>
        <p className="m-0 font-semibold">
          {stillMine(Boolean(shift.handover_at_once) && shift.offer_status !== 'claimed')} Jeśli nic się nie zmieni,
          przyjdź do pracy.
        </p>
        {cancel.isError && <InlineError>{errorMessage(cancel.error, NETWORK_PROBLEM)}</InlineError>}
        <Button
          variant="secondary"
          wide
          disabled={cancel.isPending}
          onClick={() =>
            cancel.mutate(
              { offerId: shift.offer_id! },
              {
                onSuccess: () => {
                  refresh()
                  onClose()
                },
              },
            )
          }
        >
          Jednak nie oddaję
        </Button>
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <p className="m-0">
        Damy znać osobom, które mogą wziąć tę zmianę (także z innych lokali firmy).{' '}
        {shift.handover_at_once
          ? 'Pierwsza osoba, która ją weźmie, dostaje ją od razu.'
          : 'Gdy ktoś się zgłosi, kierownik zdecyduje.'}
      </p>
      <p className="m-0 font-semibold">{stillMine(Boolean(shift.handover_at_once))}</p>
      {offer.isError && <InlineError>{errorMessage(offer.error, NETWORK_PROBLEM)}</InlineError>}
      <Button
        wide
        disabled={offer.isPending}
        onClick={() =>
          offer.mutate(
            { assignmentId: shift.id },
            {
              onSuccess: (response) => {
                setSent(response.data as OfferMadeOut)
                refresh()
              },
            },
          )
        }
      >
        Oddaj zmianę
      </Button>
    </div>
  )
}
