import { fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { SupportCompanyOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, openSelect } from '../../test/select'
import { CompaniesScreen } from './CompaniesScreen'
import { AsTeam } from './test-utils'

const TODAY = new Date(2026, 11, 25)

function company(overrides: Partial<SupportCompanyOut> = {}): SupportCompanyOut {
  return {
    id: 'c1',
    name: 'Piekarnia Pod Lipą',
    created_at: '2026-12-01T10:00:00+01:00',
    created_by_team: false,
    location_names: ['Rynek', 'Kazimierz'],
    ready_locations: 2,
    people: 14,
    pending_invitations: 0,
    owners: [{ name: 'Ewa Malinowska', phone: '+48511100001' }],
    owner_invitations: [],
    access: { kind: 'code', ends_at: '2027-03-31T23:59:59+02:00', read_only: false, days_left: 96 },
    published_until: '2026-12-31',
    next_step: null,
    ...overrides,
  }
}

const COMPANIES = [
  company(),
  company({
    id: 'c2',
    name: 'Kawiarnia Nowa',
    created_by_team: true,
    location_names: ['Główna'],
    ready_locations: 0,
    people: 0,
    pending_invitations: 3,
    owners: [],
    owner_invitations: [
      {
        name: 'Jan Kowalski',
        phone: '+48602300400',
        location_id: 'l9',
        location_name: 'Główna',
        created_at: '2026-12-20T10:00:00+01:00',
      },
    ],
    access: { kind: 'trial', ends_at: '2027-01-12T10:00:00+01:00', read_only: false, days_left: 18 },
    published_until: null,
    next_step: 'set_up_locations',
  }),
  company({
    id: 'c3',
    name: 'Bar Stary',
    location_names: [],
    ready_locations: 0,
    people: 0,
    owners: [],
    access: { kind: 'none', ends_at: null, read_only: true, days_left: 0 },
    published_until: null,
    next_step: 'add_location',
  }),
]

function show(openCompany = vi.fn()) {
  renderScreen(
    <AsTeam openCompany={openCompany}>
      <CompaniesScreen today={TODAY} />
    </AsTeam>,
  )
  return openCompany
}

const rows = () => screen.getAllByRole('listitem')

describe('CompaniesScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists every company with its next step, owner and access', async () => {
    const calls = mockApi(() => [200, COMPANIES])
    show()

    await screen.findByText('Piekarnia Pod Lipą')
    const first = within(rows()[0])
    expect(first.getByRole('link', { name: 'Piekarnia Pod Lipą' })).toHaveAttribute('href', '/zespol/firma/c1')
    expect(first.getByText('Założona 1 grudnia 2026')).toBeInTheDocument()
    expect(first.getByText('Działa')).toBeInTheDocument()
    expect(first.getByText('Gotowe lokale: 2 z 2')).toBeInTheDocument()
    expect(first.getByText('W grafiku: 14 osób')).toBeInTheDocument()
    expect(first.getByText('Właściciel: Ewa Malinowska')).toBeInTheDocument()
    expect(first.getByText('Dostęp do 31 marca 2027 · grafik do 31 grudnia')).toBeInTheDocument()

    const second = within(rows()[1])
    expect(second.getByText('Ustaw lokale')).toBeInTheDocument()
    expect(second.getByText('W grafiku: 0 osób, zaproszenia bez odpowiedzi: 3')).toBeInTheDocument()
    expect(second.getByText('Zaproszony właściciel: Jan Kowalski')).toBeInTheDocument()
    expect(second.getByText('Okres próbny do 12 stycznia 2027')).toBeInTheDocument()

    const third = within(rows()[2])
    expect(third.getByText('Dodaj lokal')).toBeInTheDocument()
    expect(third.getAllByText('Bez dostępu')).toHaveLength(2)
    expect(third.getByText('Bez lokali')).toBeInTheDocument()
    expect(third.getByText('Bez właściciela')).toBeInTheDocument()

    expect(calls[0].url).toBe('/api/support/companies')
    expect(screen.getByRole('link', { name: 'Załóż firmę' })).toHaveAttribute('href', '/rejestracja')
  })

  it('finds a company by a location, an owner or a phone number and filters by state', async () => {
    mockApi(() => [200, COMPANIES])
    show()
    await screen.findByText('Piekarnia Pod Lipą')
    const search = screen.getByLabelText('Szukaj')

    fireEvent.change(search, { target: { value: 'kazimierz' } })
    expect(rows().map((r) => within(r).getAllByRole('link')[0].textContent)).toEqual(['Piekarnia Pod Lipą'])
    // Typed on a phone, without the Polish letter.
    fireEvent.change(search, { target: { value: 'pod lipa' } })
    expect(rows().map((r) => within(r).getAllByRole('link')[0].textContent)).toEqual(['Piekarnia Pod Lipą'])
    fireEvent.change(search, { target: { value: '602 300' } })
    expect(rows().map((r) => within(r).getAllByRole('link')[0].textContent)).toEqual(['Kawiarnia Nowa'])
    fireEvent.change(search, { target: { value: 'nic takiego' } })
    expect(screen.getByText('Żadna firma nie pasuje')).toBeInTheDocument()
    fireEvent.change(search, { target: { value: '' } })

    expect((await openSelect('Pokaż')).map((o) => o.textContent)).toEqual([
      'Wszystkie (3)',
      'Do wdrożenia (2)',
      'Działają (1)',
      'Bez dostępu (1)',
    ])
    fireEvent.keyDown(screen.getByRole('option', { name: 'Do wdrożenia (2)' }), { key: 'Enter' })
    expect(rows()).toHaveLength(2)
    await chooseOption('Pokaż', 'Bez dostępu (1)')
    expect(rows().map((r) => within(r).getAllByRole('link')[0].textContent)).toEqual(['Bar Stary'])
  })

  it('opens a company in the manager panel', async () => {
    mockApi(() => [200, COMPANIES])
    const openCompany = show()
    await screen.findByText('Kawiarnia Nowa')

    fireEvent.click(within(rows()[1]).getByRole('button', { name: 'Otwórz firmę' }))

    expect(openCompany).toHaveBeenCalledWith('c2')
  })

  it('has an empty state', async () => {
    mockApi(() => [200, []])
    show()
    expect(await screen.findByText('Nie ma jeszcze żadnej firmy')).toBeInTheDocument()
  })

  it('has an error state', async () => {
    mockApi(() => [403, { detail: 'To jest panel zespołu Grafikomatu.' }])
    show()
    expect(await screen.findByText('To jest panel zespołu Grafikomatu.')).toBeInTheDocument()
  })
})
