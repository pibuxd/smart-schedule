import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { routeTree } from '../../routeTree.gen'
import { mockApi } from '../../test/render'

function openReport(search: string, signedIn: boolean) {
  vi.stubGlobal('scrollTo', vi.fn())
  window.localStorage.setItem('grafikomat.company', 'first')
  const companies = [
    { id: 'first', name: 'Hotel', role: 'owner' },
    { id: 'second', name: 'Restauracja', role: 'manager' },
    { id: 'staff', name: 'Kawiarnia', role: 'employee' },
  ]
  const calls = mockApi((_method, path) => {
    if (path === '/api/me') return signedIn
      ? [200, { id: 'p', first_name: 'Anna', last_name: 'Test', companies }]
      : [401, {}]
    if (path === '/api/auth/request-code') return [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }]
    if (path === '/api/auth/verify-code') {
      signedIn = true
      return [200, {}]
    }
    if (path === '/api/reports/hours') return [200, { month: '2026-10', rows: [], locations: [], total: 0, unpriced_hours: 0 }]
    if (path === '/api/manager/hours-changes') return [200, { waiting: 0, recent: [], pending: [] }]
    if (path === '/api/manager/overview') return [200, { locations: [] }]
    return [404, {}]
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const history = createMemoryHistory({ initialEntries: ['/kierownik/godziny?' + search] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
  return { calls, history }
}

afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
  window.sessionStorage.clear()
})

it.each([true, false])('opens the intended payroll export with an existing browser login: %s', async (signedIn) => {
  const { calls, history } = openReport('firma=second&miesiac=2026-10', signedIn)
  if (!signedIn) {
    const phone = await screen.findByLabelText('Numer telefonu')
    expect(history.location.pathname).toBe('/logowanie')
    expect(new URLSearchParams(history.location.search).get('firma')).toBe('second')
    fireEvent.change(phone, { target: { value: '512345678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    fireEvent.change(await screen.findByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '123456' } })
  }
  const csv = await screen.findByRole('link', { name: 'Pobierz plik CSV' })
  const params = new URL(csv.getAttribute('href')!, window.location.origin).searchParams
  expect(params.get('company_id')).toBe('second')
  expect(params.get('month')).toBe('2026-10')
  expect(history.location.pathname).toBe('/kierownik/godziny')
  expect(screen.getByLabelText('Firma')).toHaveTextContent('Restauracja')
  await waitFor(() => expect(calls.some(({ url }) => url.startsWith('/api/reports/hours?'))).toBe(true))
  expect(calls.some(({ url }) => url.includes('company_id=first'))).toBe(false)
})

it.each(['firma=staff&miesiac=2026-10', 'firma=second&miesiac=2026-13', 'miesiac=2026-10'])(
  'shows an invalid or unavailable report without fetching payroll for the remembered company (%s)', async (search) => {
    const { calls } = openReport(search, true)
    expect(await screen.findByText(/Nie można otworzyć wskazanego raportu/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Pobierz plik CSV' })).toBeNull()
    expect(calls.some(({ url }) => url.startsWith('/api/reports/hours'))).toBe(false)
    expect(window.localStorage.getItem('grafikomat.company')).toBe('first')
  },
)
