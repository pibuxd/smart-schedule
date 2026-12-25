import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import {
  type availableOffersResponse,
  getAvailableOffersQueryKey,
  useAvailableOffers,
  useClaimOffer,
  useWithdrawMyClaim,
} from '../../api/generated/marketplace/marketplace'
import type { AvailableOfferOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Section } from '../../components/ui/field'
import { InlineError } from '../../components/ui/status'
import { errorMessage, errorStatus, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { dayTitle, parseDate, shortTime } from '../../lib/dates'
import { FOCUSED, useScrollIntoViewOnce } from '../../lib/focus'
import { shifts as shiftsWord } from '../manager/words'

/**
 * "Zmiany do wzięcia": shifts that colleagues give away and that I can take (the server checks my calendar,
 * my other shifts and the position). "Weź zmianę" asks the manager; the shift is mine only after they approve.
 * When the shift's location hands shifts over without approval (`at_once`), it is mine right away.
 * Folded at first, with the count in the heading, so a long list does not push my own schedule down the screen
 * (Piotr, 22.11.2026). Hidden when there is nothing to take. A tapped notification about one of them (`focus`)
 * opens the list with that shift outlined.
 */
export function OffersToTake({ companyId, readOnly, focus }: { companyId: string; readOnly: boolean; focus?: string }) {
  const offers = useAvailableOffers({ company_id: companyId }, { query: { refetchOnWindowFocus: true } })
  const [taken, setTaken] = useState(false)
  // Why a shift could not be taken any more: its card may be gone from the refreshed list, so the list says it.
  const [refused, setRefused] = useState<string | null>(null)
  const queryClient = useQueryClient()
  // What the server has just answered about one offer shows at once: until the list is read again (a slow network) the
  // card would go on offering "Weź zmianę" for a shift already asked for.
  const answered = (now: AvailableOfferOut) =>
    queryClient.setQueryData<availableOffersResponse>(getAvailableOffersQueryKey({ company_id: companyId }), (old) => {
      if (old?.status !== 200) return old
      const rest = old.data.map((offer) => (offer.id === now.id ? now : offer))
      return { ...old, data: rest.filter((offer) => offer.my_claim_status !== 'approved') }
    })
  const note = taken
    ? <TakenNote onClose={() => setTaken(false)} />
    : refused && <InlineError>{refused}</InlineError>
  if (offers.isPending) return note
  if (failedToRead(offers)) {
    return <InlineError>{errorMessage(offers.error, 'Nie udało się sprawdzić, czy są zmiany do wzięcia.')}</InlineError>
  }
  const list = offers.data!.data as AvailableOfferOut[]
  if (list.length === 0) return note
  const waiting = list.filter((offer) => offer.my_claim_status === 'pending').length
  return (
    <>
      {note}
      <Section
        collapsible
        defaultOpen={list.some((offer) => offer.id === focus)}
        title="Zmiany do wzięcia"
        status={
          <>
            <span className="font-semibold text-accent">{shiftsWord(list.length)}</span>
            {waiting > 0 && (
              <>
                <span className="text-ink-muted"> · </span>
                <span className="font-semibold text-prefer-not">czeka na kierownika: {waiting}</span>
              </>
            )}
          </>
        }
      >
        <ul className="m-0 grid list-none gap-3 p-0">
          {list.map((offer) => (
            <OfferCard
              key={offer.id}
              offer={offer}
              readOnly={readOnly}
              focused={offer.id === focus}
              onAnswer={answered}
              onTaken={() => setTaken(true)}
              onRefused={setRefused}
            />
          ))}
        </ul>
      </Section>
    </>
  )
}

/** Shown in place of the list after a shift became mine at once (the card itself is gone from the list). */
function TakenNote({ onClose }: { onClose: () => void }) {
  return (
    <div role="status" className="grid gap-2 rounded-lg border-2 border-accent bg-accent-soft p-4">
      <b className="text-lg">Zmiana jest Twoja.</b>
      <p className="m-0">Masz ją już w swoim grafiku. Przyjdź do pracy o tej godzinie.</p>
      <Button variant="secondary" size="normal" onClick={onClose}>
        Rozumiem
      </Button>
    </div>
  )
}

function OfferCard({
  offer,
  readOnly,
  focused,
  onAnswer,
  onTaken,
  onRefused,
}: {
  offer: AvailableOfferOut
  readOnly: boolean
  focused: boolean
  onAnswer: (now: AvailableOfferOut) => void
  onTaken: () => void
  onRefused: (reason: string | null) => void
}) {
  const scrollTo = useScrollIntoViewOnce()
  const claim = useClaimOffer()
  const withdraw = useWithdrawMyClaim()
  const queryClient = useQueryClient()
  const refresh = () => void queryClient.invalidateQueries()
  const { shift } = offer
  const waiting = offer.my_claim_status === 'pending'
  const error = claim.error ?? withdraw.error
  // One more tap before the manager gets a request: an accidental touch should not sign someone up for a shift.
  const [asking, setAsking] = useState(false)
  // Someone was faster, the manager has decided or the offer has ended: say so and show the list as it is now.
  const showAsItIsNow = (request: { reset: () => void }) => (error: unknown) => {
    if (![404, 409].includes(errorStatus(error) ?? 0)) return
    onRefused(errorMessage(error, NETWORK_PROBLEM))
    request.reset()
    refresh()
  }

  return (
    <li
      ref={focused ? scrollTo : undefined}
      aria-current={focused || undefined}
      className={cn('grid gap-3 rounded-lg border-2 border-accent bg-surface p-4', focused && FOCUSED)}
    >
      <div className="grid gap-0.5">
        <b className="text-lg">{dayTitle(parseDate(shift.date))}</b>
        <span className="text-xl font-extrabold tabular-nums">
          {shortTime(shift.start_time)}–{shortTime(shift.end_time)}
        </span>
        <span className="font-semibold">
          {shift.position_name}
          {shift.shift_type_name ? `, ${shift.shift_type_name.toLowerCase()}` : ''}
        </span>
        <span className="text-sm text-ink-muted">
          {shift.location_name}
          {offer.away ? ' (inny lokal)' : ''}. Oddaje: {offer.offered_by_name}
        </span>
      </div>
      {waiting ? (
        <>
          <p role="status" className="m-0 rounded-sm bg-accent-soft px-3 py-2 font-semibold">
            Zgłoszone. Kierownik musi to zatwierdzić. Damy Ci znać.
          </p>
          <Button
            variant="quiet"
            size="normal"
            disabled={withdraw.isPending || readOnly}
            onClick={() => {
              onRefused(null)
              withdraw.mutate(
                { claimId: offer.my_claim_id! },
                {
                  onSuccess: () => {
                    onAnswer({ ...offer, my_claim_id: null, my_claim_status: null })
                    refresh()
                  },
                  onError: showAsItIsNow(withdraw),
                },
              )
            }}
          >
            Zrezygnuj
          </Button>
        </>
      ) : asking ? (
        <div className="grid gap-2">
          <p className="m-0 font-semibold">
            {offer.at_once
              ? 'Wziąć tę zmianę? Od razu będzie Twoja i trzeba będzie na nią przyjść.'
              : 'Wziąć tę zmianę? Kierownik dostanie Twoje zgłoszenie.'}
          </p>
          <Button
            wide
            disabled={claim.isPending || readOnly}
            onClick={() => {
              onRefused(null)
              claim.mutate(
                { offerId: offer.id },
                {
                  onSuccess: (response) => {
                    const now = response.data as AvailableOfferOut
                    if (now.my_claim_status === 'approved') onTaken()
                    onAnswer(now)
                    refresh()
                  },
                  onError: showAsItIsNow(claim),
                  onSettled: () => setAsking(false),
                },
              )
            }}
          >
            {offer.at_once ? 'Tak, biorę' : 'Tak, zgłoś mnie'}
          </Button>
          <Button variant="quiet" size="normal" wide onClick={() => setAsking(false)}>
            Nie, jednak nie
          </Button>
        </div>
      ) : (
        <Button wide disabled={readOnly} onClick={() => setAsking(true)}>
          Weź zmianę
        </Button>
      )}
      {error && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
    </li>
  )
}
