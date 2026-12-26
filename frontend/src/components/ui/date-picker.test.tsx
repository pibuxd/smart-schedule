import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { chooseDate, findDate, openCalendar } from '../../test/date'
import { DateField, DatePicker } from './date-picker'

function Field({ initial = '', ...props }: { initial?: string } & Partial<Parameters<typeof DateField>[0]>) {
  const [value, setValue] = useState(initial)
  return <DateField label="Od dnia" value={value} onChange={setValue} {...props} />
}

const day = (calendar: HTMLElement, name: string) => within(calendar).getByRole('button', { name })

describe('DatePicker', () => {
  it('shows the day in words and marks it in the month that opens', async () => {
    render(<Field initial="2026-12-26" />)
    expect(await findDate('Od dnia')).toHaveTextContent('sob 26 grudnia 2026')
    const calendar = await openCalendar('Od dnia')
    expect(within(calendar).getByText('Grudzień 2026')).toBeInTheDocument()
    expect(day(calendar, 'sobota 26 grudnia')).toHaveAttribute('aria-pressed', 'true')
    expect(day(calendar, 'sobota 26 grudnia')).toHaveFocus()
    expect(day(calendar, 'piątek 25 grudnia')).toHaveAttribute('aria-pressed', 'false')
  })

  it('gives a day of another month and closes', async () => {
    render(<Field initial="2026-12-26" />)
    await chooseDate('Od dnia', '2027-02-01')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(await findDate('Od dnia')).toHaveTextContent('pon 1 lutego 2027')
  })

  it('does not go past the first and the last day', async () => {
    render(<Field initial="2026-12-26" min="2026-12-10" max="2027-01-05" />)
    const calendar = await openCalendar('Od dnia')
    expect(day(calendar, 'środa 9 grudnia')).toBeDisabled()
    expect(day(calendar, 'czwartek 10 grudnia')).toBeEnabled()
    expect(day(calendar, 'Poprzedni miesiąc')).toBeDisabled()
    fireEvent.click(day(calendar, 'Następny miesiąc'))
    expect(day(calendar, 'wtorek 5 stycznia')).toBeEnabled()
    expect(day(calendar, 'środa 6 stycznia')).toBeDisabled()
    expect(day(calendar, 'Następny miesiąc')).toBeDisabled()
  })

  it('offers only the days it was given, with what is missing on them', async () => {
    const onChange = vi.fn()
    render(
      <DatePicker
        label="Dzień"
        value="2026-12-01"
        onChange={onChange}
        days={['2026-12-01', '2026-12-04']}
        marks={new Map([['2026-12-04', { count: 2, words: 'bez obsady: 2' }]])}
      />,
    )
    // The year goes without saying among the days of one schedule.
    expect(await findDate('Dzień')).toHaveTextContent(/^wt 1 grudnia$/)
    const calendar = await openCalendar('Dzień')
    expect(day(calendar, 'środa 2 grudnia')).toBeDisabled()
    // The arrow skips the days that cannot be chosen.
    fireEvent.keyDown(day(calendar, 'wtorek 1 grudnia'), { key: 'ArrowRight' })
    const friday = day(calendar, 'piątek 4 grudnia, bez obsady: 2')
    expect(friday).toHaveFocus()
    fireEvent.keyDown(friday, { key: 'ArrowRight' })
    expect(friday).toHaveFocus()
    fireEvent.click(friday)
    expect(onChange).toHaveBeenCalledExactlyOnceWith('2026-12-04')
  })

  it('moves by weeks and into the next month with the arrows', async () => {
    render(<Field initial="2026-12-26" />)
    const calendar = await openCalendar('Od dnia')
    fireEvent.keyDown(day(calendar, 'sobota 26 grudnia'), { key: 'ArrowDown' })
    expect(within(calendar).getByText('Styczeń 2027')).toBeInTheDocument()
    expect(day(calendar, 'sobota 2 stycznia')).toHaveFocus()
    fireEvent.keyDown(day(calendar, 'sobota 2 stycznia'), { key: 'ArrowUp' })
    expect(day(calendar, 'sobota 26 grudnia')).toHaveFocus()
  })

  it('can be emptied unless a day is needed', async () => {
    const { unmount } = render(<Field initial="2026-12-26" />)
    fireEvent.click(within(await openCalendar('Od dnia')).getByRole('button', { name: 'Wyczyść' }))
    expect(await findDate('Od dnia')).toHaveTextContent('Wybierz dzień')
    unmount()
    render(<Field initial="2026-12-26" required />)
    expect(within(await openCalendar('Od dnia')).queryByRole('button', { name: 'Wyczyść' })).toBeNull()
  })

  it('stops a form without a needed day, as the browser does with its own field', () => {
    const onSubmit = vi.fn((event: React.FormEvent) => event.preventDefault())
    render(
      <form onSubmit={onSubmit}>
        <Field required />
        <button type="submit">Zapisz</button>
      </form>,
    )
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz' }))
    expect(onSubmit).not.toHaveBeenCalled()
  })
})
