import { useQueryClient } from '@tanstack/react-query'
import { Link, useLocation } from '@tanstack/react-router'
import { useState } from 'react'

import { getMeQueryKey } from '../../api/generated/auth/auth'
import type { DataAgreementAcceptanceOut, DataAgreementOut } from '../../api/generated/model'
import {
  getCompanyDataAgreementQueryKey,
  useAcceptDataAgreement,
  useCompanyDataAgreement,
} from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { CardTitle } from '../../components/ui/heading'
import { ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { fullDate } from '../../lib/dates'
import { agreementDate, DATA_AGREEMENT_VERSION } from '../legal/operator'
import { useManager } from './ManagerContext'

// The data processing agreement (GDPR art. 28) of a company that already has an account (docs/plan.md, section 66):
// only its owner sees it and accepts it, here or on "Załóż firmę".


/** At the top of the manager's panel while the owner still has to accept the current version. "Później" hides it until
 * the panel is opened again; nothing is blocked. */
export function AgreementPrompt({ needed }: { needed: boolean }) {
  const { companyId } = useManager()
  const { pathname } = useLocation()
  const [later, setLater] = useState(false)
  const [acceptedAt, setAcceptedAt] = useState<string | null>(null)
  const state = useCompanyDataAgreement(companyId, { query: { enabled: needed && !later } })

  if (acceptedAt !== null) {
    if (acceptedAt !== pathname) return null
    return (
      <Note role="status">
        Umowa zaakceptowana. Znajdziesz ją w „Dostęp”.
      </Note>
    )
  }
  if (!needed || later || state.isPending) return null
  const known = state.data?.data as DataAgreementOut | undefined
  return (
    <Card as="section" className="grid max-w-[720px] gap-3">
      <CardTitle>Umowa powierzenia danych</CardTitle>
      <AgreementForm
        previous={known?.acceptance ?? null}
        onAccepted={() => setAcceptedAt(pathname)}
        onLater={() => setLater(true)}
      />
    </Card>
  )
}

/** In "Dostęp": who accepted the agreement, when and which version, or the form to accept it. */
export function AgreementSection() {
  const { companyId, support } = useManager()
  const state = useCompanyDataAgreement(companyId)
  return (
    <Card as="section" className="grid gap-3">
      <CardTitle>Umowa powierzenia danych</CardTitle>
      {state.isPending ? (
        <Loading>Sprawdzam umowę…</Loading>
      ) : failedToRead(state) ? (
        <ErrorState onRetry={() => void state.refetch()}>
          {errorMessage(state.error, 'Nie udało się sprawdzić umowy. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : (
        <AgreementState agreement={state.data.data as DataAgreementOut} support={support ?? false} />
      )}
    </Card>
  )
}

function AgreementState({ agreement, support }: { agreement: DataAgreementOut; support: boolean }) {
  const { acceptance, needed } = agreement
  if (needed && !support) return <AgreementForm previous={acceptance} />
  if (needed || !acceptance) return <p className="m-0">Właściciel jeszcze jej nie zaakceptował.</p>
  return (
    <>
      <p className="m-0 font-semibold">{`Zaakceptowana ${fullDate(new Date(acceptance.accepted_at))}.`}</p>
      <p className="m-0">
        {`${acceptance.accepted_by_name} w imieniu firmy „${acceptance.company_name}”. Wersja z ${agreementDate(acceptance.version)}.`}
      </p>
      <ReadLink />
    </>
  )
}

function ReadLink() {
  return (
    <Link
      to="/umowa-powierzenia"
      target="_blank"
      className={cn(buttonLook({ variant: 'quiet', size: 'normal' }), 'justify-self-start no-underline')}
    >
      Przeczytaj umowę
    </Link>
  )
}

function AgreementForm({
  previous,
  onAccepted,
  onLater,
}: {
  previous: DataAgreementAcceptanceOut | null
  onAccepted?: () => void
  onLater?: () => void
}) {
  const { companyId, companyName } = useManager()
  const queryClient = useQueryClient()
  const accept = useAcceptDataAgreement({
    mutation: {
      onSuccess: (response) => {
        queryClient.setQueryData(getCompanyDataAgreementQueryKey(companyId), response)
        void queryClient.invalidateQueries({ queryKey: getMeQueryKey() })
      },
    },
  })
  return (
    <form
      className="grid gap-3"
      onSubmit={(event) => {
        event.preventDefault()
        accept.mutate({ companyId, data: { version: DATA_AGREEMENT_VERSION } }, { onSuccess: onAccepted })
      }}
    >
      <p className="m-0">
        {previous
          ? `Umowa ma nową wersję, z ${agreementDate(DATA_AGREEMENT_VERSION)}. Do jej akceptacji obowiązuje poprzednia.`
          : `Grafikomat przechowuje dane Twoich pracowników, więc RODO wymaga umowy między ${companyName ? `firmą „${companyName}”` : 'firmą'} a Grafikomatem.`}
      </p>
      <ReadLink />
      {accept.isError && <InlineError>{errorMessage(accept.error, NETWORK_PROBLEM)}</InlineError>}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <Button type="submit" size="normal" disabled={accept.isPending}>
          {accept.isPending ? 'Zapisuję…' : 'Akceptuję umowę'}
        </Button>
        {onLater && (
          <Button variant="quiet" size="normal" onClick={onLater}>
            Później
          </Button>
        )}
      </div>
    </form>
  )
}
