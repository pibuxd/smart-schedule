import { useState } from 'react'

/** Two views of the schedule (docs/plan.md 109, point 4). */
export type ScheduleView = 'people' | 'table'

export const SCHEDULE_VIEWS: { value: ScheduleView; label: string }[] = [
  { value: 'people', label: 'Ludzie i godziny' },
  { value: 'table', label: 'Tabela' },
]

const KEY = 'grafikomat.widok-grafiku'

function remembered(): ScheduleView {
  try {
    return window.localStorage.getItem(KEY) === 'table' ? 'table' : 'people'
  } catch {
    return 'people'
  }
}

/** The view chosen last time in this browser; people and their hours until somebody chooses. */
export function useScheduleView(): [ScheduleView, (view: ScheduleView) => void] {
  const [view, setView] = useState(remembered)
  const choose = (next: ScheduleView) => {
    setView(next)
    try {
      window.localStorage.setItem(KEY, next)
    } catch {
      // A browser that keeps nothing: people and their hours next time.
    }
  }
  return [view, choose]
}
