import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { useCancelMyOffer, useOfferMyShift } from '../../api/generated/marketplace/marketplace'
import type { MyShiftOut, OfferMadeOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { Slip } from '../../components/ui/slip'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayTitle, parseDate, shortTime } from '../../lib/dates'
import { sentText, stillMine } from './give-away'

/**
 * "Oddaj tę zmianę": everyone who could take the shift gets a notification; the shift stays mine until the manager
 * approves someone (or, with the location's rule "bez zatwierdzania", until someone takes it). While it is being given
 * away, "Jednak nie oddaję" opens it to take the offer back.
 */
export function GiveAwaySheet({ shift, onClose }: { shift: MyShiftOut | null; onClose: () => void }) {
  return (
    <Sheet
      open={shift !== null}
      onOpenChange={(open) => !open && onClose()}
      title={shift?.offer_status ? 'Zatrzymać tę zmianę?' : 'Oddać tę zmianę?'}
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
        <Slip word="Wysłane.">
          <p className="m-0">{sentText(sent)}</p>
          <p className="m-0 font-semibold">{stillMine(Boolean(sent.at_once))}</p>
        </Slip>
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
            ? 'Ktoś chce ją wziąć i czeka na decyzję kierownika. Gdy ją zatrzymasz, to zgłoszenie przepadnie.'
            : 'Gdy ją zatrzymasz, nikt jej już nie weźmie.'}{' '}
          Przyjdź wtedy do pracy jak zwykle.
        </p>
        {cancel.isError && <InlineError>{errorMessage(cancel.error, NETWORK_PROBLEM)}</InlineError>}
        <Button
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
          Zatrzymaj zmianę
        </Button>
        <Button variant="quiet" size="normal" wide onClick={onClose}>
          Oddawaj dalej
        </Button>
      </div>
    )
  }

  return (
    <div className="grid gap-4">
      <p className="m-0">
        Powiadomienie dostaną osoby, które mogą wziąć tę zmianę (także z innych lokali firmy).{' '}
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
