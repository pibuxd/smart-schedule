import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type { ShiftToGiveOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { ShiftsToGive } from './ShiftsToGive'

afterEach(() => vi.unstubAllGlobals())

const shift = (over: Partial<ShiftToGiveOut> = {}): ShiftToGiveOut => ({
  assignment_id: 'as1',
  date: '2027-01-01',
  start_time: '06:00',
  end_time: '14:00',
  location_name: 'Rynek',
  position_name: 'Sprzedawca',
  at_once: false,
  status: null,
  ...over,
})

it('says why a shift was not given away', async () => {
  mockApi(() => [409, { detail: 'Ta zmiana jest już oddawana.' }])
  renderScreen(<ShiftsToGive shifts={[shift()]} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Oddaj zmianę' }))
  expect(await screen.findByText('Ta zmiana jest już oddawana.')).toBeInTheDocument()
})

it('says when whoever takes the shift has it at once', async () => {
  mockApi(() => [200, {}])
  renderScreen(<ShiftsToGive shifts={[shift({ at_once: true })]} />)
  expect(await screen.findByRole('list')).toHaveTextContent('Dopóki nikt jej nie weźmie, to nadal Twoja zmiana.')
})

it.each([
  ['open', 'Jeszcze nikt się nie zgłosił.'],
  ['claimed', 'Teraz decyduje kierownik.'],
  ['given', 'Nie jest już Twoja.'],
  ['started', 'już się zaczęła'],
  ['gone', 'nie masz już tej zmiany'],
] as const)('shows what became of the shift: %s', async (status, words) => {
  mockApi(() => [200, {}])
  renderScreen(<ShiftsToGive shifts={[shift({ status, assignment_id: null })]} />)
  expect(await screen.findByRole('list')).toHaveTextContent(words)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})
