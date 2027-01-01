import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { useApproveClaim, useCloseOffer, useManagerOffers, useRejectClaim } from '../../api/generated/marketplace/marketplace'
import type { ClaimOut, ManagerOfferOut, ManagerOffersOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { PageTitle, SectionTitle } from '../../components/ui/heading'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { shortTime } from '../../lib/dates'
import { FOCUSED, useScrollIntoViewOnce } from '../../lib/focus'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { ChangeStaffing, ShiftChangeSheet } from './ChangeStaffing'
import { useManager } from './ManagerContext'
import { OFFERS_REFRESH_MS } from './waiting-claims'
import { shortDay } from './words'

const STATUS: Record<ManagerOfferOut['status'], string> = {
  open: 'Nikt się jeszcze nie zgłosił',
  claimed: 'Czeka na Twoją decyzję',
  approved: 'Zatwierdzona',
  rejected: 'Zakończona przez kierownika',
  cancelled: 'Wycofana przez pracownika',
  expired: 'Nieaktualna',
}

const CLAIM_STATUS: Record<ClaimOut['status'], string> = {
  pending: 'czeka',
  approved: 'zatwierdzona',
  rejected: 'odrzucona',
  withdrawn: 'wycofała się',
}

/**
 * "Oddane zmiany": shifts employees give away in my locations. For each volunteer ("Weź zmianę") the manager sees
 * whether they can still take the shift (checked again by the validator) and approves one or rejects.
 * Approving changes the published schedule right away and tells everyone involved in the app.
 * The manager can also decide alone: pick any person for an offered shift, end the offer, or (below the list)
 * change who works any published shift ("Zmień obsadę sam").
 */
export function OffersScreen({ focusOffer }: { focusOffer?: string }) {
  const { companyId, readOnly } = useManager()
  const offers = useManagerOffers({ company_id: companyId }, { query: { refetchInterval: OFFERS_REFRESH_MS } })
  const list = (offers.data?.data as ManagerOffersOut | undefined)?.offers ?? []
  const { refusal, watch } = useRefusal(list.filter(isActive).flatMap((o) => [o.id, ...pendingClaims(o).map((c) => c.id)]))

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <PageTitle>Oddane zmiany</PageTitle>
        <p className="m-0 max-w-[62ch] text-ink-muted">
          Gdy ktoś zgłosi się po oddaną zmianę, decydujesz tutaj.
        </p>
      </div>
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {offers.isPending ? (
        <Loading>Wczytuję oddane zmiany…</Loading>
      ) : failedToRead(offers) ? (
        <ErrorState onRetry={() => void offers.refetch()}>
          {errorMessage(offers.error, 'Nie udało się wczytać oddanych zmian. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : list.length === 0 ? (
        <EmptyState title="Nikt nie oddaje teraz zmian">
          <p className="m-0">
            Gdy pracownik odda zmianę, zobaczysz ją tutaj razem z osobami, które chcą ją wziąć.
          </p>
        </EmptyState>
      ) : (
        <OfferList offers={list} readOnly={readOnly} focus={focusOffer} watch={watch} />
      )}
      <ChangeStaffing />
    </div>
  )
}

const isActive = (offer: ManagerOfferOut) => offer.status === 'open' || offer.status === 'claimed'
const pendingClaims = (offer: ManagerOfferOut) => offer.claims.filter((c) => c.status === 'pending')

type Watch = (row: string) => RowOptions

function OfferList({ offers, readOnly, focus, watch }: { offers: ManagerOfferOut[]; readOnly: boolean; focus?: string; watch: Watch }) {
  const active = offers.filter(isActive)
  const done = offers.filter((o) => !isActive(o))
  return (
    <>
      {active.length > 0 ? (
        <ul className="m-0 grid list-none gap-4 p-0">
          {active.map((offer) => (
            <OfferCard key={offer.id} offer={offer} readOnly={readOnly} focused={offer.id === focus} watch={watch} />
          ))}
        </ul>
      ) : (
        <p className="m-0 text-ink-muted">Nic nie czeka na decyzję.</p>
      )}
      {done.length > 0 && (
        <section aria-labelledby="done-offers" className="grid gap-3">
          <SectionTitle id="done-offers">
            Ostatnie dwa tygodnie
          </SectionTitle>
          <ul className="m-0 grid list-none gap-3 p-0">
            {done.map((offer) => (
              <OfferCard key={offer.id} offer={offer} readOnly focused={offer.id === focus} watch={watch} />
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

function OfferCard({ offer, readOnly, focused, watch }: { offer: ManagerOfferOut; readOnly: boolean; focused: boolean; watch: Watch }) {
  const scrollTo = useScrollIntoViewOnce()
  const { shift } = offer
  const pending = pendingClaims(offer)
  const decided = offer.claims.filter((c) => c.status !== 'pending')
  const waiting = offer.status === 'claimed'
  const active = isActive(offer)
  const [choosing, setChoosing] = useState(false)
  const close = useCloseOffer({ mutation: watch(offer.id) })
  const queryClient = useQueryClient()
  return (
    <Card
      as="li"
      kind={waiting ? 'ask' : 'normal'}
      ref={focused ? scrollTo : undefined}
      aria-current={focused || undefined}
      className={cn('grid gap-3', focused && FOCUSED)}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="grid gap-0.5">
          <b className="text-lg">
            {shortDay(shift.date)}, {shortTime(shift.start_time)}–{shortTime(shift.end_time)}
          </b>
          <span>
            {shift.position_name}
            {shift.shift_type_name ? `, ${shift.shift_type_name.toLowerCase()}` : ''}, {shift.location_name}
          </span>
          <span className="text-sm text-ink-muted">Oddaje: {offer.offered_by_name}</span>
        </div>
        <span className={`font-semibold ${waiting ? 'text-ink' : 'text-ink-muted'}`}>
          {offer.auto_approved ? 'Wzięta bez zatwierdzania' : STATUS[offer.status]}
        </span>
      </div>
      {pending.length > 0 && (
        <ul className="m-0 grid list-none gap-2 p-0">
          {pending.map((claim) => (
            <ClaimRow key={claim.id} claim={claim} location={shift.location_name} readOnly={readOnly} watch={watch} />
          ))}
        </ul>
      )}
      {decided.length > 0 && (
        <p className="m-0 text-sm text-ink-muted">
          {decided
            .map((c) => `${c.name} (${offer.auto_approved && c.status === 'approved' ? 'bierze' : CLAIM_STATUS[c.status]})`)
            .join(', ')}
        </p>
      )}
      {active && !readOnly && (
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="normal" disabled={close.isPending} onClick={() => setChoosing(true)}>
            Wybierz osobę sam
          </Button>
          <Button
            variant="quiet"
            size="normal"
            disabled={close.isPending}
            onClick={() =>
              close.mutate({ offerId: offer.id }, { onSuccess: () => void queryClient.invalidateQueries() })
            }
          >
            Zakończ oddawanie
          </Button>
        </div>
      )}
      {close.isError && <InlineError>{errorMessage(close.error, NETWORK_PROBLEM)}</InlineError>}
      {choosing && (
        <ShiftChangeSheet
          target={{
            id: offer.assignment_id,
            shift,
            employee_name: offer.offered_by_name,
            started: false,
            offer_id: offer.id,
          }}
          onClose={() => setChoosing(false)}
        />
      )}
    </Card>
  )
}

function ClaimRow({ claim, location, readOnly, watch }: { claim: ClaimOut; location: string; readOnly: boolean; watch: Watch }) {
  const approve = useApproveClaim({ mutation: watch(claim.id) })
  const reject = useRejectClaim({ mutation: watch(claim.id) })
  const queryClient = useQueryClient()
  const refresh = () => void queryClient.invalidateQueries()
  const busy = approve.isPending || reject.isPending
  const possible = claim.problems.length === 0
  const error = approve.error ?? reject.error
  return (
    <li className="grid gap-2 border-t border-grid pt-3">
      <div className="grid gap-0.5">
        <span className="font-semibold">Chce wziąć: {claim.name}</span>
        {claim.home_location_name !== location && (
          <span className="text-sm text-ink-muted">Na co dzień: {claim.home_location_name}</span>
        )}
        {claim.problems.map((problem) => (
          <span key={problem} className="text-sm text-cannot">
            {problem}
          </span>
        ))}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          size="normal"
          disabled={readOnly || busy || !possible}
          onClick={() => approve.mutate({ claimId: claim.id }, { onSuccess: refresh })}
        >
          Zatwierdź: {claim.name}
        </Button>
        <Button
          variant="secondary"
          size="normal"
          disabled={readOnly || busy}
          onClick={() => reject.mutate({ claimId: claim.id }, { onSuccess: refresh })}
        >
          Odrzuć
        </Button>
      </div>
      {Boolean(error) && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
    </li>
  )
}
