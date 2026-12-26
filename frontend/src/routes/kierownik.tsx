import { useEffect } from 'react'
import { createFileRoute, Link, Navigate, Outlet, useMatch, useNavigate } from '@tanstack/react-router'

import { StaleNotice } from '../components/StaleNotice'
import { ErrorState, Loading } from '../components/ui/status'
import { Wordmark } from '../components/Wordmark'
import { LoginRedirect } from '../features/auth/LoginRedirect'
import { ProfileNameForm } from '../features/auth/ProfileNameForm'
import { storeCompany, useSession } from '../features/auth/session'
import { SignOutFailed } from '../features/auth/SignOutButton'
import { useSignOut } from '../features/auth/sign-out'
import { AccessBanner } from '../features/manager/AccessBanner'
import { AssistantDrawerProvider } from '../features/manager/AssistantDrawer'
import { AgreementPrompt } from '../features/manager/CompanyAgreement'
import { isManagerRole, ManagerContext } from '../features/manager/ManagerContext'
import { ManagerAccount, ManagerMenuButton, ManagerTabs } from '../features/manager/ManagerMenu'

export const Route = createFileRoute('/kierownik')({
  component: ManagerLayout,
})

/**
 * The manager's panel: made for a computer first (wide tables), still usable on a phone. Its tabs are under the header,
 * on a phone at the bottom (`ManagerTabs`). The assistant's button sits in the bottom right corner of every screen, on a
 * phone it is the last tab (`AssistantDrawerProvider`).
 */
function ManagerLayout() {
  const session = useSession()
  const signOut = useSignOut()
  const report = useMatch({ from: '/kierownik/godziny', shouldThrow: false })?.search
  const onAccess = useMatch({ from: '/kierownik/dostep', shouldThrow: false }) !== undefined
  const linked = report?.firma !== undefined || report?.miesiac !== undefined
  const navigate = useNavigate()
  const validMonth = /^\d{4}-(0[1-9]|1[0-2])$/.test(report?.miesiac ?? '')
  const target = validMonth && session.state === 'ready'
    ? session.me.companies.find((c) => c.id === report?.firma && isManagerRole(c.role))
    : undefined
  const managed = session.state === 'ready' ? session.me.companies.filter((c) => isManagerRole(c.role)) : []
  const chosenHere = session.state === 'ready' ? managed.find((c) => c.id === session.company?.id) : undefined
  const company = linked ? target : (chosenHere ?? managed[0])
  // The company on screen is the chosen one from now on: "Mój grafik" and the next login open the same company.
  useEffect(() => {
    if (company && session.state === 'ready' && session.company?.id !== company.id) session.chooseCompany(company.id)
  }, [session, company])

  if (session.state === 'loading') return <Loading>Otwieram panel kierownika…</Loading>
  if (session.state === 'logged-out') {
    return linked ? <Navigate to="/logowanie" search={report} replace /> : <LoginRedirect />
  }
  if (session.state === 'error') {
    return (
      <main className="mx-auto max-w-(--column) px-4 py-10">
        <ErrorState onRetry={session.retry}>{session.message}</ErrorState>
      </main>
    )
  }
  const { me } = session
  if (linked && !target) {
    return <main className="mx-auto grid max-w-(--column) gap-3 px-4 py-10">
      <ErrorState>Nie można otworzyć wskazanego raportu. Sprawdź miesiąc i dostęp do firmy.</ErrorState>
      <Link to="/kierownik">Przejdź do panelu kierownika</Link>
    </main>
  }
  if (!company || !isManagerRole(company.role)) return <Navigate to="/grafik" replace />

  return (
    <ManagerContext.Provider
      value={{
        companyId: company.id,
        companyName: company.name,
        role: company.role,
        readOnly: company.read_only,
        support: company.support ?? false,
      }}
    >
      <AssistantDrawerProvider key={company.id}>
        <header className="border-b border-line bg-surface">
          <div className="mx-auto flex max-w-(--wide) items-center justify-between gap-x-4 px-4 py-2 md:pb-1">
            <Link to="/kierownik" className="shrink-0 text-ink no-underline">
              <Wordmark />
            </Link>
            <div className="flex min-w-0 items-center gap-x-3 text-base text-ink-muted">
              <span className="hidden min-w-0 truncate lg:inline">{`${me.first_name} ${me.last_name}`.trim() || 'Twoje konto'}</span>
              {me.companies.length > 1 ? (
                <select
                  aria-label="Firma"
                  className="min-h-(--touch) max-w-48 min-w-0 rounded-sm border-2 border-control bg-surface px-2 text-base"
                  value={company.id}
                  onChange={(event) => {
                    const id = event.target.value
                    // A company where the person only works has no panel: it opens on their own schedule.
                    if (!managed.some((c) => c.id === id)) {
                      storeCompany(id)
                      void navigate({ to: '/grafik' })
                    } else if (linked) void navigate({ to: '/kierownik/godziny', search: { firma: id, miesiac: report?.miesiac } })
                    else session.chooseCompany(id)
                  }}
                >
                  {me.companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="min-w-0 truncate font-semibold text-ink">{company.name}</span>
              )}
              <ManagerAccount me={me} onSignOut={signOut.run} />
              <ManagerMenuButton
                me={me}
                companyName={company.name}
                worksShifts={company.works_shifts ?? false}
                onSignOut={signOut.run}
              />
            </div>
          </div>
          <ManagerTabs companyId={company.id} worksShifts={company.works_shifts ?? false} />
        </header>
        <SignOutFailed signOut={signOut} />
        {company.support && (
          <p className="m-0 border-b border-line bg-accent-soft px-4 py-2 text-center text-ink">
            Jesteś tu jako zespół Grafikomatu, niewidoczny dla ludzi tej firmy.
          </p>
        )}
        <AccessBanner companyId={company.id} />
        <StaleNotice />
        {/* Room at the bottom, so the end of every screen can scroll clear of the tabs or the assistant's button. */}
        <main
          key={company.id}
          className="mx-auto grid max-w-(--wide) grid-cols-1 gap-6 px-4 pt-5 pb-[calc(92px+env(safe-area-inset-bottom))] md:pb-24"
        >
          {me.first_name ? (
            // "Dostęp" has the agreement in a section of its own.
            !onAccess && <AgreementPrompt needed={company.agreement_needed ?? false} />
          ) : (
            <ProfileNameForm me={me} />
          )}
          <Outlet />
        </main>
      </AssistantDrawerProvider>
    </ManagerContext.Provider>
  )
}
