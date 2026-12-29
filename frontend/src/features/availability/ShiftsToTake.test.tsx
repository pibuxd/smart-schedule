import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type { ShiftToTakeOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { ShiftsToTake } from './ShiftsToTake'

afterEach(() => vi.unstubAllGlobals())

const shift = (over: Partial<ShiftToTakeOut> = {}): ShiftToTakeOut => ({
  offer_id: 'o1',
  date: '2027-01-01',
  start_time: '06:00',
  end_time: '14:00',
  location_name: 'Rynek',
  position_name: 'Sprzedawca',
  offered_by_name: 'Ewa Nowak',
  at_once: false,
  status: null,
  ...over,
})

it('says why a shift was not taken', async () => {
  mockApi(() => [409, { detail: 'Ta zmiana koliduje z Twoją zmianą.' }])
  renderScreen(<ShiftsToTake shifts={[shift()]} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Weź zmianę' }))
  expect(await screen.findByText('Ta zmiana koliduje z Twoją zmianą.')).toBeInTheDocument()
})

it('says whether the manager decides or the shift is mine at once', async () => {
  mockApi(() => [200, {}])
  renderScreen(<ShiftsToTake shifts={[shift(), shift({ offer_id: 'o2', at_once: true })]} />)
  const [asked, atOnce] = await screen.findAllByRole('listitem')
  expect(asked).toHaveTextContent('Zmiana będzie Twoja dopiero, gdy kierownik się zgodzi.')
  expect(atOnce).toHaveTextContent('Od razu będzie Twoja i trzeba będzie na nią przyjść.')
})

it.each([
  ['waiting', 'Kierownik musi to zatwierdzić.'],
  ['mine', 'Ta zmiana jest Twoja.'],
  ['rejected', 'Kierownik nie zgodził się'],
  ['started', 'już się zaczęła'],
  ['gone', 'Tej zmiany nie można już wziąć'],
] as const)('shows what became of the shift: %s', async (status, words) => {
  mockApi(() => [200, {}])
  renderScreen(<ShiftsToTake shifts={[shift({ status })]} />)
  expect(await screen.findByRole('list')).toHaveTextContent(words)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})
