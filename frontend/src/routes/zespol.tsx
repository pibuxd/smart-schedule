import { createFileRoute, Link, Navigate, Outlet, useNavigate } from '@tanstack/react-router'

import { StaleNotice } from '../components/StaleNotice'
import { ErrorState, Loading } from '../components/ui/status'
import { Wordmark } from '../components/Wordmark'
import { cn } from '../lib/cn'
import { LoginRedirect } from '../features/auth/LoginRedirect'
import { MyDataButton } from '../features/auth/MyData'
import { useSession } from '../features/auth/session'
import { SignOutFailed } from '../features/auth/SignOutButton'
import { useSignOut } from '../features/auth/sign-out'
import { type CompanyPlace, TeamContext } from '../features/team/TeamContext'

const MENU_LINK =
  'inline-flex min-h-(--touch) shrink-0 items-center gap-1.5 rounded-sm px-2 font-semibold text-accent underline underline-offset-4 hover:bg-accent-soft'

export const Route = createFileRoute('/zespol')({
  component: TeamLayout,
})

/**
 * "Panel zespołu": only for the Grafikomat team's accounts (`MeOut.support`). Every company in one list, how far
 * its setup has got and its access; each step opens that company in the manager's panel.
 */
function TeamLayout() {
  const session = useSession()
  const signOut = useSignOut()
  const navigate = useNavigate()

  if (session.state === 'loading') return <Loading>Otwieram panel zespołu…</Loading>
  if (session.state === 'logged-out') return <LoginRedirect />
  if (session.state === 'error') {
    return (
      <main className="mx-auto max-w-(--column) px-4 py-10">
        <ErrorState onRetry={session.retry}>{session.message}</ErrorState>
      </main>
    )
  }
  const { me } = session
  if (!me.support) return <Navigate to="/" replace />

  const openCompany = (companyId: string, place: CompanyPlace = { to: '/kierownik' }) => {
    session.chooseCompany(companyId)
    if ('locationId' in place) void navigate({ to: place.to, params: { locationId: place.locationId } })
    else void navigate({ to: place.to })
  }

  return (
    <TeamContext.Provider value={{ openCompany }}>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-(--wide) flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2">
          <div className="flex items-center gap-3">
            <Link to="/zespol" className="text-ink no-underline">
              <Wordmark />
            </Link>
            <span className="font-semibold text-ink-muted">Panel zespołu</span>
          </div>
          <nav aria-label="Menu zespołu" className="flex flex-wrap gap-x-1 text-base">
            <Link to="/zespol" activeOptions={{ exact: true }} className={MENU_LINK}>
              Firmy
            </Link>
            <MyDataButton me={me} className={cn(MENU_LINK, 'cursor-pointer')} />
            <button type="button" onClick={signOut.run} className={cn(MENU_LINK, 'cursor-pointer')}>
              Wyloguj
            </button>
          </nav>
        </div>
      </header>
      <SignOutFailed signOut={signOut} />
      <StaleNotice />
      <main className="mx-auto grid max-w-(--wide) grid-cols-1 gap-6 px-4 pt-5 pb-12">
        <Outlet />
      </main>
    </TeamContext.Provider>
  )
}
