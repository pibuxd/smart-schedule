import { useQueryClient } from '@tanstack/react-query'
import { Undo2 } from 'lucide-react'
import { useState } from 'react'

import { useDeletions, useRestoreDeletion } from '../../api/generated/deletions/deletions'
import type { DeletionOut, DeletionsOut, RestoredOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Section } from '../../components/ui/field'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { dayAndMonth, toIsoDate } from '../../lib/dates'
import { useRefusal, type RowOptions } from '../../lib/refusal'
import { useManager } from './ManagerContext'
import { timeLeft } from './undo'

/** How often the list is read again, so that the time left and what others deleted stay true. */
const REFRESH_MS = 60_000

type Restored = { title: string; notes: string[] }

/**
 * "Usunięte" (docs/plan.md, section 87): what was deleted in the last 24 hours and can come back with "Przywróć", and
 * under it what was restored or can no longer be. A manager sees the things of their locations, the owner everything.
 */
export function DeletedScreen({ now = new Date() }: { now?: Date }) {
  const { companyId, readOnly } = useManager()
  const deletions = useDeletions(companyId, { query: { refetchInterval: REFRESH_MS } })
  const waiting = (deletions.data?.data as DeletionsOut | undefined)?.waiting ?? []
  const { refusal, watch } = useRefusal(waiting.map((row) => row.id))
  const [restored, setRestored] = useState<Restored | null>(null)

  return (
    <div className="mx-auto grid w-full max-w-(--column) gap-4">
      <div className="grid gap-1">
        <h1 className="m-0 text-xl font-extrabold">Usunięte</h1>
        <p className="m-0 text-ink-muted">Co usuniesz, przez 24 godziny możesz przywrócić.</p>
      </div>
      {deletions.isPending ? (
        <Loading>Wczytuję usunięte rzeczy…</Loading>
      ) : failedToRead(deletions) ? (
        <ErrorState onRetry={() => void deletions.refetch()}>
          {errorMessage(deletions.error, 'Nie udało się wczytać usuniętych rzeczy. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : (
        <Lists
          data={deletions.data.data as DeletionsOut}
          now={now}
          readOnly={readOnly}
          refusal={refusal}
          restored={restored}
          watch={watch}
          onRestored={setRestored}
        />
      )}
    </div>
  )
}

function Lists({
  data,
  now,
  readOnly,
  refusal,
  restored,
  watch,
  onRestored,
}: {
  data: DeletionsOut
  now: Date
  readOnly: boolean
  refusal: string | null
  restored: Restored | null
  watch: (row: string) => RowOptions
  onRestored: (restored: Restored | null) => void
}) {
  const many = new Set([...data.waiting, ...data.earlier].map((row) => row.location_id)).size > 1
  return (
    <>
      {restored && (
        <Note role="status">
          <span className="grid gap-1">
            <span>{`Przywrócono: ${restored.title}.`}</span>
            {restored.notes.map((note) => (
              <span key={note}>{note}</span>
            ))}
          </span>
        </Note>
      )}
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {data.waiting.length === 0 ? (
        <EmptyState title="Nic nie czeka na przywrócenie">
          <p className="m-0">
            Gdy usuniesz grafik, osobę z lokalu, stawkę albo coś z ustawień lokalu, przez 24 godziny znajdziesz to tutaj.
          </p>
        </EmptyState>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {data.waiting.map((row) => (
            <Waiting
              key={row.id}
              row={row}
              now={now}
              showLocation={many}
              readOnly={readOnly}
              decision={watch(row.id)}
              onRestored={onRestored}
            />
          ))}
        </ul>
      )}
      {data.earlier.length > 0 && (
        <Section collapsible title="Wcześniej" status={`${data.earlier.length}`}>
          <ul className="m-0 grid list-none gap-2 p-0">
            {data.earlier.map((row) => (
              <li key={row.id} className="grid gap-0.5 rounded-md border border-line bg-surface p-3 text-sm">
                <span>{row.title}</span>
                <span className="text-ink-muted">{deletedWords(row, now, many)}</span>
                <span className={row.restored_at ? 'text-prefer' : 'text-ink-muted'}>
                  {row.restored_at
                    ? `Przywrócone ${whenWords(row.restored_at, now)}${by(row.restored_by_name)}`
                    : 'Minęły 24 godziny, więc nie da się już tego przywrócić'}
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}
    </>
  )
}

function Waiting({
  row,
  now,
  showLocation,
  readOnly,
  decision,
  onRestored,
}: {
  row: DeletionOut
  now: Date
  showLocation: boolean
  readOnly: boolean
  decision: RowOptions
  onRestored: (restored: Restored | null) => void
}) {
  const queryClient = useQueryClient()
  const restore = useRestoreDeletion({
    mutation: {
      onMutate: () => {
        decision.onMutate()
        onRestored(null)
      },
      onError: decision.onError,
      // Also when the row is gone from the screen by then.
      onSuccess: (response) => {
        onRestored({ title: row.title, notes: (response.data as RestoredOut).notes })
        void queryClient.invalidateQueries()
      },
    },
  })
  return (
    <li className="grid gap-2 rounded-md border-2 border-ink bg-surface p-3">
      <div className="grid gap-0.5">
        <b>{row.title}</b>
        <span className="text-sm text-ink-muted">{deletedWords(row, now, showLocation)}</span>
        <span className="text-sm">{`Możesz przywrócić jeszcze przez ${timeLeft(row.expires_at, now)}`}</span>
      </div>
      <div>
        <Button
          size="normal"
          disabled={readOnly || restore.isPending}
          onClick={() => restore.mutate({ deletionId: row.id })}
        >
          <Undo2 aria-hidden="true" size={18} />
          {restore.isPending ? 'Przywracam…' : 'Przywróć'}
          <span className="sr-only">: {row.title}</span>
        </Button>
      </div>
      {restore.isError && <InlineError>{errorMessage(restore.error, NETWORK_PROBLEM)}</InlineError>}
    </li>
  )
}

const by = (name: string) => (name ? ` (${name})` : '')

/** "Usunięte dzisiaj o 14:05 (Jan Kowalski), przez asystenta · Rynek" */
function deletedWords(row: DeletionOut, now: Date, showLocation: boolean): string {
  const how = row.via === 'assistant' ? ', przez asystenta' : ''
  const where = showLocation && row.location_name ? ` · ${row.location_name}` : ''
  return `Usunięte ${whenWords(row.deleted_at, now)}${by(row.deleted_by_name)}${how}${where}`
}

/** "dzisiaj o 14:05", "wczoraj o 9:30", "28 grudnia o 9:30" */
function whenWords(iso: string, now: Date): string {
  const moment = new Date(iso)
  const time = `${moment.getHours()}:${String(moment.getMinutes()).padStart(2, '0')}`
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  const day =
    toIsoDate(moment) === toIsoDate(now)
      ? 'dzisiaj'
      : toIsoDate(moment) === toIsoDate(yesterday)
        ? 'wczoraj'
        : dayAndMonth(moment)
  return `${day} o ${time}`
}
