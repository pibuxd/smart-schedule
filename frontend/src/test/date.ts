import { fireEvent, screen, within } from '@testing-library/react'

/** The button that shows a chosen day and opens our calendar (`components/ui/date-picker.tsx`). */
export async function findDate(label: string) {
  return screen.findByRole('button', { name: new RegExp(`^${label}: `) })
}

/** Opens the calendar and gives it. */
export async function openCalendar(label: string) {
  fireEvent.click(await findDate(label))
  return screen.findByRole('dialog', { name: `${label}: kalendarz` })
}

/** Chooses a day ("2026-12-26"), turning the months as a person would. */
export async function chooseDate(label: string, date: string) {
  const calendar = await openCalendar(label)
  const day = () => calendar.querySelector<HTMLElement>(`[data-date="${date}"]`)
  while (!day()) {
    const later = date > calendar.querySelector<HTMLElement>('[data-date]')!.dataset.date!
    const turn = within(calendar).getByRole('button', { name: later ? 'Następny miesiąc' : 'Poprzedni miesiąc' })
    if (turn.hasAttribute('disabled')) throw new Error(`The calendar "${label}" does not reach ${date}`)
    fireEvent.click(turn)
  }
  fireEvent.click(day()!)
}
