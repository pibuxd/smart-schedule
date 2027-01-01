import { createFileRoute, Link, Navigate, Outlet, useNavigate } from '@tanstack/react-router'
import { Bell, CalendarCheck, CalendarDays } from 'lucide-react'

import { buttonLook, SMALL_BUTTON } from '../components/ui/button-look'
import { Select } from '../components/ui/select'
import { ErrorState, Loading } from '../components/ui/status'
import { TabBar, TabWords } from '../components/ui/tab-bar'
import { OPEN_TAB, TAB } from '../components/ui/tab-look'
import { EmployeeContext } from '../features/auth/EmployeeContext'
import { LoginRedirect } from '../features/auth/LoginRedirect'
import { EmployeeChatProvider, EmployeeChatTab } from '../features/availability/EmployeeChat'
import { MyDataButton } from '../features/auth/MyData'
import { NewInvitations } from '../features/auth/NewInvitations'
import { ProfileNameForm } from '../features/auth/ProfileNameForm'
import { storeCompany, useSession } from '../features/auth/session'
import { SignOutFailed } from '../features/auth/SignOutButton'
import { useSignOut } from '../features/auth/sign-out'
import { isManagerRole } from '../features/manager/ManagerContext'
import { useUnreadNotifications } from '../features/notifications/unread'

export const Route = createFileRoute('/_pracownik')({
  component: EmployeeLayout,
})

const TABS = [
  { to: '/grafik', label: 'Mój grafik', Icon: CalendarDays },
  { to: '/kiedy-moge', label: 'Kiedy mogę', Icon: CalendarCheck },
  { to: '/powiadomienia', label: 'Powiadomienia', Icon: Bell },
] as const

/**
 * The employee's screens with tabs: at the bottom on a phone (thumb reach), at the top on a computer. The assistant
 * is always one tap away: the last tab on a phone, the corner button on a computer (`EmployeeChatProvider`).
 */
function EmployeeLayout() {
  const session = useSession()
  const signOut = useSignOut()
  const navigate = useNavigate()

  if (session.state === 'loading') return <Loading>Otwieram Grafikomat…</Loading>
  if (session.state === 'logged-out') return <LoginRedirect />
  if (session.state === 'error') {
    return (
      <main className="mx-auto max-w-(--column) px-4 py-10">
        <ErrorState onRetry={session.retry}>{session.message}</ErrorState>
      </main>
    )
  }
  const { me, company } = session
  if (!company) return <Navigate to="/zaproszenia" replace />

  return (
    <EmployeeContext.Provider value={{ companyId: company.id, readOnly: company.read_only }}>
      <EmployeeChatProvider key={company.id} companyId={company.id} readOnly={company.read_only}>
        <div className="pb-(--bottom-bar)">
          <header className="mx-auto grid max-w-(--column) gap-3 px-4 pt-4">
            <div className="flex min-w-0 items-center justify-between gap-3 text-base text-ink-muted">
              <span className="min-w-0 truncate">
                {`${me.first_name} ${me.last_name}`.trim() || 'Twoje konto'}
                {me.companies.length === 1 && <span>, {company.name}</span>}
              </span>
              <span className="flex shrink-0 items-center gap-2">
                <MyDataButton me={me} className={SMALL_BUTTON} />
                <button type="button" onClick={signOut.run} className={SMALL_BUTTON}>
                  Wyloguj
                </button>
              </span>
            </div>
            <SignOutFailed signOut={signOut} />
            {me.companies.length > 1 && (
              <Select
                label="Firma"
                look="button"
                className="w-full"
                value={company.id}
                options={me.companies.map((c) => ({ value: c.id, label: c.name }))}
                onChange={(id) => {
                  // A company the person only manages has no schedule of theirs: it opens on its panel.
                  if (me.companies.some((c) => c.id === id && isManagerRole(c.role) && !c.works_shifts)) {
                    storeCompany(id)
                    void navigate({ to: '/kierownik' })
                  } else session.chooseCompany(id)
                }}
              />
            )}
            {isManagerRole(company.role) && (
              <Link
                to="/kierownik"
                className={buttonLook({ variant: 'secondary', size: 'normal' })}
              >
                Przejdź do panelu kierownika
              </Link>
            )}
            <NewInvitations me={me} />
          </header>
          <TabBar
            label="Ekrany"
            className="md:mx-auto md:mt-4 md:max-w-[calc(var(--column)-2rem)] md:grid-cols-3 md:rounded-lg md:border md:shadow-card"
          >
            {TABS.map(({ to, label, Icon }) => (
              <Link
                key={to}
                to={to}
                preload="render" // the other tabs' files are here before the internet is gone
                className={TAB}
                inactiveProps={{ className: 'text-ink-muted' }}
                activeProps={{ className: OPEN_TAB, 'aria-current': 'page' }}
              >
                <span className="relative">
                  <Icon aria-hidden="true" size={24} />
                  {to === '/powiadomienia' && <UnreadBadge companyId={company.id} />}
                </span>
                <TabWords>{label}</TabWords>
              </Link>
            ))}
            <EmployeeChatTab className="md:hidden" />
          </TabBar>
          <main key={company.id} className="mx-auto max-w-(--column) px-4 pt-4 pb-10">
            {!me.first_name && <ProfileNameForm me={me} />}
            <Outlet />
          </main>
        </div>
      </EmployeeChatProvider>
    </EmployeeContext.Provider>
  )
}

/** Number of new notifications on the bell (red-free: accent colour, plus the number itself). */
function UnreadBadge({ companyId }: { companyId: string }) {
  const unread = useUnreadNotifications(companyId)
  if (unread === 0) return null
  return (
    <span
      aria-label={`nowe: ${unread}`}
      className="absolute -top-1.5 -right-3 min-w-6 rounded-full bg-accent px-1.5 text-center text-sm leading-6 text-accent-ink"
    >
      {unread > 9 ? '9+' : unread}
    </span>
  )
}
