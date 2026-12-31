import { onlineManager } from '@tanstack/react-query'
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { MyScheduleScreen } from './MyScheduleScreen'

const shift = {
  id: 'a1',
  date: '2026-11-13',
  start_at: '2026-11-13T06:00:00+01:00',
  end_at: '2026-11-13T14:00:00+01:00',
  start_time: '06:00',
  end_time: '14:00',
  hours: 8,
  location_name: 'Wieliczka – Rynek',
  position_name: 'Sprzedawca',
  shift_type_name: 'Ranna',
  away: false,
  coworkers: ['Anna Wróbel', 'Marek Zając'],
}

const offer = {
  id: 'o1',
  shift: {
    date: '2026-11-20',
    start_time: '14:00',
    end_time: '22:00',
    hours: 8,
    location_id: 'l2',
    location_name: 'Bochnia',
    position_name: 'Sprzedawca',
    shift_type_name: 'Popołudniowa',
  },
  offered_by_name: 'Ola Kos',
  away: true,
  my_claim_id: null,
  my_claim_status: null,
}

function schedule(shifts: unknown[], offers: unknown[] = [], told = { notified: 3, notified_here: 1 }) {
  return mockApi((method, path) => {
    if (path === '/api/me/offers') return [200, offers]
    if (method === 'POST' && path === '/api/me/shifts/a1/offer') return [201, { id: 'o9', status: 'open', ...told }]
    if (method === 'POST' && path === '/api/offers/o1/claim') return [201, { ...offer, my_claim_id: 'c1', my_claim_status: 'pending' }]
    return [200, { home_location_name: 'Wieliczka – Rynek', shifts, months: [{ month: '2026-11', hours: 112 }] }]
  })
}

describe('MyScheduleScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the next shift as a big calendar page and the month total', async () => {
    schedule([shift])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
    expect(next).toHaveTextContent('jutro')
    expect(next).toHaveTextContent('13')
    expect(next).toHaveTextContent('6:00–14:00')
    expect(next).toHaveTextContent('Z Tobą: Anna Wróbel, Marek Zając')
    expect(screen.getByText('Razem w listopadzie')).toBeInTheDocument()
    expect(screen.getByText('112 godz.')).toBeInTheDocument()
    expect(screen.queryByText(/Wypłata to godziny razy stawka/)).not.toBeInTheDocument()
  })

  it('opens "Z Tobą" to everyone on the shift with their position and hours', async () => {
    // Piotr, 30.11.2026: "chcę funkcję, żeby móc zobaczyć wszystkie osoby".
    const names = ['Anna Wróbel', 'Ewa Bąk', 'Jan Kos', 'Marek Zając', 'Zofia Adamska']
    const people = names.map((name, i) => ({
      name,
      position_name: i === 0 ? 'Piekarz' : 'Sprzedawca',
      start_time: i === 0 ? '04:00' : '06:00',
      end_time: i === 0 ? '12:00' : '14:00',
    }))
    const later = { ...shift, id: 'a2', date: '2026-11-16', start_at: '2026-11-16T06:00:00+01:00' }
    schedule([{ ...shift, coworkers: names, coworker_shifts: people }, { ...later, coworkers: names, coworker_shifts: people }])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
    const summary = within(next).getByText('Z Tobą: Anna Wróbel, Ewa Bąk, Jan Kos i 2 inne osoby')
    const fold = summary.closest('details')!
    expect(fold).not.toHaveAttribute('open')
    fireEvent.click(summary)
    expect(fold).toHaveAttribute('open')
    const list = within(fold).getByRole('list', { name: 'Na zmianie z Tobą' })
    expect(within(list).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Anna Wróbel · Piekarz, 4:00–12:00',
      'Ewa Bąk · Sprzedawca, 6:00–14:00',
      'Jan Kos · Sprzedawca, 6:00–14:00',
      'Marek Zając · Sprzedawca, 6:00–14:00',
      'Zofia Adamska · Sprzedawca, 6:00–14:00',
    ])
    // The days after it say only how many, so the hours stand out, and open the same way.
    const upcoming = screen.getByRole('region', { name: 'Kolejne dni' })
    const count = within(upcoming).getByText('Z Tobą: 5 osób')
    fireEvent.click(count)
    expect(count.closest('details')).toHaveAttribute('open')
    expect(within(upcoming).getByText('Zofia Adamska')).toBeInTheDocument()
  })

  it('gives "Oddaj tę zmianę" a frame, not an underline', async () => {
    // Piotr, 30.11.2026: underlined text looked unprofessional on the card.
    schedule([shift])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const give = await screen.findByRole('button', { name: 'Oddaj tę zmianę' })
    expect(give.className).toMatch(/\bborder-accent\b/)
    expect(give.className).not.toMatch(/(^|\s)underline(\s|$)/)
  })

  it('outlines the shift of a tapped notification and opens the shift to take it is about', async () => {
    schedule([shift, { ...shift, id: 'a2', date: '2026-11-16', start_at: '2026-11-16T06:00:00+01:00' }], [offer])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} focusDay="2026-11-13" focusOffer="o1" />)
    const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
    expect(next).toHaveAttribute('aria-current', 'true')
    // "Zmiany do wzięcia" is open by itself, with the offer outlined.
    const heading = await screen.findByRole('heading', { name: 'Zmiany do wzięcia' })
    expect(heading.closest('details')).toHaveAttribute('open')
    const take = within(heading.closest('details')!).getByRole('button', { name: 'Weź zmianę' })
    expect(take.closest('li')).toHaveAttribute('aria-current', 'true')
  })

  it("opens today's shift that has ended, not tomorrow's, when its hours were approved", async () => {
    const ended = { ...shift, id: 'p1', can_report: true }
    const tomorrow = { ...shift, id: 'a2', date: '2026-11-14', start_at: '2026-11-14T06:00:00+01:00', end_at: '2026-11-14T14:00:00+01:00' }
    mockApi((_method, path) => {
      if (path === '/api/me/offers') return [200, []]
      return [200, { home_location_name: 'Wieliczka – Rynek', shifts: [tomorrow], recent: [ended], months: [] }]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date('2026-11-13T15:00:00+01:00')} focusDay="2026-11-13" />)
    const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
    expect(next).not.toHaveAttribute('aria-current')
    const past = await screen.findByRole('heading', { name: 'Minione zmiany' })
    expect(past.closest('details')).toHaveAttribute('open')
    expect(within(past.closest('details')!).getByRole('listitem')).toHaveAttribute('aria-current', 'true')
  })

  it('shows the pay under the hours only when the manager set rates', async () => {
    mockApi((_method, path) => {
      if (path === '/api/me/offers') return [200, []]
      return [
        200,
        {
          home_location_name: 'Wieliczka – Rynek',
          shifts: [shift],
          months: [
            { month: '2026-11', hours: 112, pay: 3516.8, supplements_pay: 36, unpriced_hours: 0 },
            { month: '2026-12', hours: 40, pay: 251.2, supplements_pay: 0, unpriced_hours: 32 },
            { month: '2027-01', hours: 16, pay: null, unpriced_hours: 16 },
          ],
        },
      ]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    await screen.findByText('Razem w listopadzie')
    const pay = screen.getAllByText('Wypłata brutto')
    expect(pay).toHaveLength(2) // January has no rates at all: no pay line
    expect(pay[0].parentElement).toHaveTextContent(/3516,80\szł/)
    expect(pay[1].parentElement).toHaveTextContent(/251,20\szł/)
    expect(screen.getByText('Bez 32 godz., bo kierownik nie ustawił dla nich stawki.')).toBeInTheDocument()
    expect(screen.getAllByText(/W tym dodatki/)).toHaveLength(1) // November only: December has none
    expect(screen.getByText(/W tym dodatki: 36,00\szł\./)).toBeInTheDocument()
    expect(screen.queryByText(/szacun/i)).not.toBeInTheDocument()
  })

  it('keeps an ongoing shift visible without offering it and skips an ended shift', async () => {
    schedule([shift])
    const first = renderScreen(<MyScheduleScreen companyId="c1" today={new Date(shift.start_at)} />)
    expect(await screen.findByText('Trwa Twoja zmiana')).toBeInTheDocument()
    expect(screen.queryByText('Oddaj tę zmianę')).not.toBeInTheDocument()
    first.unmount()
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(shift.end_at)} />)
    expect(await screen.findByText('Nie masz jeszcze zmian w grafiku')).toBeInTheDocument()
    expect(screen.getByText('112 godz.')).toBeInTheDocument()
  })

  it('stays true in a tab left open: midnight, and coming back to it', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      vi.setSystemTime(new Date(2026, 10, 12, 22, 0))
      let status = 200
      let shifts = [shift]
      const calls = mockApi((_method, path) =>
        path === '/api/me/offers' ? [200, []] : [status, { home_location_name: 'Rynek', shifts, months: [] }],
      )
      renderScreen(<MyScheduleScreen companyId="c1" />)
      const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
      expect(next).toHaveTextContent('jutro')
      await act(() => vi.advanceTimersByTimeAsync(2 * 3_600_000 + 1000))
      expect(next).toHaveTextContent('dzisiaj')

      // The phone slept: its timers stood still, and the manager moved the shift meanwhile.
      const back = () => act(async () => { window.dispatchEvent(new Event('visibilitychange', { bubbles: true })) })
      vi.setSystemTime(new Date(2026, 10, 13, 7, 0))
      shifts = [{ ...shift, start_time: '07:30', start_at: '2026-11-13T07:30:00+01:00' }]
      await back()
      await waitFor(() => expect(next).toHaveTextContent('7:30–14:00'))

      // No internet in the cellar: the schedule stays on the screen.
      status = 502
      const asked = calls.length
      await back()
      await waitFor(() => expect(calls.length).toBeGreaterThan(asked))
      await act(() => vi.advanceTimersByTimeAsync(1000))
      expect(next).toBeInTheDocument()
    } finally {
      vi.useRealTimers()
    }
  })

  it('gives a shift away after explaining that it stays mine until the manager decides', async () => {
    const calls = schedule([shift])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Oddaj tę zmianę' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText('Dopóki kierownik nie zdecyduje, to nadal Twoja zmiana.')).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Oddaj zmianę' }))
    expect(await within(sheet).findByText(/Daliśmy znać 3 osobom: 1 z Twojego lokalu i 2 z innych lokali firmy/)).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST' && c.url === '/api/me/shifts/a1/offer')).toBe(true)
  })

  it('says there is no internet instead of holding the change back', async () => {
    schedule([shift])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Oddaj tę zmianę' }))
    onlineManager.setOnline(false)
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    try {
      fireEvent.click(await screen.findByRole('button', { name: 'Oddaj zmianę' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Sprawdź internet')
      expect(screen.getByRole('button', { name: 'Oddaj zmianę' })).toBeEnabled()
    } finally {
      onlineManager.setOnline(true)
    }
  })

  it('tells in the right words that one person can take the shift', async () => {
    schedule([shift], [], { notified: 1, notified_here: 1 })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Oddaj tę zmianę' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Oddaj zmianę' }))
    expect(
      await within(sheet).findByText(/Daliśmy znać jednej osobie z Twojego lokalu, która może wziąć tę zmianę\./),
    ).toBeInTheDocument()
  })

  it('shows a shift being given away and lets me keep it', async () => {
    schedule([{ ...shift, offer_id: 'o9', offer_status: 'claimed' }])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Oddajesz: czeka na kierownika' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Ktoś chce wziąć tę zmianę/)).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Jednak nie oddaję' })).toBeInTheDocument()
  })

  /** "Zmiany do wzięcia" starts folded; open it the way a person does, by tapping its heading. */
  async function openOffers() {
    const heading = await screen.findByRole('heading', { name: 'Zmiany do wzięcia' })
    const fold = heading.closest('details')!
    fireEvent.click(heading)
    await waitFor(() => expect(fold).toHaveAttribute('open'))
    return fold
  }

  it('folds shifts to take under a heading that says how many there are', async () => {
    schedule([shift], [offer, { ...offer, id: 'o2', my_claim_id: 'c2', my_claim_status: 'pending' }])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const heading = await screen.findByRole('heading', { name: 'Zmiany do wzięcia' })
    const fold = heading.closest('details')!
    expect(fold).not.toHaveAttribute('open')
    expect(fold.querySelector('summary')).toHaveTextContent('2 zmiany · czeka na kierownika: 1')
    await openOffers()
    expect(within(fold).getByRole('button', { name: 'Weź zmianę' })).toBeInTheDocument()
    expect(within(fold).getByText('Zgłoszone. Kierownik musi to zatwierdzić. Damy Ci znać.')).toBeInTheDocument()
  })

  it('lists shifts to take and asks for one', async () => {
    const calls = schedule([shift], [offer])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const section = await openOffers()
    expect(section).toHaveTextContent('Bochnia (inny lokal). Oddaje: Ola Kos')
    fireEvent.click(within(section).getByRole('button', { name: 'Weź zmianę' }))
    expect(calls.some((c) => c.url === '/api/offers/o1/claim')).toBe(false) // one more tap first
    fireEvent.click(within(section).getByRole('button', { name: 'Tak, zgłoś mnie' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/offers/o1/claim')).toBe(true))
  })

  it('shows the claim right after the answer, also when the list cannot be read again', async () => {
    let claimed = false
    mockApi((method, path) => {
      if (method === 'POST' && path === '/api/offers/o1/claim') {
        claimed = true
        return [201, { ...offer, my_claim_id: 'c1', my_claim_status: 'pending' }]
      }
      if (method === 'POST' && path === '/api/claims/c1/withdraw') return [204, null]
      if (claimed) return [502, null]
      if (path === '/api/me/offers') return [200, [offer]]
      return [200, { home_location_name: 'Wieliczka – Rynek', shifts: [shift], months: [{ month: '2026-11', hours: 112 }] }]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const section = await openOffers()
    fireEvent.click(within(section).getByRole('button', { name: 'Weź zmianę' }))
    fireEvent.click(within(section).getByRole('button', { name: 'Tak, zgłoś mnie' }))
    expect(await within(section).findByText(/Zgłoszone\. Kierownik musi to zatwierdzić/)).toBeInTheDocument()
    expect(section.querySelector('summary')).toHaveTextContent('czeka na kierownika: 1')
    fireEvent.click(within(section).getByRole('button', { name: 'Zrezygnuj' }))
    expect(await within(section).findByRole('button', { name: 'Weź zmianę' })).toBeInTheDocument()
  })

  it('says that someone was faster and takes the dead offer off the list', async () => {
    let gone = false
    mockApi((method, path) => {
      if (path === '/api/me/offers') return [200, gone ? [] : [offer]]
      if (method === 'POST' && path === '/api/offers/o1/claim') {
        gone = true
        return [409, { detail: 'Tej zmiany nie można już wziąć.' }]
      }
      return [200, { home_location_name: 'Wieliczka – Rynek', shifts: [shift], months: [{ month: '2026-11', hours: 112 }] }]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const section = await openOffers()
    fireEvent.click(within(section).getByRole('button', { name: 'Weź zmianę' }))
    fireEvent.click(within(section).getByRole('button', { name: 'Tak, zgłoś mnie' }))
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Zmiany do wzięcia' })).not.toBeInTheDocument())
    expect(screen.getByText('Tej zmiany nie można już wziąć.')).toBeInTheDocument()
  })

  it('shows the list as it is now when the manager has already decided about a claim', async () => {
    let decided = false
    mockApi((method, path) => {
      if (path === '/api/me/offers') {
        return [200, decided ? [] : [{ ...offer, my_claim_id: 'c1', my_claim_status: 'pending' }]]
      }
      if (method === 'POST' && path === '/api/claims/c1/withdraw') {
        decided = true
        return [409, { detail: 'Kierownik już zdecydował w sprawie tej zmiany.' }]
      }
      return [200, { home_location_name: 'Wieliczka – Rynek', shifts: [shift], months: [{ month: '2026-11', hours: 112 }] }]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const section = await openOffers()
    fireEvent.click(within(section).getByRole('button', { name: 'Zrezygnuj' }))
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Zmiany do wzięcia' })).not.toBeInTheDocument())
    expect(screen.getByText('Kierownik już zdecydował w sprawie tej zmiany.')).toBeInTheDocument()
  })

  it('takes a shift at once when the location hands shifts over without approval', async () => {
    let taken = false
    const calls = mockApi((method, path) => {
      if (path === '/api/me/offers') return [200, taken ? [] : [{ ...offer, at_once: true }]]
      if (method === 'POST' && path === '/api/offers/o1/claim') {
        taken = true
        return [201, { ...offer, my_claim_id: 'c1', my_claim_status: 'approved', at_once: true }]
      }
      return [200, { home_location_name: 'Wieliczka – Rynek', shifts: [shift], months: [{ month: '2026-11', hours: 112 }] }]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    const section = await openOffers()
    fireEvent.click(within(section).getByRole('button', { name: 'Weź zmianę' }))
    expect(within(section).getByText(/Od razu będzie Twoja/)).toBeInTheDocument()
    fireEvent.click(within(section).getByRole('button', { name: 'Tak, biorę' }))
    expect(await screen.findByText('Zmiana jest Twoja.')).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST' && c.url === '/api/offers/o1/claim')).toBe(true)
  })

  it('says the first taker gets my shift when the location needs no approval', async () => {
    schedule([{ ...shift, handover_at_once: true }])
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Oddaj tę zmianę' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Pierwsza osoba, która ją weźmie, dostaje ją od razu/)).toBeInTheDocument()
    expect(within(sheet).getByText('Dopóki nikt jej nie weźmie, to nadal Twoja zmiana.')).toBeInTheDocument()
  })

  it('hides giving away in read-only mode and says why', async () => {
    schedule([shift])
    renderScreen(<MyScheduleScreen companyId="c1" readOnly today={new Date(2026, 10, 12)} />)
    await screen.findByRole('article', { name: 'Najbliższa zmiana' })
    expect(screen.queryByRole('button', { name: 'Oddaj tę zmianę' })).not.toBeInTheDocument()
    expect(screen.getByText(/wstrzymany dostęp do aplikacji, więc nie oddasz zmiany/)).toBeInTheDocument()
  })

  it('explains an empty schedule and points to "Kiedy mogę"', async () => {
    schedule([])
    renderScreen(<MyScheduleScreen companyId="c1" />)
    expect(await screen.findByText('Nie masz jeszcze zmian w grafiku')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'kiedy możesz pracować' })).toBeInTheDocument()
  })

  it('says which schedule the manager is still arranging', async () => {
    // December is arranged but not published: "Kiedy mogę" locks it, so this screen says why it shows nothing yet.
    mockApi((_method, path) => {
      if (path === '/api/me/offers') return [200, []]
      return [
        200,
        {
          home_location_name: 'Wieliczka – Rynek',
          shifts: [shift],
          published_until: '2026-11-30',
          months: [{ month: '2026-11', hours: 112 }],
          preparing: [
            { location_name: 'Wieliczka – Rynek', start: '2026-12-01', end: '2026-12-31' },
            { location_name: 'Bochnia', start: '2026-12-07', end: '2026-12-13' },
          ],
        },
      ]
    })
    renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
    expect(
      await screen.findByText(
        'Grafik od 1 grudnia i od 7 grudnia w lokalu Bochnia jest w przygotowaniu. Zobaczysz tu swoje zmiany, gdy kierownik go opublikuje.',
      ),
    ).toBeInTheDocument()
  })

  it('shows a plain error with a retry button', async () => {
    mockApi(() => [500, {}])
    renderScreen(<MyScheduleScreen companyId="c1" />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Nie udało się wczytać grafiku')
    expect(screen.getByRole('button', { name: 'Spróbuj jeszcze raz' })).toBeInTheDocument()
  })

  describe('other hours', () => {
    function withHours(shifts: unknown[], recent: unknown[] = []) {
      return mockApi((method, path) => {
        if (path === '/api/me/offers') return [200, []]
        if (method === 'POST' && path === '/api/me/hours-changes') return [201, { id: 'h9', status: 'pending' }]
        if (method === 'POST' && path === '/api/hours-changes/h1/cancel') return [200, { id: 'h1', status: 'cancelled' }]
        return [200, { home_location_name: 'Wieliczka – Rynek', shifts, recent, months: [{ month: '2026-11', hours: 112 }] }]
      })
    }

    it('reports leaving a running shift early with "Wychodzę teraz"', async () => {
      const calls = withHours([{ ...shift, can_report: true }])
      const now = new Date(Date.parse(shift.start_at) + 5 * 3_600_000)
      renderScreen(<MyScheduleScreen companyId="c1" today={now} />)
      fireEvent.click(await screen.findByRole('button', { name: 'Zgłoś inne godziny' }))
      const sheet = await screen.findByRole('dialog')
      expect(within(sheet).getByRole('status')).toHaveTextContent('To te same godziny, które są w grafiku.')
      expect(within(sheet).getByRole('button', { name: 'Wyślij kierownikowi' })).toBeDisabled()

      // The screen was opened at 11:00; the click comes at 11:15 by the location's clock.
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date(Date.parse(shift.start_at) + 5.25 * 3_600_000))
      fireEvent.click(within(sheet).getByRole('button', { name: 'Wychodzę teraz' }))
      vi.useRealTimers()
      fireEvent.change(within(sheet).getByLabelText('Powód (nie musisz pisać)'), { target: { value: 'źle się czuję' } })
      expect(within(sheet).getByRole('status')).toHaveTextContent('Krócej o 2 h 45 min')
      fireEvent.click(within(sheet).getByRole('button', { name: 'Wyślij kierownikowi' }))

      expect(await within(sheet).findByText(/Wysłane\. Kierownik zatwierdzi albo odrzuci te godziny/)).toBeInTheDocument()
      const sent = calls.find((c) => c.method === 'POST' && c.url === '/api/me/hours-changes')
      expect(sent?.body).toEqual({ assignment_id: 'a1', start_time: '06:00', end_time: '11:15', reason: 'źle się czuję' })
    })

    it('says what overtime means while typing the hours', async () => {
      withHours([{ ...shift, can_report: true }])
      renderScreen(<MyScheduleScreen companyId="c1" today={new Date(Date.parse(shift.start_at) - 3_600_000)} />)
      fireEvent.click(await screen.findByRole('button', { name: 'Zgłoś inne godziny' }))
      const sheet = await screen.findByRole('dialog')
      expect(within(sheet).queryByRole('button', { name: 'Wychodzę teraz' })).not.toBeInTheDocument() // not started yet
      fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '15:30' } })
      expect(within(sheet).getByRole('status')).toHaveTextContent('Nadgodziny: +1 h 30 min')
    })

    it('shows approved hours, a waiting report and lets me take the report back', async () => {
      const calls = withHours([
        {
          ...shift,
          can_report: true,
          end_at: '2026-11-13T15:00:00+01:00',
          end_time: '15:00',
          hours: 9,
          changed_from: { start_time: '06:00', end_time: '14:00', difference_minutes: 60, by_manager: false },
          report: { id: 'h1', start_time: '06:00', end_time: '16:00', hours: 10, difference_minutes: 120, reason: '' },
        },
      ])
      renderScreen(<MyScheduleScreen companyId="c1" today={new Date(shift.start_at)} />)
      const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
      expect(next).toHaveTextContent('6:00–15:00')
      expect(next).toHaveTextContent('Wcześniej 6:00–14:00, nadgodziny: +1 h (zatwierdzone)')
      expect(next).toHaveTextContent('Zgłoszone 6:00–16:00: czeka na kierownika')

      fireEvent.click(within(next).getByRole('button', { name: 'Zgłoszone inne godziny: zmień albo wycofaj' }))
      const sheet = await screen.findByRole('dialog')
      expect(within(sheet).getByText(/Czeka na kierownika: 6:00–16:00 \(nadgodziny: \+2 h\)/)).toBeInTheDocument()
      fireEvent.click(within(sheet).getByRole('button', { name: 'Wycofaj zgłoszenie' }))
      await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/hours-changes/h1/cancel')).toBe(true))
    })

    it('offers other hours for past shifts and not for a shift next week', async () => {
      const later = { ...shift, id: 'a2', date: '2026-11-20', start_at: '2026-11-20T06:00:00+01:00', end_at: '2026-11-20T14:00:00+01:00', can_report: true }
      const past = { ...shift, id: 'a0', date: '2026-11-10', start_at: '2026-11-10T06:00:00+01:00', end_at: '2026-11-10T14:00:00+01:00', can_report: true }
      withHours([later], [past])
      renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
      await screen.findByRole('article', { name: 'Najbliższa zmiana' })
      expect(screen.queryByRole('button', { name: 'Zgłoś inne godziny' })).not.toBeInTheDocument()
      fireEvent.click(screen.getByText('Minione zmiany'))
      fireEvent.click(await screen.findByRole('button', { name: 'Inne godziny' }))
      expect(await screen.findByRole('dialog')).toHaveTextContent('w grafiku 6:00–14:00')
    })

    it('lets me take back a report of a shift still ahead', async () => {
      // 27.12.2026: the assistant prepared "I will be late on 31 December", and no screen could withdraw it.
      const report = { id: 'h1', start_time: '06:30', end_time: '14:00', hours: 7.5, difference_minutes: -30, reason: '' }
      const on = (date: string, id: string) => ({
        ...shift, id, date, start_at: `${date}T06:00:00+01:00`, end_at: `${date}T14:00:00+01:00`, can_report: true, report,
      })
      const calls = withHours([on('2026-11-20', 'a2'), on('2026-11-25', 'a3')])
      renderScreen(<MyScheduleScreen companyId="c1" today={new Date(2026, 10, 12)} />)
      const next = await screen.findByRole('article', { name: 'Najbliższa zmiana' })
      expect(within(next).getByRole('button', { name: 'Zgłoszone inne godziny: zmień albo wycofaj' })).toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Zmień albo wycofaj' }))
      fireEvent.click(await screen.findByRole('button', { name: 'Wycofaj zgłoszenie' }))
      await waitFor(() => expect(calls.some((c) => c.url === '/api/hours-changes/h1/cancel')).toBe(true))
    })

    it('moves a shift that just ended to the past shifts, with other hours at hand', async () => {
      withHours([{ ...shift, can_report: true }])
      renderScreen(<MyScheduleScreen companyId="c1" today={new Date(shift.end_at)} />)
      fireEvent.click(await screen.findByText('Minione zmiany'))
      fireEvent.click(await screen.findByRole('button', { name: 'Inne godziny' }))
      expect(await screen.findByRole('dialog')).toHaveTextContent('w grafiku 6:00–14:00')
    })

    it('hides reporting in read-only mode', async () => {
      withHours([{ ...shift, can_report: true }])
      renderScreen(<MyScheduleScreen companyId="c1" readOnly today={new Date(shift.start_at)} />)
      await screen.findByText('Trwa Twoja zmiana')
      expect(screen.queryByRole('button', { name: 'Zgłoś inne godziny' })).not.toBeInTheDocument()
    })
  })
})
