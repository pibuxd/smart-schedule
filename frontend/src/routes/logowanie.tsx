import { createFileRoute, Navigate, useRouter } from '@tanstack/react-router'
import { useEffect } from 'react'

import { payrollSearch } from '../features/manager/payroll-search'
import { Loading } from '../components/ui/status'
import { LoginScreen } from '../features/auth/LoginScreen'
import { returnPath } from '../features/auth/return-path'
import { useSession } from '../features/auth/session'

export const Route = createFileRoute('/logowanie')({
  validateSearch: (search: Record<string, unknown>): ReturnType<typeof payrollSearch> & { powrot?: string } => ({
    ...payrollSearch(search),
    powrot: returnPath(search.powrot),
  }),
  component: LoginPage,
})

function LoginPage() {
  // Asking who is logged in also sets the CSRF cookie the login form needs.
  const session = useSession()
  const { powrot, ...search } = Route.useSearch()
  const linked = search.firma !== undefined || search.miesiac !== undefined
  if (session.state === 'loading') return <Loading>Otwieram Grafikomat…</Loading>
  if (session.state === 'ready') {
    if (linked) return <Navigate to="/kierownik/godziny" search={search} replace />
    return powrot ? <GoBack path={powrot} /> : <Navigate to="/" replace />
  }
  return <LoginScreen stayAfterLogin={linked || powrot !== undefined} />
}

/** The screen the person wanted before logging in, with its search parameters (which day, which offer). */
function GoBack({ path }: { path: string }) {
  const { history } = useRouter()
  useEffect(() => history.replace(path), [history, path])
  return <Loading>Otwieram Grafikomat…</Loading>
}
