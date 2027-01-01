import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'

/**
 * A strip that floats over the bottom of a screen ("Cofnij", "Dane mogą być stare"): one above the page would move what
 * the person is about to tap. It stays clear of the save bar, the tabs and the assistant's button.
 */
export function FloatingStrip({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div
      role="status"
      className={cn(
        'strip-in fixed inset-x-4 bottom-[calc(var(--bottom-bar)+5rem)] z-30 mx-auto max-w-md rounded-lg border border-line',
        'bg-surface p-2 pl-4 shadow-sheet md:bottom-[calc(5.5rem+env(safe-area-inset-bottom))]',
        className,
      )}
    >
      {children}
    </div>
  )
}
