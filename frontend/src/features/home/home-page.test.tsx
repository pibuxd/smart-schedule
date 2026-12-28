import { MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { reloadWhenOutdated } from '../../lib/api-error'
import { routeTree } from '../../routeTree.gen'
import { mockApi, type Call } from '../../test/render'
import { OPERATOR } from '../legal/operator'

let signedIn = false
let knownNumber = true
let calls: Call[] = []

beforeEach(() => {
  signedIn = false
  knownNumber = true
  vi.stubGlobal('scrollTo', vi.fn())
  calls = mockApi((_method, path) => {
    if (path === '/api/me' && !signedIn) return [401, {}]
    if (path === '/api/me') {
      return [200, { id: 'p', first_name: 'Anna', last_name: 'Test', pending_invitations: 0, companies: [{ id: 'c', name: 'Piekarnia', role: 'employee' }] }]
    }
    if (path === '/api/auth/request-code' && !knownNumber) return [404, { detail: 'Nie znamy tego numeru.' }]
    if (path === '/api/auth/request-code') return [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }]
    if (path === '/api/auth/verify-code') {
      signedIn = true
      return [200, {}]
    }
    return [404, {}]
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  window.sessionStorage.clear()
})

function open(address: string) {
  const queryClient: QueryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
    // As in main.tsx: a refused change (404) reads everything again.
    mutationCache: new MutationCache({ onError: (error) => reloadWhenOutdated(error, queryClient) }),
  })
  const history = createMemoryHistory({ initialEntries: [address] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
  return history
}

it("says what Grafikomat does at the site's own address, next to the login form", async () => {
  const history = open('/')

  expect(await screen.findByRole('heading', { level: 1, name: 'Grafikomat układa grafik pracy za Ciebie' })).toBeInTheDocument()
  expect(history.location.pathname).toBe('/')
  expect(screen.getByRole('heading', { level: 2, name: 'Zaloguj się' })).toBeInTheDocument()
  expect(screen.getByLabelText('Numer telefonu')).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: 'Załóż konto firmy' })[0]).toHaveAttribute('href', '/rejestracja')
  expect(screen.getAllByRole('link', { name: 'Zobacz, jak to działa' })[0]).toHaveAttribute('href', '/grafik-pracy')
  expect(screen.getByRole('link', { name: 'Polityka prywatności' })).toHaveAttribute('href', '/prywatnosc')
  // Every picture says in words what it shows.
  for (const picture of screen.getAllByRole('img')) expect(picture).toHaveAccessibleName(/.{40,}/)
})

it('ends with a footer: how to reach us and the copyright line', async () => {
  open('/')

  const footer = within(await screen.findByRole('contentinfo'))
  expect(footer.getByRole('heading', { level: 2, name: 'Kontakt' })).toBeInTheDocument()
  expect(footer.getByRole('link', { name: OPERATOR.email })).toHaveAttribute('href', `mailto:${OPERATOR.email}`)
  expect(footer.getByRole('link', { name: '+48 660 559 972' })).toHaveAttribute('href', 'tel:+48660559972')
  expect(footer.getByText('© 2026 Grafikomat')).toBeInTheDocument()
})

it('leaves only the code on the screen once it is sent, then opens the schedule', async () => {
  const history = open('/')

  fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
  fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
  expect(await screen.findByRole('heading', { level: 1, name: 'Wpisz kod z SMS-a' })).toBeInTheDocument()
  expect(screen.queryByText('Automatyczny grafik pracy')).not.toBeInTheDocument()

  fireEvent.change(screen.getByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '123456' } })
  await waitFor(() => expect(history.location.pathname).toBe('/grafik'))
})

it('is the login screen of a link to a screen too', async () => {
  const history = open('/kierownik/godziny')
  expect(await screen.findByRole('heading', { level: 1, name: 'Grafikomat układa grafik pracy za Ciebie' })).toBeInTheDocument()
  expect(history.location.pathname).toBe('/logowanie')
})

it('keeps the typed number and says why it was refused', async () => {
  knownNumber = false
  open('/')

  fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
  fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Nie znamy tego numeru.')

  // The refusal also asks who is logged in again; the form must live through that.
  await waitFor(() => expect(calls.filter((call) => call.url.startsWith('/api/me'))).toHaveLength(2))
  await new Promise((resolve) => setTimeout(resolve, 50))
  expect(screen.getByRole('alert')).toHaveTextContent('Nie znamy tego numeru.')
  expect(screen.getByLabelText('Numer telefonu')).toHaveValue('512345678')
})
