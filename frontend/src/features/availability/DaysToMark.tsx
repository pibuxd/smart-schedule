import { useQueryClient } from '@tanstack/react-query'
import { CalendarCheck } from 'lucide-react'

import { useSaveMyCalendar } from '../../api/generated/availability/availability'
import type { CalendarMarksOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'

const NOW: Record<NonNullable<CalendarMarksOut['status']>, string> = {
  done: 'Zapisane w „Kiedy mogę”.',
  closed: 'Tych dni nie można już zmienić: minęły albo ich grafik jest już ułożony.',
  expired: 'Ta propozycja wygasła po 24 godzinach. Napisz o tych dniach jeszcze raz.',
}

/** Days the person asked the assistant to mark. Only "Zapisz w kalendarzu" saves them, as "Kiedy mogę" would. */
export function DaysToMark({ companyId, marks }: { companyId: string; marks: CalendarMarksOut | null }) {
  const queryClient = useQueryClient()
  // Pending until everything is read again, so the button does not come back for a moment.
  const save = useSaveMyCalendar({ mutation: { onSuccess: () => queryClient.invalidateQueries() } })
  if (!marks) return null
  return (
    <Card role="group" aria-label="Dni do zaznaczenia" className="grid gap-2">
      <span className="flex items-center gap-1.5 text-sm font-semibold text-ink-muted">
        <CalendarCheck size={16} aria-hidden="true" /> Dni do zaznaczenia
      </span>
      <ul className="m-0 grid list-none gap-1 p-0 font-semibold">
        {marks.lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {marks.status !== null ? (
        <p role="status" className="m-0 text-sm font-semibold text-ink-muted">
          {NOW[marks.status]}
        </p>
      ) : (
        <div>
          <Button
            size="normal"
            disabled={save.isPending}
            onClick={() => save.mutate({ data: { company_id: companyId, days: marks.days } })}
          >
            {save.isPending ? 'Zapisuję…' : 'Zapisz w kalendarzu'}
          </Button>
        </div>
      )}
      {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}
