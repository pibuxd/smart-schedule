import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { MyLeaveOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { AvailabilityScreen } from './AvailabilityScreen'
import { EmployeeChatProvider } from './EmployeeChat'

const TODAY = new Date(2026, 10, 13)
const day = (n: number) => `2026-12-${String(n).padStart(2, '0')}`

/** December, where nobody has asked about any day after the 7th. The server keeps marks and leaves. */
function api(leaves: MyLeaveOut[] = [], refuse = false, manager = false, waits = !manager) {
  const marks: Record<string, string> = {}
  for (const leave of leaves) for (const date of leave.days) marks[date] = 'cannot'
  return mockApi((method, path, body) => {
    if (path === '/api/me/requests') return [200, []]
    if (path === '/api/me/calendar' && method === 'PUT') {
      for (const d of (body as { days: { date: string; state: string }[] }).days) marks[d.date] = d.state
      return [204, null]
    }
    if (path === '/api/me/leaves') {
      if (refuse) return [400, { detail: 'Nie tym razem.' }]
      leaves = [...leaves, {
        id: 'u9',
        status: waits ? 'pending' : 'approved',
        days: (body as { days: string[] }).days,
        own_decision: manager,
      }]
      return [201, leaves.at(-1)]
    }
    if (path.endsWith('/cancel')) {
      const cancelled = leaves.find((leave) => path.includes(leave.id))
      leaves = leaves.filter((leave) => leave !== cancelled)
      return [200, { ...cancelled, status: 'cancelled' }]
    }
    if (path === '/api/me/calendar') {
      return [
        200,
        {
          start: day(1),
          end: day(31),
          days: Object.entries(marks).map(([date, state]) => ({ date, state })),
          locked: [],
          period: null,
          submitted_at: null,
          location_names: ['Rynek'],
          leave_askable: Array.from({ length: 24 }, (_, i) => day(i + 8)),
          leaves,
          leave_needs_approval: !manager,
        },
      ]
    }
    return [200, { period: null, days: [], submitted_at: null }]
  })
}

const show = (readOnly = false) =>
  renderScreen(
    <EmployeeChatProvider companyId="c1" readOnly={readOnly}>
      <AvailabilityScreen companyId="c1" readOnly={readOnly} today={TODAY} />
    </EmployeeChatProvider>,
  )

const tap = async (name: string) => fireEvent.click(await screen.findByRole('button', { name }))
const question = () => screen.queryByRole('region', { name: 'Pytanie o urlop' })

describe('leave in "Kiedy mogę"', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('asks once about all days marked "nie mogę", and sends them to the manager', async () => {
    const calls = api()
    show()
    await tap('wtorek 8 grudnia: mogę')
    await tap('środa 9 grudnia: mogę')
    await tap('piątek 11 grudnia: mogę')
    expect(within(question()!).getByRole('status')).toHaveTextContent(
      '8–9 grudnia, 11 grudnia: czy to urlop?',
    )
    // One tap is enough, also while the last day is still being saved.
    fireEvent.click(screen.getByRole('button', { name: 'Poproś o urlop' }))
    await waitFor(() => expect(question()).not.toBeInTheDocument())
    // What came of it stays where the question was, until the next tap.
    const sent = 'Wysłane. Prośba o urlop 8–9 grudnia, 11 grudnia czeka na kierownika.'
    expect(screen.getByText(/^Prośba o urlop/).closest('[role=status]')).toHaveTextContent(sent)
    expect(calls.find((c) => c.url === '/api/me/leaves')?.body).toEqual({
      company_id: 'c1',
      days: [day(8), day(9), day(11)],
    })
    const mine = within(await screen.findByRole('region', { name: 'Twoje urlopy' }))
    expect(mine.getByText('8–9 grudnia, 11 grudnia')).toBeInTheDocument()
    expect(mine.getByText('Czeka na kierownika')).toBeInTheDocument()
    const day8 = screen.getByRole('button', { name: 'wtorek 8 grudnia: nie mogę, urlop' })
    fireEvent.click(day8)
    expect(screen.queryByText(/^Prośba o urlop/)).not.toBeInTheDocument()
    expect(screen.getByText(/Na ten dzień masz urlop\. Żeby go zmienić, najpierw wycofaj urlop/)).toBeInTheDocument()
  })

  it('says that a leave waits also where leaves are approved automatically', async () => {
    // A shift on those days or an earlier refusal: the server leaves it to the manager.
    api([], false, true, true)
    show()
    await tap('wtorek 8 grudnia: mogę')
    fireEvent.click(screen.getByRole('button', { name: 'Tak, urlop' }))
    expect(await screen.findByText(/Urlop 8 grudnia musi zatwierdzić kierownik\./)).toHaveTextContent('Wysłane.')
    expect(screen.queryByText(/jest zatwierdzony/)).not.toBeInTheDocument()
  })

  it('does not ask about days the manager has asked about, or about other marks', async () => {
    const calls = api()
    show()
    await tap('poniedziałek 7 grudnia: mogę')
    fireEvent.click(screen.getByRole('button', { name: 'Chętnie' }))
    await tap('wtorek 8 grudnia: mogę')
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(2))
    expect(question()).not.toBeInTheDocument()
  })

  it('forgets a day changed back, and stops asking after "Nie"', async () => {
    const calls = api()
    show()
    await tap('wtorek 8 grudnia: mogę')
    await tap('środa 9 grudnia: mogę')
    fireEvent.click(screen.getByRole('button', { name: 'Mogę' }))
    await tap('wtorek 8 grudnia: nie mogę')
    expect(question()).toHaveTextContent('9 grudnia: czy to urlop?')
    fireEvent.click(screen.getByRole('button', { name: 'Nie' }))
    expect(question()).not.toBeInTheDocument()
    expect(calls.some((c) => c.url === '/api/me/leaves')).toBe(false)
  })

  it('keeps the question when sending fails', async () => {
    api([], true)
    show()
    await tap('wtorek 8 grudnia: mogę')
    fireEvent.click(screen.getByRole('button', { name: 'Poproś o urlop' }))
    expect(await screen.findByText('Nie tym razem.')).toBeInTheDocument()
    expect(question()).toBeInTheDocument()
  })

  it('leaves the days of a leave alone until it is withdrawn', async () => {
    const calls = api([{ id: 'u1', status: 'approved', days: [day(8)] }])
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Mogę' }))
    await tap('wtorek 8 grudnia: nie mogę, urlop')
    expect(calls.some((c) => c.method === 'PUT')).toBe(false)
    // The manager agreed to it, so withdrawing asks first.
    await tap('Wycofaj urlop')
    const sheet = within(await screen.findByRole('dialog', { name: 'Wycofać zatwierdzony urlop?' }))
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
    fireEvent.click(sheet.getByRole('button', { name: 'Wycofaj urlop' }))
    await tap('wtorek 8 grudnia: nie mogę')
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
  })

  it("does not ask anybody about a manager's own leave", async () => {
    const calls = api([], false, true)
    show()
    await tap('wtorek 8 grudnia: mogę')
    fireEvent.click(screen.getByRole('button', { name: 'Tak, urlop' }))
    expect(await screen.findByText('Zatwierdzony')).toBeInTheDocument()
    expect(screen.getByText(/Urlop 8 grudnia jest zatwierdzony\./)).toHaveTextContent('Zapisane.')
    // Nobody else agreed to it, so withdrawing needs no question.
    await tap('Wycofaj urlop')
    await waitFor(() => expect(calls.some((c) => c.url === '/api/leaves/u9/cancel')).toBe(true))
  })

  it('says what a refused leave means for the calendar', async () => {
    api([{ id: 'u1', status: 'rejected', days: [day(8)] }])
    show()
    const mine = within(await screen.findByRole('region', { name: 'Twoje urlopy' }))
    expect(mine.getByText('Niezatwierdzony')).toBeInTheDocument()
    expect(mine.getByText(/Te dni to nadal „nie mogę”/)).toBeInTheDocument()
    expect(mine.queryByRole('button')).not.toBeInTheDocument()
  })
})
