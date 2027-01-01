import { createFileRoute, Link, Navigate, Outlet, useLocation, useNavigate } from '@tanstack/react-router'
import { Bell, CalendarCheck, CalendarDays } from 'lucide-react'

import type { MeOut, MyCompanyOut } from '../api/generated/model'
import { buttonLook, SMALL_BUTTON } from '../components/ui/button-look'
import { PageTitle } from '../components/ui/heading'
import { Select } from '../components/ui/select'
import { ErrorState, Loading } from '../components/ui/status'
import { TabBar, TabWords } from '../components/ui/tab-bar'
import { OPEN_TAB, TAB } from '../components/ui/tab-look'
import { EmployeeContext } from '../features/auth/EmployeeContext'
import { LoginRedirect } from '../features/auth/LoginRedirect'
import { EmployeeChatProvider, EmployeeChatTab } from '../features/availability/EmployeeChat'
import { MyAccountButton } from '../features/auth/MyData'
import { NewInvitations } from '../features/auth/NewInvitations'
import { ProfileNameForm } from '../features/auth/ProfileNameForm'
import { storeCompany, useSession } from '../features/auth/session'
import { isManagerRole } from '../features/manager/ManagerContext'
import { useUnreadNotifications } from '../features/notifications/unread'
import { cn } from '../lib/cn'
import { usePageTitle } from '../lib/page-title'

export const Route = createFileRoute('/_pracownik')({
  component: EmployeeLayout,
})

/** A tab and its screen have one name. */
const TABS = [
  { to: '/grafik', title: 'Mój grafik', Icon: CalendarDays },
  { to: '/kiedy-moge', title: 'Kiedy mogę', Icon: CalendarCheck },
  { to: '/powiadomienia', title: 'Powiadomienia', Icon: Bell },
] as const

/**
 * The employee's screens with tabs: at the bottom on a phone (thumb reach), at the top on a computer. The assistant
 * is always one tap away: the last tab on a phone, the corner button on a computer (`EmployeeChatProvider`).
 */
function EmployeeLayout() {
  const session = useSession()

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
          <TabBar
            label="Ekrany"
            className="md:mx-auto md:mt-4 md:max-w-[calc(var(--column)-2rem)] md:grid-cols-3 md:rounded-lg md:border md:shadow-card"
          >
            {TABS.map(({ to, title, Icon }) => (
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
                <TabWords>{title}</TabWords>
              </Link>
            ))}
            <EmployeeChatTab className="md:hidden" />
          </TabBar>
          <Header me={me} company={company} chooseCompany={session.chooseCompany} />
          <main key={company.id} className="mx-auto max-w-(--column) px-4 pt-4 pb-10">
            {!me.first_name && (
              <div className="mb-5">
                <ProfileNameForm me={me} />
              </div>
            )}
            <Outlet />
          </main>
        </div>
      </EmployeeChatProvider>
    </EmployeeContext.Provider>
  )
}

/**
 * The title of the open screen and "Twoje dane", which also says who is logged in and holds "Wyloguj"; under them only
 * what some people have: a choice of companies, the way to the manager's panel, new invitations.
 */
function Header({
  me,
  company,
  chooseCompany,
}: {
  me: MeOut
  company: MyCompanyOut
  chooseCompany: (id: string) => void
}) {
  const navigate = useNavigate()
  const path = useLocation({ select: (location) => location.pathname })
  const title = TABS.find((tab) => path.startsWith(tab.to))?.title
  usePageTitle(title, useUnreadNotifications(company.id))
  return (
    <header className="mx-auto grid max-w-(--column) gap-3 px-4 pt-4">
      {/* A title of two words wraps beside the button; only when its longest word does not fit does the button go under it. */}
      <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-3">
        <PageTitle className="min-w-min flex-1">{title}</PageTitle>
        <MyAccountButton me={me} company={company.name} className={SMALL_BUTTON} />
      </div>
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
            } else chooseCompany(id)
          }}
        />
      )}
      {isManagerRole(company.role) && (
        <Link to="/kierownik" className={cn(buttonLook({ variant: 'secondary', size: 'normal' }), 'text-center')}>
          Przejdź do panelu kierownika
        </Link>
      )}
      <NewInvitations me={me} />
    </header>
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
