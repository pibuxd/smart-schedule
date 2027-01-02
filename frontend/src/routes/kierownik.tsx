import { useEffect } from 'react'
import { createFileRoute, Link, Navigate, Outlet, useMatch, useNavigate } from '@tanstack/react-router'

import { StaleNotice } from '../components/StaleNotice'
import { CLEAR_OF_FAB } from '../components/ui/bottom-bar'
import { Select } from '../components/ui/select'
import { ErrorState, Loading, Note } from '../components/ui/status'
import { Wordmark } from '../components/Wordmark'
import { LoginRedirect } from '../features/auth/LoginRedirect'
import { NewInvitations } from '../features/auth/NewInvitations'
import { ProfileNameForm } from '../features/auth/ProfileNameForm'
import { storeCompany, useSession } from '../features/auth/session'
import { SignOutFailed } from '../features/auth/SignOutButton'
import { useSignOut } from '../features/auth/sign-out'
import { AccessBanner } from '../features/manager/AccessBanner'
import { AssistantDrawerProvider } from '../features/manager/AssistantDrawer'
import { AgreementPrompt } from '../features/manager/CompanyAgreement'
import { isManagerRole, ManagerContext } from '../features/manager/ManagerContext'
import { ManagerAccount, ManagerMenuButton, ManagerTabs } from '../features/manager/ManagerMenu'
import { UndoProvider } from '../features/manager/Undo'
import { cn } from '../lib/cn'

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
              {/* On a phone the name of the chosen company gets the room, or it would be cut to a few letters. */}
              <Wordmark compact={me.companies.length > 1} />
            </Link>
            <div className="flex min-w-0 items-center gap-x-3 text-base text-ink-muted">
              <span className="hidden min-w-0 truncate lg:inline">{`${me.first_name} ${me.last_name}`.trim() || 'Twoje konto'}</span>
              {me.companies.length > 1 ? (
                <Select
                  label="Firma"
                  look="button"
                  className="max-w-56"
                  value={company.id}
                  options={me.companies.map((c) => ({ value: c.id, label: c.name }))}
                  onChange={(id) => {
                    // A company where the person only works has no panel: it opens on their own schedule.
                    if (!managed.some((c) => c.id === id)) {
                      storeCompany(id)
                      void navigate({ to: '/grafik' })
                    } else if (linked) void navigate({ to: '/kierownik/godziny', search: { firma: id, miesiac: report?.miesiac } })
                    else session.chooseCompany(id)
                  }}
                />
              ) : (
                <span className="min-w-0 truncate font-semibold text-ink">{company.name}</span>
              )}
              <ManagerAccount me={me} worksShifts={company.works_shifts ?? false} onSignOut={signOut.run} />
              <ManagerMenuButton
                me={me}
                companyId={company.id}
                companyName={company.name}
                worksShifts={company.works_shifts ?? false}
                onSignOut={signOut.run}
              />
            </div>
          </div>
          <ManagerTabs companyId={company.id} />
        </header>
        <SignOutFailed signOut={signOut} />
        <StaleNotice />
        {/* Room at the bottom, so the end of every screen can scroll clear of the tabs or the assistant's button. */}
        <main
          key={company.id}
          className={cn(
            'mx-auto grid max-w-(--wide) grid-cols-1 gap-6 px-4 pt-5 pb-[calc(var(--bottom-bar)+27px)] md:pb-24',
            CLEAR_OF_FAB,
          )}
        >
          {company.support && <Note>Jesteś tu jako zespół Grafikomatu, niewidoczny dla ludzi tej firmy.</Note>}
          <AccessBanner companyId={company.id} />
          <NewInvitations me={me} className="justify-self-start" />
          {me.first_name ? (
            // "Dostęp" has the agreement in a section of its own.
            !onAccess && <AgreementPrompt needed={company.agreement_needed ?? false} />
          ) : (
            <ProfileNameForm me={me} />
          )}
          <UndoProvider key={company.id}>
            <Outlet />
          </UndoProvider>
        </main>
      </AssistantDrawerProvider>
    </ManagerContext.Provider>
  )
}
