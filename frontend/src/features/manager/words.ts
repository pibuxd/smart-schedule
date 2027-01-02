import type { PeriodOut, SubscriptionOut, VersionShiftOut } from '../../api/generated/model'
import type { TagTone } from '../../components/ui/tag'
import { dayAndMonth, parseDate, periodName, periodWords, toIsoDate, weekdayShort } from '../../lib/dates'

export const PERIOD_STATUS: Record<string, string> = {
  collecting: 'Zbieranie dyspozycji',
  draft: 'Szkic grafiku',
  published: 'Grafik opublikowany',
}

/** The one tag of a published schedule with a newer draft, which alone would read "opublikowany" and "szkic" at once. */
export const CORRECTION_WAITS = 'Poprawki czekają na publikację'
/** What the crew sees meanwhile, on "Lokale" and on "Grafik". */
export const SEEN_MEANWHILE = 'Pracownicy widzą na razie wersję bez poprawek.'

export const correctionWaits = (period: Pick<PeriodOut, 'status' | 'latest_version_status'>) =>
  period.status === 'published' && period.latest_version_status === 'draft'

/** The tone of a schedule's tag, the same on every screen: until it is out it waits for somebody. */
export const STATUS_TONE: Record<string, TagTone> = { collecting: 'wait', draft: 'wait', published: 'done' }

/** A period's one tag. */
export const periodTag = (period: Pick<PeriodOut, 'status' | 'latest_version_status'>): { words: string; tone: TagTone } =>
  correctionWaits(period)
    ? { words: CORRECTION_WAITS, tone: 'wait' }
    : { words: PERIOD_STATUS[period.status], tone: STATUS_TONE[period.status] }

/** Periods in a list to choose from, the newest first: "luty 2027 (szkic grafiku)". */
export const periodOptions = (periods: PeriodOut[]) =>
  [...periods]
    .sort((a, b) => b.start.localeCompare(a.start))
    .map((p) => ({
      value: p.id,
      label: `${periodName(p.start, p.end)} (${periodTag(p).words.toLowerCase()})`,
    }))

/** "w grudniu" or "1–7 grudnia" with a capital letter for headings: "Grudzień" reads worse than "Okres: w grudniu". */
export function periodTitle(start: string, end: string): string {
  return periodWords(start, end)
}

/** "pt 27 listopada" */
export function shortDay(iso: string): string {
  const day = parseDate(iso)
  return `${weekdayShort(day)} ${dayAndMonth(day)}`
}

/** "1.12, 14:05": when a version was made or a shift changed hands. */
export const dateTimeText = (iso: string) =>
  new Date(iso).toLocaleString('pl-PL', { day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit' })

/** Days from today to the deadline: negative when it has passed. */
export function daysUntil(iso: string, today: Date = new Date()): number {
  return Math.round((parseDate(iso).getTime() - parseDate(toIsoDate(today)).getTime()) / 86_400_000)
}

/** "termin minął 2 dni temu", "termin: dziś", "termin za 5 dni" */
export function deadlineWords(iso: string, today: Date = new Date()): string {
  const days = daysUntil(iso, today)
  if (days === 0) return 'termin mija dziś'
  if (days === 1) return 'termin mija jutro'
  if (days > 1) return `do terminu ${days} dni`
  if (days === -1) return 'termin minął wczoraj'
  return `termin minął ${-days} dni temu`
}

/** "Anna Wróbel, Marek Zając, Ola Lis i 4 inne osoby"; `others`: what the rest is called when the names are not people's. */
export function namesList(names: string[], shown = 3, others: [string, string, string] = ['inna osoba', 'inne osoby', 'innych osób']): string {
  if (names.length <= shown) return names.join(', ')
  return `${names.slice(0, shown).join(', ')} i ${countWords(names.length - shown, others)}`
}

/** The form that goes with a number (1, 2–4 except 12–14, the rest): `formFor(3, ['widzi', 'widzą', 'widzi'])` is "widzą". */
export function formFor(n: number, [one, few, many]: [string, string, string]): string {
  if (n === 1) return one
  const last = n % 10
  const teen = n % 100 >= 12 && n % 100 <= 14
  return last >= 2 && last <= 4 && !teen ? few : many
}

/** Polish count: `countWords(3, ['prośba', 'prośby', 'próśb'])` is "3 prośby". */
export function countWords(n: number, forms: [string, string, string]): string {
  return `${n} ${formFor(n, forms)}`
}

/** 1 osoba, 2 osoby, 5 osób */
export function people(n: number): string {
  return countWords(n, ['osoba', 'osoby', 'osób'])
}

/** Experience levels set by the manager; the employee never sees them. */
export const EXPERIENCE: Record<1 | 2 | 3, { label: string; hint: string; tone: TagTone }> = {
  1: { label: 'Początkujący', hint: 'Dopiero się uczy, nie powinien zostawać sam z innymi nowymi.', tone: 'wait' },
  2: { label: 'Samodzielny', hint: 'Radzi sobie sam, ale nie prowadzi nowych.', tone: 'fact' },
  3: { label: 'Doświadczony', hint: 'Może pilnować początkujących na zmianie.', tone: 'done' },
}

/** "1 zmiana", "3 zmiany", "5 zmian" */
export function shifts(n: number): string {
  if (n === 1) return '1 zmiana'
  const last = n % 10
  const teen = n % 100 >= 12 && n % 100 <= 14
  return `${n} ${last >= 2 && last <= 4 && !teen ? 'zmiany' : 'zmian'}`
}

/** "1 zmiana bez obsady", "3 zmiany bez obsady" */
export const holesWords = (n: number) => `${shifts(n)} bez obsady`

/** "Okres próbny: zostało 9 dni" */
export function statusWords(data: Pick<SubscriptionOut, 'read_only' | 'trial' | 'days_left'>): string {
  if (data.read_only) return 'Tylko do oglądania'
  if (data.trial) return `Okres próbny: ${daysWords(data.days_left)}`
  return `Dostęp aktywny: ${daysWords(data.days_left)}`
}

/** "został 1 dzień", "zostały 2 dni", "zostało 5 dni" */
function daysWords(days: number): string {
  if (days === 1) return 'został 1 dzień'
  const last = days % 10
  const teen = days % 100 >= 12 && days % 100 <= 14
  return `${last >= 2 && last <= 4 && !teen ? 'zostały' : 'zostało'} ${days} dni`
}

/** "Zaproś 1 osobę / 3 osoby / 5 osób" (the object of a sentence; `people` is the subject). */
export function persons(n: number): string {
  return countWords(n, ['osobę', 'osoby', 'osób'])
}

/** After "Dodaj zmianę": "Dodano zmianę: Anna Wróbel, pt 1 stycznia, 15:00–19:30." */
export const addedShift = (shift: VersionShiftOut) =>
  `Dodano zmianę: ${shift.employee_name || 'bez obsady'}, ${shortDay(shift.date)}, ${shift.start_time}–${shift.end_time}.`
