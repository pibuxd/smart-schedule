import * as Popover from '@radix-ui/react-popover'
import { Link, useLocation } from '@tanstack/react-router'
import {
  ArchiveRestore,
  ArrowLeftRight,
  Bell,
  CalendarDays,
  ChevronDown,
  Clock,
  History,
  KeyRound,
  LogOut,
  Menu,
  Palmtree,
  Store,
  UserRound,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'

import type { MeOut } from '../../api/generated/model'
import { buttonLook, SMALL_BUTTON } from '../../components/ui/button-look'
import { POPUP } from '../../components/ui/opener-look'
import { Sheet } from '../../components/ui/sheet'
import { TabBar, TabWords } from '../../components/ui/tab-bar'
import { cn } from '../../lib/cn'
import { MyDataSheet } from '../auth/MyData'
import { useUnreadNotifications } from '../notifications/unread'
import { AssistantTab } from './AssistantDrawer'
import { CLOSED_PANEL_TAB, OPEN_PANEL_TAB, PANEL_ICON, PANEL_TAB } from './panel-tab'
import { useWaitingClaims } from './waiting-claims'
import { useWaitingHours } from './waiting-hours'
import { useWaitingLeaves } from './waiting-leaves'

/** What is opened a few times a year: under "Więcej" on a computer, in "Menu" on a phone. */
const RARE: { to: string; label: string; Icon: LucideIcon }[] = [
  { to: '/kierownik/usuniete', label: 'Usunięte', Icon: ArchiveRestore },
  { to: '/kierownik/historia', label: 'Historia zmian', Icon: History },
  { to: '/kierownik/dostep', label: 'Dostęp', Icon: KeyRound },
]

/**
 * The tabs of the manager's panel, with the open one marked: one row under the header on a computer, with the less used
 * places under "Więcej"; on a phone a bar at the bottom, as in the employee's screens and the app, with the assistant
 * last and the rest in "Menu" (`ManagerMenuButton`).
 */
export function ManagerTabs({ companyId }: { companyId: string }) {
  const claims = useWaitingClaims(companyId)
  const hours = useWaitingHours(companyId)
  const leaves = useWaitingLeaves(companyId)
  const unread = useUnreadNotifications(companyId)
  const path = useLocation({ select: (location) => location.pathname })
  const inLocation = /^\/kierownik\/(lokal|grupa)\//.test(path)
  return (
    <TabBar
      label="Menu kierownika"
      className="@container md:mx-auto md:flex md:max-w-(--wide) md:gap-x-1 md:border-t-0 md:px-1.5"
    >
      <Tab to="/kierownik" exact current={inLocation} label="Lokale" Icon={Store} />
      <Tab to="/kierownik/pracownicy" label="Pracownicy" Icon={Users} className="hidden md:flex" />
      <Tab to="/kierownik/oddane-zmiany" label="Oddane zmiany" Icon={ArrowLeftRight} count={claims} countLabel="czeka" />
      <Tab
        to="/kierownik/urlopy"
        label="Urlopy"
        Icon={Palmtree}
        count={leaves}
        countLabel="czeka"
        className="hidden md:flex"
      />
      <Tab to="/kierownik/godziny" label="Godziny" Icon={Clock} count={hours} countLabel="czeka" />
      <Tab to="/kierownik/powiadomienia" label="Powiadomienia" Icon={Bell} count={unread} countLabel="nowe" />
      <More inside={RARE.some((place) => path.startsWith(place.to))} />
      <AssistantTab />
    </TabBar>
  )
}

/** "Więcej": the last tab on a computer. Marked as open while one of its screens is (`inside`). */
function More({ inside }: { inside: boolean }) {
  const [open, setOpen] = useState(false)
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger
        aria-current={inside ? 'true' : undefined}
        className={cn(PANEL_TAB, 'hidden md:flex', inside ? OPEN_PANEL_TAB : CLOSED_PANEL_TAB)}
      >
        Więcej
        <ChevronDown aria-hidden="true" size={20} className={cn('fill-none!', open && 'rotate-180')} />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          aria-label="Więcej"
          align="end"
          sideOffset={4}
          collisionPadding={8}
          className={cn(POPUP, 'grid min-w-56 p-1 outline-none')}
        >
          {RARE.map(({ to, label, Icon }) => (
            <Link
              key={to}
              to={to}
              onClick={() => setOpen(false)}
              className="flex min-h-(--touch) items-center gap-2.5 rounded-sm px-3 font-semibold no-underline hover:bg-paper"
              activeProps={{ className: 'bg-accent-soft text-accent' }}
              inactiveProps={{ className: 'text-ink' }}
            >
              <Icon aria-hidden="true" size={20} className="shrink-0" />
              {label}
            </Link>
          ))}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}

function Tab({
  to,
  exact = false,
  current = false,
  label,
  Icon,
  count = 0,
  countLabel,
  className,
}: {
  to: string
  exact?: boolean
  /** A screen inside this tab is open (one location, under "Lokale"). */
  current?: boolean
  label: string
  Icon: LucideIcon
  count?: number
  countLabel?: string
  className?: string
}) {
  return (
    <Link
      to={to}
      activeOptions={{ exact }}
      aria-current={current ? 'true' : undefined}
      className={cn(PANEL_TAB, className)}
      activeProps={{ className: OPEN_PANEL_TAB }}
      inactiveProps={{ className: current ? OPEN_PANEL_TAB : CLOSED_PANEL_TAB }}
    >
      <Icon aria-hidden="true" size={24} className={PANEL_ICON} />
      <TabWords>{label}</TabWords>
      {count > 0 && (
        <span
          aria-label={`${countLabel}: ${count}`}
          className="absolute top-0.5 left-[calc(50%+5px)] min-w-5.5 rounded-full bg-accent px-1.5 text-center text-xs leading-5.5 text-accent-ink md:static"
        >
          {count > 9 ? '9+' : count}
        </span>
      )}
    </Link>
  )
}

type AccountProps = { me: MeOut; companyId: string; companyName: string; worksShifts: boolean; onSignOut: () => void }

/** The person's own things at the end of the header on a computer: "Mój grafik" leaves the panel, so it is no tab. */
export function ManagerAccount({ me, worksShifts, onSignOut }: Pick<AccountProps, 'me' | 'worksShifts' | 'onSignOut'>) {
  const [data, setData] = useState(false)
  return (
    <div className="hidden shrink-0 items-center gap-2 md:flex">
      {me.support && (
        <Link to="/zespol" className={SMALL_BUTTON}>
          Panel zespołu
        </Link>
      )}
      {worksShifts && (
        <Link to="/grafik" className={SMALL_BUTTON}>
          <CalendarDays aria-hidden="true" size={20} />
          Mój grafik
        </Link>
      )}
      <button type="button" onClick={() => setData(true)} className={SMALL_BUTTON}>
        <UserRound aria-hidden="true" size={20} />
        Twoje dane
      </button>
      <button type="button" onClick={onSignOut} className={SMALL_BUTTON}>
        Wyloguj
      </button>
      <MyDataSheet me={me} open={data} onOpenChange={setData} />
    </div>
  )
}

/** How many things wait, in a button. */
function WaitingCount({ count }: { count: number }) {
  if (count === 0) return null
  return (
    <span aria-label={`czeka: ${count}`} className="min-w-5.5 rounded-full bg-accent px-1.5 text-center text-xs leading-5.5 text-accent-ink">
      {count > 9 ? '9+' : count}
    </span>
  )
}

/** "Menu" at the top of a phone: what has no room in the bar at the bottom. */
export function ManagerMenuButton({ me, companyId, companyName, worksShifts, onSignOut }: AccountProps) {
  const [open, setOpen] = useState(false)
  const [data, setData] = useState(false)
  const leaves = useWaitingLeaves(companyId)
  const close = () => setOpen(false)
  const row = cn(buttonLook({ variant: 'quiet', wide: true }), 'justify-start gap-3 no-underline')
  return (
    <div className="md:hidden">
      <button type="button" onClick={() => setOpen(true)} className={SMALL_BUTTON}>
        <Menu aria-hidden="true" size={20} />
        Menu
        <WaitingCount count={leaves} />
      </button>
      <Sheet
        open={open}
        onOpenChange={setOpen}
        title="Menu"
        description={[`${me.first_name} ${me.last_name}`.trim(), companyName].filter(Boolean).join(', ')}
      >
        <div className="grid gap-3">
          <Link to="/kierownik/pracownicy" onClick={close} className={row}>
            <Users aria-hidden="true" size={20} />
            Pracownicy
          </Link>
          <Link to="/kierownik/urlopy" onClick={close} className={row}>
            <Palmtree aria-hidden="true" size={20} />
            Urlopy
            <WaitingCount count={leaves} />
          </Link>
          {worksShifts && (
            <Link to="/grafik" onClick={close} className={row}>
              <CalendarDays aria-hidden="true" size={20} />
              Mój grafik
            </Link>
          )}
          {RARE.map(({ to, label, Icon }) => (
            <Link key={to} to={to} onClick={close} className={row}>
              <Icon aria-hidden="true" size={20} />
              {label}
            </Link>
          ))}
          {me.support && (
            <Link to="/zespol" onClick={close} className={row}>
              <Store aria-hidden="true" size={20} />
              Panel zespołu
            </Link>
          )}
          <button
            type="button"
            onClick={() => {
              close()
              setData(true)
            }}
            className={row}
          >
            <UserRound aria-hidden="true" size={20} />
            Twoje dane
          </button>
          <button
            type="button"
            onClick={() => {
              close()
              onSignOut()
            }}
            className={row}
          >
            <LogOut aria-hidden="true" size={20} />
            Wyloguj
          </button>
        </div>
      </Sheet>
      <MyDataSheet me={me} open={data} onOpenChange={setData} />
    </div>
  )
}
