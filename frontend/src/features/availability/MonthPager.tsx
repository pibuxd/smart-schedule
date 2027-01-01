import { ChevronLeft, ChevronRight } from 'lucide-react'

import { CardTitle } from '../../components/ui/heading'
import { cn } from '../../lib/cn'
import { monthName, shiftMonth } from '../../lib/dates'

/**
 * The month on screen with an arrow on each side: "Kiedy mogę" and the manager's window for a person. Where there is no
 * further month there is no arrow. `busy`: for a moment nothing turns the page (the last days are being saved), which
 * does not change how the arrows look, or they would blink at every marked day.
 */
export function MonthPager({
  month,
  onChange,
  canGoBack,
  canGoForward,
  busy = false,
}: {
  month: string
  onChange: (month: string) => void
  canGoBack: boolean
  canGoForward: boolean
  busy?: boolean
}) {
  const arrow =
    'grid size-(--touch) flex-none cursor-pointer place-items-center rounded-md border-2 border-control bg-surface text-accent shadow-edge ' +
    'active:translate-y-[3px] active:shadow-none disabled:cursor-default'
  return (
    <div className="flex items-center justify-between gap-2">
      <button
        type="button"
        className={cn(arrow, !canGoBack && 'invisible')}
        aria-label="Poprzedni miesiąc"
        disabled={!canGoBack || busy}
        onClick={() => onChange(shiftMonth(month, -1))}
      >
        <ChevronLeft aria-hidden="true" size={24} />
      </button>
      <CardTitle aria-live="polite">
        {monthName(month)}
      </CardTitle>
      <button
        type="button"
        className={cn(arrow, !canGoForward && 'invisible')}
        aria-label="Następny miesiąc"
        disabled={!canGoForward || busy}
        onClick={() => onChange(shiftMonth(month, 1))}
      >
        <ChevronRight aria-hidden="true" size={24} />
      </button>
    </div>
  )
}
