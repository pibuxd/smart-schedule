import { type RefObject, useCallback } from 'react'

import { type AvailabilityState, markOf, type Marks, sameMark } from './marks'

/** What a tap on a day does: marks it with this state, or opens its hours. */
export type Tool = AvailabilityState | 'hours'

/**
 * Marking days of `AvailabilityCalendar` with the chosen state, for the employee's calendar and the manager's window.
 * `marksRef` holds what the calendar shows now, `stroke` the days touched in the current movement as they were before.
 */
export function useDayPainting({
  tool,
  locked,
  marksRef,
  stroke,
  apply,
  onChanged,
  onOpenDay,
}: {
  tool: Tool
  locked: Set<string>
  marksRef: RefObject<Marks>
  stroke: RefObject<Marks | null>
  /** Shows new marks at once, also in `marksRef`. */
  apply: (changes: Marks) => void
  /** The days one movement (or tap) changed, once, at its end. */
  onChanged?: (changes: Marks) => void
  onOpenDay: (date: string) => void
}) {
  const paint = useCallback(
    (date: string) => {
      if (tool === 'hours' || locked.has(date)) return
      stroke.current ??= {}
      if (date in stroke.current) return
      const before = markOf(marksRef.current, date)
      stroke.current[date] = before
      // A day that already has this state keeps its hours; a tap on it opens the day instead (see endStroke).
      if (before.state !== tool) apply({ [date]: { state: tool, from: null, to: null } })
    },
    [tool, locked, marksRef, stroke, apply],
  )

  const endStroke = useCallback(() => {
    const touched = stroke.current ?? {}
    stroke.current = null
    const changes: Marks = {}
    for (const date of Object.keys(touched)) {
      if (!sameMark(touched[date], markOf(marksRef.current, date))) changes[date] = markOf(marksRef.current, date)
    }
    const touchedDates = Object.keys(touched)
    if (touchedDates.length === 1 && Object.keys(changes).length === 0) {
      // Tapping a day that already shows the chosen state opens it: its hours can be seen and changed.
      onOpenDay(touchedDates[0])
      return
    }
    onChanged?.(changes)
  }, [marksRef, stroke, onChanged, onOpenDay])

  return { paint, endStroke }
}
