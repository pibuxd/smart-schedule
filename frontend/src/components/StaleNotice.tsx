import { notifyManager, useQueryClient } from '@tanstack/react-query'
import { useCallback, useState, useSyncExternalStore } from 'react'

import { failedToRead } from '../lib/api-error'
import { Button } from './ui/button'

/**
 * Says that the screen may be out of date: something on it could not be read again (no connection, the server
 * restarting), so it keeps the earlier answer (`failedToRead`). It floats, because a strip above the screen would move
 * what the manager is about to tap or drop, and stays clear of the save bar and the tabs or the assistant's button at the bottom.
 */
export function StaleNotice() {
  const queryClient = useQueryClient()
  const cache = queryClient.getQueryCache()
  const stale = useSyncExternalStore(
    useCallback((onChange) => cache.subscribe(notifyManager.batchCalls(onChange)), [cache]),
    () =>
      cache.getAll().some((query) => {
        const { status, error, data } = query.state
        const isError = status === 'error'
        return isError && data !== undefined && query.isActive() && !failedToRead({ isError, error, data })
      }),
  )
  const [asking, setAsking] = useState(false)
  if (!stale) return null
  const askAgain = async () => {
    setAsking(true)
    await queryClient.refetchQueries({ type: 'active' })
    setAsking(false)
  }
  return (
    <div
      role="status"
      className="fixed inset-x-4 bottom-[calc(9rem+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-md flex-wrap items-center gap-x-3 gap-y-1 rounded-md border border-line bg-surface p-2 pl-4 shadow-sheet md:bottom-[calc(5.5rem+env(safe-area-inset-bottom))]"
    >
      <span className="min-w-40 flex-1">Nie udało się odświeżyć danych. Widzisz wcześniejsze.</span>
      <Button variant="secondary" size="normal" disabled={asking} onClick={() => void askAgain()}>
        {asking ? 'Odświeżam…' : 'Odśwież'}
      </Button>
    </div>
  )
}
