import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { PeriodOut } from '../../api/generated/model'
import { parseDate } from '../../lib/dates'
import { mockApi, renderScreen } from '../../test/render'
import { AvailabilityOverviewScreen } from './AvailabilityScreen'
import { AsManager } from './test-utils'
import { UndoProvider } from './Undo'

const period: PeriodOut = {
  id: 'p1',
  location_id: 'l1',
  start: '2027-02-01',
  end: '2027-02-28',
  status: 'collecting',
  deadline: '2027-01-25',
  availability_requested_at: '2027-01-10T10:00:00+01:00',
  published_version_id: null,
  latest_version_id: null,
  latest_version_status: null,
  active_run_id: null,
  manual_changes: 0,
  missing_availability: 0,
  experienced_short: [],
}

const person = (id: string, name: string, sent: boolean, state: 'cannot' | 'prefer' | 'neutral' = 'neutral') => ({
  id,
  name,
  positions: ['Sprzedawca'],
  submitted_at: sent ? '2027-01-12T10:00:00+01:00' : null,
  late_days: 0,
  days: state === 'neutral' ? [] : [{ date: '2027-02-01', state, from_time: null, to_time: null, late: false }],
})

function show(employees: ReturnType<typeof person>[], { over = {}, today = '2027-01-15' } = {}) {
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/locations/l1/periods')) return [200, [{ ...period, ...over }]]
    if (path.endsWith('/availability')) return [200, { period, employees }]
    if (path.endsWith('/requests')) return [200, []]
    if (path.endsWith('/locations/l1')) return [200, { id: 'l1', name: 'Wieliczka' }]
    return [404, { detail: 'Nie ma.' }]
  })
  renderScreen(
    <AsManager>
      <UndoProvider>
        <AvailabilityOverviewScreen locationId="l1" today={parseDate(today)} />
      </UndoProvider>
    </AsManager>,
  )
  return calls
}

describe('AvailabilityOverviewScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('says that everyone has sent and offers to arrange, without arranging by itself', async () => {
    const calls = show([person('e1', 'Anna Wróbel', true), person('e2', 'Jan Lis', true)])
    expect(await screen.findByText('Komplet.')).toBeInTheDocument()
    expect(screen.getByText('Wszyscy wysłali dyspozycje.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Ułóż grafik' }))
    expect(await screen.findByRole('dialog', { name: /^Ułożyć grafik/ })).toBeInTheDocument()
    expect(calls.every((call) => call.method === 'GET')).toBe(true)
  })

  it('names the people who have not sent, and waits for them until the deadline', async () => {
    show([person('e1', 'Anna Wróbel', true), person('e2', 'Jan Lis', false)])
    expect(await screen.findByText('Jeszcze nie:')).toBeInTheDocument()
    expect(screen.getByText('Jeszcze nie:').closest('p')).toHaveTextContent('Jeszcze nie: Jan Lis')
    expect(screen.queryByText('Komplet.')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ułóż grafik' })).not.toBeInTheDocument()
  })

  it('offers to arrange once the deadline has passed, also without everybody', async () => {
    show([person('e1', 'Anna Wróbel', true), person('e2', 'Jan Lis', false)], { today: '2027-01-26' })
    expect(await screen.findByRole('button', { name: 'Ułóż grafik' })).toBeInTheDocument()
    expect(screen.getByText(/^Termin minął\./)).toBeInTheDocument()
  })

  it('says nothing about "komplet" once the schedule is out', async () => {
    show([person('e1', 'Anna Wróbel', true)], { over: { status: 'published', published_version_id: 'v1' } })
    expect(await screen.findByText('Kto kiedy może')).toBeInTheDocument()
    expect(screen.queryByText('Komplet.')).not.toBeInTheDocument()
  })

  it('lists on a phone who can work on one day, and opens a person at that day', async () => {
    show([
      person('e1', 'Anna Wróbel', true, 'cannot'),
      person('e2', 'Jan Lis', true, 'prefer'),
      person('e3', 'Ola Kot', true),
      person('e4', 'Ewa Nowak', false),
    ])
    const names = async (group: string) => {
      const heading = await screen.findByRole('heading', { name: group })
      return within(heading.closest('section')!)
        .getAllByRole('button')
        .map((button) => button.getAttribute('aria-label'))
    }
    expect(await names('Chętnie (1)')).toEqual(['Zmień dyspozycje: Jan Lis'])
    expect(await names('Może (1)')).toEqual(['Zmień dyspozycje: Ola Kot'])
    expect(await names('Nie wysłano (1)')).toEqual(['Zmień dyspozycje: Ewa Nowak'])
    expect(await names('Nie może (1)')).toEqual(['Zmień dyspozycje: Anna Wróbel'])
    // The next day nobody has marked anything: whoever has sent can work.
    fireEvent.click(screen.getByRole('button', { name: /^wt 2 lutego/ }))
    await waitFor(async () => expect(await names('Może (3)')).toHaveLength(3))
    fireEvent.click(within(screen.getByRole('heading', { name: 'Może (3)' }).closest('section')!).getAllByRole('button')[0])
    expect(await screen.findByRole('dialog', { name: /Anna Wróbel/ })).toBeInTheDocument()
  })
})
