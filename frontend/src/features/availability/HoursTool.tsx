import { Clock } from 'lucide-react'

import { cn } from '../../lib/cn'
import type { Tool } from './painting'

/** "Godziny dnia": while it is on, a tap on a day opens its hours instead of marking the day. */
export function HoursTool({
  tool,
  onChange,
  hint = 'Gdy możesz tylko przez część dnia',
}: {
  tool: Tool
  onChange: (tool: Tool) => void
  hint?: string
}) {
  const on = tool === 'hours'
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={() => onChange(on ? 'cannot' : 'hours')}
      className={cn(
        'choice flex min-h-(--touch-main) cursor-pointer items-center gap-2.5 rounded-md border-2 border-control bg-surface px-3 text-left font-semibold',
        on && 'border-accent bg-accent-soft ring-3 ring-accent-soft',
      )}
    >
      <Clock aria-hidden="true" size={26} className="flex-none text-accent" />
      <span>
        Godziny dnia
        <span className="block text-sm font-normal text-ink-muted">
          {on ? 'Stuknij dzień w kalendarzu. Stuknij tu, żeby wrócić.' : hint}
        </span>
      </span>
    </button>
  )
}
