import { onlineManager } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { MyCalendarOut } from '../../api/generated/model'
import { ReadAgain } from '../../test/ReadAgain'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
import { AvailabilityScreen } from './AvailabilityScreen'
import { EmployeeChatProvider } from './EmployeeChat'

const period = {
  id: 'p1',
  location_name: 'Wieliczka – Rynek',
  start: '2026-12-01',
  end: '2026-12-31',
  status: 'collecting' as const,
  deadline: '2099-11-24',
  editable: true,
}

const TODAY = new Date(2026, 10, 13)

const HINT = 'Wybierz i stuknij dni albo przejedź po nich w bok:'

type Server = {
  period?: typeof period | null
  submitted_at?: string | null
  submitted_by_manager?: boolean
  locked?: string[]
  unpublished?: string[]
  days?: MyCalendarOut['days']
  location_names?: string[]
}

/** The two reads of the screen (the open request, then one month of the calendar) and every write. */
function api({
  period: asked = period,
  submitted_at = null,
  submitted_by_manager = false,
  locked = [],
  unpublished = [],
  days,
  location_names = ['Rynek'],
}: Server = {}) {
  const marked = days ?? [{ date: '2026-12-04', state: 'prefer' as const, from_time: '22:00:00', to_time: '06:00:00' }]
  return mockApi((method, path) => {
    if (path === '/api/me/requests') return [200, []]
    if (path === '/api/me/calendar' && method === 'GET') {
      // The test server answers for December whatever month is asked; enough for one screen.
      return [
        200,
        {
          start: '2026-12-01',
          end: '2026-12-31',
          days: marked,
          locked,
          unpublished,
          period: asked,
          submitted_at,
          submitted_by_manager,
          location_names,
        },
      ]
    }
    if (path === '/api/me/calendar') return [204, null]
    return [200, { period: asked, days: [], submitted_at }]
  })
}

// As in the employee layout: the chat with "Twoje prośby" lives around the screen.
const show = (readOnly = false) =>
  renderScreen(
    <EmployeeChatProvider companyId="c1" readOnly={readOnly}>
      <AvailabilityScreen companyId="c1" readOnly={readOnly} today={TODAY} />
    </EmployeeChatProvider>,
  )

/** A day that already is "mogę", tapped with "Mogę", opens. */
async function openFirst() {
  fireEvent.click(await screen.findByRole('button', { name: 'Mogę' }))
  fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę' }))
}

describe('AvailabilityScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('is open for marking ahead when the manager has not asked yet', async () => {
    const calls = api({ period: null, days: [] })
    show()
    expect(await screen.findByRole('heading', { name: 'Listopad 2026' })).toBeInTheDocument()
    // No note: marking days needs no explanation.
    expect(screen.queryByText(/Zaznacz, kiedy możesz pracować/)).not.toBeInTheDocument()
    expect(await screen.findByText(HINT)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Wyślij kierownikowi/ })).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Następny miesiąc' }))
    expect(screen.getByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
    await waitFor(() => expect(calls.filter((c) => c.url.includes('/api/me/calendar?'))).toHaveLength(2))
    expect(calls.some((c) => c.url.includes('start=2026-12-01&end=2026-12-31'))).toBe(true)
  })

  it('takes a request for the month before the manager asks', async () => {
    const calls = api({ period: null, days: [] })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Napisz prośbę' }))
    const box = await screen.findByLabelText('Twoja prośba')
    expect(screen.getByText(/Prośba dotyczy tego miesiąca/)).toBeInTheDocument()
    fireEvent.change(box, { target: { value: 'W grudniu bez nocek.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/me/requests')).toBe(true))
    expect(calls.find((c) => c.method === 'POST' && c.url === '/api/me/requests')?.body).toEqual({
      company_id: 'c1',
      month: '2026-12-01',
      text: 'W grudniu bez nocek.',
    })
  })

  it('opens on the month a notification links to, but not beyond what the calendar reaches', async () => {
    api()
    const { unmount } = renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <AvailabilityScreen companyId="c1" readOnly={false} month="2027-01" today={TODAY} />
      </EmployeeChatProvider>,
    )
    expect(await screen.findByRole('heading', { name: 'Styczeń 2027' })).toBeInTheDocument()
    unmount()
    renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <AvailabilityScreen companyId="c1" readOnly={false} month="2026-01" today={TODAY} />
      </EmployeeChatProvider>,
    )
    expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument() // the asked period
  })

  it('opens a later month from a notification when its period is open, even past the usual reach', async () => {
    // Tests of PR #82 (26.11.2026): with December still open, a link about March opened December.
    const march = { ...period, id: 'p3', start: '2027-03-01', end: '2027-03-31' }
    const calls = mockApi((method, path, _body, url) => {
      if (path === '/api/me/requests') return [200, []]
      if (path === '/api/me/calendar' && method === 'GET') {
        const inMarch = url?.includes('start=2027-03-01')
        const [start, end] = inMarch ? ['2027-03-01', '2027-03-31'] : ['2026-12-01', '2026-12-31']
        const asked = inMarch ? march : url?.includes('start=2027-04-01') ? null : period
        return [200, { start, end, days: [], locked: [], unpublished: [], period: asked, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period, days: [], submitted_at: null }]
    })
    const open = (month: string) =>
      renderScreen(
        <EmployeeChatProvider companyId="c1" readOnly={false}>
          <AvailabilityScreen companyId="c1" readOnly={false} month={month} today={TODAY} />
        </EmployeeChatProvider>,
      )
    const { unmount } = open('2027-03')
    expect(await screen.findByRole('heading', { name: 'Marzec 2027' })).toBeInTheDocument()
    expect(await screen.findByText(/Zaznacz, kiedy możesz pracować w marcu/)).toBeInTheDocument()
    // The last month that can be opened has no arrow to a further one.
    expect(screen.getByLabelText('Następny miesiąc')).toHaveClass('invisible')
    expect(calls.some((c) => c.url.includes('start=2027-03-01&end=2027-03-31'))).toBe(true)
    unmount()
    // April has no open period, so its link falls back to the period the manager asked about.
    open('2027-04')
    expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
  })

  it('opens on the period the manager asked about and shows the deadline', async () => {
    api()
    show()
    expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
    expect(await screen.findByText(/Zaznacz, kiedy możesz pracować w grudniu/)).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Wyślij kierownikowi' })).toBeInTheDocument()
  })

  it('does not let days with an arranged schedule be changed', async () => {
    const calls = api({ locked: ['2026-12-01', '2026-12-02'] })
    show()
    await screen.findByText(HINT)
    fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę, nie da się zmienić' }), { detail: 0 })
    expect(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę, nie da się zmienić' })).toBeInTheDocument()
    expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(0)
    expect(screen.getByText(/Dni z cienką ramką są zamknięte: grafik na nie jest opublikowany\./)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Moim grafiku' })).toHaveAttribute('href', '/grafik')
  })

  it('answers a tap on a closed day: why it is closed and what to do', async () => {
    const calls = api({
      locked: ['2026-12-01', '2026-12-02', '2026-12-03'],
      unpublished: ['2026-12-02'],
      days: [],
    })
    renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <AvailabilityScreen companyId="c1" readOnly={false} today={new Date(2026, 11, 2)} />
      </EmployeeChatProvider>,
    )
    expect(await screen.findByText(/grafik na nie jest opublikowany albo w przygotowaniu\./)).toBeInTheDocument()
    const closed = (day: string) => screen.getByRole('button', { name: `${day} grudnia: mogę, nie da się zmienić` })
    fireEvent.click(closed('wtorek 1'))
    expect(screen.getByText('Ten dzień już minął, więc go nie zmienisz.')).toBeInTheDocument()
    fireEvent.click(closed('środa 2'))
    expect(screen.getByText(/Kierownik układa już grafik na ten dzień\./)).toBeInTheDocument()
    fireEvent.click(closed('czwartek 3'))
    expect(screen.getByText(/Grafik na ten dzień jest opublikowany\./).closest('[role=status]')).not.toBeNull()
    expect(screen.getByRole('link', { name: 'Zobacz „Mój grafik”' })).toHaveAttribute('href', '/grafik?dzien=2026-12-03')
    // The next marked day takes the answer away.
    fireEvent.click(screen.getByRole('button', { name: 'piątek 4 grudnia: mogę' }), { detail: 0 })
    expect(screen.queryByText(/Grafik na ten dzień jest opublikowany\./)).not.toBeInTheDocument()
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(1))
  })

  it('lets a person answer when another location has already arranged every asked day', async () => {
    // Otherwise the manager who asks waits for them for good and "Przypomnij" keeps sending reminders.
    const december = Array.from({ length: 31 }, (_, i) => `2026-12-${String(i + 1).padStart(2, '0')}`)
    const week = { ...period, start: '2026-12-28', end: '2027-01-03' }
    const calls = api({ period: week, locked: december, location_names: ['Rynek', 'Dworcowa'] })
    show()
    expect(await screen.findByText(/grafik na dni z tego ekranu jest już ułożony\. Wyślij odpowiedź bez zaznaczania/)).toBeInTheDocument()
    expect(screen.queryByText(/Zaznacz, kiedy możesz pracować/)).not.toBeInTheDocument()
    expect(screen.queryByText(HINT)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kierownikowi' }))
    await waitFor(() => expect(calls.some((c) => c.url.endsWith('/api/me/availability/submit'))).toBe(true))
  })

  it('says that the manager entered the availability, so there is nothing to send', async () => {
    api({ submitted_at: '2026-11-13T10:00:00Z', submitted_by_manager: true })
    show()
    expect(
      await screen.findByText(/Kierownik wpisał Twoje dyspozycje 13 listopada\. Nie musisz ich wysyłać\. Dopóki/),
    ).toBeInTheDocument()
    expect(screen.getByText(/Kierownik ma już Twoje dyspozycje na/)).toHaveTextContent('na grudzień.')
    expect(screen.queryByText(/Wysłane/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Wyślij kierownikowi' })).not.toBeInTheDocument()
  })

  it('says only that the answer was sent when none of the asked days can change', async () => {
    const december = Array.from({ length: 31 }, (_, i) => `2026-12-${String(i + 1).padStart(2, '0')}`)
    api({ locked: december, submitted_at: '2026-11-13T10:00:00Z' })
    show()
    expect(await screen.findByText('Wysłane 13 listopada. Grafik na dni z tego ekranu jest już ułożony.')).toBeInTheDocument()
    expect(screen.queryByText(/możesz jeszcze coś zmienić/)).not.toBeInTheDocument()
    expect(screen.queryByText(/bez zaznaczania/)).not.toBeInTheDocument()
  })

  it('starts at the first day of the asked period when the days before it are arranged', async () => {
    // Piotr, 30.11.2026: the calendar shows from the moment availability is collected for, else from today.
    const first = Array.from({ length: 14 }, (_, i) => `2026-12-${String(i + 1).padStart(2, '0')}`)
    api({ period: { ...period, start: '2026-12-15' }, locked: first })
    show()
    expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
    await screen.findByText(HINT)
    expect(screen.queryByRole('button', { name: /^niedziela 13 grudnia/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^wtorek 1 grudnia/ })).not.toBeInTheDocument()
    // The week of 15 December starts on Monday the 14th, already arranged.
    expect(screen.getByRole('button', { name: 'poniedziałek 14 grudnia: mogę, nie da się zmienić' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'wtorek 15 grudnia: mogę' })).toBeInTheDocument()
  })

  it("starts at today's week when nothing is asked for", async () => {
    const past = Array.from({ length: 9 }, (_, i) => `2026-12-0${i + 1}`)
    api({ period: null, locked: past, days: [] })
    renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <AvailabilityScreen companyId="c1" readOnly={false} today={new Date(2026, 11, 10)} />
      </EmployeeChatProvider>,
    )
    expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
    await screen.findByText(HINT)
    expect(screen.queryByRole('button', { name: /^niedziela 6 grudnia/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'poniedziałek 7 grudnia: mogę, nie da się zmienić' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: mogę' })).toBeInTheDocument()
  })

  it('says when the locked days are still being arranged, not published', async () => {
    // Piotr, 23.11.2026: "Kiedy mogę" said December was arranged while "Mój grafik" showed nothing of it.
    api({ locked: ['2026-12-01', '2026-12-02'], unpublished: ['2026-12-01', '2026-12-02'] })
    show()
    expect(await screen.findByText(/są zamknięte: grafik na nie jest w przygotowaniu\./)).toBeInTheDocument()
    expect(screen.getByText(/gdy kierownik go opublikuje/)).toBeInTheDocument()
    expect(screen.queryByText(/opublikowany/)).not.toBeInTheDocument()
  })

  it('says in one sentence when the whole month is closed', async () => {
    const december = Array.from({ length: 31 }, (_, i) => `2026-12-${String(i + 1).padStart(2, '0')}`)
    api({ period: null, locked: december })
    renderScreen(<AvailabilityScreen companyId="c1" readOnly={false} month="2026-12" today={TODAY} />)
    expect(
      await screen.findByText(/Grafik na grudzień jest opublikowany, więc tych dni już nie zmienisz\. Zmianę oddasz w/),
    ).toBeInTheDocument()
    expect(screen.queryByText(HINT)).not.toBeInTheDocument()
  })

  it('sends with one tap also while the last day is being saved, and says what the manager has now', async () => {
    const order: string[] = []
    mockApi((method, path) => {
      if (path === '/api/me/requests') return [200, []]
      if (method !== 'GET') order.push(path)
      if (path === '/api/me/calendar' && method === 'PUT') return [204, null]
      if (path === '/api/me/availability/submit') return [200, { period, days: [], submitted_at: '2026-11-13T10:00:00Z' }]
      if (path === '/api/me/calendar') {
        return [200, { start: '2026-12-01', end: '2026-12-31', days: [], locked: [], period, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period, days: [], submitted_at: null }]
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'czwartek 10 grudnia: mogę' }), { detail: 0 })
    const send = screen.getByRole('button', { name: 'Wyślij kierownikowi' })
    expect(send).toBeEnabled() // it does not blink while the day is being saved
    fireEvent.click(send)
    const strip = (await screen.findByText(/^Wysłane\. Kierownik ma Twoje dyspozycje na/)).closest('[role=status]')!
    expect(strip).toHaveTextContent('Wysłane. Kierownik ma Twoje dyspozycje na grudzień.')
    expect(strip.closest('.sticky')).toContainElement(screen.getByRole('button', { name: 'Chętnie' }))
    expect(order).toEqual(['/api/me/calendar', '/api/me/availability/submit'])
    expect(screen.queryByRole('button', { name: 'Wyślij kierownikowi' })).not.toBeInTheDocument()
    // The note above the calendar says until when days can still change.
    expect(screen.getByText(/^Wysłane 13 listopada\. Do/)).toHaveTextContent('Do wtorku 24 listopada możesz jeszcze coś zmienić.')
  })

  it('says that availability is shared when the person works in several locations', async () => {
    api({ location_names: ['Rynek', 'Dworcowa'] })
    show()
    expect(await screen.findByText(/Pracujesz w kilku lokalach \(Rynek, Dworcowa\)\. Dyspozycje są wspólne/)).toBeInTheDocument()
  })

  it('shows states with words for screen readers, including night hours', async () => {
    api()
    show()
    const day = await screen.findByRole('button', { name: 'piątek 4 grudnia: chętnie, tylko 22:00–06:00 (do rana)' })
    expect(day).toHaveTextContent('22–6')
    expect(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę' })).toBeInTheDocument()
  })

  it('marks a day with the chosen state and saves it', async () => {
    const calls = api()
    show()
    await screen.findByText(HINT)
    fireEvent.click(screen.getByRole('button', { name: 'Nie mogę' }))
    // A keyboard press (detail 0) paints one day, like a tap does.
    fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę' }), { detail: 0 })
    expect(screen.getByRole('button', { name: 'wtorek 1 grudnia: nie mogę' })).toBeInTheDocument()
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(1))
    expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({
      company_id: 'c1',
      days: [{ date: '2026-12-01', state: 'cannot', from_time: null, to_time: null }],
    })

    expect(screen.queryByRole('button', { name: 'Cofnij' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Więcej opcji' })).not.toBeInTheDocument()
  })

  it('finishes a delayed write before sending the next choice for the same day', async () => {
    const calls = api()
    const respond = globalThis.fetch
    let release!: () => void
    const delayed = new Promise<void>((resolve) => { release = resolve })
    let writes = 0
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if (init.method === 'PUT' && ++writes === 1) await delayed
      return respond(url, init)
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'wtorek 1 grudnia: mogę' }), { detail: 0 })
    await waitFor(() => expect(writes).toBe(1))
    fireEvent.click(screen.getByRole('button', { name: 'Chętnie' }))
    fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: nie mogę' }), { detail: 0 })
    release()
    await screen.findByText('Zapisane')
    const saved = calls.filter((c) => c.method === 'PUT').map((c) => (c.body as { days: { state: string }[] }).days[0].state)
    expect(saved).toEqual(['cannot', 'prefer'])
  })

  it('shows days marked from a request, but keeps the ones it is still saving', async () => {
    let days: MyCalendarOut['days'] = []
    let finish!: () => void
    const slow = new Promise<void>((resolve) => { finish = resolve })
    const ask = {
      id: 'r1', text: 'We wtorki nie mogę od 9 do 11', status: 'interpreted', summary: 'Nie możesz we wtorki 9:00–11:00.',
      reply: null, notes: [], created_at: '2026-11-12T10:00:00Z', carried_from: '2026-11-01',
      cannot_marks: [{ days: ['2026-12-01'], from_time: '09:00', to_time: '11:00', windows: [{ start: '00:00', end: '09:00' }, { start: '11:00', end: '00:00' }] }],
    }
    mockApi((method, path, body) => {
      if (path === '/api/me/requests') return [200, [ask]]
      if (path === '/api/me/calendar' && method === 'PUT') {
        const [day] = (body as { days: MyCalendarOut['days'] }).days
        if (day.date === '2026-12-01') days = [day]
        return [204, null]
      }
      if (path === '/api/me/calendar') {
        return [200, { start: '2026-12-01', end: '2026-12-31', days, locked: [], unpublished: [], period, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period, days: [], submitted_at: null }]
    })
    const respond = globalThis.fetch
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if (init.method === 'PUT' && String(init.body).includes('2026-12-10')) await slow
      return respond(url, init)
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'czwartek 10 grudnia: mogę' }), { detail: 0 })
    fireEvent.click(await screen.findByRole('button', { name: 'Zaznacz „Mogę” do 9:00 i od 11:00' }))

    expect(await screen.findByRole('button', { name: 'wtorek 1 grudnia: mogę, tylko do 09:00 lub od 11:00' })).toBeInTheDocument()
    // The answer does not know this day yet: its own save is on its way.
    expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: nie mogę' })).toBeInTheDocument()
    finish()
    expect(await screen.findByText('Zapisane')).toBeInTheDocument()
  })

  it('keeps marks that are not saved when reading the calendar again fails or finds a new period', async () => {
    let server: 'up' | 'down' | 'period' = 'up'
    let saves = 0
    mockApi((method, path) => {
      if (path === '/api/me/requests') return [200, []]
      if (path === '/api/me/calendar' && method === 'PUT') { saves += 1; return [502, {}] }
      if (server === 'down') return [502, {}]
      const asked = server === 'period' ? period : null
      if (path === '/api/me/calendar') {
        return [200, { start: '2026-12-01', end: '2026-12-31', days: [], locked: [], unpublished: [], period: asked, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period: asked, days: [], submitted_at: null }]
    })
    renderScreen(
      <>
        <ReadAgain />
        <AvailabilityScreen companyId="c1" readOnly={false} month="2026-12" today={TODAY} />
      </>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'czwartek 10 grudnia: mogę' }), { detail: 0 })
    expect(await screen.findByText('Nie zapisano')).toBeInTheDocument()
    expect(saves).toBe(5) // a passing failure is tried again four times

    server = 'down'
    fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: nie mogę' })).toBeInTheDocument()

    // The manager asked for December meanwhile. The unsaved day goes first, so there is nothing to send yet.
    server = 'period'
    fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
    expect(await screen.findByText(/Zaznacz, kiedy możesz pracować w grudniu/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Zapisz jeszcze raz' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Wyślij kierownikowi' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: nie mogę' })).toBeInTheDocument()
    expect(screen.getByText('Nie zapisano')).toBeInTheDocument()
  })

  it('lets go of marks on days the manager arranged meanwhile, and saves the rest', async () => {
    const refusal = 'Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi.'
    let locked: string[] = []
    let saved: MyCalendarOut['days'] = []
    const calls = mockApi((method, path, body) => {
      if (path === '/api/me/requests') return [200, []]
      if (path === '/api/me/calendar' && method === 'PUT') {
        const { days } = body as { days: MyCalendarOut['days'] }
        locked = ['2026-12-10']
        if (days.some((day) => locked.includes(day.date))) return [409, { detail: refusal }]
        saved = days
        return [204, null]
      }
      if (path === '/api/me/calendar') {
        return [200, { start: '2026-12-01', end: '2026-12-31', days: saved, locked, unpublished: locked, period, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period, days: [], submitted_at: null }]
    })
    show()
    const wednesday = await screen.findByRole('button', { name: 'środa 9 grudnia: mogę' })
    const thursday = screen.getByRole('button', { name: 'czwartek 10 grudnia: mogę' })
    // One drag over both days.
    document.elementFromPoint = () => thursday
    fireEvent.pointerDown(wednesday, { pointerType: 'mouse', isPrimary: true, button: 0, buttons: 1 })
    fireEvent.pointerMove(wednesday, { pointerType: 'mouse', buttons: 1 })
    fireEvent.pointerUp(wednesday, { pointerType: 'mouse' })
    Reflect.deleteProperty(document, 'elementFromPoint')

    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(2))
    const sent = calls.filter((c) => c.method === 'PUT').map((c) => (c.body as { days: { date: string }[] }).days.map((d) => d.date))
    expect(sent).toEqual([['2026-12-09', '2026-12-10'], ['2026-12-09']])
    expect(await screen.findByText(refusal)).toBeInTheDocument()
    expect(screen.getByText('Nie zapisano')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Zapisz jeszcze raz' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'środa 9 grudnia: nie mogę' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: mogę, nie da się zmienić' })).toBeInTheDocument()
    // Nothing waits any more: the rest can be sent to the manager, and the next mark clears the message.
    expect(screen.getByRole('button', { name: 'Wyślij kierownikowi' })).toBeEnabled()
    fireEvent.click(screen.getByRole('button', { name: 'piątek 11 grudnia: mogę' }), { detail: 0 })
    expect(await screen.findByText('Zapisane')).toBeInTheDocument()
    expect(screen.queryByText(refusal)).not.toBeInTheDocument()
  })

  it('stays on the month it opened on when the calendar is read again', async () => {
    let asked: typeof period | null = null
    mockApi((_method, path, _body, url) => {
      if (path === '/api/me/requests') return [200, []]
      if (path === '/api/me/calendar') {
        const start = new URL(url ?? '', 'http://test').searchParams.get('start') ?? ''
        const end = start.startsWith('2026-11') ? '2026-11-30' : '2026-12-31'
        return [200, { start, end, days: [], locked: [], unpublished: [], period: null, submitted_at: null, location_names: ['Rynek'] }]
      }
      return [200, { period: asked, days: [], submitted_at: null }]
    })
    renderScreen(
      <>
        <ReadAgain />
        <AvailabilityScreen companyId="c1" readOnly={false} today={TODAY} />
      </>,
    )
    expect(await screen.findByRole('heading', { name: 'Listopad 2026' })).toBeInTheDocument()
    // The manager asks for December while the person is marking November.
    asked = period
    fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.getByRole('heading', { name: 'Listopad 2026' })).toBeInTheDocument()
  })

  it('holds marks back without internet, says so and saves them once it is back', async () => {
    const calls = api()
    show()
    await screen.findByText(HINT)
    onlineManager.setOnline(false)
    try {
      fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę' }), { detail: 0 })
      const waiting = await screen.findByText(/Brak internetu. Zapiszę zmiany po połączeniu/)
      expect(waiting.closest('.sticky')).not.toBeNull() // in the strip, so it is always in sight
      expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(0)
    } finally {
      onlineManager.setOnline(true)
    }
    expect(await screen.findByText('Zapisane')).toBeInTheDocument()
    expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(1)
  })

  it('warns plainly that "chętnie" with hours blocks other shifts that day', async () => {
    api()
    show()
    await openFirst()
    fireEvent.click(await screen.findByRole('button', { name: 'Chętnie' })) // the screen behind is hidden from the reader
    fireEvent.click(screen.getByRole('radio', { name: /Mogę tylko w tych godzinach/ }))
    expect(screen.getByText('Zmiany spoza godzin 14:00–22:00 tego dnia nie dostaniesz.')).toBeInTheDocument()
  })

  it('keeps "nie mogę" for the whole day and points to "mogę" for part of a day', async () => {
    const calls = api()
    show()
    await openFirst()
    fireEvent.click(await screen.findByRole('radio', { name: /Mogę tylko w tych godzinach/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Nie mogę' }))
    expect(screen.queryByRole('radio', { name: /w tych godzinach/ })).not.toBeInTheDocument()
    expect(screen.getByText(/Możesz w części dnia\? Wybierz „Mogę” i godziny/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz ten dzień' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
    expect(calls.find((c) => c.method === 'PUT')!.body).toMatchObject({
      days: [{ date: '2026-12-01', state: 'cannot', from_time: null, to_time: null }],
    })
  })

  it('saves two windows in a day with "albo" (only one shift)', async () => {
    const calls = api()
    show()
    await openFirst()
    fireEvent.click(await screen.findByRole('radio', { name: /Mogę tylko w tych godzinach/ }))
    await chooseOption('Od', '6:00')
    await chooseOption('Do', '10:00')
    fireEvent.click(screen.getByRole('button', { name: 'Dodaj drugi przedział' }))
    await chooseOption('Od', '16:00', 1)
    fireEvent.click(screen.getByRole('radio', { name: /Albo: tylko jedna zmiana/ }))
    expect(screen.getByText('Zmiany spoza godzin 6:00–10:00 i 16:00–22:00 tego dnia nie dostaniesz.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz ten dzień' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
    expect(calls.find((c) => c.method === 'PUT')!.body).toMatchObject({
      days: [
        {
          date: '2026-12-01',
          state: 'neutral',
          from_time: '06:00',
          to_time: '10:00',
          from_time_2: '16:00',
          to_time_2: '22:00',
          one_shift: true,
        },
      ],
    })
  })

  it('puts hours chosen once on every day of a stroke, then opens a day that already has them', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Godziny' }))
    const window = await screen.findByRole('dialog', { name: 'Wybierz godziny' })
    // Always hours, so neither "Nie mogę" (a whole day) nor "Cały dzień".
    expect(within(window).queryByRole('button', { name: 'Nie mogę' })).not.toBeInTheDocument()
    expect(within(window).queryByRole('radio')).not.toBeInTheDocument()
    await chooseOption('Od', '5:00')
    await chooseOption('Do', '14:00')
    fireEvent.click(screen.getByRole('button', { name: 'Wybierz dni' }))
    expect(await screen.findByText('Mogę 5–14: przejedź w bok po dniach')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Godziny' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Mogę' })).toHaveAttribute('aria-pressed', 'false')
    expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(0)

    const thursday = screen.getByRole('button', { name: 'czwartek 3 grudnia: mogę' })
    const friday = screen.getByRole('button', { name: /^piątek 4 grudnia: chętnie/ })
    document.elementFromPoint = (x) => (x < 50 ? thursday : friday)
    fireEvent.pointerDown(thursday, { pointerType: 'touch', isPrimary: true, clientX: 20, clientY: 10 })
    fireEvent.pointerMove(thursday, { pointerType: 'touch', clientX: 80, clientY: 12 })
    fireEvent.pointerUp(thursday, { pointerType: 'touch' })
    Reflect.deleteProperty(document, 'elementFromPoint')
    await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')).toHaveLength(1))
    expect(calls.find((c) => c.method === 'PUT')!.body).toMatchObject({
      days: ['2026-12-03', '2026-12-04'].map((date) => ({ date, state: 'neutral', from_time: '05:00', to_time: '14:00' })),
    })

    fireEvent.click(screen.getByRole('button', { name: 'czwartek 3 grudnia: mogę, tylko 05:00–14:00' }), { detail: 0 })
    expect(await screen.findByRole('dialog', { name: 'czwartek 3 grudnia' })).toBeInTheDocument()
  })

  it('keeps the chosen hours in the next month and offers them again after another state', async () => {
    api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Godziny' }))
    await chooseOption('Od', '5:00')
    fireEvent.click(screen.getByRole('button', { name: 'Chętnie' }))
    fireEvent.click(screen.getByRole('button', { name: 'Wybierz dni' }))
    expect(await screen.findByText('Chętnie 5–22: przejedź w bok po dniach')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Następny miesiąc' }))
    expect(await screen.findByRole('heading', { name: 'Styczeń 2027' })).toBeInTheDocument()
    expect(await screen.findByText('Chętnie 5–22: przejedź w bok po dniach')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Godziny' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Zamknij' }))
    fireEvent.click(screen.getByRole('button', { name: 'Nie mogę' }))
    expect(screen.getByText(HINT)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Godziny' }))
    expect(await findSelect('Od')).toHaveTextContent('5:00')
  })

  it('folds a long list of days with hours', async () => {
    const days = [1, 2, 3, 4, 5].map((n) => ({
      date: `2026-12-0${n}`,
      state: 'neutral' as const,
      from_time: '05:00:00',
      to_time: '14:00:00',
    }))
    api({ days })
    show()
    const heading = await screen.findByText('Dni z godzinami (5)')
    expect(heading.closest('details')).not.toHaveAttribute('open')
  })

  it('opens a day with its hours when it is tapped with the state it already has', async () => {
    api()
    show()
    expect(await screen.findByText('Dni z godzinami')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Chętnie' }))
    fireEvent.click(screen.getByRole('button', { name: /^piątek 4 grudnia: chętnie/ }), { detail: 0 })
    expect(await screen.findByRole('dialog', { name: 'piątek 4 grudnia' })).toBeInTheDocument()
    expect(await findSelect('Od')).toHaveTextContent('22:00')
    expect(await findSelect('Do')).toHaveTextContent('6:00')
  })

  it('cannot be changed when the company is read-only', async () => {
    api()
    show(true)
    expect(await screen.findByText(/wstrzymany dostęp/)).toBeInTheDocument()
    expect(await screen.findByRole('grid')).toBeInTheDocument()
    expect(screen.queryByText(HINT)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'wtorek 1 grudnia: mogę, nie da się zmienić' }))
    expect(screen.getAllByText(/wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz/)).toHaveLength(2)
  })

  it('asks before leaving when the last marks were not saved', async () => {
    let down = true
    const calls = mockApi((method, path) => {
      if (path === '/api/me/requests') return [200, []]
      if (path === '/api/me/calendar' && method === 'GET') {
        return [
          200,
          { start: '2026-12-01', end: '2026-12-31', days: [], locked: [], unpublished: [], period, submitted_at: null, location_names: ['Rynek'] },
        ]
      }
      if (path === '/api/me/calendar') return down ? [500, {}] : [204, null]
      return [200, { period, days: [], submitted_at: null }]
    })
    renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <Link to="/grafik">Mój grafik</Link>
        <AvailabilityScreen companyId="c1" readOnly={false} today={TODAY} />
      </EmployeeChatProvider>,
    )
    await screen.findByText(HINT)
    fireEvent.click(screen.getByRole('button', { name: 'Nie mogę' }))
    fireEvent.click(screen.getByRole('button', { name: 'czwartek 10 grudnia: mogę' }), { detail: 0 })
    expect(await screen.findByText('Nie zapisano')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Następny miesiąc' }))
    expect(await screen.findByRole('dialog', { name: 'Zmiany się nie zapisały' })).toBeInTheDocument()
    expect(screen.getByText(/^grudzień 2026$/i)).toBeInTheDocument()

    // The same for another screen.
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    fireEvent.click(screen.getByRole('link', { name: 'Mój grafik' }))
    expect(await screen.findByRole('dialog', { name: 'Zmiany się nie zapisały' })).toBeInTheDocument()

    // Staying keeps the marks and tries once more by itself.
    down = false
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz jeszcze raz' }))
    expect(await screen.findByText('Zapisane')).toBeInTheDocument()
    const saves = calls.filter((c) => c.method === 'PUT' && c.url === '/api/me/calendar')
    expect(saves.at(-1)?.body).toMatchObject({ days: [{ date: '2026-12-10', state: 'cannot' }] })
    fireEvent.click(screen.getByRole('button', { name: 'Następny miesiąc' }))
    expect(await screen.findByText(/^styczeń 2027$/i)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('link', { name: 'Mój grafik' }))
    await waitFor(() => expect(screen.queryByRole('grid')).not.toBeInTheDocument())
  })

  it('asks before leaving while a slow save is still on its way, and leaves once it is through', async () => {
    api()
    let finish!: () => void
    const slow = new Promise<void>((resolve) => { finish = resolve })
    const respond = globalThis.fetch
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if (init.method === 'PUT') await slow
      return respond(url, init)
    })
    renderScreen(
      <EmployeeChatProvider companyId="c1" readOnly={false}>
        <Link to="/grafik">Mój grafik</Link>
        <AvailabilityScreen companyId="c1" readOnly={false} today={TODAY} />
      </EmployeeChatProvider>,
    )
    vi.useFakeTimers({ shouldAdvanceTime: true })
    try {
      fireEvent.click(await screen.findByRole('button', { name: 'czwartek 10 grudnia: mogę' }), { detail: 0 })
      expect(await screen.findByText('Zapisuję…')).toBeInTheDocument()
      await act(() => vi.advanceTimersByTimeAsync(2100))
      fireEvent.click(screen.getByRole('link', { name: 'Mój grafik' }))
      expect(await screen.findByRole('dialog', { name: 'Zmiany jeszcze się nie zapisały' })).toBeInTheDocument()
      fireEvent.click(screen.getByRole('button', { name: 'Poczekaj na zapis' }))
      await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
      expect(screen.getByRole('button', { name: 'czwartek 10 grudnia: nie mogę' })).toBeInTheDocument()

      fireEvent.click(screen.getByRole('link', { name: 'Mój grafik' }))
      expect(await screen.findByRole('dialog', { name: 'Zmiany jeszcze się nie zapisały' })).toBeInTheDocument()
      finish()
      await waitFor(() => expect(screen.queryByRole('grid')).not.toBeInTheDocument())
    } finally {
      vi.useRealTimers()
    }
  })
})
