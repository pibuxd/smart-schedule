import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { routeTree } from '../../routeTree.gen'
import { mockApi } from '../../test/render'

afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

const bakery = { id: 'c1', name: 'Piekarnia', read_only: false, works_shifts: true }
const cafe = { ...bakery, id: 'c2', name: 'Kawiarnia' }

/** Opens the invitations of someone who already has a role in the bakery, accepts one and says where that leads. */
async function accept({ was, joins, to = cafe }: { was: string; joins: string; to?: typeof cafe }) {
  vi.stubGlobal('scrollTo', vi.fn())
  let accepted = false
  const calls = mockApi((_method, path) => {
    if (path === '/api/me') {
      const companies = [{ ...bakery, role: was }, ...(accepted && to !== bakery ? [{ ...to, role: joins }] : [])]
      return [200, { id: 'p', phone: '+48512345678', first_name: 'Anna', last_name: 'Test', companies, pending_invitations: accepted ? 0 : 1 }]
    }
    if (path === '/api/me/invitations') {
      const invitation = { id: 'i1', company_name: to.name, location_name: 'Rynek', location_address: '', role: joins, invited_by_name: '', created_at: '2026-12-25T10:00:00Z' }
      return [200, accepted ? [] : [invitation]]
    }
    if (path === '/api/invitations/i1/accept') {
      accepted = true
      return [200, {}]
    }
    return [404, {}]
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const history = createMemoryHistory({ initialEntries: ['/zaproszenia'] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
  fireEvent.click(await screen.findByRole('button', { name: 'Przyjmij zaproszenie' }))
  await waitFor(() => expect(history.location.pathname).not.toBe('/zaproszenia'))
  await waitFor(() => expect(calls.some(({ url }) => url.includes('company_id='))).toBe(true))
  const companies = new Set(calls.flatMap(({ url }) => new URL(url, window.location.origin).searchParams.getAll('company_id')))
  return { path: history.location.pathname, companies: [...companies] }
}

it.each([
  { was: 'employee', joins: 'employee', path: '/grafik' },
  { was: 'manager', joins: 'employee', path: '/grafik' },
  { was: 'employee', joins: 'manager', path: '/kierownik' },
])('opens the company somebody has just joined ($was before, $joins there)', async ({ was, joins, path }) => {
  expect(await accept({ was, joins })).toEqual({ path, companies: ['c2'] })
})

it('stays in the company when the invitation is to another location of it', async () => {
  expect(await accept({ was: 'employee', joins: 'employee', to: bakery })).toEqual({ path: '/grafik', companies: ['c1'] })
})

it('opens the panel of a manager who accepted all their locations with one button', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  const places = ['Rynek', 'Dworcowa', 'Kazimierz', 'Podgórze']
  const accepted: string[] = []
  mockApi((_method, path) => {
    if (path === '/api/me') {
      const companies = accepted.length ? [{ ...bakery, role: 'manager', works_shifts: false }] : []
      const left = places.length - accepted.length
      return [200, { id: 'p', phone: '+48512345678', first_name: 'Barbara', last_name: 'Test', companies, pending_invitations: left }]
    }
    if (path === '/api/me/invitations') {
      const row = { company_name: 'Piekarnia', location_address: '', role: 'manager', invited_by_name: '', created_at: '2026-12-28T10:00:00Z' }
      return [200, places.filter((name) => !accepted.includes(name)).map((name) => ({ ...row, id: name, location_name: name }))]
    }
    const answered = path.match(/^\/api\/invitations\/(.+)\/accept$/)
    if (answered) {
      accepted.push(decodeURI(answered[1]!))
      return [200, {}]
    }
    return [404, {}]
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const history = createMemoryHistory({ initialEntries: ['/'] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
  fireEvent.click(await screen.findByRole('button', { name: 'Przyjmij wszystkie' }))
  await waitFor(() => expect(history.location.pathname).toBe('/kierownik'))
  expect(accepted).toEqual(places)
})
