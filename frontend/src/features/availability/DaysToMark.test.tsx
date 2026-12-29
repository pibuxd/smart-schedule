import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type { CalendarMarksOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { DaysToMark } from './DaysToMark'

afterEach(() => vi.unstubAllGlobals())

const marks = (over: Partial<CalendarMarksOut> = {}): CalendarMarksOut => ({
  days: [
    { date: '2027-02-05', state: 'neutral', from_time: '06:00', to_time: '14:00' },
    { date: '2027-02-06', state: 'cannot' },
  ],
  lines: ['pt. 05.02: „mogę” tylko 6:00–14:00', 'sob. 06.02: „nie mogę”'],
  status: null,
  ...over,
})

it('saves the days only when the person presses the button', async () => {
  const calls = mockApi(() => [200, {}])
  renderScreen(<DaysToMark companyId="c1" marks={marks()} />)
  const card = await screen.findByRole('group', { name: 'Dni do zaznaczenia' })
  expect(card).toHaveTextContent('pt. 05.02: „mogę” tylko 6:00–14:00')
  expect(card).toHaveTextContent('sob. 06.02: „nie mogę”')
  expect(calls.some((c) => c.method === 'PUT')).toBe(false)

  fireEvent.click(screen.getByRole('button', { name: 'Zapisz w kalendarzu' }))
  await vi.waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
  const put = calls.find((c) => c.method === 'PUT')!
  expect(put.url).toBe('/api/me/calendar')
  expect(put.body).toEqual({ company_id: 'c1', days: marks().days })
})

it('says why the days were not saved', async () => {
  mockApi(() => [409, { detail: 'Grafik na te dni jest już ułożony.' }])
  renderScreen(<DaysToMark companyId="c1" marks={marks()} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Zapisz w kalendarzu' }))
  expect(await screen.findByText('Grafik na te dni jest już ułożony.')).toBeInTheDocument()
})

it.each([
  ['done', 'Zapisane w „Kiedy mogę”.'],
  ['closed', 'Tych dni nie można już zmienić'],
  ['expired', 'Napisz o tych dniach jeszcze raz.'],
] as const)('shows what became of the days: %s', async (status, words) => {
  mockApi(() => [200, {}])
  renderScreen(<DaysToMark companyId="c1" marks={marks({ days: [], status })} />)
  expect(await screen.findByRole('group')).toHaveTextContent(words)
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})

it('shows nothing for a message without days', () => {
  mockApi(() => [200, {}])
  renderScreen(<DaysToMark companyId="c1" marks={null} />)
  expect(screen.queryByRole('group')).not.toBeInTheDocument()
})
