import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ScheduleScreen } from './ScheduleScreen'
import { renderScreen } from '../../test/render'
import { AsManager } from './test-utils'

const period = {
  id: 'p1', location_id: 'l1', start: '2026-12-01', end: '2026-12-03', status: 'draft', deadline: '2026-11-24',
  availability_requested_at: null, published_version_id: null, latest_version_id: 'v1', latest_version_status: 'draft',
  active_run_id: null, manual_changes: 0, experienced_short: [], missing_availability: 0,
}

const scores = {
  holes: 0, slots: 3, manager_rules: 90, employee_requests: 90, stability_changes: 0, hard_violations: 0,
  unmeasured_rules: 0, unscored_requests: 0, is_complete: true, is_valid: true, notes: [],
}

const names: Record<string, string> = { e1: 'Anna Wróbel', e2: 'Marek Zając', e3: 'Julia Lis' }

/** Who holds each shift on the "server". */
let held: Record<string, string>

const shift = (id: string, day: number) => ({
  id, date: `2026-12-0${day}`, start_time: '06:00', end_time: '14:00', hours: 8, shift_type_id: 'st1', shift_type_name: 'Ranna',
  position_id: 'pos1', position_name: 'Sprzedawca', employee_id: held[id], employee_name: names[held[id]], pinned: false,
  manual: false, borrowed: false, wish: 'neutral', problems: [], past: false, forced: false, overridden: [],
})

const version = () => ({
  id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, editable: true, period,
  location_id: 'l1', location_name: 'Rynek', scores, shifts: [shift('s1', 1), shift('s2', 2), shift('s3', 3)], employees: [],
  positions: [{ id: 'pos1', name: 'Sprzedawca' }], hard_problems: [], accepted_problems: [], rules: [], unmet_requests: [],
  unmet_request_count: 0, notes: [], changed_people: [], not_joined: [], restorable: false, today: '2026-11-26',
  history: [{ id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, generated: true, created_by_name: '' }],
})

const fine = { ok: true, can_force: false, problems: [], clashes: [], ok_if_removed: true, can_force_if_removed: false, problems_if_removed: [], after: scores }

type Change = { shift_id: string; employee_id: string | null }

/** Answers that the test lets out one by one ("PATCH", "check"); everything else is answered at once. */
let waiting: { what: string; answer: () => void }[]
let sent: { what: string; changes: Change[] }[]

function server(held_back: string[], checked: object = fine) {
  waiting = []
  sent = []
  vi.stubGlobal('fetch', vi.fn((url: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase()
    const path = url.split('?')[0]
    const what = method === 'PATCH' ? 'PATCH' : path.split('/').pop()!
    const reply = (): Response => {
      let body: unknown = []
      if (path.endsWith('/periods')) body = [period]
      else if (path === '/api/versions/v1') body = version()
      else if (path.endsWith('/check')) body = checked
      else if (path.endsWith('/assignments')) {
        for (const c of (JSON.parse(String(init.body)) as { changes: Change[] }).changes) held[c.shift_id] = c.employee_id!
        body = fine
      }
      return new Response(JSON.stringify(body), { status: 200 })
    }
    if (init.body) sent.push({ what, changes: (JSON.parse(String(init.body)) as { changes: Change[] }).changes })
    if (!held_back.includes(what)) return Promise.resolve(reply())
    return new Promise<Response>((resolve) => waiting.push({ what, answer: () => resolve(reply()) }))
  }))
}

/** Lets out the oldest waiting answer of a kind. */
async function answer(what: string) {
  await waitFor(() => expect(waiting.some((w) => w.what === what)).toBe(true))
  const [next] = waiting.splice(waiting.findIndex((w) => w.what === what), 1)
  await act(async () => next.answer())
}

const chip = (name: string) => screen.getByRole('button', { name: new RegExp(`^${name}, 06:00`) })

/** jsdom has no layout: each chip is a 100 × 40 box under the one before it, in the order of the days. */
beforeEach(() => {
  held = { s1: 'e1', s2: 'e2', s3: 'e3' }
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const chips = [...document.querySelectorAll('button[aria-label*="06:00–14:00"]')]
    const at = chips.findIndex((c) => c === this || c.parentElement === this)
    return at < 0 ? new DOMRect(0, 0, 0, 0) : new DOMRect(0, at * 50, 100, 40)
  })
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

const middle = (element: HTMLElement) => ({ clientX: 50, clientY: element.getBoundingClientRect().top + 20 })

async function drag(from: string, to: string) {
  const [a, b] = [chip(from), chip(to)]
  const [start, end] = [middle(a), middle(b)]
  fireEvent.mouseDown(a, { ...start, button: 0 })
  await act(async () => { fireEvent.mouseMove(document, { ...start, clientY: start.clientY + 10 }) })
  await act(async () => { fireEvent.mouseMove(document, end) })
  await act(async () => { await new Promise((r) => setTimeout(r, 20)) })
  await act(async () => { fireEvent.mouseUp(document, end) })
}

/** A finger on `from`, held for `hold` ms, then moved to `to` and lifted (phones send both touch and pointer events). */
async function finger(from: string, to: string, hold: number) {
  const [a, b] = [chip(from), chip(to)]
  const [start, end] = [middle(a), middle(b)]
  const near = { ...start, clientY: start.clientY + 20 }
  const pointer = { pointerType: 'touch', isPrimary: true, button: 0 }
  fireEvent.pointerDown(a, { ...start, ...pointer })
  fireEvent.touchStart(a, { touches: [start], changedTouches: [start] })
  await act(async () => { await new Promise((r) => setTimeout(r, hold)) })
  for (const at of [near, end]) {
    await act(async () => {
      fireEvent.pointerMove(document, { ...at, ...pointer })
      fireEvent.touchMove(a, { touches: [at], changedTouches: [at] })
    })
  }
  await act(async () => { await new Promise((r) => setTimeout(r, 20)) })
  await act(async () => {
    fireEvent.pointerUp(document, { ...end, ...pointer })
    fireEvent.touchEnd(a, { touches: [], changedTouches: [end] })
  })
}

const open = async () => {
  renderScreen(<AsManager><ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} /></AsManager>)
  await screen.findByRole('button', { name: /^Anna Wróbel, 06:00/ })
}

describe('dragging people on the schedule', () => {
  it('works the same among people and their hours', async () => {
    window.localStorage.setItem('grafikomat.widok-grafiku', 'people')
    server([])
    await open()
    expect(screen.getByRole('button', { name: 'Ludzie i godziny' })).toHaveAttribute('aria-pressed', 'true')
    await drag('Anna Wróbel', 'Marek Zając')
    await waitFor(() => expect(held).toEqual({ s1: 'e2', s2: 'e1', s3: 'e3' }))
  })

  it('waits with the next drag until the last one is on screen, so nobody loses a shift', async () => {
    server(['PATCH'])
    await open()
    await drag('Anna Wróbel', 'Marek Zając')
    await waitFor(() => expect(sent.filter((s) => s.what === 'PATCH')).toHaveLength(1))
    // The chips still show the people from before the swap: this drag would write Marek back over Anna.
    await drag('Julia Lis', 'Marek Zając')
    await answer('PATCH')
    await waitFor(() => expect(screen.getAllByRole('button', { name: /06:00–14:00/ })[0]).toHaveAccessibleName(/^Marek Zając/))
    expect(sent.filter((s) => s.what === 'PATCH')).toHaveLength(1)
    expect(held).toEqual({ s1: 'e2', s2: 'e1', s3: 'e3' })

    // Now the grid is right again and the next drag counts.
    await drag('Julia Lis', 'Marek Zając')
    await answer('PATCH')
    expect(held).toEqual({ s1: 'e3', s2: 'e1', s3: 'e2' })
  })

  it('scrolls when a finger swipes over the chips and drags only after holding still', async () => {
    server([])
    await open()
    expect(chip('Anna Wróbel')).not.toHaveClass('touch-none')
    await finger('Anna Wróbel', 'Marek Zając', 0)
    await act(async () => { await new Promise((r) => setTimeout(r, 400)) })
    expect(sent).toEqual([])
    expect(held).toEqual({ s1: 'e1', s2: 'e2', s3: 'e3' })

    await finger('Anna Wróbel', 'Marek Zając', 350)
    await waitFor(() => expect(held).toEqual({ s1: 'e2', s2: 'e1', s3: 'e3' }))
  })

  it('does not lose a drop whose check is slow when the next drag begins', async () => {
    server(['check'])
    await open()
    await drag('Anna Wróbel', 'Marek Zając')
    await drag('Julia Lis', 'Marek Zając')
    while (waiting.length > 0) await answer('check')
    await waitFor(() => expect(held).toEqual({ s1: 'e2', s2: 'e1', s3: 'e3' }))
  })

  // A month is several screens long: what a drop asks or answers must not stay above the part on screen.
  it('asks in a window when the dropped person has another shift at that time', async () => {
    const clash = { kind: 'draft', shift_id: 's9', text: 'Anna Wróbel ma w tym czasie inną zmianę: śr. 02.12.', can_remove: true, reason: '' }
    server([], { ...fine, ok: false, clashes: [clash] })
    await open()
    await drag('Anna Wróbel', 'Marek Zając')
    const sheet = await screen.findByRole('dialog', { name: 'Przenieść tę osobę?' })
    expect(within(sheet).getByText(clash.text)).toBeInTheDocument()
    expect(sent.some((s) => s.what === 'PATCH')).toBe(false)
    await act(async () => { await new Promise((r) => setTimeout(r, 60)) }) // dnd-kit lets no click through for 50 ms
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, przenieś tutaj' }))
    await waitFor(() => expect(sent.some((s) => s.what === 'PATCH')).toBe(true))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('keeps the answer to a drop in sight at the bottom of the screen', async () => {
    const problem = 'Anna Wróbel nie pracuje na stanowisku Sprzedawca (02.12 Ranna 06:00–14:00).'
    server([], { ...fine, ok: false, problems: [problem] })
    await open()
    await drag('Anna Wróbel', 'Marek Zając')
    const message = (await screen.findByText(problem)).closest('.sticky')!
    expect(message).toHaveRole('status')
    expect(chip('Julia Lis').compareDocumentPosition(message)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)

    // The next thing the manager does is about something else, so the old answer goes.
    await act(async () => { await new Promise((r) => setTimeout(r, 60)) }) // dnd-kit lets no click through for 50 ms
    fireEvent.click(chip('Julia Lis'))
    await screen.findByRole('dialog')
    expect(screen.queryByText(problem)).not.toBeInTheDocument()
  })

  // Two managers on one draft. The refusal makes the screen read the new version, and the grid that asked is gone.
  it('says that a change was not saved when someone else has just published the schedule', async () => {
    server([])
    await open()
    const answered = globalThis.fetch
    let published = false
    vi.stubGlobal('fetch', vi.fn((url: string, init: RequestInit = {}) => {
      const reply = (body: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(body), { status }))
      if (init.method?.toUpperCase() === 'PATCH') {
        published = true
        return reply({ detail: 'Ten grafik jest już opublikowany albo jest starszą wersją.' }, 409)
      }
      const now = { status: 'published', latest_version_status: 'published', published_version_id: 'v1' }
      if (published && url.split('?')[0].endsWith('/periods')) return reply([{ ...period, ...now }])
      if (published && url === '/api/versions/v1') {
        return reply({ ...version(), status: 'published', editable: false, period: { ...period, ...now } })
      }
      return answered(url, init)
    }))
    await drag('Anna Wróbel', 'Marek Zając')
    expect(await screen.findByRole('alert')).toHaveTextContent(/^Twoja ostatnia zmiana się nie zapisała/)
    expect(screen.getByText('Opublikowany')).toBeInTheDocument()
    expect(held).toEqual({ s1: 'e1', s2: 'e2', s3: 'e3' })
  })
})
