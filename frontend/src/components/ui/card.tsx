import type { ComponentPropsWithRef, ElementType } from 'react'

import { cn } from '../../lib/cn'

type Kind = 'normal' | 'list' | 'aside' | 'ask'

const LOOK: Record<Kind, string> = {
  normal: 'border-line bg-surface p-4 shadow-card',
  // Rows with their own padding, which reach the edges: the corners cut them (`clip`, so a sticky head still works).
  list: 'list-none overflow-clip border-line bg-surface p-0 shadow-card',
  // Put aside: what has ended, was refused or is not here yet. Still readable, but it does not lie with the rest.
  aside: 'border-dashed border-control bg-transparent p-4',
  // Waits for a decision: a question before something happens, somebody's request.
  ask: 'border-2 border-ink bg-surface p-4 shadow-card',
}

/**
 * A sheet of paper on the worktop: every card of the app (docs/plan.md 107). One corner, one padding, one soft shadow.
 * `as` names the element (`li`, `section`, `form`…). `kind`: `list` for rows that have their own padding (a `<ul>`, a
 * table), `ask` for what waits for a decision of the person (with `border-cannot` when it deletes something), `aside` for
 * what has ended, was refused or is not here yet. What lies inside (grid, gaps) goes in `className`. No cards in cards:
 * inside one, parts are divided with `border-t border-grid`.
 */
export function Card<T extends ElementType = 'div'>({
  as,
  kind = 'normal',
  className,
  ...props
}: { as?: T; kind?: Kind; className?: string } & Omit<ComponentPropsWithRef<T>, 'as' | 'kind' | 'className'>) {
  const Element: ElementType = as ?? 'div'
  return <Element className={cn('m-0 min-w-0 rounded-lg border', LOOK[kind], className)} {...props} />
}
