import { fireEvent, renderHook, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { OverviewScreen } from './OverviewScreen'
import { useChosenPeriod } from './periods'
import { AsManager } from './test-utils'

const location = {
  id: 'l1',
  name: 'Wieliczka – Rynek',
  address: 'Rynek Górny 4',
  group_id: 'g1',
  group_name: 'Piekarnie pod Krakowem',
  schedule_period: 'month',
  availability_deadline_days: 7,
  archived: false,
  employees: 3,
  pending_invitations: 0,
  setup_missing: [],
  period: {
    id: 'p1',
    start: '2026-12-01',
    end: '2026-12-31',
    status: 'collecting',
    deadline: '2026-11-10',
    availability_requested_at: '2026-11-03T09:00:00+01:00',
    submitted: 1,
    missing: ['Anna Wróbel', 'Marek Zając'],
    late_days: 2,
    latest_version_id: null,
    latest_version_status: null,
    active_run_id: null,
    manual_changes: 0,
    experienced_short: [],
  },
}

const overview = {
  company_id: 'c1',
  company_name: 'Złoty Kłos',
  role: 'owner',
  subscription: { read_only: false, read_only_message: '', never_started: false, trial: false, days_left: 20, expiring_soon: false },
  groups: [{ id: 'g1', name: 'Piekarnie pod Krakowem' }],
  locations: [location],
  archived: [],
}

describe('OverviewScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows who is missing, late changes, and that the schedule can be arranged after the deadline', async () => {
    mockApi(() => [200, overview])
    renderScreen(
      <AsManager>
        <OverviewScreen today={new Date(2026, 10, 12)} />
      </AsManager>,
    )
    expect(await screen.findByText('Wieliczka – Rynek')).toBeInTheDocument()
    expect(screen.getByText('Dyspozycje wysłało: 1 z 3')).toBeInTheDocument()
    expect(screen.getByText('Anna Wróbel, Marek Zając')).toBeInTheDocument()
    expect(screen.getByText('Zmiany po terminie: 2 dni')).toBeInTheDocument()
    expect(screen.getByText(/Termin minął. Możesz układać grafik/)).toBeInTheDocument()
  })

  it('says in each location why its schedule could not be arranged', async () => {
    const second = { ...location, id: 'l2', name: 'Skawina', period: { ...location.period, id: 'p2' } }
    const run = (id: string, period: string) => ({ id, status: 'queued', period_ids: [period], error: '', versions: [], created_at: '' })
    mockApi((method, path) => {
      if (method === 'POST') return [202, [run('r1', 'p1'), run('r2', 'p2')]]
      if (path === '/api/generation-runs/r1') return [200, { ...run('r1', 'p1'), status: 'succeeded' }]
      if (path === '/api/generation-runs/r2') return [200, { ...run('r2', 'p2'), status: 'failed', error: 'Ustaw obsadę.' }]
      return [200, { ...overview, locations: [location, second] }]
    })
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Ułóż dla wszystkich' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Ułóż dla 2 lokali' }))
    const row = (await screen.findByRole('link', { name: 'Skawina' })).closest('li')!
    expect(await within(row).findByRole('alert')).toHaveTextContent('Nie udało się ułożyć grafiku.Ustaw obsadę.')
    expect(screen.getAllByRole('alert')).toHaveLength(1)
  })

  it('reminds only those who have not answered', async () => {
    const calls = mockApi((method) =>
      method === 'POST' ? [200, { period: {}, notified: 2 }] : [200, overview],
    )
    renderScreen(
      <AsManager>
        <OverviewScreen today={new Date(2026, 10, 12)} />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Przypomnij (2)' }))
    expect(await screen.findByText(/Wysłane \(2\)/)).toBeInTheDocument()
    const post = calls.find((c) => c.method === 'POST')!
    expect(post.url).toBe('/api/periods/p1/ask-availability')
    expect(post.body).toEqual({ only_missing: true })
  })

  it('arranges a schedule only when the manager confirms, warning who has not answered', async () => {
    const calls = mockApi((method) => (method === 'POST' ? [202, [{ id: 'r1', status: 'queued', period_ids: ['p1'] }]] : [200, overview]))
    renderScreen(
      <AsManager>
        <OverviewScreen today={new Date(2026, 10, 12)} />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Ułóż grafik' }))
    expect(await within(await screen.findByRole('dialog')).findByText(/Dyspozycji nie wysłali: 2 osoby/)).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Ułóż grafik' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/periods/generate')).toBe(true))
    expect(calls.find((c) => c.url === '/api/periods/generate')!.body).toEqual({ period_ids: ['p1'] })
  })

  it('warns before the deadline and about unpinned manual changes', async () => {
    const draft = { ...location.period, deadline: '2026-11-20', latest_version_id: 'v1', latest_version_status: 'draft', manual_changes: 3 }
    const early = {
      ...overview,
      locations: [
        { ...location, period: draft },
        { ...location, id: 'l2', name: 'Skawina', period: { ...draft, id: 'p2', manual_changes: 0 } },
      ],
    }
    mockApi(() => [200, early])
    renderScreen(
      <AsManager>
        <OverviewScreen today={new Date(2026, 10, 12)} />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Ułóż dla wszystkich' }))
    expect(await screen.findByText(/W 2 lokalach termin jeszcze nie minął/)).toBeInTheDocument()
    expect(screen.getByText(/Stracisz ręczne poprawki bez przypięcia: Wieliczka – Rynek: 3/)).toBeInTheDocument()
  })

  describe('has one main button for a location, decided by its stage', () => {
    const show = async (change: object, period: object | null = {}) => {
      const one = { ...location, ...change, period: period && { ...location.period, ...period } }
      mockApi(() => [200, { ...overview, locations: [one] }])
      renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
      const card = (await screen.findByRole('link', { name: 'Wieliczka – Rynek' })).closest('li')!
      const names = [...card.querySelectorAll('a, button')].map((el) => el.textContent)
      expect(names.shift()).toBe('Wieliczka – Rynek')
      return { card, names }
    }

    it('asks for availability first', async () => {
      const { names } = await show({}, { deadline: '2026-11-20', availability_requested_at: null })
      expect(names).toEqual(['Poproś o dyspozycje'])
    })

    it('reminds until the deadline', async () => {
      const { names } = await show({}, { deadline: '2026-11-20' })
      expect(names).toEqual(['Przypomnij (2)'])
    })

    it('arranges after the deadline, with a reminder beside it', async () => {
      const { card, names } = await show({}, {})
      expect(names).toEqual(['Ułóż grafik', 'Przypomnij (2)'])
      expect(within(card).getByRole('button', { name: 'Ułóż grafik' })).toHaveClass('bg-accent')
      expect(within(card).getByRole('button', { name: 'Przypomnij (2)' })).not.toHaveClass('bg-accent')
    })

    it('has only one filled button also when nobody was asked before the deadline', async () => {
      const { card, names } = await show({}, { availability_requested_at: null })
      expect(names).toEqual(['Ułóż grafik', 'Poproś o dyspozycje'])
      expect(within(card).getByRole('button', { name: 'Poproś o dyspozycje' })).not.toHaveClass('bg-accent')
    })

    it('opens a draft to check and publish', async () => {
      const { card, names } = await show({}, { status: 'draft', latest_version_id: 'v1', latest_version_status: 'draft' })
      expect(names).toEqual(['Sprawdź i opublikuj'])
      expect(within(card).getByRole('link', { name: 'Sprawdź i opublikuj' })).toHaveAttribute('href', '/kierownik/lokal/l1/grafik')
      expect(within(card).getByText('Szkic czeka na publikację')).toBeInTheDocument()
      expect(within(card).getByText('Pracownicy jeszcze nie widzą grafiku.')).toBeInTheDocument()
    })

    it('says one thing about corrections of a published schedule, not that it is published', async () => {
      const { card, names } = await show({}, { status: 'published', latest_version_id: 'v2', latest_version_status: 'draft' })
      expect(names).toEqual(['Sprawdź i opublikuj'])
      expect(within(card).getByText('Poprawki czekają na publikację')).toBeInTheDocument()
      expect(within(card).queryByText('Grafik opublikowany')).not.toBeInTheDocument()
    })

    it('says "komplet" when everyone has sent, also before the deadline', async () => {
      const { card, names } = await show({}, { deadline: '2026-11-20', submitted: 3, missing: [] })
      expect(names).toEqual(['Ułóż grafik'])
      expect(within(card).getByText('Komplet.').parentElement).toHaveTextContent('Komplet. Wszyscy wysłali dyspozycje.')
      // The tag says the same: nothing is being collected any more.
      expect(within(card).getByText('Czeka na ułożenie')).toBeInTheDocument()
      expect(within(card).queryByText('Zbieranie dyspozycji')).not.toBeInTheDocument()
    })

    it('goes on to the next period once the current schedule is out', async () => {
      const march = { ...location.period, id: 'p2', start: '2027-01-01', end: '2027-01-31', deadline: '2026-12-20' }
      const { card, names } = await show(
        { next_period: march },
        { status: 'published', latest_version_id: 'v1', latest_version_status: 'published' },
      )
      expect(names).toEqual(['Przypomnij (2)'])
      expect(within(card).getByText('Grafik w styczniu')).toBeInTheDocument()
      expect(within(card).getByText('Grafik w grudniu: opublikowany')).toBeInTheDocument()
    })

    it('asks for new dates when the last schedule is over', async () => {
      const { names } = await show(
        {},
        { start: '2026-10-01', end: '2026-10-31', status: 'published', latest_version_id: 'v1', latest_version_status: 'published' },
      )
      expect(names).toEqual(['Wybierz okres grafiku'])
    })

    it('has nothing filled once the schedule is published', async () => {
      const { card, names } = await show({}, { status: 'published', latest_version_id: 'v1', latest_version_status: 'published' })
      expect(names).toEqual(['Zobacz grafik'])
      expect(within(card).getByRole('link', { name: 'Zobacz grafik' })).not.toHaveClass('bg-accent')
    })

    it('leads to the dates when there are none yet', async () => {
      const { card } = await show({}, null)
      expect(within(card).getByRole('link', { name: 'Wybierz okres grafiku' })).toHaveAttribute('href', '/kierownik/lokal/l1/dyspozycje')
    })

    it('leads to invitations when nobody works there', async () => {
      const { names } = await show({ employees: 0 }, { missing: [], submitted: 0 })
      expect(names).toEqual(['Zaproś pracowników'])
    })
  })

  it('opens the tabs of a location on the period its row is about', async () => {
    const next = { ...location.period, id: 'p2', start: '2027-01-01', end: '2027-01-31', latest_version_id: 'v2', latest_version_status: 'draft', status: 'draft' }
    const current = { ...location.period, status: 'published', latest_version_id: 'v1', latest_version_status: 'published' }
    mockApi(() => [200, { ...overview, locations: [{ ...location, id: 'l9', period: current, next_period: next }] }])
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 11, 5)} /></AsManager>)
    fireEvent.click(await screen.findByRole('link', { name: 'Sprawdź i opublikuj' }))
    expect(renderHook(() => useChosenPeriod('l9')).result.current[0]).toBe('p2')
  })

  it('says in one sentence what waits, and lists those locations first in their group', async () => {
    const period = (over: object) => ({ ...location.period, deadline: '2026-11-20', ...over })
    const published = { status: 'published', latest_version_id: 'v', latest_version_status: 'published' }
    const locations = [
      { ...location, id: 'a', name: 'Bochnia', period: period(published) },
      { ...location, id: 'b', name: 'Dobczyce', period: period({}) },
      { ...location, id: 'c', name: 'Skawina', period: period({}) },
      { ...location, id: 'd', name: 'Wieliczka', period: period({ status: 'draft', latest_version_id: 'v', latest_version_status: 'draft' }) },
    ]
    let answer = locations
    mockApi((method) => (method === 'POST' ? [200, { period: {}, notified: 2 }] : [200, { ...overview, locations: answer }]))
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    expect(
      await screen.findByText('1 lokal czeka na publikację, 2 zbierają dyspozycje (termin pt 20 listopada).'),
    ).toBeInTheDocument()
    const order = () => screen.getAllByRole('listitem').map((row) => within(row).getAllByRole('link')[0].textContent)
    expect(order()).toEqual(['Wieliczka', 'Dobczyce', 'Skawina', 'Bochnia'])
    expect(screen.getByRole('link', { name: 'Wieliczka' }).closest('li')).toHaveClass('border-l-ink')
    expect(screen.getByRole('link', { name: 'Skawina' }).closest('li')).not.toHaveClass('border-l-ink')

    // The last answers come in while the list is open: the sentence follows, the rows stay where they are.
    answer = locations.map((l) => (l.id === 'c' ? { ...l, period: period({ missing: [], submitted: 3 }) } : l))
    fireEvent.click(screen.getAllByRole('button', { name: 'Przypomnij (2)' })[0])
    expect(await screen.findByText(/^1 lokal czeka na publikację, 1 czeka na ułożenie grafiku, 1 zbiera/)).toBeInTheDocument()
    expect(order()).toEqual(['Wieliczka', 'Dobczyce', 'Skawina', 'Bochnia'])
  })

  describe('a location before its first schedule', () => {
    const fresh = { ...location, id: 'l2', name: 'Skawina', employees: 0, period: null, setup_missing: ['staffing', 'employees'] }
    const setup = {
      positions: [{ id: 'p1', name: 'Kelner' }, { id: 'p2', name: 'Kucharz' }],
      shift_types: [{ id: 's1', name: 'Ranna' }],
      staffing: [],
    }
    const show = (locations: object[], periods: object[] = [], readOnly = false, there: object = setup) => {
      mockApi((_method, path) => {
        if (path.endsWith('/setup')) return [200, there]
        if (path.endsWith('/periods')) return [200, periods]
        return [200, { ...overview, subscription: { ...overview.subscription, read_only: readOnly }, locations }]
      })
      renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    }

    it('has five numbered steps with one button, for the step to do now', async () => {
      show([fresh])
      const steps = await screen.findByRole('list', { name: 'Kroki do pierwszego grafiku' })
      expect(screen.getByText('Krok 3 z 5')).toBeInTheDocument()
      await within(steps).findByText('Kelner, Kucharz')
      expect(within(steps).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
        'Zrobione:StanowiskaKelner, Kucharz',
        'Zrobione:Zmiany i godzinyRanna',
        '3Teraz:ObsadaIle osób potrzeba na każdej zmianie.Ustaw obsadę',
        '4Potem:PracownicyWystarczą numery telefonów.',
        '5Potem:Okres grafikuDni, na które układasz grafik, i termin dyspozycji.',
      ])
      const [button, ...others] = within(steps).getAllByRole('link')
      expect(button).toHaveAttribute('href', '/kierownik/lokal/l2/ustawienia#obsada')
      expect(others).toEqual([])
    })

    it('counts the positions and shifts it does not name, not people', async () => {
      const named = (names: string[]) => names.map((name) => ({ id: name, name }))
      show([fresh], [], false, {
        ...setup,
        positions: named(['Kelner', 'Kucharz', 'Barista', 'Kasjer', 'Cukiernik']),
        shift_types: named(['ranna 2', 'ranna 1', 'ranna', 'a', 'b', 'c', 'd', 'e', 'f']),
      })
      const steps = await screen.findByRole('list', { name: 'Kroki do pierwszego grafiku' })
      expect(await within(steps).findByText('Kelner, Kucharz, Barista i 2 inne stanowiska')).toBeInTheDocument()
      expect(within(steps).getByText('ranna 2, ranna 1, ranna i 6 innych zmian')).toBeInTheDocument()
    })

    it('draws only the first of several whole, so the screen has one main button', async () => {
      show([fresh, { ...fresh, id: 'l3', name: 'Niepołomice', setup_missing: [] }])
      expect(await screen.findAllByRole('list', { name: 'Kroki do pierwszego grafiku' })).toHaveLength(1)
      const second = screen.getByRole('link', { name: 'Niepołomice' }).closest('li')!
      expect(second).toHaveTextContent('Krok 5 z 5: Okres grafiku')
      expect(within(second).getByRole('link', { name: 'Wybierz okres grafiku' })).toHaveClass('bg-surface')
      expect(screen.getByRole('link', { name: 'Ustaw obsadę' })).toHaveClass('bg-accent')
    })

    it('goes on with the steps when the period was chosen before the rest', async () => {
      show([{ ...fresh, period: location.period }], [{ id: 'p1', status: 'collecting', published_version_id: null }])
      expect(await screen.findByRole('link', { name: 'Ustaw obsadę' })).toBeInTheDocument()
      // The sentence at the top is about the steps too, not about the period.
      expect(screen.getByText('Zanim ułożysz pierwszy grafik, przygotuj lokal.')).toBeInTheDocument()
    })

    it('does not go back to them once a schedule was published', async () => {
      show([{ ...fresh, employees: 3, period: location.period }], [{ id: 'p0', status: 'published', published_version_id: 'v1' }])
      expect(await screen.findByText('Dyspozycje wysłało: 1 z 3')).toBeInTheDocument()
      expect(screen.queryByText('Krok 3 z 5')).not.toBeInTheDocument()
    })

    it('has no button when the company can only look', async () => {
      show([fresh], [], true)
      expect(await screen.findByText('Krok 3 z 5')).toBeInTheDocument()
      expect(screen.queryByRole('link', { name: 'Ustaw obsadę' })).not.toBeInTheDocument()
    })
  })

  it('offers to copy a message instead of a reminder while nobody has accepted the invitation', async () => {
    mockApi(() => [200, { ...overview, locations: [{ ...location, not_joined: 3, period: { ...location.period, deadline: '2026-11-20' } }] }])
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    expect(await screen.findByRole('button', { name: 'Skopiuj wiadomość dla pracowników' })).toBeInTheDocument()
    expect(screen.getByText(/Prośby nikt jeszcze nie widzi/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Przypomnij/ })).not.toBeInTheDocument()
  })

  it('offers a group only when there are two locations to put in it', async () => {
    mockApi(() => [200, { ...overview, groups: [], locations: [{ ...location, group_id: null, group_name: null }] }])
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    expect(await screen.findByRole('button', { name: 'Nowy lokal' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Nowa grupa' })).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Bez grupy' })).not.toBeInTheDocument()
  })

  it('says why an archived location was not brought back', async () => {
    mockApi((method) =>
      method === 'PATCH'
        ? [409, { detail: 'Masz już lokal o tej nazwie.' }]
        : [200, { ...overview, archived: [{ id: 'l2', name: 'Kiosk' }] }],
    )
    renderScreen(<AsManager><OverviewScreen today={new Date(2026, 10, 12)} /></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Przywróć' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Masz już lokal o tej nazwie.')
  })

  it('has an empty state and an error state', async () => {
    mockApi(() => [200, { ...overview, locations: [] }])
    const { unmount } = renderScreen(
      <AsManager>
        <OverviewScreen />
      </AsManager>,
    )
    expect(await screen.findByText('Zacznij od lokalu')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Nowy lokal' }))
    expect(await screen.findByRole('dialog', { name: 'Nowy lokal' })).toBeInTheDocument()
    unmount()
    mockApi(() => [500, {}])
    renderScreen(
      <AsManager>
        <OverviewScreen />
      </AsManager>,
    )
    expect(await screen.findByRole('alert')).toHaveTextContent('Nie udało się wczytać lokali')
  })
})
