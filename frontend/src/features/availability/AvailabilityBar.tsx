import { Check } from 'lucide-react'
import type { ReactNode } from 'react'

import type { AvailabilityPeriodOut } from '../../api/generated/model'
import { ABOVE_BOTTOM_BAR } from '../../components/ui/bottom-bar'
import { Button } from '../../components/ui/button'
import { InlineError } from '../../components/ui/status'
import { cn } from '../../lib/cn'
import { periodFor } from '../../lib/dates'
import { type SaveStatus, useOnceSaved } from './once-saved'

/**
 * The strip at the bottom of "Kiedy mogę" that stays on the screen: answers to what was just tapped, the brush and the
 * one thing the manager waits for. What a finger marks and what came of it are always in sight.
 */
export function AvailabilityBar({ children }: { children: ReactNode }) {
  return (
    <div
      className={cn(
        'sticky z-20 -mx-4 grid gap-2 border-t border-line bg-paper px-4 pt-2 pb-2.5',
        ABOVE_BOTTOM_BAR,
        // A short phone screen keeps more of the calendar in sight; lying on its side, the bar scrolls with the page.
        '[@media(max-height:800px)]:gap-1.5 [@media(max-height:800px)]:pt-1.5 [@media(max-height:800px)]:pb-1.5',
        '[@media(max-height:500px)]:static',
      )}
    >
      {children}
    </div>
  )
}

/** Marks wait for the internet. On a phone lying on its side the strip scrolls away, so these words leave it. */
export function WaitingForInternet() {
  return (
    <p
      role="status"
      className={cn(
        'm-0 text-sm font-semibold',
        '[@media(max-height:500px)]:fixed [@media(max-height:500px)]:inset-x-0 [@media(max-height:500px)]:bottom-0',
        '[@media(max-height:500px)]:z-30 [@media(max-height:500px)]:border-t [@media(max-height:500px)]:border-line',
        '[@media(max-height:500px)]:bg-paper [@media(max-height:500px)]:px-4 [@media(max-height:500px)]:py-2',
      )}
    >
      Brak internetu. Zapiszę zmiany po połączeniu. Zostaw tę stronę otwartą.
    </p>
  )
}

/** "Wyślij kierownikowi", and in the same place what came of it. */
export function SendToManager({
  period,
  sent,
  byManager,
  status,
  pending,
  error,
  onSend,
}: {
  period: AvailabilityPeriodOut
  sent: boolean
  byManager: boolean
  status: SaveStatus
  pending: boolean
  error: string | null
  onSend: () => void
}) {
  const { waiting, run } = useOnceSaved(status, onSend)
  if (sent) {
    return (
      <p role="status" className="m-0 flex items-start gap-1.5 text-sm font-semibold text-prefer">
        <Check aria-hidden="true" size={16} className="mt-0.5 shrink-0" />
        <span>
          {byManager ? 'Kierownik ma już Twoje dyspozycje na ' : 'Wysłane. Kierownik ma Twoje dyspozycje na '}
          <span className="whitespace-nowrap">{periodFor(period.start, period.end)}</span>.
        </span>
      </p>
    )
  }
  const sending = waiting || pending
  return (
    <>
      {error && <InlineError>{error}</InlineError>}
      <Button wide disabled={sending} onClick={run}>
        {sending ? 'Wysyłam…' : 'Wyślij kierownikowi'}
      </Button>
    </>
  )
}
