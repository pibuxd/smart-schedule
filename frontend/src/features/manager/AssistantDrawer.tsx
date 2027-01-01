import { MessageCircle } from 'lucide-react'
import { useId, useMemo, useRef, useState, type ReactNode } from 'react'

import type { ManagerOverviewOut } from '../../api/generated/model'
import { useManagerOverview } from '../../api/generated/tenancy/tenancy'
import { AssistantFab } from '../../components/assistant/AssistantFab'
import { Button } from '../../components/ui/button'
import { Drawer } from '../../components/ui/drawer'
import { CardTitle } from '../../components/ui/heading'
import { Select } from '../../components/ui/select'
import { EmptyState, ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { AssistantPanel } from './Assistant'
import { AssistantDrawerContext, useAssistantDrawer, type OpenOptions, type PeriodOnScreen } from './assistant-drawer'
import { useManager } from './ManagerContext'
import { PANEL_TAB } from './panel-tab'

type Chat = OpenOptions & { visit: number }

/**
 * One assistant chat for the whole manager panel: the "Asystent" button in the bottom right corner (on a phone the
 * last tab at the bottom) opens it on every screen, and it slides in from the right over whatever is open, so the manager can agree a rule and watch
 * it land in the period's agreements without leaving the screen. The chat is about one location: the one that came on
 * screen last or was picked from the list above the chat (or the only one); with several and none chosen yet, the
 * manager picks one first.
 */
export function AssistantDrawerProvider({ children }: { children: ReactNode }) {
  const { readOnly } = useManager()
  const [open, setOpen] = useState(false)
  // The live location on screen, and the location the chat is about: the one that came on screen last, or the one
  // picked in the chat since.
  const [onScreen, setOnScreen] = useState<string | null>(null)
  const [chosen, setChosen] = useState<string | null>(null)
  const [period, setPeriod] = useState<PeriodOnScreen | null>(null)
  // A new draft or period remounts the chat (`visit`), so the prefilled text is never stale.
  const [chat, setChat] = useState<Chat>({ visit: 0 })
  // What was typed about each location and not sent: closing the drawer to look at the screen must not lose it.
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const opener = useRef<HTMLElement | null>(null)
  const api = useMemo(
    () => ({
      openChat: (options: OpenOptions = {}) => {
        const { locationId, text } = options
        opener.current = document.activeElement as HTMLElement | null
        if (locationId) setChosen(locationId)
        if (locationId && text) setDrafts((old) => ({ ...old, [locationId]: text }))
        setChat((old) =>
          options.text || options.periodId !== old.periodId || options.locationId !== old.locationId
            ? { ...options, visit: old.visit + 1 }
            : old,
        )
        setOpen(true)
      },
      showLocation: (locationId: string | null) => {
        setOnScreen(locationId)
        if (locationId) setChosen(locationId)
      },
      showPeriod: (shown: PeriodOnScreen | null) => {
        setPeriod(shown)
        // Another period came on screen: the one the chat was opened for no longer is what the manager means.
        if (shown) setChat((old) => (old.periodId && old.periodId !== shown.id ? { ...old, periodId: undefined } : old))
      },
    }),
    [],
  )
  const value = useMemo(() => ({ ...api, open }), [api, open])
  return (
    <AssistantDrawerContext.Provider value={value}>
      {/* On a wide screen the page moves aside, so the agreements stay visible next to the chat. */}
      <div className={cn('min-w-0', open ? 'xl:pr-(--chat-room) xl:[--chat-room:420px]' : !readOnly && '[--fab-room:72px]')}>{children}</div>
      {!readOnly && (
        // On a phone the button is a tab in the bar at the bottom (`AssistantTab`).
        <AssistantFab nameFrom="wide" hidden={open} className="hidden md:inline-flex" onClick={() => api.openChat()} />
      )}
      <Drawer
        open={open}
        onOpenChange={setOpen}
        opener={opener}
        title="Asystent"
        description="Ustal zasadę w rozmowie i zatwierdź ją."
      >
        <LocationChat
          onScreen={onScreen}
          period={period}
          chosen={chosen}
          onChoose={setChosen}
          chat={chat}
          drafts={drafts}
          onDraft={(locationId, text) => setDrafts((old) => ({ ...old, [locationId]: text }))}
        />
      </Drawer>
    </AssistantDrawerContext.Provider>
  )
}

/**
 * The chat of the chosen (or only) location. With several locations the list above the chat names its location, also
 * on a phone where it covers the page, and switches to another with one choice (docs/plan.md 95).
 */
function LocationChat({
  onScreen,
  period,
  chosen,
  onChoose,
  chat,
  drafts,
  onDraft,
}: {
  onScreen: string | null
  period: PeriodOnScreen | null
  chosen: string | null
  onChoose: (locationId: string) => void
  chat: Chat
  drafts: Record<string, string>
  onDraft: (locationId: string, text: string) => void
}) {
  const { companyId } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const live = (overview.data?.data as ManagerOverviewOut | undefined)?.locations
  const listId = useId()
  const chatAbout = (locationId: string) => {
    // A period belongs to the location it was opened for, or to the one on screen.
    const asked = !chat.locationId || chat.locationId === locationId ? chat.periodId : undefined
    const shown = locationId === onScreen ? period : null
    return (
      <>
        {live && live.length > 1 && (
          <div className="flex shrink-0 items-center gap-3 border-b border-grid px-4 py-2 text-sm">
            <label htmlFor={listId} className="shrink-0 font-semibold">
              Lokal
            </label>
            <Select
              id={listId}
              look="button"
              className="min-w-0 flex-1"
              value={locationId}
              onChange={onChoose}
              options={live.map((location) => ({ value: location.id, label: location.name }))}
            />
          </div>
        )}
        <AssistantPanel
          key={`${locationId}:${chat.visit}`}
          locationId={locationId}
          periodId={asked ?? (shown?.takesAgreements ? shown.id : undefined)}
          screenPeriodId={shown?.id}
          initialText={drafts[locationId]}
          onText={(text) => onDraft(locationId, text)}
        />
      </>
    )
  }
  // Until the list arrives, a location opened by name is trusted; then it must still be live.
  const current = live
    ? (live.find((location) => location.id === chosen) ?? (live.length === 1 ? live[0] : undefined))
    : undefined
  const locationId = live ? current?.id : (chosen ?? onScreen)
  if (locationId) return chatAbout(locationId)
  if (failedToRead(overview)) {
    return (
      <div className="p-4">
        <ErrorState onRetry={() => void overview.refetch()}>
          {errorMessage(overview.error, 'Nie udało się wczytać lokali. Sprawdź internet i spróbuj jeszcze raz.')}
        </ErrorState>
      </div>
    )
  }
  if (!live) return <Loading>Wczytuję lokale…</Loading>
  if (live.length === 0) {
    return (
      <div className="p-4">
        <EmptyState title="Nie masz jeszcze lokalu">Asystent pomaga w grafiku lokalu. Dodaj lokal na ekranie „Lokale”.</EmptyState>
      </div>
    )
  }
  return (
    <div className="grid content-start gap-3 overflow-y-auto p-4">
      <CardTitle as="h3">O którym lokalu chcesz rozmawiać?</CardTitle>
      <ul className="m-0 grid list-none gap-2 p-0">
        {live.map((location) => (
          <li key={location.id}>
            <Button variant="secondary" size="normal" wide className="justify-start text-left" onClick={() => onChoose(location.id)}>
              {location.name}
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** The assistant as the last tab of the bar at the bottom of a phone, where a round button would cover the page. */
export function AssistantTab() {
  const { readOnly } = useManager()
  const drawer = useAssistantDrawer()
  if (readOnly || !drawer) return null
  return (
    <button type="button" onClick={() => drawer.openChat()} className={cn(PANEL_TAB, 'text-ink-muted md:hidden')}>
      <MessageCircle aria-hidden="true" size={24} />
      Asystent
    </button>
  )
}

/** A button that slides the chat in for one location and period ("Ustal w rozmowie"); nothing outside the panel. */
export function OpenAssistantButton({
  locationId,
  periodId,
  children = 'Asystent',
  variant = 'secondary',
}: {
  locationId?: string
  periodId?: string
  children?: ReactNode
  variant?: 'primary' | 'secondary'
}) {
  const drawer = useAssistantDrawer()
  if (!drawer) return null
  return (
    <Button variant={variant} size="normal" onClick={() => drawer.openChat({ locationId, periodId })}>
      <MessageCircle aria-hidden="true" size={20} />
      {children}
    </Button>
  )
}
