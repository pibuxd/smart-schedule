import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { routeTree } from '../routeTree.gen'
import { mockApi } from '../test/render'
import { chooseOption, openSelect } from '../test/select'

// Somebody who runs one company and works shifts in another one.
const own = { id: 'own', name: 'Moja kawiarnia', role: 'owner', read_only: false, works_shifts: false }
const job = { id: 'job', name: 'Piekarnia', role: 'employee', read_only: false, works_shifts: true }

beforeEach(() => void vi.stubGlobal('scrollTo', vi.fn()))
afterEach(() => {
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

function open(path: string, companies: object[] = [own, job]) {
  const calls = mockApi((_method, url) =>
    url === '/api/me'
      ? [200, { id: 'p', phone: '+48512345678', first_name: 'Anna', last_name: 'Test', companies, pending_invitations: 0 }]
      : [404, { detail: 'Nie ma' }],
  )
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const history = createMemoryHistory({ initialEntries: [path] })
  const router = createRouter({ routeTree, history, context: { queryClient } })
  render(<QueryClientProvider client={queryClient}><RouterProvider router={router} /></QueryClientProvider>)
  return { history, calls }
}

it("leads from the manager's panel to the company where the person only works", async () => {
  window.localStorage.setItem('grafikomat.company', 'own')
  const other = { ...own, id: 'other', name: 'Bistro' }
  const { history, calls } = open('/kierownik', [other, own, job])
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Moja kawiarnia')
  const choices = await openSelect('Firma')
  expect(choices.map((o) => o.textContent)).toEqual(['Bistro', 'Moja kawiarnia', 'Piekarnia'])

  fireEvent.keyDown(choices[2]!, { key: 'Enter' })
  await waitFor(() => expect(history.location.pathname).toBe('/grafik'))
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Piekarnia')
  await waitFor(() => expect(calls.some(({ url }) => url === '/api/me/schedule?company_id=job')).toBe(true))
  // Not through the panel of another company on the way.
  expect(calls.filter(({ url }) => url.includes('other'))).toEqual([])
})

it('opens the company chosen last time, also after logging in again', async () => {
  window.localStorage.setItem('grafikomat.company', 'job')
  const { history } = open('/')
  await waitFor(() => expect(history.location.pathname).toBe('/grafik'))
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Piekarnia')
})

it.each([
  { chosen: null, why: 'nothing chosen yet' },
  { chosen: 'gone', why: 'the chosen company is no longer theirs' },
])("starts in the manager's panel: $why", async ({ chosen }) => {
  if (chosen) window.localStorage.setItem('grafikomat.company', chosen)
  const { history } = open('/', [job, own])
  await waitFor(() => expect(history.location.pathname).toBe('/kierownik'))
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Moja kawiarnia')
})

it('leads back from "Mój grafik" to the panel of the company the person only manages', async () => {
  window.localStorage.setItem('grafikomat.company', 'job')
  const { history, calls } = open('/grafik')
  await chooseOption('Firma', 'Moja kawiarnia')
  await waitFor(() => expect(history.location.pathname).toBe('/kierownik'))
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Moja kawiarnia')
  // Not through "you do not work in this company" on the way.
  expect(calls.filter(({ url }) => url === '/api/me/schedule?company_id=own')).toEqual([])
})

it.each([null, 'job'])('opens "Mój grafik" of the company whose panel was open (chosen before: %s)', async (chosen) => {
  if (chosen) window.localStorage.setItem('grafikomat.company', chosen)
  const { history } = open('/kierownik', [job, { ...own, works_shifts: true }])
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Moja kawiarnia')
  fireEvent.click(screen.getAllByRole('link', { name: 'Mój grafik' })[0]!)
  await waitFor(() => expect(history.location.pathname).toBe('/grafik'))
  expect(await screen.findByRole('combobox', { name: 'Firma' })).toHaveTextContent('Moja kawiarnia')
})
