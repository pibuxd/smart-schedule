import { type RefObject, useCallback } from 'react'

import { hasHours, type Mark, markOf, type Marks, sameMark } from './marks'

/**
 * What a tap or a stroke marks (`mark`): a state for the whole day, or "Mogę"/"Chętnie" in chosen hours ("Godziny").
 * `hours` are the hours chosen last, offered again after another state.
 */
export type Brush = { mark: Mark; hours: Mark }

export const FIRST_BRUSH: Brush = {
  mark: { state: 'cannot', from: null, to: null },
  hours: { state: 'neutral', from: '14:00', to: '22:00' },
}

/** Whether a day already is what the brush marks. A state for the whole day leaves the hours of a day that has it. */
const covers = (brush: Mark, day: Mark) => (hasHours(brush) ? sameMark(day, brush) : day.state === brush.state)

/**
 * Marking days of `AvailabilityCalendar` with the brush, for the employee's calendar and the manager's window.
 * `marksRef` holds what the calendar shows now, `stroke` the days touched in the current movement as they were before.
 */
export function useDayPainting({
  brush,
  locked,
  marksRef,
  stroke,
  apply,
  onChanged,
  onOpenDay,
}: {
  brush: Brush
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
      if (locked.has(date)) return
      stroke.current ??= {}
      if (date in stroke.current) return
      const before = markOf(marksRef.current, date)
      stroke.current[date] = before
      if (!covers(brush.mark, before)) apply({ [date]: brush.mark })
    },
    [brush, locked, marksRef, stroke, apply],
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
      // Tapping a day that already is what the brush marks opens it: its hours can be seen and changed.
      onOpenDay(touchedDates[0])
      return
    }
    onChanged?.(changes)
  }, [marksRef, stroke, onChanged, onOpenDay])

  return { paint, endStroke }
}
