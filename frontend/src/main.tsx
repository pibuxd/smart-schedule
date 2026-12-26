import { MutationCache, onlineManager, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createRouter, RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { config as configureZod } from 'zod'

import '@fontsource-variable/atkinson-hyperlegible-next'
import './index.css'
import { ScreenError } from './components/ui/ScreenError'
import { errorStatus, reloadWhenOutdated } from './lib/api-error'
import { announcePerson, watchPerson } from './lib/other-tabs'
import { noteUnauthorized, rememberSession } from './lib/session-ended'
import { getLogoutMutationKey, getMeQueryKey, type meResponse } from './api/generated/auth/auth'
import { QUERY_DEFAULTS } from './api/query-defaults'
import { returnSearch } from './features/auth/return-path'
import { payrollSearch } from './features/manager/payroll-search'
import { routeTree } from './routeTree.gen'

// The server's Content-Security-Policy (deploy/Caddyfile) allows no code made from text, so Zod should not try.
configureZod({ jitless: true })

/** Who the screens of this tab belong to. */
const personHere = (): string | undefined => {
  const me = queryClient.getQueryData<meResponse>(getMeQueryKey())
  return me?.status === 200 ? me.data.id : undefined
}

/** The session ended (logged out elsewhere, expired): go to the login screen instead of showing errors. */
function onApiError(error: unknown) {
  if (errorStatus(error) !== 401) return
  const path = window.location.pathname
  if (path.startsWith('/logowanie') || path.startsWith('/rejestracja')) return
  const hadSession = Boolean(queryClient.getQueryData(getMeQueryKey()))
  noteUnauthorized(hadSession)
  // The home page has the login form itself, so the person stays at the site's own address.
  if (path === '/') return
  queryClient.clear()
  // The app's link to the hours of one company and month carries both through the login screen.
  const report = path === '/kierownik/godziny'
    ? payrollSearch(Object.fromEntries(new URLSearchParams(window.location.search)))
    : {}
  const search = report.firma ?? report.miesiac ? report : returnSearch(path + window.location.search)
  void router.navigate({ to: '/logowanie', search, replace: true })
}

// A screen's file did not load. When it is gone (a new version went live), the router loads the page again, once.
// Without internet that would end on the browser's error page, with the marks still waiting to be saved lost, so the
// page stays and `ScreenError` asks to check the internet.
window.addEventListener('vite:preloadError', (event) => {
  if (!onlineManager.isOnline()) event.preventDefault()
})

const queryClient = new QueryClient({
  defaultOptions: QUERY_DEFAULTS,
  queryCache: new QueryCache({
    onError: onApiError,
    onSuccess: (_, query) => {
      if (query.queryKey[0] !== getMeQueryKey()[0]) return
      rememberSession(true)
      announcePerson(personHere() ?? null)
    },
  }),
  mutationCache: new MutationCache({
    onError: (error) => {
      onApiError(error)
      reloadWhenOutdated(error, queryClient)
    },
    onSuccess: (_data, _vars, _result, mutation) => {
      if (mutation.options.mutationKey?.[0] !== getLogoutMutationKey()[0]) return
      rememberSession(false)
      announcePerson(null)
    },
  }),
})

watchPerson(personHere, () => window.location.reload())

const router = createRouter({ routeTree, context: { queryClient }, defaultErrorComponent: ScreenError })

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
