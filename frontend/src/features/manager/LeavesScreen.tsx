import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { useApproveLeave, useManagerLeaves, useRejectLeave } from '../../api/generated/leave/leave'
import type { AutoLeaveLocationOut, ManagerLeaveOut, ManagerLeavesOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { dayRanges, toIsoDate } from '../../lib/dates'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { AutomaticLeaves } from './AutomaticLeaves'
import { useManager } from './ManagerContext'
import { LEAVES_REFRESH_MS } from './waiting-leaves'
import { countWords, shortDay } from './words'

/**
 * "Urlopy": days employees marked "nie mogę" before anyone asked for availability and called leave. The manager agrees
 * or refuses, or lets the location approve by itself (`AutomaticLeaves`); the calendar says "nie mogę" either way, so no
 * schedule changes here.
 */
export function LeavesScreen() {
  const { companyId, readOnly } = useManager()
  const leaves = useManagerLeaves({ company_id: companyId }, { query: { refetchInterval: LEAVES_REFRESH_MS } })
  const data = leaves.data?.data as ManagerLeavesOut | undefined
  const { refusal, watch } = useRefusal([...(data?.pending ?? []), ...(data?.approved ?? [])].map((leave) => leave.id))

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <h1 className="m-0 text-2xl font-extrabold">Urlopy</h1>
        <p className="m-0 max-w-[62ch] text-ink-muted">{intro(data?.locations ?? [])}</p>
      </div>
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {leaves.isPending ? (
        <Loading>Wczytuję urlopy…</Loading>
      ) : failedToRead(leaves) || !data ? (
        <ErrorState onRetry={() => void leaves.refetch()}>
          {errorMessage(leaves.error, 'Nie udało się wczytać urlopów. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : data.pending.length + data.approved.length + data.rejected.length === 0 ? (
        <EmptyState title="Nikt nie prosi teraz o urlop">
          <p className="m-0">
            Gdy pracownik zaznaczy „nie mogę” na dni, o które nie było jeszcze prośby o dyspozycje, zapytamy go, czy to
            urlop. Jeśli tak, zobaczysz go tutaj.
          </p>
        </EmptyState>
      ) : (
        <>
          {data.pending.length > 0 ? (
            <LeaveList leaves={data.pending} readOnly={readOnly} watch={watch} />
          ) : (
            <p className="m-0 text-ink-muted">Nic nie czeka na decyzję.</p>
          )}
          <Group title="Zatwierdzone" leaves={data.approved} readOnly={readOnly} watch={watch} />
          <Group title="Odrzucone w ostatnich dwóch tygodniach" leaves={data.rejected} readOnly watch={watch} />
        </>
      )}
      {data && !failedToRead(leaves) && <AutomaticLeaves locations={data.locations ?? []} readOnly={readOnly} />}
    </div>
  )
}

function intro(locations: AutoLeaveLocationOut[]): string {
  const automatic = locations.filter((location) => location.leave_without_approval).length
  if (automatic === 0) return 'Gdy pracownik poprosi o urlop, decydujesz tutaj.'
  if (automatic === locations.length) return 'Urlopy zatwierdzają się automatycznie. Zgodę możesz tu cofnąć.'
  return 'W części lokali urlopy zatwierdzają się automatycznie. O pozostałych decydujesz tutaj.'
}

type ListProps = { leaves: ManagerLeaveOut[]; readOnly: boolean; watch: (row: string) => RowOptions }

function Group({ title, ...list }: ListProps & { title: string }) {
  if (list.leaves.length === 0) return null
  return (
    <section aria-label={title} className="grid gap-3">
      <h2 className="m-0 text-lg font-extrabold">{title}</h2>
      <LeaveList {...list} />
    </section>
  )
}

function LeaveList({ leaves, readOnly, watch }: ListProps) {
  return (
    <ul className="m-0 grid list-none gap-3 p-0">
      {leaves.map((leave) => (
        // The status in the key: a decided leave starts afresh in its new list.
        <LeaveCard key={`${leave.id}:${leave.status}`} leave={leave} readOnly={readOnly} options={watch(leave.id)} />
      ))}
    </ul>
  )
}

function LeaveCard({ leave, readOnly, options }: { leave: ManagerLeaveOut; readOnly: boolean; options: RowOptions }) {
  const queryClient = useQueryClient()
  const mutation = { ...options, onSuccess: () => queryClient.invalidateQueries() }
  const approve = useApproveLeave({ mutation })
  const reject = useRejectLeave({ mutation })
  const [takingBack, setTakingBack] = useState(false)
  const busy = approve.isPending || reject.isPending
  const error = approve.error ?? reject.error
  const waiting = leave.status === 'pending'
  const refuse = () => reject.mutate({ leaveId: leave.id }, { onSettled: () => setTakingBack(false) })
  return (
    <li
      className={cn(
        'grid gap-3 rounded-lg border bg-surface p-4',
        waiting ? 'border-l-[6px] border-prefer-not' : 'border-line',
      )}
    >
      <div className="grid gap-0.5">
        <b className="text-lg">{leave.employee_name}</b>
        <span>
          {dayRanges(leave.days)} ({countWords(leave.days.length, ['dzień', 'dni', 'dni'])})
        </span>
        <span className="text-sm text-ink-muted">
          {leave.location_name},{' '}
          {leave.own_decision
            ? 'własny urlop kierownika'
            : `prośba z ${shortDay(toIsoDate(new Date(leave.created_at)))}`}
          {!leave.own_decision && leave.decided_by_name && `, decyzja: ${leave.decided_by_name}`}
          {leave.auto_approved && ', zatwierdzony automatycznie'}
        </span>
      </div>
      {waiting && !readOnly && (
        <div className="flex flex-wrap gap-2">
          <Button size="normal" disabled={busy} onClick={() => approve.mutate({ leaveId: leave.id })}>
            Zatwierdź urlop
          </Button>
          <Button variant="secondary" size="normal" disabled={busy} onClick={refuse}>
            Odrzuć
          </Button>
        </div>
      )}
      {leave.status === 'approved' && !leave.own_decision && !readOnly && (
        <div>
          <Button variant="quiet" size="normal" disabled={busy} onClick={() => setTakingBack(true)}>
            Cofnij zgodę
          </Button>
        </div>
      )}
      {Boolean(error) && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
      <Sheet open={takingBack} onOpenChange={setTakingBack} title="Cofnąć zgodę na urlop?">
        <div className="grid gap-4">
          <p className="m-0">
            {leave.employee_name} dostanie powiadomienie. W kalendarzu dni {dayRanges(leave.days)} zostaną „nie mogę”.
          </p>
          <Button wide disabled={busy} onClick={refuse}>
            Cofnij zgodę
          </Button>
          <Button variant="secondary" wide onClick={() => setTakingBack(false)}>
            Zostaw urlop
          </Button>
        </div>
      </Sheet>
    </li>
  )
}
