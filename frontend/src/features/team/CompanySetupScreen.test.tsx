import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { SupportCompanyDetailOut, SupportLocationOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { chooseDate, findDate } from '../../test/date'
import { CompanySetupScreen } from './CompanySetupScreen'
import { AsTeam } from './test-utils'

const TODAY = new Date(2026, 11, 25)

function location(overrides: Partial<SupportLocationOut> = {}): SupportLocationOut {
  return {
    id: 'l1',
    name: 'Rynek',
    address: 'Rynek 1, Kraków',
    positions: 2,
    shift_types: 3,
    staffing_rules: 14,
    employees: 7,
    pending_invitations: 0,
    managers: [{ name: 'Anna Nowak', phone: '+48511100002' }],
    missing: [],
    period: { start: '2027-01-01', end: '2027-01-31', status: 'collecting' },
    published_until: null,
    ...overrides,
  }
}

const DETAIL: SupportCompanyDetailOut = {
  company: {
    id: 'c2',
    name: 'Kawiarnia Nowa',
    created_at: '2026-12-20T10:00:00+01:00',
    created_by_team: true,
    location_names: ['Główna', 'Rynek'],
    ready_locations: 1,
    people: 7,
    pending_invitations: 2,
    owners: [],
    owner_invitations: [],
    access: { kind: 'trial', ends_at: '2027-01-19T10:00:00+01:00', read_only: false, days_left: 25 },
    published_until: null,
    next_step: 'set_up_locations',
  },
  locations: [
    location({
      id: 'l2',
      name: 'Główna',
      address: '',
      positions: 1,
      shift_types: 0,
      staffing_rules: 0,
      employees: 0,
      pending_invitations: 2,
      managers: [],
      missing: ['shift_types', 'staffing', 'employees'],
      period: null,
    }),
    location(),
  ],
  archived_locations: 1,
  access_history: [],
}

function show(answer: Parameters<typeof mockApi>[0] = () => [200, DETAIL]) {
  const calls = mockApi(answer)
  const openCompany = vi.fn()
  renderScreen(
    <AsTeam openCompany={openCompany}>
      <CompanySetupScreen companyId="c2" today={TODAY} />
    </AsTeam>,
  )
  return { calls, openCompany }
}

describe('CompanySetupScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows each location step by step and opens the screen of a missing step', async () => {
    const { calls, openCompany } = show()

    expect(await screen.findByRole('heading', { name: 'Kawiarnia Nowa' })).toBeInTheDocument()
    expect(calls[0].url).toBe('/api/support/companies/c2')
    expect(screen.getByText('Założona 20 grudnia przez zespół')).toBeInTheDocument()
    const [main, square] = screen.getAllByRole('listitem').filter((li) => li.parentElement?.tagName === 'UL')

    const first = within(main)
    expect(first.getByText('Stanowiska: 1')).toBeInTheDocument()
    expect(first.getByText('Bez kierownika')).toBeInTheDocument()
    expect(first.getByText('Okres grafiku')).toBeInTheDocument()
    fireEvent.click(first.getByRole('button', { name: 'Dodaj zmiany' }))
    expect(openCompany).toHaveBeenLastCalledWith('c2', { to: '/kierownik/lokal/$locationId/ustawienia', locationId: 'l2', hash: 'zmiany' })
    fireEvent.click(first.getByRole('button', { name: 'Zaproś pracowników' }))
    expect(openCompany).toHaveBeenLastCalledWith('c2', { to: '/kierownik/lokal/$locationId/pracownicy', locationId: 'l2', hash: 'zapros' })

    const second = within(square)
    expect(second.getByText('Kierownik: Anna Nowak')).toBeInTheDocument()
    expect(second.getByText('Obsada ustawiona')).toBeInTheDocument()
    expect(second.getByText('W grafiku: 7 osób')).toBeInTheDocument()
    expect(second.getByText('Zbieranie dyspozycji: styczeń 2027')).toBeInTheDocument()
    expect(second.queryAllByRole('button')).toHaveLength(0)

    expect(screen.getByText('Zarchiwizowane lokale: 1')).toBeInTheDocument()
    expect(screen.getByText('Firma nie ma jeszcze właściciela.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zaproś właściciela' }))
    expect(openCompany).toHaveBeenLastCalledWith('c2', { to: '/kierownik/lokal/$locationId/pracownicy', locationId: 'l2' })
    fireEvent.click(screen.getByRole('button', { name: 'Otwórz firmę' }))
    expect(openCompany).toHaveBeenLastCalledWith('c2', undefined)
  })

  it('sets the last day of access with a note', async () => {
    let saved = false
    const { calls } = show((method) => {
      if (method === 'POST') {
        saved = true
        return [200, { kind: 'team', ends_at: '2027-03-31T23:59:59+02:00', read_only: false, days_left: 96 }]
      }
      return [200, DETAIL]
    })

    expect(await screen.findByText('Okres próbny do 19 stycznia 2027')).toBeInTheDocument()
    expect(await findDate('Dostęp do')).toHaveTextContent('wt 19 stycznia 2027')
    await chooseDate('Dostęp do', '2027-03-31')
    fireEvent.change(screen.getByLabelText('Notatka (nieobowiązkowo)'), { target: { value: 'opłacone' } })
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz dostęp' }))

    await waitFor(() => expect(saved).toBe(true))
    expect(calls.find((c) => c.method === 'POST')).toMatchObject({
      url: '/api/support/companies/c2/access',
      body: { until: '2027-03-31', note: 'opłacone' },
    })
    expect(await screen.findByText('Zapisane. Dostęp do 31 marca 2027.')).toBeInTheDocument()
  })

  it('says why access was not set', async () => {
    show((method) =>
      method === 'POST' ? [400, { detail: 'Wybierz dzisiejszy albo późniejszy dzień.' }] : [200, DETAIL],
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Zapisz dostęp' }))
    expect(await screen.findByText('Wybierz dzisiejszy albo późniejszy dzień.')).toBeInTheDocument()
  })

  it('shows owners, invited owners and the access history', async () => {
    show(() => [
      200,
      {
        ...DETAIL,
        company: {
          ...DETAIL.company,
          owner_invitations: [
            {
              name: 'Jan Kowalski',
              phone: '+48602300400',
              location_id: 'l1',
              location_name: 'Rynek',
              created_at: '2026-12-21T10:00:00+01:00',
            },
          ],
          access: { kind: 'team', ends_at: '2026-12-20T23:59:59+01:00', read_only: true, days_left: 0 },
        },
        access_history: [
          {
            created_at: '2026-11-20T10:00:00+01:00',
            ends_at: '2026-12-20T23:59:59+01:00',
            previous_ends_at: null,
            by: 'Piotr Zespołowy',
            note: 'opłacone',
          },
        ],
      },
    ])

    expect(await screen.findByText('Dostęp minął 20 grudnia')).toBeInTheDocument()
    expect(screen.getByText('Jan Kowalski')).toBeInTheDocument()
    expect(screen.getByText(', +48 602 300 400, 21 grudnia')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Zobacz zaproszenia' })).toBeInTheDocument()
    // Expired access starts the form a month from today.
    expect(await findDate('Dostęp do')).toHaveTextContent('niedz 24 stycznia 2027')
    expect(screen.getByText('Historia dostępu')).toBeInTheDocument()
    expect(screen.getByText(/20 listopada: do 20 grudnia, Piotr Zespołowy/)).toBeInTheDocument()
  })

  it('shows the owner, who runs locations without their own manager', async () => {
    const owners = [{ name: 'Ewa Malinowska', phone: '+48511100001' }]
    show(() => [200, { ...DETAIL, company: { ...DETAIL.company, owners } }])

    expect(await screen.findByText('Ewa Malinowska')).toBeInTheDocument()
    expect(screen.getByText(', +48 511 100 001')).toBeInTheDocument()
    expect(screen.getByText('Prowadzi właściciel')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Zaproś właściciela' })).not.toBeInTheDocument()
  })

  it('has an empty state for a company without locations', async () => {
    show(() => [200, { ...DETAIL, locations: [], archived_locations: 0 }])
    expect(await screen.findByText('Firma nie ma jeszcze lokali')).toBeInTheDocument()
    expect(screen.getByText('Właściciela zaprosisz z lokalu, więc najpierw dodaj lokal.')).toBeInTheDocument()
  })

  it('has an error state', async () => {
    show(() => [404, { detail: 'Nie znaleziono.' }])
    expect(await screen.findByText('Nie znaleziono.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Wszystkie firmy' })).toHaveAttribute('href', '/zespol')
  })
})
