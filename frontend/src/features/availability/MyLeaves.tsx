import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import type { MyLeaveOut } from '../../api/generated/model'
import { useCancelMyLeave, useRequestMyLeave } from '../../api/generated/leave/leave'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { SectionTitle } from '../../components/ui/heading'
import { Sheet } from '../../components/ui/sheet'
import { GoneRefusal, InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayRanges } from '../../lib/dates'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { isActiveLeave, LEAVE_STATUS } from './leaves'

/**
 * "Czy to urlop?", asked after marking "nie mogę" on days the manager has not asked about yet. It stays with the brush
 * at the bottom of the screen and gathers the days, so somebody who taps them one by one answers once.
 */
export function LeaveQuestion({
  companyId,
  days,
  needsApproval,
  ready,
  onAnswered,
}: {
  companyId: string
  days: string[]
  /** False when the leave is approved at once: the person manages their own location, or it approves automatically. */
  needsApproval: boolean
  /** The marks are saved: the server takes only days that are "nie mogę" there. */
  ready: boolean
  onAnswered: () => void
}) {
  const queryClient = useQueryClient()
  const ask = useRequestMyLeave({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  return (
    <Card as="section" aria-label="Pytanie o urlop" className="mb-2.5 grid gap-2">
      <p role="status" className="m-0">
        <b>Czy to urlop?</b> Zaznaczasz „nie mogę”: {dayRanges(days)}.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button
          size="normal"
          disabled={!ready || ask.isPending}
          onClick={() => ask.mutate({ data: { company_id: companyId, days } }, { onSuccess: onAnswered })}
        >
          {needsApproval ? 'Tak, poproś o urlop' : 'Tak, to urlop'}
        </Button>
        <Button variant="secondary" size="normal" disabled={ask.isPending} onClick={onAnswered}>
          Nie
        </Button>
      </div>
      {ask.isError && <InlineError>{errorMessage(ask.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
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
