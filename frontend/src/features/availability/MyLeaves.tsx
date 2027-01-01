import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import type { MyLeaveOut } from '../../api/generated/model'
import { useCancelMyLeave, useRequestMyLeave } from '../../api/generated/leave/leave'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { SectionTitle } from '../../components/ui/heading'
import { Sheet } from '../../components/ui/sheet'
import { GoneRefusal, InlineError, Note } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayRanges } from '../../lib/dates'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { isActiveLeave, LEAVE_STATUS } from './leaves'
import { type SaveStatus, useOnceSaved } from './once-saved'

/**
 * "Czy to urlop?", asked after marking "nie mogę" on days the manager has not asked about yet. It stays with the brush
 * at the bottom of the screen and gathers the days, so somebody who taps them one by one answers once. One line: a box
 * covered the very days that were being marked.
 */
export function LeaveQuestion({
  companyId,
  days,
  needsApproval,
  status,
  onAnswered,
}: {
  companyId: string
  days: string[]
  /** False when the leave is approved at once: the person manages their own location, or it approves automatically. */
  needsApproval: boolean
  /** The server takes only days that are "nie mogę" there, so the marks go first. */
  status: SaveStatus
  /** With the leave the server made, or without one after "Nie". */
  onAnswered: (leave?: MyLeaveOut) => void
}) {
  const queryClient = useQueryClient()
  const ask = useRequestMyLeave({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  const { waiting, run } = useOnceSaved(status, () =>
    ask.mutate(
      { data: { company_id: companyId, days } },
      { onSuccess: (response) => onAnswered(response.data as MyLeaveOut) },
    ),
  )
  const busy = waiting || ask.isPending
  return (
    <Card as="section" kind="ask" aria-label="Pytanie o urlop" className="grid gap-2 p-2 text-sm">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5">
        {/* The words wrap beside the buttons, and the buttons go under them only on the narrowest phones. */}
        <p role="status" className="m-0 min-w-0 flex-1 basis-24 pl-1">
          <b>{dayRanges(days)}:</b> czy to urlop?
        </p>
        <span className="ml-auto flex gap-2">
          <Button
            size="normal"
            className="px-3 text-sm"
            disabled={busy || status === 'failed'}
            onClick={run}
          >
            {busy ? 'Wysyłam…' : needsApproval ? 'Poproś o urlop' : 'Tak, urlop'}
          </Button>
          <Button
            variant="secondary"
            size="normal"
            className="px-3 text-sm"
            disabled={busy}
            onClick={() => onAnswered()}
          >
            Nie
          </Button>
        </span>
      </div>
      {ask.isError && <InlineError>{errorMessage(ask.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}

/**
 * What came of the answer, in the place of the question until the next tap. In the words of the server's answer: a leave
 * can wait for the manager also where they are approved automatically (a shift on those days, an earlier refusal).
 */
export function LeaveAnswer({ leave, expectedAtOnce }: { leave: MyLeaveOut; expectedAtOnce: boolean }) {
  const days = dayRanges(leave.days)
  const waits = leave.status === 'pending'
  return (
    <Note role="status" tone="done" className="text-sm">
      <b>{waits ? 'Wysłane.' : 'Zapisane.'}</b>{' '}
      {!waits
        ? `Urlop ${days} jest zatwierdzony.`
        : expectedAtOnce
          ? `Urlop ${days} musi zatwierdzić kierownik.`
          : `Prośba o urlop ${days} czeka na kierownika.`}
    </Note>
  )
}

/** "Twoje urlopy" under the calendar: what waits, what the manager decided, and "Wycofaj urlop". */
export function MyLeaves({ leaves, readOnly }: { leaves: MyLeaveOut[]; readOnly: boolean }) {
  const { refusal, watch } = useRefusal(leaves.filter(isActiveLeave).map((leave) => leave.id))
  if (leaves.length === 0 && !refusal) return null
  return (
    <section aria-labelledby="my-leaves" className="grid gap-2">
      <SectionTitle id="my-leaves">
        Twoje urlopy
      </SectionTitle>
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      <ul className="m-0 grid list-none gap-2 p-0">
        {leaves.map((leave) => (
          <LeaveRow key={leave.id} leave={leave} readOnly={readOnly} options={watch(leave.id)} />
        ))}
      </ul>
    </section>
  )
}

function LeaveRow({ leave, readOnly, options }: { leave: MyLeaveOut; readOnly: boolean; options: RowOptions }) {
  const queryClient = useQueryClient()
  const cancel = useCancelMyLeave({
    mutation: { ...options, onSuccess: () => queryClient.invalidateQueries() },
  })
  const [asking, setAsking] = useState(false)
  const withdraw = () => cancel.mutate({ leaveId: leave.id }, { onSettled: () => setAsking(false) })
  return (
    <Card as="li" className="grid gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="grid gap-0.5">
          <b>{dayRanges(leave.days)}</b>
          <span className="text-sm text-ink-muted">{LEAVE_STATUS[leave.status]}</span>
        </div>
        {isActiveLeave(leave) && !readOnly && (
          <Button
            variant="secondary"
            size="normal"
            disabled={cancel.isPending}
            onClick={() => (leave.status === 'approved' && !leave.own_decision ? setAsking(true) : withdraw())}
          >
            Wycofaj urlop
          </Button>
        )}
      </div>
      {leave.status === 'rejected' && (
        <p className="m-0 text-sm text-ink-muted">
          Te dni to nadal „nie mogę”. Jeśli możesz wtedy pracować, zmień je w kalendarzu.
        </p>
      )}
      {cancel.isError && <InlineError>{errorMessage(cancel.error, NETWORK_PROBLEM)}</InlineError>}
      <Sheet open={asking} onOpenChange={setAsking} title="Wycofać zatwierdzony urlop?">
        <div className="grid gap-4">
          <p className="m-0">
            Kierownik się o tym dowie. Dni {dayRanges(leave.days)} zostaną „nie mogę”, dopóki ich nie zmienisz.
          </p>
          <Button wide disabled={cancel.isPending} onClick={withdraw}>
            Wycofaj urlop
          </Button>
          <Button variant="secondary" wide onClick={() => setAsking(false)}>
            Zostaw urlop
          </Button>
        </div>
      </Sheet>
    </Card>
  )
}
