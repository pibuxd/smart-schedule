import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type { LeaveAskOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { LeaveToAsk } from './LeaveToAsk'

afterEach(() => vi.unstubAllGlobals())

const DAYS = ['2027-02-10', '2027-02-11', '2027-02-12']

const leave = (over: Partial<LeaveAskOut> = {}): LeaveAskOut => ({
  days: DAYS,
  mark: DAYS.slice(1).map((date) => ({ date, state: 'cannot' })),
  needs_approval: true,
  status: null,
  ...over,
})

it('marks the days and asks for the leave only when the person presses the button', async () => {
  const calls = mockApi((method) => (method === 'PUT' ? [204, null] : [201, {}]))
  renderScreen(<LeaveToAsk companyId="c1" leave={leave()} />)
  const card = await screen.findByRole('group', { name: 'Prośba o urlop' })
  expect(card).toHaveTextContent('10–12 lutego (3 dni)')
  expect(card).toHaveTextContent('Te dni będą „nie mogę”, a prośbę dostanie kierownik.')
  expect(calls.some((c) => c.method !== 'GET')).toBe(false)

  fireEvent.click(screen.getByRole('button', { name: 'Poproś o urlop' }))
  await vi.waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
  const changes = calls.filter((c) => c.method !== 'GET')
  expect(changes.map((c) => `${c.method} ${c.url}`)).toEqual(['PUT /api/me/calendar', 'POST /api/me/leaves'])
  expect(changes[0].body).toEqual({ company_id: 'c1', days: leave().mark })
  expect(changes[1].body).toEqual({ company_id: 'c1', days: DAYS })
})

it('only asks when the days are "nie mogę" already', async () => {
  const calls = mockApi(() => [201, {}])
  renderScreen(<LeaveToAsk companyId="c1" leave={leave({ mark: [] })} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Poproś o urlop' }))
  await vi.waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
  expect(calls.some((c) => c.method === 'PUT')).toBe(false)
})

it('does not ask when the days could not be marked, and says why', async () => {
  const calls = mockApi(() => [409, { detail: 'Grafik na te dni jest już ułożony.' }])
  renderScreen(<LeaveToAsk companyId="c1" leave={leave()} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Poproś o urlop' }))
  expect(await screen.findByText('Grafik na te dni jest już ułożony.')).toBeInTheDocument()
  expect(calls.some((c) => c.method === 'POST')).toBe(false)
})

it('says why the leave was refused', async () => {
  mockApi((method) => (method === 'PUT' ? [204, null] : [409, { detail: 'Część tych dni jest już zgłoszona jako urlop.' }]))
  renderScreen(<LeaveToAsk companyId="c1" leave={leave()} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Poproś o urlop' }))
  expect(await screen.findByText('Część tych dni jest już zgłoszona jako urlop.')).toBeInTheDocument()
})

it('lets somebody who manages their own location save the leave at once', async () => {
  mockApi(() => [201, {}])
  renderScreen(<LeaveToAsk companyId="c1" leave={leave({ needs_approval: false })} />)
  const card = await screen.findByRole('group', { name: 'Prośba o urlop' })
  expect(card).toHaveTextContent('Nikt nie musi zatwierdzać tego urlopu.')
  expect(screen.getByRole('button', { name: 'Zapisz urlop' })).toBeInTheDocument()
})

it.each([
  ['done', 'Ten urlop znajdziesz w „Kiedy mogę”, w części „Twoje urlopy”.'],
  ['closed', 'O urlop na te dni już tu nie poprosisz'],
  ['expired', 'Napisz o urlopie jeszcze raz.'],
] as const)('shows what became of the leave: %s', async (status, words) => {
  mockApi(() => [200, {}])
  renderScreen(<LeaveToAsk companyId="c1" leave={leave({ mark: [], status })} />)
  const card = await screen.findByRole('group')
  expect(card).toHaveTextContent(words)
  expect(card).toHaveTextContent('10–12 lutego')
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})

it('shows nothing for a message without a leave', () => {
  mockApi(() => [200, {}])
  renderScreen(<LeaveToAsk companyId="c1" leave={null} />)
  expect(screen.queryByRole('group')).not.toBeInTheDocument()
})
