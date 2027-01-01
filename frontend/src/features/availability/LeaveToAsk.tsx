import { useQueryClient } from '@tanstack/react-query'
import { Palmtree } from 'lucide-react'

import { useSaveMyCalendar } from '../../api/generated/availability/availability'
import { useRequestMyLeave } from '../../api/generated/leave/leave'
import type { LeaveAskOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayRanges } from '../../lib/dates'
import { countWords } from '../manager/words'

const LATER: Record<Exclude<NonNullable<LeaveAskOut['status']>, 'done'>, string> = {
  closed:
    'O urlop na te dni już tu nie poprosisz: minęły, kierownik zbiera na nie dyspozycje albo ich grafik jest ułożony.',
  expired: 'Ta propozycja wygasła po 24 godzinach. Napisz o urlopie jeszcze raz.',
}

/**
 * A leave the person asked the assistant for. Only the button asks: it marks the days "nie mogę" and sends the
 * request, the two things "Kiedy mogę" does after "Tak, poproś o urlop".
 */
export function LeaveToAsk({ companyId, leave }: { companyId: string; leave: LeaveAskOut | null }) {
  const queryClient = useQueryClient()
  // Pending until everything is read again, so the button does not come back for a moment.
  const ask = useRequestMyLeave({ mutation: { onSettled: () => queryClient.invalidateQueries() } })
  // The request follows the marks also when the chat is closed by then, so it is the hook's own `onSuccess`.
  const mark = useSaveMyCalendar({
    mutation: { onSuccess: (_, sent) => ask.mutate({ data: { company_id: sent.data.company_id, days: leaveDays } }) },
  })
  const leaveDays = leave?.days ?? []
  if (!leave) return null
  const own = !leave.needs_approval
  const busy = mark.isPending || ask.isPending
  const send = () =>
    leave.mark.length > 0
      ? mark.mutate({ data: { company_id: companyId, days: leave.mark } })
      : ask.mutate({ data: { company_id: companyId, days: leave.days } })
  const failure = mark.error ?? ask.error
  return (
    <Card role="group" aria-label="Prośba o urlop" className="grid gap-2">
      <span className="flex items-center gap-1.5 text-sm font-semibold text-ink-muted">
        <Palmtree size={16} aria-hidden="true" /> {own ? 'Urlop' : 'Prośba o urlop'}
      </span>
      <b>
        {dayRanges(leave.days)} ({countWords(leave.days.length, ['dzień', 'dni', 'dni'])})
      </b>
      {leave.status === null ? (
        <>
          <p className="m-0 text-sm text-ink-muted">
            {own
              ? 'Te dni będą „nie mogę”. Nikt nie musi zatwierdzać tego urlopu.'
              : 'Te dni będą „nie mogę”, a prośbę dostanie kierownik.'}
          </p>
          <div>
            <Button size="normal" disabled={busy} onClick={send}>
              {busy ? 'Wysyłam…' : own ? 'Zapisz urlop' : 'Poproś o urlop'}
            </Button>
          </div>
        </>
      ) : (
        <p role="status" className="m-0 text-sm font-semibold text-ink-muted">
          {leave.status === 'done'
            ? 'Gotowe. Ten urlop znajdziesz w „Kiedy mogę”, w części „Twoje urlopy”.'
            : LATER[leave.status]}
        </p>
      )}
      {failure != null && <InlineError>{errorMessage(failure, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}
