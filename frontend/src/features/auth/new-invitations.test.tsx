import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { routeTree } from '../../routeTree.gen'
import { mockApi } from '../../test/render'

beforeEach(() => void vi.stubGlobal('scrollTo', vi.fn()))
afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

/** Opens a screen of somebody who already has a role in the bakery, while `invitations` wait for their number. */
function open(path: string, role: string, invitations: number, whenLoggedIn = invitations) {
  mockApi((_method, url) => {
    if (url === '/api/me') {
      const companies = [{ id: 'c1', name: 'Piekarnia', role, read_only: false, works_shifts: true }]
      return [200, { id: 'p', phone: '+48512345678', first_name: 'Anna', last_name: 'Test', companies, pending_invitations: whenLoggedIn }]
    }
    if (url === '/api/me/invitations') return [200, Array.from({ length: invitations }, (_, i) => ({ id: `i${i}` }))]
    return [404, {}]
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const router = createRouter({ routeTree, history: createMemoryHistory({ initialEntries: [path] }), context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
}

it.each([
  { path: '/kierownik/powiadomienia', role: 'manager' },
  { path: '/powiadomienia', role: 'employee' },
])('leads a person at work to their new invitations ($role)', async ({ path, role }) => {
  open(path, role, 2)
  const link = await screen.findByRole('link', { name: 'Masz 2 zaproszenia do pracy. Zobacz' })
  expect(link).toHaveAttribute('href', '/zaproszenia')
})

it('notices an invitation sent after the panel was opened', async () => {
  open('/kierownik/powiadomienia', 'manager', 1, 0)
  expect(await screen.findByRole('link', { name: 'Masz nowe zaproszenie do pracy. Zobacz' })).toBeInTheDocument()
})

it('says nothing when none waits', async () => {
  open('/kierownik/powiadomienia', 'manager', 0)
  expect(await screen.findByRole('navigation', { name: 'Menu kierownika' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /zaproszenie/ })).not.toBeInTheDocument()
})
