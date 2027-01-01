import { Link, Outlet } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'

import type { LocationOut } from '../../api/generated/model'
import { useLocationDetail } from '../../api/generated/tenancy/tenancy'
import { PageTitle } from '../../components/ui/heading'
import { ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { usePageTitle } from '../../lib/page-title'
import { useChatLocation } from './assistant-drawer'
import { OpenAssistantButton } from './AssistantDrawer'
import { FirstStepsStrip } from './FirstSteps'
import { useManager } from './ManagerContext'

const TABS = [
  { to: '/kierownik/lokal/$locationId/dyspozycje', label: 'Dyspozycje' },
  { to: '/kierownik/lokal/$locationId/grafik', label: 'Grafik' },
  { to: '/kierownik/lokal/$locationId/asystent', label: 'Ustalenia' },
  { to: '/kierownik/lokal/$locationId/pracownicy', label: 'Pracownicy' },
  { to: '/kierownik/lokal/$locationId/ustawienia', label: 'Ustawienia', more: ' lokalu' },
  { to: '/kierownik/lokal/$locationId/zasady', label: 'Zasady' },
] as const satisfies { to: string; label: string; more?: string }[]

/**
 * One location: its tabs, and "Asystent" in its header. The chat (this button, the one in the corner or a
 * phone's last tab) talks about this location while it is open, and the browser tab has its name.
 */
export function LocationLayout({ locationId }: { locationId: string }) {
  const { readOnly } = useManager()
  const location = useLocationDetail(locationId)
  const live = location.data && !(location.data.data as LocationOut).archived
  useChatLocation(live ? locationId : null)
  usePageTitle((location.data?.data as LocationOut | undefined)?.name)
  if (location.isPending) return <Loading>Wczytuję lokal…</Loading>
  if (failedToRead(location)) {
    return (
      <ErrorState onRetry={() => void location.refetch()}>
        {errorMessage(location.error, 'Nie udało się wczytać lokalu. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = location.data.data as LocationOut
  return (
    <div className="grid min-w-0 grid-cols-1 gap-5">
      <div className="grid gap-2 lg:flex lg:items-center lg:gap-5">
        <Link
          to="/kierownik"
          // On a phone "Lokale" at the bottom does the same.
          className="hidden min-h-(--touch) w-fit shrink-0 items-center gap-1.5 md:inline-flex font-semibold text-accent underline underline-offset-4"
        >
          <ArrowLeft aria-hidden="true" size={20} />
          Wszystkie lokale
        </Link>
        <div className="flex flex-1 flex-wrap items-center justify-between gap-x-3 gap-y-2">
          <div className="flex flex-wrap items-baseline gap-x-3">
            <PageTitle>{data.name}</PageTitle>
            {data.group_name && <span className="text-ink-muted">{data.group_name}</span>}
            {data.archived && <span className="font-semibold text-cannot">W archiwum</span>}
          </div>
          {!readOnly && !data.archived && (
            // On a phone the assistant is a tab at the bottom, which talks about this location too.
            <div className="hidden md:block">
              <OpenAssistantButton locationId={locationId} />
            </div>
          )}
        </div>
      </div>
      {/* Tabs drawn as buttons: grey words with a line under one of them read as a line of text on a phone, where
          they break into rows and nothing tints under a finger. The open one stays pressed in, as every chosen tile; a
          blue filling would say "the main button of this screen". */}
      <nav aria-label="Ekrany lokalu" className="flex min-w-0 flex-wrap gap-x-2 gap-y-2.5 pb-1">
        {TABS.map((tab) => (
          <Link
            key={tab.to}
            to={tab.to}
            params={{ locationId }}
            // Three in a row on a phone; with large text as many as fit, none narrower than its word.
            className="choice inline-flex min-w-fit flex-[1_0_30%] items-center justify-center px-1 text-sm sm:flex-none sm:px-3"
            activeProps={{ 'aria-current': 'page' }}
          >
            {tab.label}
            {/* On a phone the tabs are three in a row, with room for one word. */}
            {'more' in tab && <span className="whitespace-pre max-sm:sr-only">{tab.more}</span>}
          </Link>
        ))}
      </nav>
      {live && <FirstStepsStrip locationId={locationId} />}
      <Outlet />
    </div>
  )
}
