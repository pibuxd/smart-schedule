import { onlineManager } from '@tanstack/react-query'
import { useRouter } from '@tanstack/react-router'
import { useState } from 'react'

import { SERVER_PROBLEM } from '../../lib/api-error'
import { ErrorState } from './status'

/** In place of a screen that crashed, or whose file could not be loaded (the router's own page is in English). */
export function ScreenError() {
  const router = useRouter()
  const [hadInternet] = useState(() => onlineManager.isOnline())
  // Without internet the page stays: reloading would lose it, with everything that still waits to be saved.
  const retry = () => (onlineManager.isOnline() ? window.location.reload() : void router.invalidate())
  return (
    <div className="mx-auto max-w-(--column) px-4 py-10">
      <ErrorState onRetry={retry}>
        Nie udało się otworzyć tego ekranu. {hadInternet ? SERVER_PROBLEM : 'Sprawdź internet i spróbuj jeszcze raz.'}
      </ErrorState>
    </div>
  )
}
