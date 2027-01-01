import type { ReactNode } from 'react'

import { ABOVE_BOTTOM_BAR } from '../../components/ui/bottom-bar'
import { cn } from '../../lib/cn'

/**
 * The line with the save button under something longer than the screen. `stays`: in sight while scrolling, as long as there
 * is something to save (and to say that it is saved).
 */
export function SaveBar({ stays, children }: { stays: boolean; children: ReactNode }) {
  return (
    <div
      className={cn(
        '-mx-4 flex flex-wrap items-center gap-3 border-t border-line bg-paper px-4 py-3',
        stays && cn('sticky z-20 shadow-sheet', ABOVE_BOTTOM_BAR),
      )}
    >
      {children}
    </div>
  )
}
