import { useState } from 'react'

/** Two views of the schedule being tried out next to each other (docs/plan.md 109, point 4); one of them will stay. */
export type ScheduleView = 'table' | 'people'

export const SCHEDULE_VIEWS: { value: ScheduleView; label: string }[] = [
  { value: 'table', label: 'Tabela' },
  { value: 'people', label: 'Ludzie i godziny' },
]

const KEY = 'grafikomat.widok-grafiku'

function remembered(): ScheduleView {
  try {
    return window.localStorage.getItem(KEY) === 'people' ? 'people' : 'table'
  } catch {
    return 'table'
  }
}

/** The view chosen last time in this browser. */
export function useScheduleView(): [ScheduleView, (view: ScheduleView) => void] {
  const [view, setView] = useState(remembered)
  const choose = (next: ScheduleView) => {
    setView(next)
    try {
      window.localStorage.setItem(KEY, next)
    } catch {
      // A browser that keeps nothing: the table next time.
    }
  }
  return [view, choose]
}
