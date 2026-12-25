import type { AccessOut, SupportCompanyOut } from '../../api/generated/model'
import { dayAndMonth, parseDate } from '../../lib/dates'
import { searchable } from '../../lib/search'

/** The next thing to do before a company runs on its own. */
export const NEXT_STEP: Record<NonNullable<SupportCompanyOut['next_step']>, string> = {
  add_location: 'Dodaj lokal',
  set_up_locations: 'Ustaw lokale',
  invite_owner: 'Zaproś właściciela',
  first_schedule: 'Czeka na pierwszy grafik',
}

export const nextStepWords = (step: SupportCompanyOut['next_step']) => (step ? NEXT_STEP[step] : 'Działa')

/** "4 grudnia", with the year when it is not this year's ("4 grudnia 2027"). A date or a moment (local day). */
export function dayWords(iso: string, today: Date = new Date()): string {
  const day = iso.length === 10 ? parseDate(iso) : new Date(iso)
  return day.getFullYear() === today.getFullYear() ? dayAndMonth(day) : `${dayAndMonth(day)} ${day.getFullYear()}`
}

/** "Okres próbny do 12 stycznia", "Dostęp do 31 marca", "Dostęp minął 3 grudnia", "Bez dostępu". */
export function accessWords(access: AccessOut, today: Date = new Date()): string {
  if (!access.ends_at) return 'Bez dostępu'
  const day = dayWords(access.ends_at, today)
  if (access.kind === 'trial') return access.read_only ? `Okres próbny minął ${day}` : `Okres próbny do ${day}`
  return access.read_only ? `Dostęp minął ${day}` : `Dostęp do ${day}`
}

/** Typed words or digits of a phone number match the company, its locations, owners and invited owners. */
export function matches(company: SupportCompanyOut, query: string): boolean {
  const words = searchable(query)
  if (!words) return true
  const people = [...company.owners, ...company.owner_invitations]
  const text = searchable([company.name, ...company.location_names, ...people.map((p) => p.name)].join('\n'))
  if (text.includes(words)) return true
  const digits = words.replace(/\D/g, '')
  return digits.length >= 3 && people.some((p) => p.phone.replace(/\D/g, '').includes(digits))
}

export type CompanyFilter = 'all' | 'setup' | 'running' | 'no_access'

export const FILTERS: { value: CompanyFilter; label: string }[] = [
  { value: 'all', label: 'Wszystkie' },
  { value: 'setup', label: 'Do wdrożenia' },
  { value: 'running', label: 'Działają' },
  { value: 'no_access', label: 'Bez dostępu' },
]

export function inFilter(company: SupportCompanyOut, filter: CompanyFilter): boolean {
  if (filter === 'setup') return company.next_step !== null
  if (filter === 'running') return company.next_step === null && !company.access.read_only
  if (filter === 'no_access') return company.access.read_only
  return true
}
