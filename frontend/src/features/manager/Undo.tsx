import { useQueryClient } from '@tanstack/react-query'
import { Link, useLocation } from '@tanstack/react-router'
import { Undo2, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import { useRestoreDeletion } from '../../api/generated/deletions/deletions'
import type { RestoredOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { FloatingStrip } from '../../components/ui/floating-strip'
import { MARK_SQUARES, MarkSquares } from '../../components/ui/squares'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { UndoContext } from './undo'

/** How long the offer stays on screen. After that the same thing waits in "Usunięte" for the rest of its 24 hours. */
const SHOWN_MS = 30_000
/** One of the six squares goes out. */
const SQUARE_MS = SHOWN_MS / MARK_SQUARES

type Offer = { id: string; what: string }

/**
 * "Cofnij" right after a deletion (docs/plan.md, section 87), in a strip like `StaleNotice`. The screens call `useUndo().offer` with what the deleting
 * endpoint answered.
 */
export function UndoProvider({ children }: { children: ReactNode }) {
  const [offered, setOffered] = useState<Offer | null>(null)
  const offer = useCallback((deletionId: string | null | undefined, what: string) => {
    if (deletionId) setOffered({ id: deletionId, what })
  }, [])
  const close = useCallback(() => setOffered(null), [])
  const value = useMemo(() => ({ offer }), [offer])
  // The list "Usunięte" has the same thing with its own button.
  const onList = useLocation({ select: (location) => location.pathname === '/kierownik/usuniete' })
  useEffect(() => {
    if (onList) close()
  }, [onList, close])
  return (
    <UndoContext.Provider value={value}>
      {children}
      {offered && !onList && <UndoStrip key={offered.id} offered={offered} onClose={close} />}
    </UndoContext.Provider>
  )
}

function UndoStrip({ offered, onClose }: { offered: Offer; onClose: () => void }) {
  const queryClient = useQueryClient()
  const restore = useRestoreDeletion({
    // Also when the manager has moved to another screen meanwhile.
    mutation: { onSuccess: () => void queryClient.invalidateQueries() },
  })
  const notes = restore.isSuccess ? (restore.data.data as RestoredOut).notes : []
  // It goes away by itself only while it has nothing to read: a refusal or a note stays until closed.
  const waits = restore.isPending || restore.isError || notes.length > 0
  const [squares, setSquares] = useState(MARK_SQUARES)
  useEffect(() => {
    if (waits) return
    const timer = window.setInterval(() => setSquares((left) => left - 1), SQUARE_MS)
    return () => window.clearInterval(timer)
  }, [waits])
  useEffect(() => {
    if (squares <= 0) onClose()
  }, [squares, onClose])

  return (
    <FloatingStrip className="z-40 grid gap-2">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        {/* Narrow enough for both buttons beside it on a phone. */}
        <span className="flex min-w-36 flex-1 items-center gap-2.5">
          {/* How long the strip stays, for the eye only: a screen reader hears the sentence once. */}
          {!restore.isSuccess && !restore.isError && <MarkSquares filled={squares} />}
          <span className="min-w-0">{restore.isSuccess ? 'Przywrócono.' : offered.what}</span>
        </span>
        {!restore.isSuccess && (
          <Button
            variant="secondary"
            size="normal"
            disabled={restore.isPending}
            // "Przywrócono." gets its own half a minute.
            onClick={() => restore.mutate({ deletionId: offered.id }, { onSuccess: () => setSquares(MARK_SQUARES) })}
          >
            <Undo2 aria-hidden="true" size={20} />
            {restore.isPending ? 'Przywracam…' : 'Cofnij'}
          </Button>
        )}
        <button type="button" onClick={onClose} aria-label="Zamknij" title="Zamknij" className={SMALL_BUTTON}>
          <X aria-hidden="true" size={20} />
        </button>
      </div>
      {notes.length > 0 && (
        <ul className="m-0 grid list-none gap-1 p-0 pr-2 text-sm">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
      {restore.isError && (
        <div className="grid gap-1 pr-2">
          <InlineError>{errorMessage(restore.error, NETWORK_PROBLEM)}</InlineError>
          <span className="text-sm">
            Przez 24 godziny znajdziesz to w{' '}
            <Link to="/kierownik/usuniete" onClick={onClose}>
              Usunięte
            </Link>
            .
          </span>
        </div>
      )}
    </FloatingStrip>
  )
}
