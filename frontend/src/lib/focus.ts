import { useCallback, useRef } from 'react'

/**
 * What a tapped notification is about (a shift, a day, a given-away shift) is outlined and scrolled into view
 * once. Links: "/grafik?dzien=…&oferta=…", "/kierownik/oddane-zmiany?oferta=…" (backend `push_path`).
 */
export const FOCUSED = 'ring-3 ring-accent'

export function useScrollIntoViewOnce(): (element: HTMLElement | null) => void {
  const done = useRef(false)
  return useCallback((element: HTMLElement | null) => {
    if (!element || done.current) return
    done.current = true
    element.scrollIntoView?.({ block: 'center' })
  }, [])
}

/** Opens a fold (`Section` with an `id`) from a button elsewhere and goes there. */
export function openFold(id: string) {
  const fold = document.getElementById(id)
  if (!fold) return
  if (fold instanceof HTMLDetailsElement) fold.open = true
  goTo(fold.querySelector<HTMLElement>('summary') ?? fold, 'start')
}

/** Brings an element into view and gives it the focus, so the keyboard and a screen reader go on from there. */
export function goTo(element: HTMLElement | null | undefined, block: ScrollLogicalPosition = 'center') {
  element?.scrollIntoView?.({ block, inline: 'nearest' })
  element?.focus({ preventScroll: true })
}

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/
const ID = /^[\w-]{1,64}$/

/** `?dzien=2026-12-04` */
export const searchDay = (value: unknown): string | undefined =>
  typeof value === 'string' && ISO_DAY.test(value) ? value : undefined

/** `?oferta=<id>`, `?okres=<id>` */
export const searchId = (value: unknown): string | undefined =>
  typeof value === 'string' && ID.test(value) ? value : undefined
