import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { routeTree } from '../../routeTree.gen'
import { mockApi } from '../../test/render'

// The menu as the person sees it: the whole panel at one address (the routes decide which tab is open).
function openPanel(path: string, company: object = {}) {
  mockApi((_method, url) => {
    if (url === '/api/me') {
      return [
        200,
        {
          id: 'm',
          first_name: 'Teresa',
          last_name: 'Gawlik',
          phone: '+48500100100',
          pending_invitations: 0,
          companies: [{ id: 'c', name: 'Piekarnia', role: 'owner', ...company }],
        },
      ]
    }
    if (url === '/api/locations/l1') return [200, { id: 'l1', name: 'Rynek', group_name: null, archived: false }]
    return [404, { detail: 'Nie ma' }]
  })
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: [path] }),
    context: { queryClient: new QueryClient() },
  })
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

const tabs = async () => within(await screen.findByRole('navigation', { name: 'Menu kierownika' }))

describe('manager menu', () => {
  beforeEach(() => void vi.stubGlobal('scrollTo', vi.fn()))
  afterEach(() => vi.unstubAllGlobals())

  it('marks the open tab and only that one', async () => {
    openPanel('/kierownik/godziny')
    const menu = await tabs()
    expect(menu.getByRole('link', { name: 'Godziny' })).toHaveAttribute('aria-current', 'page')
    expect(menu.getByRole('link', { name: 'Godziny' })).toHaveClass('text-accent')
    for (const name of ['Lokale', 'Pracownicy', 'Oddane zmiany', 'Urlopy', 'Powiadomienia']) {
      expect(menu.getByRole('link', { name })).not.toHaveAttribute('aria-current')
      expect(menu.getByRole('link', { name })).not.toHaveClass('text-accent')
    }
    expect(menu.getByRole('button', { name: 'Więcej' })).not.toHaveAttribute('aria-current')
  })

  it('has six tabs in the row and the less used places under "Więcej"', async () => {
    const router = openPanel('/kierownik/godziny')
    const menu = await tabs()
    expect(menu.getAllByRole('link').map((link) => link.textContent)).toHaveLength(6)
    for (const name of ['Usunięte', 'Historia zmian', 'Dostęp']) {
      expect(menu.queryByRole('link', { name })).not.toBeInTheDocument()
    }
    fireEvent.click(menu.getByRole('button', { name: 'Więcej' }))
    const more = within(await screen.findByRole('dialog', { name: 'Więcej' }))
    expect(more.getAllByRole('link').map((link) => link.textContent)).toEqual(['Usunięte', 'Historia zmian', 'Dostęp'])
    fireEvent.click(more.getByRole('link', { name: 'Historia zmian' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/kierownik/historia'))
    expect(screen.queryByRole('dialog', { name: 'Więcej' })).not.toBeInTheDocument()
  })

  it('marks "Więcej" while one of its screens is open', async () => {
    openPanel('/kierownik/usuniete')
    const menu = await tabs()
    expect(menu.getByRole('button', { name: 'Więcej' })).toHaveAttribute('aria-current', 'true')
    expect(menu.getByRole('button', { name: 'Więcej' })).toHaveClass('text-accent')
    expect(menu.getByRole('link', { name: 'Lokale' })).not.toHaveAttribute('aria-current')
  })

  it('puts "Mój grafik" beside "Twoje dane", because it leaves the panel', async () => {
    openPanel('/kierownik/godziny', { works_shifts: true })
    expect((await tabs()).queryByRole('link', { name: 'Mój grafik' })).not.toBeInTheDocument()
    const header = within(screen.getByRole('banner'))
    expect(header.getByRole('link', { name: 'Mój grafik' })).toHaveAttribute('href', '/grafik')
  })

  it('names the browser tab after the screen', async () => {
    openPanel('/kierownik/godziny')
    await waitFor(() => expect(document.title).toBe('Godziny · Grafikomat'))
  })

  it('names the browser tab after the screen and its location', async () => {
    openPanel('/kierownik/lokal/l1/zasady')
    await waitFor(() => expect(document.title).toBe('Zasady · Rynek · Grafikomat'))
  })

  it('keeps "Lokale" marked inside one location', async () => {
    openPanel('/kierownik/lokal/l1/zasady')
    const menu = await tabs()
    expect(menu.getByRole('link', { name: 'Lokale' })).toHaveAttribute('aria-current', 'true')
    expect(menu.getByRole('link', { name: 'Lokale' })).toHaveClass('text-accent')
    expect(menu.getByRole('link', { name: 'Pracownicy' })).not.toHaveClass('text-accent')
  })

  it('keeps the open tab of a location pressed in, without the filling of a main button', async () => {
    openPanel('/kierownik/lokal/l1/zasady')
    const location = within(await screen.findByRole('navigation', { name: 'Ekrany lokalu' }))
    for (const tab of location.getAllByRole('link')) {
      expect(tab).toHaveClass('choice')
      expect(tab.className).not.toMatch(/bg-accent|text-accent-ink/)
    }
    // `.choice[aria-current='page']` (tokens.css) is what draws it pressed.
    expect(location.getByRole('link', { name: 'Zasady' })).toHaveAttribute('aria-current', 'page')
    expect(location.getByRole('link', { name: 'Grafik' })).not.toHaveAttribute('aria-current')
  })

  it('has the rest under "Menu" on a phone, which closes once a place is chosen', async () => {
    const router = openPanel('/kierownik/godziny', { works_shifts: true })
    fireEvent.click(await screen.findByRole('button', { name: 'Menu' }))
    const sheet = within(await screen.findByRole('dialog', { name: 'Menu' }))
    expect(sheet.getByText('Teresa Gawlik, Piekarnia')).toBeInTheDocument()
    expect(sheet.getByRole('link', { name: 'Mój grafik' })).toHaveAttribute('href', '/grafik')
    expect(sheet.getByRole('button', { name: 'Wyloguj' })).toBeInTheDocument()
    fireEvent.click(sheet.getByRole('link', { name: 'Pracownicy' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/kierownik/pracownicy'))
    expect(screen.queryByRole('dialog', { name: 'Menu' })).not.toBeInTheDocument()
  })

  it('opens "Twoje dane" in place of the menu', async () => {
    openPanel('/kierownik/godziny')
    fireEvent.click(await screen.findByRole('button', { name: 'Menu' }))
    fireEvent.click(within(await screen.findByRole('dialog', { name: 'Menu' })).getByRole('button', { name: 'Twoje dane' }))
    expect(await screen.findByRole('dialog', { name: 'Twoje dane' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Menu' })).not.toBeInTheDocument()
  })

  it('has the assistant as the last tab', async () => {
    openPanel('/kierownik/godziny')
    fireEvent.click((await tabs()).getByRole('button', { name: 'Asystent' }))
    expect(await screen.findByRole('dialog', { name: 'Asystent' })).toBeInTheDocument()
  })

  it('has no assistant tab when the company is read-only', async () => {
    openPanel('/kierownik/godziny', { read_only: true })
    expect((await tabs()).queryByRole('button', { name: 'Asystent' })).not.toBeInTheDocument()
  })
})
