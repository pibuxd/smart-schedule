import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { getMeQueryKey } from '../../api/generated/auth/auth'
import type { MeOut, MyInvitationOut } from '../../api/generated/model'
import {
  getMyInvitationsQueryKey,
  useAcceptInvitation,
  useDeclineInvitation,
} from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { buttonLook, SMALL_BUTTON } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { CardTitle, PageTitle } from '../../components/ui/heading'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, isOutdated, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { usePageTitle } from '../../lib/page-title'
import { isManagerRole } from '../manager/ManagerContext'
import { countWords } from '../manager/words'
import { prettyPhone } from './phone'
import { ProfileNameForm } from './ProfileNameForm'
import { MyAccountButton } from './MyData'
import { SignOutButton } from './SignOutButton'
import { useWaitingInvitations } from './waiting-invitations'

const ROLE_WORDS: Record<MyInvitationOut['role'], string> = {
  employee: 'pracownik',
  manager: 'kierownik',
  owner: 'właściciel firmy',
}

/**
 * Invitations waiting for this phone number. Also the screen of a person with no company yet, so at its end stand the
 * number and "Wyloguj" (someone who logged in with the wrong number must be able to try another one).
 */
export function InvitationsScreen({ me, onJoined }: { me: MeOut; onJoined?: (companyId: string) => void }) {
  const invitations = useWaitingInvitations()
  const waiting = (invitations.data?.data as MyInvitationOut[] | undefined) ?? []
  const { refusal, watch } = useRefusal(waiting.map((invitation) => invitation.id))
  const all = useAcceptAll(me, onJoined)
  const name = `${me.first_name} ${me.last_name}`.trim()
  const phone = prettyPhone(me.phone)
  usePageTitle('Zaproszenia do pracy')

  return (
    <main className="mx-auto grid max-w-(--column) gap-5 px-4 pt-4 pb-10">
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-3">
        <PageTitle className="min-w-min flex-1">Zaproszenia do pracy</PageTitle>
        <MyAccountButton me={me} className={SMALL_BUTTON} />
      </div>
      {!name && me.companies.length > 0 && <ProfileNameForm me={me} />}
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {all.problem && <GoneRefusal>{all.problem}</GoneRefusal>}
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
          {waiting.length > 1 && (
            <AllInvitations invitations={waiting} busy={all.busy} onAccept={() => void all.accept(waiting)} />
          )}
          {waiting.map((invitation) => (
            <InvitationCard
              key={invitation.id}
              invitation={invitation}
              answer={watch(invitation.id)}
              acceptingAll={all.busy}
              me={me}
              onJoined={onJoined}
            />
          ))}
          <BackToSchedule me={me} />
        </>
      )}
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-t border-line pt-4">
        <p className="m-0 min-w-0 text-sm text-ink-muted">
          Logujesz się numerem <span className="whitespace-nowrap">{phone}</span>.
        </p>
        <SignOutButton />
      </div>
    </main>
  )
}

/** For someone who already works somewhere: the invitation can wait. Not "/", which leads back here until then. */
function BackToSchedule({ me }: { me: MeOut }) {
  if (me.companies.length === 0) return null
  return (
    <Link
      to={me.companies.some((c) => isManagerRole(c.role)) ? '/kierownik' : '/grafik'}
      className={cn(buttonLook({ variant: 'quiet', size: 'normal' }), 'justify-self-start')}
    >
      Wróć do grafiku
    </Link>
  )
}

/** What happens after an answer: everything is read again and, for "Przyjmij", the company just joined opens. */
function useAfterAnswer(me: MeOut, onJoined?: (companyId: string) => void) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: getMyInvitationsQueryKey() })
    await queryClient.invalidateQueries({ queryKey: getMeQueryKey() })
  }
  const open = async () => {
    // Someone who works elsewhere too sees the company they have just joined, not the one before.
    const now = queryClient.getQueryData<{ data: MeOut }>(getMeQueryKey())?.data
    const joined = now?.companies.find((c) => !me.companies.some((before) => before.id === c.id))
    if (joined) onJoined?.(joined.id)
    await navigate({ to: '/' })
  }
  return { refresh, open }
}

/**
 * "Przyjmij wszystkie": one invitation after another. One that is gone meanwhile does not stop the rest, a lost
 * connection does. With any problem the person stays here to read it, with whatever still waits.
 */
function useAcceptAll(me: MeOut, onJoined?: (companyId: string) => void) {
  const { refresh, open } = useAfterAnswer(me, onJoined)
  const one = useAcceptInvitation()
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const accept = async (invitations: MyInvitationOut[]) => {
    setBusy(true)
    setProblem(null)
    let failed: string | null = null
    for (const invitation of invitations) {
      try {
        await one.mutateAsync({ invitationId: invitation.id })
      } catch (error) {
        failed = `${invitation.location_name}: ${errorMessage(error, NETWORK_PROBLEM)}`
        if (!isOutdated(error)) break
      }
    }
    await refresh()
    setProblem(failed)
    setBusy(false)
    if (!failed) await open()
  }
  return { accept, busy, problem }
}

/**
 * The first thing on the screen when several invitations wait: how many there are and to which locations. Two cards fill
 * a laptop's screen, so a manager invited to four locations took the first two for all of them.
 */
function AllInvitations({
  invitations,
  busy,
  onAccept,
}: {
  invitations: MyInvitationOut[]
  busy: boolean
  onAccept: () => void
}) {
  const oneCompany = invitations.every((i) => i.company_name === invitations[0]?.company_name)
  return (
    <Card as="section" className="grid gap-3">
      <CardTitle>
        Masz {countWords(invitations.length, ['zaproszenie', 'zaproszenia', 'zaproszeń'])}
      </CardTitle>
      <ul className="m-0 grid list-none gap-1 p-0">
        {invitations.map((i) => (
          <li key={i.id}>
            <b>{i.location_name}</b>
            {!oneCompany && ` (${i.company_name})`}, {ROLE_WORDS[i.role]}
          </li>
        ))}
      </ul>
      <Button wide disabled={busy} onClick={onAccept}>
        {busy ? 'Przyjmuję…' : 'Przyjmij wszystkie'}
      </Button>
      <p className="m-0 text-ink-muted">Niżej możesz odpowiedzieć na każde osobno.</p>
    </Card>
  )
}

function InvitationCard({
  invitation,
  answer,
  acceptingAll,
  me,
  onJoined,
}: {
  invitation: MyInvitationOut
  answer: RowOptions
  /** "Przyjmij wszystkie" is on its way: this one gets its answer from there. */
  acceptingAll: boolean
  me: MeOut
  onJoined?: (companyId: string) => void
}) {
  const [confirmDecline, setConfirmDecline] = useState(false)
  const { refresh, open } = useAfterAnswer(me, onJoined)
  const accept = useAcceptInvitation({ mutation: answer })
  const decline = useDeclineInvitation({ mutation: answer })
  const busy = accept.isPending || decline.isPending || acceptingAll

  return (
    <Card as="article" className="grid gap-4">
      <CardTitle>{invitation.company_name} zaprasza Cię do pracy</CardTitle>
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5">
        {/* Somebody who has an account knows their name; for a new person it says that the invitation is theirs. */}
        {invitation.first_name && !me.first_name && (
          <>
            <dt className="text-ink-muted">Dla</dt>
            <dd className="m-0 font-semibold">{invitation.first_name}</dd>
          </>
        )}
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
        <Card kind="ask" className="grid gap-3 border-cannot">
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
        </Card>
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
                      await open()
                    },
                  },
                )
              }
            >
              {accept.isPending ? 'Przyjmuję…' : 'Przyjmij zaproszenie'}
            </Button>
            <Button variant="secondary" wide disabled={busy} onClick={() => setConfirmDecline(true)}>
              Odrzuć zaproszenie
            </Button>
          </div>
        </>
      )}
      {(accept.isError || decline.isError) && (
        <InlineError>{errorMessage(accept.error ?? decline.error, NETWORK_PROBLEM)}</InlineError>
      )}
    </Card>
  )
}
