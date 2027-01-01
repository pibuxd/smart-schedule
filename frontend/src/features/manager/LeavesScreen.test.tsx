import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { LeavesScreen } from './LeavesScreen'
import { AsManager } from './test-utils'

const leave = {
  id: 'u1',
  status: 'pending',
  employee_id: 'e1',
  employee_name: 'Ala Nowak',
  location_name: 'Rynek',
  days: ['2027-02-01', '2027-02-02', '2027-02-03', '2027-02-08'],
  created_at: '2026-12-30T10:00:00+01:00',
  decided_at: null,
  decided_by_name: '',
  own_decision: false,
  auto_approved: false,
}
const approved = { ...leave, id: 'u2', status: 'approved', employee_name: 'Jan Wrona', decided_by_name: 'Teresa Gawlik' }

const rynek = { id: 'l1', name: 'Rynek', leave_without_approval: false }

type Lists = { pending?: object[]; approved?: object[]; rejected?: object[]; locations?: (typeof rynek)[] }

function show({ pending = [], approved = [], rejected = [], ...more }: Lists, readOnly = false, refuse = false) {
  let waiting = pending
  let locations = more.locations ?? [rynek]
  const calls = mockApi((method, path, body) => {
    if (method === 'PATCH') {
      if (refuse) return [403, { detail: 'Nie kierujesz tym lokalem.' }]
      locations = locations.map((row) => (path.endsWith(row.id) ? { ...row, ...(body as object) } : row))
      return [200, {}]
    }
    if (method === 'POST') {
      waiting = []
      return refuse ? [409, { detail: 'Ten urlop jest już rozpatrzony albo wycofany.' }] : [200, leave]
    }
    if (path === '/api/manager/leaves') return [200, { pending: waiting, approved, rejected, waiting: waiting.length, locations }]
    return [404, { detail: 'Nie ma' }]
  })
  renderScreen(
    <AsManager readOnly={readOnly}>
      <LeavesScreen />
    </AsManager>,
  )
  return calls
}

describe('LeavesScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('says what will appear here when nobody asks', async () => {
    show({})
    expect(await screen.findByRole('heading', { name: 'Nikt nie prosi teraz o urlop' })).toBeInTheDocument()
  })

  it('names the person and the days, and approves', async () => {
    const calls = show({ pending: [leave] })
    expect(await screen.findByText('Ala Nowak')).toBeInTheDocument()
    expect(screen.getByText('1–3 lutego, 8 lutego (4 dni)')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zatwierdź urlop' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/leaves/u1/approve')).toBe(true))
    await waitFor(() => expect(screen.queryByText('Ala Nowak')).not.toBeInTheDocument())
  })

  it('refuses with one button', async () => {
    const calls = show({ pending: [leave] })
    fireEvent.click(await screen.findByRole('button', { name: 'Odrzuć' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/leaves/u1/reject')).toBe(true))
  })

  it('says why when the leave was withdrawn a moment ago', async () => {
    show({ pending: [leave] }, false, true)
    fireEvent.click(await screen.findByRole('button', { name: 'Zatwierdź urlop' }))
    expect(await screen.findByText('Ten urlop jest już rozpatrzony albo wycofany.')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Ala Nowak')).not.toBeInTheDocument())
  })

  it('takes an approval back only after a question', async () => {
    const calls = show({ approved: [approved] })
    const group = within(await screen.findByRole('region', { name: 'Zatwierdzone' }))
    expect(group.getByText(/decyzja: Teresa Gawlik/)).toBeInTheDocument()
    fireEvent.click(group.getByRole('button', { name: 'Cofnij zgodę' }))
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
    const sheet = within(await screen.findByRole('dialog', { name: 'Cofnąć zgodę na urlop?' }))
    fireEvent.click(sheet.getByRole('button', { name: 'Cofnij zgodę' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/leaves/u2/reject')).toBe(true))
  })

  it("shows a manager's own leave without a way to take it back", async () => {
    show({ approved: [{ ...approved, own_decision: true, decided_by_name: 'Jan Wrona' }] })
    expect(await screen.findByText('Rynek, własny urlop kierownika')).toBeInTheDocument()
    expect(screen.queryByText(/decyzja:/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cofnij zgodę' })).not.toBeInTheDocument()
  })

  it('lets one location approve leaves automatically', async () => {
    const calls = show({})
    expect(await screen.findByText('wyłączone')).toBeInTheDocument()
    expect(screen.getByText('Gdy pracownik poprosi o urlop, decydujesz tutaj.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('heading', { name: 'Automatyczne zatwierdzanie' }))
    fireEvent.click(screen.getByRole('switch', { name: 'Zatwierdzaj urlopy automatycznie' }))
    expect(await screen.findByText('włączone')).toBeInTheDocument()
    const patch = calls.find((c) => c.method === 'PATCH')!
    expect([patch.url, patch.body]).toEqual(['/api/locations/l1', { leave_without_approval: true }])
    expect(screen.getByRole('switch', { name: 'Zatwierdzaj urlopy automatycznie' })).toBeChecked()
    expect(screen.getByText(/^Urlopy zatwierdzają się automatycznie/)).toBeInTheDocument()
  })

  it('has a switch for each location and says how many are on', async () => {
    const centrum = { id: 'l2', name: 'Centrum', leave_without_approval: true }
    const calls = show({ locations: [centrum, rynek] })
    expect(await screen.findByText('włączone w 1 z 2 lokali')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('heading', { name: 'Automatyczne zatwierdzanie' }))
    expect(screen.getByRole('switch', { name: 'Rynek' })).not.toBeChecked()
    fireEvent.click(screen.getByRole('switch', { name: 'Centrum' }))
    await waitFor(() => expect(screen.getByText('wyłączone')).toBeInTheDocument())
    expect(calls.find((c) => c.method === 'PATCH')).toMatchObject({
      url: '/api/locations/l2',
      body: { leave_without_approval: false },
    })
  })

  it('leaves nothing behind after switching a location on and off again quickly', async () => {
    const calls = show({ locations: [rynek, { id: 'l2', name: 'Centrum', leave_without_approval: false }] })
    fireEvent.click(await screen.findByRole('heading', { name: 'Automatyczne zatwierdzanie' }))
    const list = screen.getByRole('switch', { name: 'Centrum' }).closest('ul')!
    fireEvent.click(screen.getByRole('switch', { name: 'Centrum' }))
    await waitFor(() => expect(screen.getByRole('switch', { name: 'Centrum' })).toBeChecked())
    fireEvent.click(screen.getByRole('switch', { name: 'Centrum' }))
    await waitFor(() => expect(calls.filter((c) => c.method === 'PATCH')).toHaveLength(2))
    expect(calls.filter((c) => c.method === 'PATCH').map((c) => c.body)).toEqual([
      { leave_without_approval: true },
      { leave_without_approval: false },
    ])
    await waitFor(() => expect(screen.getByRole('switch', { name: 'Centrum' })).not.toBeChecked())
    expect(list).toHaveTextContent(/^RynekCentrum$/)
  })

  it('says why a location could not be switched and keeps it as it was', async () => {
    show({}, false, true)
    fireEvent.click(await screen.findByRole('heading', { name: 'Automatyczne zatwierdzanie' }))
    const box = screen.getByRole('switch', { name: 'Zatwierdzaj urlopy automatycznie' })
    fireEvent.click(box)
    expect(await screen.findByText('Nie kierujesz tym lokalem.')).toBeInTheDocument()
    expect(box).not.toBeChecked()
  })

  it('says that a leave was approved automatically, and it can be taken back', async () => {
    show({ approved: [{ ...approved, auto_approved: true, decided_by_name: '' }] })
    expect(await screen.findByText(/, zatwierdzony automatycznie$/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cofnij zgodę' })).toBeInTheDocument()
  })

  it('only shows the lists when the company is read-only', async () => {
    show({ pending: [leave], approved: [approved] }, true)
    expect(await screen.findByText('Ala Nowak')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
    expect(screen.getByRole('switch', { hidden: true })).toBeDisabled()
  })
})
