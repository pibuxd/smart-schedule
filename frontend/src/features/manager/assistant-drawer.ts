import { createContext, useContext, useEffect } from 'react'

import type { PeriodOut } from '../../api/generated/model'
import { toIsoDate } from '../../lib/dates'

export type OpenOptions = {
  /** The location to talk about; without it, the one on screen or the last one. */
  locationId?: string
  /** The availability period the agreements are for; without it the server picks the newest open one. */
  periodId?: string
  /** Text put into the message field of `locationId` (never sent by itself). */
  text?: string
}

/** The period on screen; `takesAgreements`: what is agreed in the chat can still be saved for it. */
export type PeriodOnScreen = { id: string; takesAgreements: boolean }

export const AssistantDrawerContext = createContext<{
  /** The chat is open at the right edge: another panel has no room there. */
  open?: boolean
  openChat: (options?: OpenOptions) => void
  /** The location on screen (null when none, or when it is archived): the chat talks about it. */
  showLocation: (locationId: string | null) => void
  /** The period on "Grafik" or "Dyspozycje" (null elsewhere): "ten grafik" in the chat means this one. */
  showPeriod: (period: PeriodOnScreen | null) => void
} | null>(null)

/** Opens the assistant chat from any manager screen. Null outside the manager panel (the caller hides its button). */
export function useAssistantDrawer() {
  return useContext(AssistantDrawerContext)
}

/** A location's screens tell the chat which location is on screen. */
export function useChatLocation(locationId: string | null) {
  const show = useAssistantDrawer()?.showLocation
  useEffect(() => {
    if (!show) return
    show(locationId)
    return () => show(null)
  }, [show, locationId])
}

/** "Grafik" and "Dyspozycje" tell the chat which period is on screen. */
export function useChatPeriod({
  id,
  status,
  end,
  availability_requested_at: asked,
}: Pick<PeriodOut, 'id' | 'status' | 'end' | 'availability_requested_at'>) {
  const show = useAssistantDrawer()?.showPeriod
  // The server's rule (`agreements.takes_agreements`), and only days that are still ahead.
  const takesAgreements =
    status !== 'published' && (status === 'draft' || asked !== null) && end >= toIsoDate(new Date())
  useEffect(() => {
    if (!show) return
    show({ id, takesAgreements })
    return () => show(null)
  }, [show, id, takesAgreements])
}
