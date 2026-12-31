import { createContext, useContext } from 'react'

export const UndoContext = createContext<{
  /**
   * Right after a deletion: offer "Cofnij" for it. `deletionId` is what the deleting endpoint answered (null when
   * nothing was deleted), `what` a whole sentence, e.g. "Usunięto szkic grafiku."
   */
  offer: (deletionId: string | null | undefined, what: string) => void
} | null>(null)

/** Under every question before a deletion that can be undone (docs/plan.md, section 87). */
export const CAN_RESTORE = 'Przez 24 godziny możesz to przywrócić w „Usunięte”.'

const NOWHERE = { offer: () => {} }

/** Offers "Cofnij" after a deletion from any manager screen. Outside the manager's panel it does nothing. */
export function useUndo() {
  return useContext(UndoContext) ?? NOWHERE
}

/** The entry of "Usunięte" that a deleting endpoint answered with; none from a server that is one version behind. */
export function deletionId(response: { data: unknown }): string | null {
  return (response.data as { deletion_id?: string | null } | null | undefined)?.deletion_id ?? null
}

/** How much of the 24 hours is left: "23 godz.", "40 min", "chwilę". */
export function timeLeft(expiresAt: string, now: Date): string {
  const minutes = Math.floor((new Date(expiresAt).getTime() - now.getTime()) / 60_000)
  if (minutes >= 60) return `${Math.floor(minutes / 60)} godz.`
  return minutes >= 1 ? `${minutes} min` : 'chwilę'
}
