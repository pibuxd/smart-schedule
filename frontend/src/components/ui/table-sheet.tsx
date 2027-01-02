import { useCallback, useState, type ComponentPropsWithRef, type CSSProperties } from 'react'

import { cn } from '../../lib/cn'
import { Card } from './card'

/**
 * A wide table on a sheet: put a `<table className="w-full">` inside and make its heading `sticky top-0`. While the whole
 * width fits, the sheet is as high as the table and the heading stays at the top of the window, so the page has one
 * scroll bar. A table that is too wide scrolls in the sheet both ways, never higher than the screen, and the heading stays
 * at the top of the sheet.
 * `width`: how wide the sheet would like to be. Past the page's column it grows into both margins, as far as the window
 * (and the open chat) lets it.
 */
export function TableSheet({ width, className, ...props }: ComponentPropsWithRef<'div'> & { width?: string }) {
  const [fits, setFits] = useState(true)
  const sheet = useCallback((element: HTMLDivElement | null) => {
    const table = element?.querySelector('table')
    if (!element || !table) return
    // `offsetWidth` also while the sheet has its own scroll bar, or the answer would change back and forth. 2 = the frame.
    const measure = () => setFits(table.offsetWidth <= element.offsetWidth - 2)
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    observer.observe(table)
    measure()
    return () => observer.disconnect()
  }, [])
  const box = (
    <Card
      ref={sheet}
      kind="list"
      // A box that scrolls is scrolled with the keyboard too.
      tabIndex={fits ? undefined : 0}
      className={cn(!fits && 'max-h-[85dvh] overflow-auto', className)}
      {...props}
    />
  )
  if (!width) return box
  return (
    // The outer box keeps its own width whatever the sheet takes, so nothing beside the sheet moves.
    <div className="min-w-0 [contain:inline-size]">
      <div className="into-margins" style={{ '--sheet-width': width } as CSSProperties}>
        {box}
      </div>
    </div>
  )
}
