import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { type Call, mockApi, renderScreen } from '../../test/render'
import { InvitationsScreen } from './InvitationsScreen'

const invitation = {
  id: 'i1',
  company_name: 'Piekarnia Złoty Kłos',
  location_name: 'Wieliczka – Rynek',
  location_address: 'Rynek Górny 4',
  role: 'employee',
  invited_by_name: 'Teresa Gawlik',
  created_at: '2026-11-12T10:00:00Z',
}

const me = { id: 'u1', phone: '+48510000001', first_name: '', last_name: '', companies: [], pending_invitations: 0 }
const halina = { ...me, first_name: 'Halina', last_name: 'Olszewska' }
const company = { id: 'c1', name: 'Złoty Kłos', role: 'employee' as const, read_only: false, works_shifts: true }

describe('InvitationsScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('invites a new person by name and says who invites and where', async () => {
    mockApi(() => [200, [{ ...invitation, first_name: 'Igor' }]])
    const first = renderScreen(<InvitationsScreen me={me} />)
    expect(await screen.findByRole('heading', { name: 'Piekarnia Złoty Kłos zaprasza Cię do pracy' })).toBeInTheDocument()
    expect(screen.getByText('Dla').nextElementSibling).toHaveTextContent('Igor')
    expect(document.title).toBe('Zaproszenia do pracy | Grafikomat')
    // The number that got in is at the end, beside the way out.
    expect(screen.getByText('+48 510 000 001')).toBeInTheDocument()
    first.unmount()
    // Somebody with an account knows their name.
    renderScreen(<InvitationsScreen me={halina} />)
    await screen.findByText('Teresa Gawlik')
    expect(screen.queryByText('Dla')).not.toBeInTheDocument()
  })

  it('asks once more before declining', async () => {
    const calls = mockApi((method) => (method === 'GET' ? [200, [invitation]] : [200, invitation]))
    renderScreen(<InvitationsScreen me={halina} />)
    expect(await screen.findByText('Teresa Gawlik')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Odrzuć zaproszenie' }))
    expect(screen.getByText(/Na pewno odrzucić/)).toBeInTheDocument()
    expect(calls.filter((c) => c.method === 'POST')).toHaveLength(0)
    fireEvent.click(screen.getByRole('button', { name: 'Tak, odrzucam' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/invitations/i1/decline')).toBe(true))
  })

  it('tells an owner or a manager what they will do, not when they can work', async () => {
    mockApi(() => [200, [{ ...invitation, role: 'owner' }]])
    renderScreen(<InvitationsScreen me={halina} />)
    expect(await screen.findByText(/ułożysz grafik i zaprosisz pracowników/)).toBeInTheDocument()
    expect(screen.queryByText(/kiedy możesz pracować/)).not.toBeInTheDocument()
  })

  it('says why the invitation could not be accepted when it is gone', async () => {
    let withdrawn = false
    mockApi((method) => {
      if (method === 'GET') return [200, withdrawn ? [] : [invitation]]
      withdrawn = true
      return [409, { detail: 'To zaproszenie nie jest już aktualne.' }]
    })
    renderScreen(<InvitationsScreen me={halina} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Przyjmij zaproszenie' }))
    expect(await screen.findByText('Nie masz żadnych zaproszeń')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('To zaproszenie nie jest już aktualne.')
  })

  it('has an empty state that names the number and has no way back to a schedule without a company', async () => {
    mockApi(() => [200, []])
    renderScreen(<InvitationsScreen me={me} />)
    expect(await screen.findByText('Nie masz żadnych zaproszeń')).toBeInTheDocument()
    expect(screen.getAllByText('+48 510 000 001')).toHaveLength(2)
    expect(screen.queryByRole('link', { name: 'Wróć do grafiku' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Prowadzisz lokal? Załóż firmę' })).toBeInTheDocument()
  })

  it('leads back to the schedule when the person already works somewhere', async () => {
    mockApi(() => [200, []])
    renderScreen(<InvitationsScreen me={{ ...halina, companies: [company] }} />)
    expect(await screen.findByRole('link', { name: 'Wróć do grafiku' })).toBeInTheDocument()
    // Who is logged in stands in "Twoje dane".
    fireEvent.click(screen.getByRole('button', { name: 'Twoje dane' }))
    expect(within(await screen.findByRole('dialog')).getByText('Halina Olszewska')).toBeInTheDocument()
  })

  it('lets someone who already works somewhere decide later', async () => {
    mockApi(() => [200, [invitation]])
    // "/" would lead straight back here while the invitation waits.
    const { unmount } = renderScreen(<InvitationsScreen me={{ ...halina, companies: [company], pending_invitations: 1 }} />)
    expect(await screen.findByRole('link', { name: 'Wróć do grafiku' })).toHaveAttribute('href', '/grafik')
    unmount()
    const manager = { ...halina, companies: [company, { ...company, id: 'c2', role: 'manager' as const }], pending_invitations: 1 }
    renderScreen(<InvitationsScreen me={manager} />)
    expect(await screen.findByRole('link', { name: 'Wróć do grafiku' })).toHaveAttribute('href', '/kierownik')
  })

  it('logs out without a company', async () => {
    const calls = mockApi((method) => (method === 'POST' ? [204, null] : [200, []]))
    renderScreen(<InvitationsScreen me={me} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Wyloguj' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/auth/logout')).toBe(true))
  })

  describe('invited to several locations at once', () => {
    const four = ['Rynek', 'Dworcowa', 'Kazimierz', 'Podgórze'].map((location_name, i) => ({
      ...invitation,
      id: `i${i + 1}`,
      location_name,
      role: 'manager',
    }))
    const summary = async () => within((await screen.findByRole('heading', { name: /^Masz \d/ })).closest('section')!)

    it('says first how many invitations wait and to which locations', async () => {
      mockApi(() => [200, four])
      renderScreen(<InvitationsScreen me={halina} />)
      const top = await summary()
      expect(top.getByRole('heading', { name: 'Masz 4 zaproszenia' })).toBeInTheDocument()
      expect(top.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
        'Rynek, kierownik',
        'Dworcowa, kierownik',
        'Kazimierz, kierownik',
        'Podgórze, kierownik',
      ])
      expect(screen.getAllByRole('button', { name: 'Przyjmij zaproszenie' })).toHaveLength(4)
    })

    it('names the companies when there are several', async () => {
      mockApi(() => [200, [four[0], { ...four[1], company_name: 'Kawiarnia', role: 'employee' }]])
      renderScreen(<InvitationsScreen me={halina} />)
      const items = (await summary()).getAllByRole('listitem').map((item) => item.textContent)
      expect(items).toEqual(['Rynek (Piekarnia Złoty Kłos), kierownik', 'Dworcowa (Kawiarnia), pracownik'])
    })

    it('has no summary above a single invitation', async () => {
      mockApi(() => [200, [invitation]])
      renderScreen(<InvitationsScreen me={halina} />)
      expect(await screen.findByRole('button', { name: 'Przyjmij zaproszenie' })).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Przyjmij wszystkie' })).not.toBeInTheDocument()
    })

    /** The server with the four invitations; `refuse` answers for those that cannot be accepted. */
    function server(refuse: Record<string, [number, unknown]> = {}) {
      const waiting = new Set(four.map((i) => i.id))
      return mockApi((method, path) => {
        if (path === '/api/me') return [200, { ...halina, companies: [{ ...company, role: 'manager' }] }]
        if (method === 'GET') return [200, four.filter((i) => waiting.has(i.id))]
        const id = path.split('/')[3]!
        if (refuse[id]?.[0] === 409) waiting.delete(id)
        if (refuse[id]) return refuse[id]
        waiting.delete(id)
        return [200, four.find((i) => i.id === id)]
      })
    }
    const accepted = (calls: Call[]) => calls.filter((c) => c.method === 'POST').map((c) => c.url)

    it('accepts the rest when one has been taken back, and says which', async () => {
      const calls = server({ i2: [409, { detail: 'To zaproszenie nie jest już aktualne.' }] })
      renderScreen(<InvitationsScreen me={halina} />)
      fireEvent.click((await summary()).getByRole('button', { name: 'Przyjmij wszystkie' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Dworcowa: To zaproszenie nie jest już aktualne.')
      expect(accepted(calls)).toHaveLength(4)
      expect(screen.getByText('Nie masz żadnych zaproszeń')).toBeInTheDocument()
    })

    it('stops when the server fails and keeps what still waits', async () => {
      const calls = server({ i3: [500, {}] })
      renderScreen(<InvitationsScreen me={halina} />)
      fireEvent.click((await summary()).getByRole('button', { name: 'Przyjmij wszystkie' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Kazimierz: To błąd po stronie Grafikomatu')
      expect(accepted(calls)).toHaveLength(3)
      expect(screen.getByRole('heading', { name: 'Masz 2 zaproszenia' })).toBeInTheDocument()
    })
  })

  it('shows an invitation sent while the screen is open', async () => {
    let list = [invitation]
    mockApi(() => [200, list])
    renderScreen(<InvitationsScreen me={halina} />)
    expect(await screen.findByText('Wieliczka – Rynek')).toBeInTheDocument()
    list = [invitation, { ...invitation, id: 'i2', location_name: 'Skawina' }]
    // Back to the tab: the invited person was asked on the phone to look again.
    window.dispatchEvent(new Event('visibilitychange'))
    expect(await screen.findByRole('heading', { name: 'Masz 2 zaproszenia' })).toBeInTheDocument()
  })
})
