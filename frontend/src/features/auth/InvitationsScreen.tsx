import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { getMeQueryKey } from '../../api/generated/auth/auth'
import type { MeOut, MyInvitationOut } from '../../api/generated/model'
import {
  getMyInvitationsQueryKey,
  useAcceptInvitation,
  useDeclineInvitation,
  useMyInvitations,
} from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { isManagerRole } from '../manager/ManagerContext'
import { prettyPhone } from './phone'
import { ProfileNameForm } from './ProfileNameForm'
import { MyDataButton } from './MyData'
import { SignOutButton } from './SignOutButton'

const ROLE_WORDS: Record<MyInvitationOut['role'], string> = {
  employee: 'pracownik',
  manager: 'kierownik',
  owner: 'właściciel firmy',
}

/**
 * Invitations waiting for this phone number. Also the screen of a person with no company yet, so it has its own
 * "Wyloguj" (someone who logged in with the wrong number must be able to try another one).
 */
export function InvitationsScreen({ me, onJoined }: { me: MeOut; onJoined?: (companyId: string) => void }) {
  const invitations = useMyInvitations()
  const waiting = (invitations.data?.data as MyInvitationOut[] | undefined) ?? []
  const { refusal, watch } = useRefusal(waiting.map((invitation) => invitation.id))
  const name = `${me.first_name} ${me.last_name}`.trim()
  const phone = prettyPhone(me.phone)

  return (
    <main className="mx-auto grid max-w-(--column) gap-5 px-4 pt-4 pb-10">
      <div className="flex min-w-0 items-center justify-between gap-3 text-base text-ink-muted">
        <span className="min-w-0 truncate">{name || phone}</span>
        <span className="flex shrink-0 items-center">
          <MyDataButton
            me={me}
            className="inline-flex min-h-(--touch) cursor-pointer items-center gap-1.5 rounded-sm px-2 font-semibold text-accent underline underline-offset-4 hover:bg-accent-soft"
          />
          <SignOutButton />
        </span>
      </div>
      {!name && me.companies.length > 0 && <ProfileNameForm me={me} />}
      <h1 className="m-0 text-xl font-extrabold">Zaproszenia do pracy</h1>
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {invitations.isPending ? (
        <Loading>Sprawdzam zaproszenia…</Loading>
      ) : failedToRead(invitations) ? (
        <ErrorState onRetry={() => void invitations.refetch()}>
          Nie udało się wczytać zaproszeń. Sprawdź internet i spróbuj jeszcze raz.
        </ErrorState>
      ) : waiting.length === 0 ? (
        <EmptyState title="Nie masz żadnych zaproszeń">
          <p className="m-0">
            Gdy kierownik zaprosi Cię na numer <b className="whitespace-nowrap text-ink">{phone}</b>, zaproszenie
            pojawi się tutaj.
          </p>
          <BackToSchedule me={me} />
          <Link to="/rejestracja" className="font-semibold text-accent underline underline-offset-4">
            Prowadzisz lokal? Załóż firmę
          </Link>
        </EmptyState>
      ) : (
        <>
          {waiting.map((invitation) => (
            <InvitationCard
              key={invitation.id}
              invitation={invitation}
              answer={watch(invitation.id)}
              me={me}
              onJoined={onJoined}
            />
          ))}
          <BackToSchedule me={me} />
        </>
      )}
    </main>
  )
}

/** For someone who already works somewhere: the invitation can wait. Not "/", which leads back here until then. */
function BackToSchedule({ me }: { me: MeOut }) {
  if (me.companies.length === 0) return null
  return (
    <Link
      to={me.companies.some((c) => isManagerRole(c.role)) ? '/kierownik' : '/grafik'}
      className="min-h-(--touch) content-center justify-self-start font-semibold text-accent underline underline-offset-4"
    >
      Wróć do grafiku
    </Link>
  )
}

function InvitationCard({
  invitation,
  answer,
  me,
  onJoined,
}: {
  invitation: MyInvitationOut
  answer: RowOptions
  me: MeOut
  onJoined?: (companyId: string) => void
}) {
  const [confirmDecline, setConfirmDecline] = useState(false)
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const accept = useAcceptInvitation({ mutation: answer })
  const decline = useDeclineInvitation({ mutation: answer })
  const busy = accept.isPending || decline.isPending

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: getMyInvitationsQueryKey() })
    await queryClient.invalidateQueries({ queryKey: getMeQueryKey() })
  }

  return (
    <article className="grid gap-4 rounded-lg border border-line bg-surface p-5">
      <h2 className="m-0 text-lg font-extrabold">{invitation.company_name}</h2>
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
        <dt className="text-ink-muted">Lokal</dt>
        <dd className="m-0 font-semibold">{invitation.location_name}</dd>
        {invitation.location_address && (
          <>
            <dt className="text-ink-muted">Adres</dt>
            <dd className="m-0 font-semibold">{invitation.location_address}</dd>
          </>
        )}
        {invitation.invited_by_name && (
          <>
            <dt className="text-ink-muted">Zaprasza</dt>
            <dd className="m-0 font-semibold">{invitation.invited_by_name}</dd>
          </>
        )}
        <dt className="text-ink-muted">Jako</dt>
        <dd className="m-0 font-semibold">{ROLE_WORDS[invitation.role]}</dd>
      </dl>
      {confirmDecline ? (
        <div className="grid gap-3 rounded-md bg-cannot-soft p-4">
          <p className="m-0">
            Na pewno odrzucić? Jeśli zmienisz zdanie, kierownik będzie musiał zaprosić Cię jeszcze raz.
          </p>
          <Button
            variant="danger"
            wide
            disabled={busy}
            onClick={() => decline.mutate({ invitationId: invitation.id }, { onSuccess: refresh })}
          >
            Tak, odrzucam
          </Button>
          <Button variant="secondary" wide disabled={busy} onClick={() => setConfirmDecline(false)}>
            Wróć
          </Button>
        </div>
      ) : (
        <>
          <p className="m-0 text-ink-muted">
            {invitation.role === 'employee'
              ? 'Gdy przyjmiesz zaproszenie, zobaczysz swój grafik i zaznaczysz, kiedy możesz pracować.'
              : 'Gdy przyjmiesz zaproszenie, ułożysz grafik i zaprosisz pracowników.'}
          </p>
          <div className="grid gap-2">
            <Button
              wide
              disabled={busy}
              onClick={() =>
                accept.mutate(
                  { invitationId: invitation.id },
                  {
                    onSuccess: async () => {
                      await refresh()
                      // Someone who works elsewhere too sees the company they have just joined, not the one before.
                      const now = queryClient.getQueryData<{ data: MeOut }>(getMeQueryKey())?.data
                      const joined = now?.companies.find((c) => !me.companies.some((before) => before.id === c.id))
                      if (joined) onJoined?.(joined.id)
                      // "/" opens the panel of anyone who manages a company, also after joining another as an employee.
                      const asEmployee = joined?.role === 'employee' && now?.pending_invitations === 0
                      await navigate({ to: asEmployee ? '/grafik' : '/' })
                    },
                  },
                )
              }
            >
              {accept.isPending ? 'Przyjmuję…' : 'Przyjmij zaproszenie'}
            </Button>
            <Button variant="secondary" wide disabled={busy} onClick={() => setConfirmDecline(true)}>
              Odrzucam
            </Button>
          </div>
        </>
      )}
      {(accept.isError || decline.isError) && (
        <InlineError>{errorMessage(accept.error ?? decline.error, NETWORK_PROBLEM)}</InlineError>
      )}
    </article>
  )
}
