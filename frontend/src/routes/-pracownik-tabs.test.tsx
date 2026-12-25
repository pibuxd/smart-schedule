import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router'
import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { routeTree } from '../routeTree.gen'
import { mockApi } from '../test/render'

afterEach(() => vi.unstubAllGlobals())

it('has the files of all the tabs once one is open, so the others open without internet', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  mockApi((_method, path) => {
    if (path === '/api/me') {
      return [200, { id: 'p', first_name: 'Anna', last_name: 'Test', pending_invitations: 0, companies: [{ id: 'c', name: 'Piekarnia', role: 'employee' }] }]
    }
    return [404, {}]
  })
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: ['/powiadomienia'] }),
    context: { queryClient: new QueryClient() },
  })
  const fetchedAhead = vi.spyOn(router, 'preloadRoute')
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  await screen.findByRole('link', { name: 'Kiedy mogę' })
  await waitFor(() =>
    expect(fetchedAhead.mock.calls.map(([options]) => options.to)).toEqual(
      expect.arrayContaining(['/grafik', '/kiedy-moge', '/powiadomienia']),
    ),
  )
})
