import { ChevronLeft, ChevronRight } from 'lucide-react'

import { CardTitle } from '../../components/ui/heading'
import { monthName, shiftMonth } from '../../lib/dates'

/** The month on screen with an arrow on each side: "Kiedy mogę" and the manager's window for a person. */
export function MonthPager({
  month,
  onChange,
  canGoBack,
  canGoForward,
}: {
  month: string
  onChange: (month: string) => void
  canGoBack: boolean
  canGoForward: boolean
}) {
  const arrow =
    'grid size-(--touch) flex-none cursor-pointer place-items-center rounded-md border-2 border-control bg-surface text-accent shadow-edge ' +
    'active:translate-y-[3px] active:shadow-none disabled:cursor-default disabled:opacity-40 disabled:shadow-none'
  return (
    <div className="flex items-center justify-between gap-2">
      <button
        type="button"
        className={arrow}
        aria-label="Poprzedni miesiąc"
        disabled={!canGoBack}
        onClick={() => onChange(shiftMonth(month, -1))}
      >
        <ChevronLeft aria-hidden="true" size={24} />
      </button>
      <CardTitle aria-live="polite">
        {monthName(month)}
      </CardTitle>
      <button
        type="button"
        className={arrow}
        aria-label="Następny miesiąc"
        disabled={!canGoForward}
        onClick={() => onChange(shiftMonth(month, 1))}
      >
        <ChevronRight aria-hidden="true" size={24} />
      </button>
    </div>
  )
}
