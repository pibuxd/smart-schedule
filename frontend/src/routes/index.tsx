import { createFileRoute, Navigate } from '@tanstack/react-router'

import { ErrorState, Loading } from '../components/ui/status'
import { useSession } from '../features/auth/session'
import { isManagerRole } from '../features/manager/ManagerContext'

export const Route = createFileRoute('/')({
  component: StartPage,
})

/** Sends the person where they need to be: login, invitations, the team's panel, or their schedule. */
function StartPage() {
  const session = useSession()
  if (session.state === 'loading') return <Loading>Otwieram Grafikomat…</Loading>
  if (session.state === 'logged-out') return <Navigate to="/logowanie" replace />
  if (session.state === 'error') {
    return (
      <main className="mx-auto max-w-(--column) px-4 py-10">
        <ErrorState onRetry={session.retry}>{session.message}</ErrorState>
      </main>
    )
  }
  // The Grafikomat team starts in its own panel (invitations to it still come first).
  if (session.me.support && session.me.pending_invitations === 0) return <Navigate to="/zespol" replace />
  if (session.me.pending_invitations > 0 || !session.company) return <Navigate to="/zaproszenia" replace />
  // The company chosen last time decides, as in the phone app; with none chosen, one the person manages comes first.
  const { chosen, me } = session
  const manages = chosen ? isManagerRole(chosen.role) : me.companies.some((c) => isManagerRole(c.role))
  return <Navigate to={manages ? '/kierownik' : '/grafik'} replace />
}
