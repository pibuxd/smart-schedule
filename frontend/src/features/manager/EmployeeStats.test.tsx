import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { CompanyEmployeesScreen } from './CompanyEmployeesScreen'
import { EmployeesScreen } from './EmployeesScreen'
import { AsManager } from './test-utils'

const person = (id: string, first: string) => ({
  id,
  first_name: first,
  last_name: 'Nowak',
  phone: '+48600100001',
  position_ids: [],
  experience: 2,
  position_experience: [],
  is_active: true,
})

const week = (start: string, end: string, hours: number) => ({ start, end, hours })

const stats = (over = {}) => ({
  date_from: '2026-10-04',
  date_to: '2027-01-01',
  shifts: 41,
  hours: 312.5,
  longer: 3.5,
  shorter: 0,
  pay: 9850.4,
  supplements_pay: 320,
  pay_per_hour: 31.52,
  unpriced_hours: 0,
  elsewhere: false,
  positions: [
    { name: 'Sprzedawca', shifts: 30, hours: 234.375 },
    { name: 'Kucharz', shifts: 11, hours: 78.125 },
  ],
  weeks: [week('2026-10-04', '2026-10-04', 0), week('2026-10-05', '2026-10-11', 40), week('2026-10-12', '2026-10-18', 24)],
  by_weekday: [5, 5, 4, 5, 12, 10, 0],
  usual_hours: { start_time: '06:00', end_time: '14:00', shifts: 20 },
  companion: { employee_id: 'e2', name: 'Jan Lis', shifts: 18 },
  weekends_worked: 9,
  weekends: 13,
  longest_streak: 6,
  given_away: 2,
  taken_over: 1,
  first_day: '2026-03-03',
  all_shifts: 160,
  all_hours: 1240,
  next_shift: { date: '2027-01-04', start_time: '06:00', end_time: '14:00', location_name: 'Rynek', position_name: 'Sprzedawca' },
  ...over,
})

function api(answer: [number, unknown] = [200, stats()]) {
  const state = { answer }
  const calls = mockApi((_, path) => {
    if (path.endsWith('/stats')) return state.answer
    if (path.endsWith('/overview')) return [200, { locations: [{ id: 'l1', name: 'Rynek', groups: [] }] }]
    if (path.endsWith('/employees')) return [200, [person('e1', 'Ala'), person('e2', 'Ola')]]
    if (path.endsWith('/setup')) return [200, { positions: [] }]
    if (path.endsWith('/invitations')) return [200, []]
    return [404, { detail: 'Nie ma' }]
  })
  return { state, calls }
}

async function open(name = 'Ala Nowak') {
  renderScreen(
    <AsManager>
      <CompanyEmployeesScreen />
    </AsManager>,
  )
  fireEvent.click(await screen.findByRole('button', { name: `Statystyki: ${name}` }))
  return within(await screen.findByRole('dialog', { name }))
}

/** The text with ordinary spaces. */
const words = (element: Element | null) => element?.textContent?.replace(/\s/g, ' ')

/** What the window says next to a label of "Ciekawostki". */
const fact = (sheet: ReturnType<typeof within>, label: string) => words(sheet.getByText(label).nextElementSibling)

describe('statistics of one person', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('opens from the row with hours, cost, positions and facts', async () => {
    const { calls } = api()
    const sheet = await open()

    expect(await sheet.findByText('312,5 godz.')).toBeInTheDocument()
    expect(calls.filter((c) => c.url.includes('/stats')).map((c) => c.url)).toEqual(['/api/employees/e1/stats'])
    expect(sheet.getByText(/^41 zmian, średnio 7,6 godz\.$/)).toBeInTheDocument()
    expect(sheet.getByText(/^9850,40\szł$/)).toBeInTheDocument()
    expect(sheet.getByText(/^średnio 31,52\szł za godzinę$/)).toBeInTheDocument()
    expect(sheet.getByText(/^Godziny razy stawka, w tym dodatki 320,00\szł\. Bez składek pracodawcy\.$/)).toBeInTheDocument()
    expect(sheet.getAllByRole('listitem').map(words)).toEqual([
      'Sprzedawca234,38 godz. 75%',
      'Kucharz78,13 godz. 25%',
    ])
    expect(fact(sheet, 'Najczęstszy dzień')).toBe('piątek 12 zmian')
    expect(fact(sheet, 'Najczęstsze godziny')).toBe('6:00–14:00 20 zmian')
    expect(fact(sheet, 'Najczęściej na zmianie z')).toBe('Jan Lis 18 zmian')
    expect(fact(sheet, 'Weekendy w pracy')).toBe('9 z 13')
    expect(fact(sheet, 'Najwięcej dni z rzędu')).toBe('6 dni')
    expect(fact(sheet, 'Dłużej niż w grafiku')).toBe('+3,5 godz.')
    expect(fact(sheet, 'Oddawanie zmian')).toBe('oddane: 2, wzięte: 1')
    expect(fact(sheet, 'Od początku')).toBe('1240 godz. 160 zmian od 3 marca 2026')
    expect(fact(sheet, 'Najbliższa zmiana')).toBe('pon 4 stycznia 6:00–14:00')
    expect(sheet.queryByText('Krócej niż w grafiku')).not.toBeInTheDocument()

    fireEvent.click(sheet.getByRole('button', { name: 'Zamknij' }))
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('reads out the week under the pointer, and has every week in a table', async () => {
    api()
    const sheet = await open()

    expect(await sheet.findByText(/Najwięcej:/)).toHaveTextContent('Najwięcej: 5.10–11.10, 40 godz.')
    fireEvent.pointerEnter(document.querySelector('[data-week="2026-10-12"]')!)
    expect(sheet.getByText(/^12\.10–18\.10,/)).toHaveTextContent('12.10–18.10, 24 godz.')
    const rows = within(sheet.getByRole('table', { name: 'Godziny w kolejnych tygodniach' })).getAllByRole('row')
    expect(rows.map(words)).toEqual(['4.100 godz.', '5.10–11.1040 godz.', '12.10–18.1024 godz.'])
  })

  it('says what the numbers leave out', async () => {
    api([200, stats({ elsewhere: true, unpriced_hours: 12, by_weekday: [3, 3, 3, 0, 0, 0, 0] })])
    const sheet = await open()

    expect(await sheet.findByText(/lokalach, których nie prowadzisz, więc liczby są niepełne/)).toBeInTheDocument()
    expect(sheet.getByText('12 godz. bez stawki, poza tą kwotą')).toBeInTheDocument()
    expect(sheet.queryByText('Najczęstszy dzień')).not.toBeInTheDocument() // no day stands out
  })

  it('without a rate shows where to set it instead of 0 zł', async () => {
    api([200, stats({ pay: null, supplements_pay: null, pay_per_hour: null, unpriced_hours: 312.5 })])
    const sheet = await open()

    expect(await sheet.findByText('Brak stawki')).toBeInTheDocument()
    expect(sheet.getByText('Wpisz ją w ustawieniach lokalu, przy stanowisku.')).toBeInTheDocument()
    expect(sheet.queryByText(/zł/)).not.toBeInTheDocument()
  })

  it('somebody without shifts gets a sentence, not zeros', async () => {
    const nothing = {
      shifts: 0, hours: 0, longer: 0, pay: null, supplements_pay: null, pay_per_hour: null, positions: [],
      weeks: [week('2026-10-04', '2026-10-04', 0)], by_weekday: [0, 0, 0, 0, 0, 0, 0], usual_hours: null, companion: null,
      weekends_worked: 0, weekends: 0, longest_streak: 0, given_away: 0, taken_over: 0, first_day: null, all_shifts: 0,
      all_hours: 0, next_shift: null,
    }
    api([200, stats(nothing)])
    const sheet = await open()

    expect(await sheet.findByText('Nie ma zakończonych zmian z tych dni')).toBeInTheDocument()
    expect(sheet.queryByText('Ciekawostki')).not.toBeInTheDocument()
  })

  it('somebody who worked only earlier still has their sum from the start', async () => {
    api([200, stats({ shifts: 0, hours: 0, weekends_worked: 0, by_weekday: [0, 0, 0, 0, 0, 0, 0], usual_hours: null })])
    const sheet = await open()

    expect(await sheet.findByText('Nie ma zakończonych zmian z tych dni')).toBeInTheDocument()
    expect(fact(sheet, 'Od początku')).toMatch(/^1240 godz\./)
    expect(sheet.queryByText('Weekendy w pracy')).not.toBeInTheDocument()
  })

  it('a failed read can be tried again', async () => {
    const { state } = api([403, { detail: 'Statystyki widzi tylko kierownik lokalu, w którym ta osoba pracuje.' }])
    const sheet = await open()

    expect(await sheet.findByText(/Statystyki widzi tylko kierownik lokalu/)).toBeInTheDocument()
    state.answer = [200, stats()]
    fireEvent.click(sheet.getByRole('button', { name: /jeszcze raz/i }))
    expect(await sheet.findByText('312,5 godz.')).toBeInTheDocument()
  })

  it('opens from the list of one location too, next to "Zmień"', async () => {
    api()
    renderScreen(
      <AsManager>
        <EmployeesScreen locationId="l1" />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Statystyki: Ola Nowak' }))
    expect(await within(await screen.findByRole('dialog', { name: 'Ola Nowak' })).findByText('312,5 godz.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Zmień: Ola Nowak', hidden: true })).toBeInTheDocument()
  })
})
