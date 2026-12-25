import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { routeTree } from '../../routeTree.gen'
import { mockApi } from '../../test/render'
import { returnPath, returnSearch } from './return-path'

afterEach(() => {
  vi.unstubAllGlobals()
  window.sessionStorage.clear()
})

it('opens the screen of a link after logging in, with its parameters', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  let signedIn = false
  mockApi((_method, path) => {
    if (path === '/api/me' && !signedIn) return [401, {}]
    if (path === '/api/me') {
      return [200, { id: 'p', first_name: 'Anna', last_name: 'Test', pending_invitations: 0, companies: [{ id: 'c', name: 'Piekarnia', role: 'employee' }] }]
    }
    if (path === '/api/auth/request-code') return [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }]
    if (path === '/api/auth/verify-code') {
      signedIn = true
      return [200, {}]
    }
    return [404, {}]
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const history = createMemoryHistory({ initialEntries: ['/kiedy-moge?miesiac=2027-02'] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)

  fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
  expect(history.location.pathname).toBe('/logowanie')
  fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
  fireEvent.change(await screen.findByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '123456' } })

  await waitFor(() => expect(history.location.pathname).toBe('/kiedy-moge'))
  expect(new URLSearchParams(history.location.search).get('miesiac')).toBe('2027-02')
})

it('takes only the screens of the app as the place to come back to', () => {
  expect(returnPath('/grafik?dzien=2026-12-24')).toBe('/grafik?dzien=2026-12-24')
  expect(returnPath('/kierownik/lokal/1/grafik')).toBe('/kierownik/lokal/1/grafik')
  for (const wrong of ['//evil.example', 'https://evil.example/grafik', '/grafikx', '/logowanie', '', 7, undefined]) {
    expect(returnPath(wrong)).toBeUndefined()
  }
  expect(returnSearch('/grafik')).toEqual({})
  expect(returnSearch('/zaproszenia')).toEqual({})
  expect(returnSearch('/powiadomienia')).toEqual({ powrot: '/powiadomienia' })
  // The team's panel: a company's page comes back, the list is where the team starts anyway.
  expect(returnSearch('/zespol')).toEqual({})
  expect(returnSearch('/zespol/firma/c1')).toEqual({ powrot: '/zespol/firma/c1' })
})
