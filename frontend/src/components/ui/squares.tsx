import { Check } from 'lucide-react'
import type { CSSProperties } from 'react'

import { cn } from '../../lib/cn'

/** How many squares the mark has. */
export const MARK_SQUARES = 6

/**
 * The six squares of the Grafikomat mark. `working`: they fill one after another (something is being read or arranged);
 * `filled`: that many are full, the rest have gone out (how much time is left); without either they stand empty (there is
 * nothing here yet). An ornament: the words always stand next to it.
 */
export function MarkSquares({
  working = false,
  filled = 0,
  large = false,
}: {
  working?: boolean
  filled?: number
  large?: boolean
}) {
  return (
    <span
      aria-hidden="true"
      data-testid="mark-squares"
      data-working={working || undefined}
      className="mark-squares"
      style={{ '--square': large ? '14px' : '7px' } as CSSProperties}
    >
      {Array.from({ length: MARK_SQUARES }, (_, i) => (
        <i key={i} data-filled={i < filled || undefined} style={{ '--i': i } as CSSProperties} />
      ))}
    </span>
  )
}

/** Up to this many people each have a square of their own; more would be a wall nobody counts. */
const MOST_SQUARES = 30

/**
 * How many people of all have done something, one square for each ("20 z 23"): three empty ones are seen without
 * counting. Above thirty people it is a bar. Put the same numbers in words next to it; `label` says what is counted to a
 * screen reader.
 */
export function PeopleSquares({ done, total, label }: { done: number; total: number; label: string }) {
  const squares = total > 0 && total <= MOST_SQUARES
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={total}
      aria-valuenow={done}
      aria-valuetext={`${done} z ${total}`}
      className={squares ? 'flex flex-wrap gap-1' : 'h-3 overflow-hidden rounded-sm border border-ink bg-paper-deep'}
    >
      {squares ? (
        Array.from({ length: total }, (_, i) => (
          <span
            key={i}
            className={cn(
              'grid size-4.5 place-items-center rounded-[20%] border-2', // as round as the squares of the mark
              i < done ? 'border-ink bg-ink text-surface' : 'border-control bg-surface',
            )}
          >
            {i < done && <Check aria-hidden="true" size={16} strokeWidth={3} />}
          </span>
        ))
      ) : (
        <div className="h-full bg-ink" style={{ width: `${total ? Math.round((done / total) * 100) : 0}%` }} />
      )}
    </div>
  )
}
