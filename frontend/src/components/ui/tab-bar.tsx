import { useLayoutEffect, useRef, type ReactNode } from 'react'

import { cn } from '../../lib/cn'

/**
 * The tabs of the app's screens. On a phone a bar fixed to the bottom, at the top of the page on a wider screen and on a
 * phone lying on its side, which has no room for a fixed bar; how they look there is in `className`. Each tab gets as
 * much width as its words need and the spare room is shared; only when there is not enough do words wrap, so with a
 * zoomed page or large text every tab stays on the screen (docs/plan.md 107).
 */
export function TabBar({ label, className, children }: { label: string; className?: string; children: ReactNode }) {
  const bar = useRef<HTMLElement>(null)
  useHeightOnPage(bar)
  return (
    <nav
      ref={bar}
      aria-label={label}
      className={cn(
        'fixed inset-x-0 bottom-0 z-30 grid auto-cols-auto grid-flow-col border-t border-line bg-surface',
        'pb-[env(safe-area-inset-bottom)] md:static [@media(max-height:500px)]:static',
        className,
      )}
    >
      {children}
    </nav>
  )
}

/**
 * Writes the real height of the bar into `--bottom-bar` (tokens.css), which the strips above it (`ABOVE_BOTTOM_BAR`) and
 * the room at the end of a page are counted from: with large text the bar grows, and a fixed number let it cover them.
 */
function useHeightOnPage(ref: React.RefObject<HTMLElement | null>) {
  useLayoutEffect(() => {
    const bar = ref.current
    if (!bar) return
    const page = document.documentElement.style
    const measure = () => {
      // Not at the bottom: what tokens.css says holds (0).
      if (getComputedStyle(bar).position !== 'fixed') page.removeProperty('--bottom-bar')
      else page.setProperty('--bottom-bar', `${bar.getBoundingClientRect().height}px`)
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(bar, { box: 'border-box' })
    return () => {
      observer.disconnect()
      page.removeProperty('--bottom-bar')
    }
  }, [ref])
}

/** Where a long word of a tab may break ("Powiado-mienia"). */
const SOFT_HYPHEN: Record<string, string> = { Powiadomienia: 'Powiado\u00admienia' }

/** The words of a tab. A screen reader gets the word whole, without the hyphen inside. */
export function TabWords({ children }: { children: string }) {
  const breakable = SOFT_HYPHEN[children]
  if (!breakable) return <span>{children}</span>
  return (
    <>
      <span aria-hidden="true">{breakable}</span>
      <span className="sr-only">{children}</span>
    </>
  )
}
