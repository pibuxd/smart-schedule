import { createFileRoute, Navigate } from '@tanstack/react-router'

import { payrollSearch } from '../features/manager/payroll-search'
import { Loading } from '../components/ui/status'
import { LoginScreen } from '../features/auth/LoginScreen'
import { useSession } from '../features/auth/session'

export const Route = createFileRoute('/logowanie')({
  validateSearch: payrollSearch,
  component: LoginPage,
})

function LoginPage() {
  // Asking who is logged in also sets the CSRF cookie the login form needs.
  const session = useSession()
  const search = Route.useSearch()
  const linked = search.firma !== undefined || search.miesiac !== undefined
  if (session.state === 'loading') return <Loading>Otwieram Grafikomat…</Loading>
  if (session.state === 'ready') return linked
    ? <Navigate to="/kierownik/godziny" search={search} replace />
    : <Navigate to="/" replace />
  return <LoginScreen stayAfterLogin={linked} />
}
