import { Link, useLocation } from '@tanstack/react-router'
import {
  ArchiveRestore,
  ArrowLeftRight,
  Bell,
  CalendarDays,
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
import { Sheet } from '../../components/ui/sheet'
import { cn } from '../../lib/cn'
import { MyDataSheet } from '../auth/MyData'
import { useUnreadNotifications } from '../notifications/unread'
import { AssistantTab } from './AssistantDrawer'
import { PANEL_TAB } from './panel-tab'
import { useWaitingClaims } from './waiting-claims'
import { useWaitingHours } from './waiting-hours'
import { useWaitingLeaves } from './waiting-leaves'

/**
 * The tabs of the manager's panel, with the open one marked: a row under the header on a computer; on a phone a bar at
 * the bottom, as in the employee's screens and the app, with the assistant last. The less used places are in "Menu"
 * there (`ManagerMenuButton`).
 */
export function ManagerTabs({ companyId, worksShifts }: { companyId: string; worksShifts: boolean }) {
  const claims = useWaitingClaims(companyId)
  const hours = useWaitingHours(companyId)
  const leaves = useWaitingLeaves(companyId)
  const unread = useUnreadNotifications(companyId)
  const path = useLocation({ select: (location) => location.pathname })
  const inLocation = /^\/kierownik\/(lokal|grupa)\//.test(path)
  return (
    <nav
      aria-label="Menu kierownika"
      className={
        'fixed inset-x-0 bottom-0 z-30 flex border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] ' +
        'md:static md:mx-auto md:max-w-(--wide) md:flex-wrap md:gap-x-1 md:border-t-0 md:px-2 lg:px-1.5 ' +
        // A phone lying on its side has no room for a fixed bar: the tabs stay at the top of the page.
        '[@media(max-height:500px)]:static'
      }
    >
      <Tab to="/kierownik" exact current={inLocation} label="Lokale" Icon={Store} />
      <Tab to="/kierownik/pracownicy" label="Pracownicy" Icon={Users} className="hidden md:flex" />
      <Tab
        to="/kierownik/oddane-zmiany"
        label="Oddane zmiany"
        Icon={ArrowLeftRight}
        count={claims}
        countLabel="czeka"
        // Two lines on the narrowest phones, so the words of the tabs do not touch.
        className="max-[359px]:max-w-15"
      />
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
      <Tab to="/kierownik/usuniete" label="Usunięte" Icon={ArchiveRestore} className="hidden md:flex" />
      <Tab to="/kierownik/historia" label="Historia zmian" Icon={History} className="hidden md:flex" />
      <Tab to="/kierownik/dostep" label="Dostęp" Icon={KeyRound} className="hidden md:flex" />
      {worksShifts && <Tab to="/grafik" label="Mój grafik" Icon={CalendarDays} className="hidden md:flex" />}
      <AssistantTab />
    </nav>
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
  const open = 'text-accent before:bg-accent md:bg-accent-soft'
  return (
    <Link
      to={to}
      activeOptions={{ exact }}
      aria-current={current ? 'true' : undefined}
      className={cn(PANEL_TAB, className)}
      activeProps={{ className: open }}
      inactiveProps={{ className: current ? open : 'text-ink-muted md:hover:bg-paper md:hover:text-ink' }}
    >
      <Icon aria-hidden="true" className="size-6.5 md:hidden lg:block lg:size-5" />
      <span>{label}</span>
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

/** The person's own things at the end of the header on a computer. */
export function ManagerAccount({ me, onSignOut }: Pick<AccountProps, 'me' | 'onSignOut'>) {
  const [data, setData] = useState(false)
  return (
    <div className="hidden shrink-0 items-center gap-2 md:flex">
      {me.support && (
        <Link to="/zespol" className={SMALL_BUTTON}>
          Panel zespołu
        </Link>
      )}
      <button type="button" onClick={() => setData(true)} className={SMALL_BUTTON}>
        <UserRound aria-hidden="true" size={18} />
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
        <Menu aria-hidden="true" size={18} />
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
          <Link to="/kierownik/usuniete" onClick={close} className={row}>
            <ArchiveRestore aria-hidden="true" size={20} />
            Usunięte
          </Link>
          <Link to="/kierownik/historia" onClick={close} className={row}>
            <History aria-hidden="true" size={20} />
            Historia zmian
          </Link>
          <Link to="/kierownik/dostep" onClick={close} className={row}>
            <KeyRound aria-hidden="true" size={20} />
            Dostęp
          </Link>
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
