import { MutationCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from '@tanstack/react-router'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { vi } from 'vitest'

import { QUERY_DEFAULTS } from '../api/query-defaults'
import { reloadWhenOutdated } from '../lib/api-error'

/** Render a screen inside a router and a fresh query client (components use <Link> and API hooks). */
export function renderScreen(ui: ReactNode) {
  const queryClient: QueryClient = new QueryClient({
    defaultOptions: {
      queries: { ...QUERY_DEFAULTS.queries, retry: false },
      mutations: { ...QUERY_DEFAULTS.mutations, retry: false, retryDelay: 0 },
    },
    // As in main.tsx.
    mutationCache: new MutationCache({ onError: (error) => reloadWhenOutdated(error, queryClient) }),
  })
  const root = createRootRoute()
  const page = createRoute({ getParentRoute: () => root, path: '/', component: () => <>{ui}</> })
  const other = [
    '/kiedy-moge',
    '/grafik',
    '/zaproszenia',
    '/logowanie',
    '/kierownik',
    '/kierownik/grupa/$groupId/zasady',
    '/kierownik/lokal/$locationId/dyspozycje',
    '/kierownik/lokal/$locationId/pracownicy',
    '/kierownik/lokal/$locationId/ustawienia',
    '/kierownik/lokal/$locationId/zasady',
    '/kierownik/lokal/$locationId/asystent',
    '/kierownik/lokal/$locationId/grafik',
    '/kierownik/godziny',
    '/kierownik/oddane-zmiany',
    '/kierownik/urlopy',
    '/powiadomienia',
    '/kierownik/dostep',
    '/kierownik/usuniete',
    '/rejestracja',
    '/prywatnosc',
    '/usuwanie-konta',
    '/umowa-powierzenia',
    '/zespol',
    '/zespol/firma/$companyId',
  ].map((path) =>
    createRoute({ getParentRoute: () => root, path, component: () => null }),
  )
  const router = createRouter({
    routeTree: root.addChildren([page, ...other]),
    history: createMemoryHistory({ initialEntries: ['/'] }),
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

export type Call = { url: string; method: string; body: unknown }

/** Replace fetch with a table of answers: `route(method, path) -> [status, body]`. Records every call. */
export function mockApi(answer: (method: string, path: string, body: unknown, url?: string) => [number, unknown]) {
  const calls: Call[] = []
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const method = (init.method ?? 'GET').toUpperCase()
      // A file upload (multipart) is recorded as its fields; a File stays a File.
      const body =
        init.body instanceof FormData
          ? Object.fromEntries(init.body.entries())
          : init.body
            ? JSON.parse(String(init.body))
            : undefined
      calls.push({ url, method, body })
      const [status, data] = answer(method, url.split('?')[0], body, url)
      return new Response(status === 204 ? null : JSON.stringify(data), { status })
    }),
  )
  return calls
}
