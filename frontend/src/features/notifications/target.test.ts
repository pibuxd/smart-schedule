import { expect, it } from 'vitest'

import { targetOf } from './target'

const label = (kind: string, path: string | null) => targetOf({ kind, path })?.label

it('opens exactly what the notification is about and says what it is', () => {
  expect(targetOf({ kind: 'shift_offered', path: '/grafik?oferta=o1' })).toEqual({
    to: '/grafik',
    search: { oferta: 'o1' },
    label: 'Zobacz tę zmianę',
  })
  expect(targetOf({ kind: 'availability_requested', path: '/kiedy-moge?miesiac=2027-02' })).toEqual({
    to: '/kiedy-moge',
    search: { miesiac: '2027-02' },
    label: 'Zaznacz, kiedy możesz',
  })
  expect(label('claim_approved', '/grafik?dzien=2027-02-04')).toBe('Zobacz tę zmianę')
  // The shift is not mine any more: its day is there to see, the shift is not.
  expect(label('shift_unassigned', '/grafik?dzien=2027-02-04')).toBe('Zobacz „Mój grafik”')
  expect(label('schedule_published', '/grafik?dzien=2027-02-01')).toBe('Zobacz „Mój grafik”')
  expect(label('leave_approved', '/kiedy-moge?miesiac=2027-04')).toBe('Zobacz „Kiedy mogę”')
})

it("names the manager's screens", () => {
  expect(label('offer_made', '/kierownik/oddane-zmiany?oferta=o1')).toBe('Otwórz „Oddane zmiany”')
  expect(label('leave_requested', '/kierownik/urlopy')).toBe('Otwórz „Urlopy”')
  expect(label('hours_reported', '/kierownik/godziny')).toBe('Otwórz „Godziny”')
  expect(label('rules_changed', '/kierownik/historia?lokal=l1')).toBe('Otwórz „Historia zmian”')
  expect(label('request_for_manager', '/kierownik/lokal/l1/dyspozycje')).toBe('Otwórz „Dyspozycje”')
  expect(label('shifts_freed', '/kierownik/lokal/l1/grafik?okres=p1')).toBe('Otwórz „Grafik”')
  expect(label('invitation_declined', '/kierownik/lokal/l1/pracownicy')).toBe('Otwórz „Pracownicy”')
  expect(label('made_manager', '/kierownik')).toBe('Otwórz „Lokale”')
})

it('has no button when there is nothing to open', () => {
  expect(targetOf({ kind: 'bank_account_set', path: null })).toBeNull()
  expect(targetOf({ kind: 'borrowed' })).toBeNull()
})
