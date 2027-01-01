import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { routeTree } from '../routeTree.gen'
import { mockApi } from '../test/render'

afterEach(() => vi.unstubAllGlobals())

function open(path: string, answers: Record<string, unknown> = {}) {
  vi.stubGlobal('scrollTo', vi.fn())
  mockApi((_method, url) => {
    if (url === '/api/me') {
      return [200, { id: 'p', phone: '+48512345678', first_name: 'Anna', last_name: 'Test', pending_invitations: 0, companies: [{ id: 'c', name: 'Piekarnia', role: 'employee' }] }]
    }
    return url in answers ? [200, answers[url]] : [404, {}]
  })
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: [path] }),
    context: { queryClient: new QueryClient() },
  })
  const fetchedAhead = vi.spyOn(router, 'preloadRoute')
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { fetchedAhead }
}

it('has the files of all the tabs once one is open, so the others open without internet', async () => {
  const { fetchedAhead } = open('/powiadomienia')
  await screen.findByRole('link', { name: 'Kiedy mogę' })
  await waitFor(() =>
    expect(fetchedAhead.mock.calls.map(([options]) => options.to)).toEqual(
      expect.arrayContaining(['/grafik', '/kiedy-moge', '/powiadomienia']),
    ),
  )
})

it('names the screen in the header and in the browser tab, with the number of new notifications', async () => {
  open('/grafik', { '/api/me/notifications': { unread: 2, notifications: [] } })
  const title = await screen.findByRole('heading', { level: 1 })
  expect(title).toHaveTextContent('Mój grafik')
  await waitFor(() => expect(document.title).toBe('(2) Mój grafik | Grafikomat'))

  fireEvent.click(screen.getByRole('link', { name: 'Kiedy mogę' }))
  await waitFor(() => expect(title).toHaveTextContent('Kiedy mogę'))
  expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1)
  expect(document.title).toBe('(2) Kiedy mogę | Grafikomat')
})

it('keeps "Wyloguj" out of the header, in "Twoje dane" with the name and the company', async () => {
  open('/grafik')
  const header = (await screen.findByRole('heading', { level: 1 })).closest('header')!
  expect(within(header).getAllByRole('button').map((button) => button.textContent)).toEqual(['Twoje dane'])
  fireEvent.click(within(header).getByRole('button', { name: 'Twoje dane' }))
  const sheet = within(await screen.findByRole('dialog', { name: 'Twoje dane' }))
  expect(sheet.getByText('Anna Test')).toBeInTheDocument()
  expect(sheet.getByText('Piekarnia')).toBeInTheDocument()
  expect(sheet.getByRole('button', { name: 'Wyloguj' })).toBeInTheDocument()
})
