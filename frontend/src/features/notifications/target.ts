import type { NotificationOut } from '../../api/generated/model'

/** The screen a notification is about, as a link and the words of its one button. */
export type Target = { to: string; search: Record<string, string>; label: string }

/** Notifications about a shift that is (still) mine. After "Jedna zmiana mniej" there is only the schedule to see. */
const ONE_SHIFT = new Set([
  'claim_approved',
  'claim_taken',
  'offer_claimed',
  'offer_closed',
  'offer_expired',
  'offer_opened_for_you',
  'shift_assigned',
  'hours_approved',
  'hours_rejected',
  'hours_set',
])

/** The manager's screens by the end of their address. */
const MANAGER_SCREENS: Record<string, string> = {
  kierownik: 'Lokale',
  grafik: 'Grafik',
  dyspozycje: 'Dyspozycje',
  pracownicy: 'Pracownicy',
  'oddane-zmiany': 'Oddane zmiany',
  urlopy: 'Urlopy',
  godziny: 'Godziny',
  historia: 'Historia zmian',
}

/**
 * Where the button under a notification leads: the server's `path`, the same that a tap on the push opens, so "Zmiana do
 * wzięcia" opens on that very shift. The button says what opens. Null when there is nothing to open.
 */
export function targetOf({ path, kind }: Pick<NotificationOut, 'path' | 'kind'>): Target | null {
  if (!path) return null
  const { pathname, searchParams } = new URL(path, window.location.origin)
  const target = (label: string): Target => ({ to: pathname, search: Object.fromEntries(searchParams), label })
  if (pathname === '/grafik') {
    const one = searchParams.has('oferta') || (searchParams.has('dzien') && ONE_SHIFT.has(kind))
    return target(one ? 'Zobacz tę zmianę' : 'Zobacz „Mój grafik”')
  }
  if (pathname === '/kiedy-moge') {
    // The manager has marked the days or decided about leave: there is something to look at, nothing to mark.
    return target(kind === 'availability_requested' ? 'Zaznacz, kiedy możesz' : 'Zobacz „Kiedy mogę”')
  }
  const screen = MANAGER_SCREENS[pathname.split('/').pop() ?? '']
  return target(screen ? `Otwórz „${screen}”` : 'Zobacz')
}
