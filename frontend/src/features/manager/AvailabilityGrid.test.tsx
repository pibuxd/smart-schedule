import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { AvailabilityGrid } from './AvailabilityGrid'

const data = {
  period: {
    id: 'p1',
    location_id: 'l1',
    location_name: 'Wieliczka',
    start: '2026-12-01',
    end: '2026-12-03',
    status: 'collecting' as const,
    deadline: '2026-11-24',
    requested_at: null,
  },
  employees: [
    {
      id: 'e1',
      name: 'Anna Wróbel',
      positions: ['Sprzedawca'],
      submitted_at: null,
      late_days: 1,
      days: [
        { date: '2026-12-01', state: 'cannot' as const, from_time: null, to_time: null, late: false },
        { date: '2026-12-02', state: 'prefer' as const, from_time: '06:00:00', to_time: '14:00:00', late: true },
      ],
    },
  ],
}

describe('AvailabilityGrid', () => {
  it('keeps the days and the names in view while the table scrolls', () => {
    render(<AvailabilityGrid data={data} />)
    // jsdom has no layout: what sticks is read from the classes (`TableSheet` decides what it sticks to).
    for (const heading of screen.getAllByRole('columnheader')) expect(heading).toHaveClass('sticky', 'top-0')
    for (const name of screen.getAllByRole('rowheader')) expect(name).toHaveClass('sticky', 'left-0')
  })

  it('counts above the people who cannot work each day and says which days are hard', () => {
    const [anna] = data.employees
    const people = ['Anna Wróbel', 'Ewa Nowak', 'Jan Lis', 'Ola Kot'].map((name, n) => ({
      ...anna,
      id: `e${n}`,
      name,
      days: [
        { ...anna.days[0], state: n < 2 ? ('cannot' as const) : ('neutral' as const) },
        { ...anna.days[1], state: n < 1 ? ('cannot' as const) : ('neutral' as const) },
      ],
    }))
    render(<AvailabilityGrid data={{ ...data, employees: people }} />)
    const row = screen.getByRole('row', { name: /^Nie może \(z 4\)/ })
    const counts = within(row).getAllByRole('cell')
    expect(counts.map((cell) => cell.textContent)).toEqual(['2 (trudny dzień)', '1', '–'])
  })

  it('describes every day in words, with hours and the late mark', () => {
    render(<AvailabilityGrid data={data} />)
    expect(screen.getByRole('img', { name: 'wtorek 1 grudnia: nie mogę' })).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: 'środa 2 grudnia: chętnie 6–14, zmienione po terminie' }),
    ).toBeInTheDocument()
    // Nothing was sent, so the third day is not her "mogę", although it counts like one.
    expect(screen.getByRole('img', { name: 'czwartek 3 grudnia: nie wysłano' })).toHaveClass('avail-unknown')
    expect(screen.getByText('Nie wysłano')).toBeInTheDocument()
  })

  it('shows an unmarked day as "mogę" once the person has sent', () => {
    const [anna] = data.employees
    render(<AvailabilityGrid data={{ ...data, employees: [{ ...anna, submitted_at: '2026-11-20T10:00:00Z' }] }} />)
    expect(screen.getByRole('img', { name: 'czwartek 3 grudnia: mogę' })).toHaveClass('avail-neutral')
    expect(screen.queryByText('Nie wysłano')).not.toBeInTheDocument()
  })

  it('says who has not accepted the invitation yet, instead of "nie wysłano"', () => {
    const [anna] = data.employees
    render(<AvailabilityGrid data={{ ...data, employees: [{ ...anna, invited: true }] }} />)
    expect(screen.getByText('Zaproszenie czeka')).toBeInTheDocument()
    expect(screen.queryByText('Nie wysłano')).not.toBeInTheDocument()
  })

  it('opens a person to change them, by the name or by any of their days', () => {
    const onChange = vi.fn()
    render(<AvailabilityGrid data={data} onChange={onChange} />)
    fireEvent.click(screen.getByRole('button', { name: 'Zmień dyspozycje: Anna Wróbel' }))
    fireEvent.click(screen.getByRole('img', { name: 'czwartek 3 grudnia: nie wysłano' }))
    // The day tells which month to open.
    expect(onChange.mock.calls.map(([person, day]) => [person.id, day])).toEqual([
      ['e1', undefined],
      ['e1', '2026-12-03'],
    ])
  })

  it('names the months when the period runs over two', () => {
    const { rerender } = render(<AvailabilityGrid data={data} />)
    expect(screen.queryByText(/^Grudzień/)).not.toBeInTheDocument()
    rerender(<AvailabilityGrid data={{ ...data, period: { ...data.period, start: '2026-12-30', end: '2027-01-02' } }} />)
    expect(screen.getByText('Grudzień 2026').closest('th')).toHaveAttribute('colspan', '2')
    expect(screen.getByText('Styczeń 2027').closest('th')).toHaveAttribute('colspan', '2')
  })

  it('says whose days were just saved', () => {
    render(<AvailabilityGrid data={data} savedId="e1" />)
    expect(screen.getByText('Zapisane.')).toBeInTheDocument()
  })

  it('has nothing to press when the data is read-only', () => {
    render(<AvailabilityGrid data={data} />)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('says what the manager entered', () => {
    const [anna] = data.employees
    const entered = { ...anna, submitted_at: '2026-11-20T10:00:00Z', submitted_by_manager: true }
    const days = [{ ...anna.days[0], by_manager: true }]
    render(<AvailabilityGrid data={{ ...data, employees: [{ ...entered, days }] }} />)
    expect(screen.getByRole('img', { name: 'wtorek 1 grudnia: nie mogę, wpisane przez kierownika' })).toBeInTheDocument()
    expect(screen.getByText('Wpisał kierownik')).toBeInTheDocument()
    expect(screen.queryByText('Nie wysłano')).not.toBeInTheDocument()
  })
})
