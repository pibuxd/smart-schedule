import { useEffect, useState } from 'react'

/** Whether the server has everything that is marked in the calendar. */
export type SaveStatus = 'saved' | 'saving' | 'failed'

/**
 * For a button that needs the marked days on the server. A tap while the last ones are still being saved waits for them
 * (`waiting`) instead of a button that fades for a moment after every marked day. When the save fails, the tap is
 * forgotten: the screen then asks to save again.
 */
export function useOnceSaved(status: SaveStatus, action: () => void): { waiting: boolean; run: () => void } {
  const [waiting, setWaiting] = useState(false)
  useEffect(() => {
    if (!waiting || status === 'saving') return
    setWaiting(false)
    if (status === 'saved') action()
  }, [waiting, status, action])
  return { waiting, run: () => setWaiting(true) }
}
