import { useLocation } from '@tanstack/react-router'
import { type ReactNode, useEffect, useRef } from 'react'

/**
 * A part of a screen that links lead to (`<Link hash="obsada">`). The router scrolls only to what is already drawn, so a
 * part that comes after "Wczytuję…" scrolls to itself. A folded section inside opens, and the keyboard goes on from here.
 */
export function Anchor({ id, children }: { id: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const here = useLocation({ select: (location) => location.hash === id })
  useEffect(() => {
    const part = ref.current
    if (!here || !part) return
    part.querySelector(':scope > details')?.setAttribute('open', '')
    part.scrollIntoView?.({ block: 'nearest' })
    part.focus({ preventScroll: true })
  }, [here])
  return (
    <div id={id} ref={ref} tabIndex={-1} className="grid min-w-0 scroll-mt-4 scroll-mb-[calc(var(--bottom-bar,0px)+1rem)] grid-cols-1 outline-none">
      {children}
    </div>
  )
}
