import { fireEvent, render, screen } from '@testing-library/react'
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
  it('keeps the days in view while a long list of people scrolls', () => {
    render(<AvailabilityGrid data={data} />)
    // jsdom has no layout: the box scrolls (its height is limited) and every heading sticks to its top.
    expect(screen.getByLabelText('Kto kiedy może')).toHaveClass('max-h-[85dvh]', 'overflow-auto')
    for (const heading of screen.getAllByRole('columnheader')) expect(heading).toHaveClass('sticky', 'top-0')
  })

  it('describes every day in words, with hours and the late mark', () => {
    render(<AvailabilityGrid data={data} />)
    expect(screen.getByRole('img', { name: 'wtorek 1 grudnia: nie mogę' })).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: 'środa 2 grudnia: chętnie 6–14, zmienione po terminie' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'czwartek 3 grudnia: mogę' })).toBeInTheDocument()
    expect(screen.getByText('Nie wysłano')).toBeInTheDocument()
  })

  it('opens a person to change them, by the button or by any of their days', () => {
    const onChange = vi.fn()
    render(<AvailabilityGrid data={data} onChange={onChange} />)
    fireEvent.click(screen.getByRole('button', { name: 'Zmień dyspozycje: Anna Wróbel' }))
    fireEvent.click(screen.getByRole('img', { name: 'czwartek 3 grudnia: mogę' }))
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
    expect(screen.getByText('Zapisano')).toBeInTheDocument()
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
