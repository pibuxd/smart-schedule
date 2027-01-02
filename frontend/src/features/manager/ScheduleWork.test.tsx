import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { openMenu } from '../../test/menu'
import { mockApi, renderScreen } from '../../test/render'
import { findSelect } from '../../test/select'
import { AssistantDrawerContext } from './assistant-drawer'
import { explanation, fine, openInTable, period, scores, shift, version } from './schedule-test-data'
import { ScheduleScreen } from './ScheduleScreen'
import { AsManager } from './test-utils'

// The way through a schedule: from a number or a list to the shift it is about, its card beside the table, arranging and
// publishing. What the parts of the screen show is in ScheduleScreen.test.tsx.

/** Two shifts without a person, a rule that single shifts break and one that only several together do. */
const twoHoles = {
  ...version,
  shifts: [...version.shifts, shift('s4', '2026-12-02', null, { start_time: '14:00', end_time: '22:00', shift_type_id: 'st2', shift_type_name: 'Nocna' })],
  scores: { ...scores, holes: 2, slots: 4 },
  rules: [
    {
      code: 'min_rest_between_shifts',
      label: 'Odpoczynek między zmianami',
      hard: false,
      percent: 50,
      broken: 1,
      examples: ['Marek Zając ma 8 h przerwy.'],
      breaches: [{ text: 'Marek Zając ma 8 h przerwy.', shift_ids: ['s2'] }],
    },
    {
      code: 'hours_target',
      label: 'Cel godzin',
      hard: false,
      percent: 80,
      broken: 1,
      examples: ['Anna Wróbel ma 8 h, a cel to 100 h.'],
      breaches: [{ text: 'Anna Wróbel ma 8 h, a cel to 100 h.', shift_ids: ['s1', 's2'], together: true }],
    },
  ],
}

type Answers = { version?: unknown; period?: unknown; more?: (method: string, path: string) => [number, unknown] | undefined }

function api({ version: shown = twoHoles, period: current = period, more }: Answers = {}) {
  return mockApi((method, path) => {
    const own = more?.(method, path)
    if (own) return own
    if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [current]]
    if (method === 'GET' && path === '/api/versions/v1') return [200, shown]
    if (method === 'GET' && path.endsWith('/explain')) return [200, explanation]
    if (method === 'POST' && path.endsWith('/check')) return [200, fine]
    if (method === 'PATCH') return [200, fine]
    return [404, { detail: 'Nie ma.' }]
  })
}

const show = () =>
  renderScreen(
    <AsManager>
      <ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} />
    </AsManager>,
  )

const chip = (id: string) => document.querySelector<HTMLElement>(`[data-shift="${id}"]`)!
/** A window wide enough for the card of a shift beside the table. */
const wideWindow = () => vi.stubGlobal('matchMedia', (query: string) => ({ matches: query === '(min-width: 80rem)' }))

describe('leading to what is wrong', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('goes from the number of empty shifts to the first one, and with "Następny brak" round all of them', async () => {
    api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: '2 z 4 zmian bez obsady. Pokaż braki' }))
    expect(chip('s3')).toHaveFocus()
    const next = screen.getAllByRole('button', { name: 'Następny brak' })[0]
    fireEvent.click(next)
    expect(chip('s4')).toHaveFocus()
    fireEvent.click(next)
    expect(chip('s3')).toHaveFocus()
  })

  it('opens the list behind a percentage and puts the keyboard on its heading', async () => {
    api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^91,3.% zasady kierownika\. 2 złamane$/ }))
    const rules = screen.getByRole('heading', { name: 'Jak grafik trzyma się zasad' }).closest('details')!
    expect(rules).toHaveAttribute('open')
    expect(rules.querySelector('summary')).toHaveFocus()
    fireEvent.click(screen.getByRole('button', { name: /prośby pracowników\. 1 niespełniona$/ }))
    expect(screen.getByRole('heading', { name: 'Niespełnione prośby' }).closest('details')).toHaveAttribute('open')
  })

  it('leads from the manager’s orders, which count in the percentage of the rules', async () => {
    const unmet_requests = [{ employee_name: 'Anna Wróbel', text: 'Anna ma zamykać w piątki.', kind: 'instruction', percent_kept: 0, shift_ids: ['s1'] }]
    api({ version: { ...twoHoles, rules: [], unmet_requests, unmet_request_count: 0 } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /zasady kierownika\. 1 polecenie niespełnione$/ }))
    expect(document.activeElement).toHaveTextContent('Twoje polecenia, których nie udało się spełnić w całości')
    fireEvent.click(screen.getByRole('button', { name: 'Pokaż w grafiku: Anna ma zamykać w piątki.' }))
    expect(chip('s1')).toHaveFocus()
  })

  it('has a sentence, not a key, where nothing was measured, and then a link to the rules', async () => {
    const nothing = { ...scores, holes: 0, rules_measured: false, requests_measured: false }
    api({ version: { ...twoHoles, rules: [], unmet_requests: [], unmet_request_count: 0, scores: { ...nothing, unscored_requests: 0 } } })
    show()
    const marks = within(await screen.findByRole('region', { name: 'Ocena grafiku' }))
    expect(marks.queryByRole('button')).not.toBeInTheDocument()
    expect(marks.getByText('3 z 3')).toBeInTheDocument()
    expect(marks.getByText('Bez zasad')).toBeInTheDocument()
    expect(marks.getByText('Bez próśb')).toBeInTheDocument()
    expect(marks.getByRole('link', { name: 'Ustaw zasady' })).toHaveAttribute('href', '/kierownik/lokal/l1/zasady')
  })

  it('marks the shifts that break a rule by themselves, not those that do only together', async () => {
    api()
    show()
    expect(await screen.findByRole('button', { name: /^Marek Zając.*łamie zasadę$/ })).toBe(chip('s2'))
    expect(chip('s1')).not.toHaveAccessibleName(/łamie zasadę/)
    fireEvent.click(chip('s2'))
    const sheet = await screen.findByRole('dialog')
    // Its card names both.
    expect(await within(sheet).findByText('Odpoczynek między zmianami: Marek Zając ma 8 h przerwy.')).toBeInTheDocument()
    expect(within(sheet).getByText('Cel godzin: Anna Wróbel ma 8 h, a cel to 100 h.')).toBeInTheDocument()
  })

  it('shows all shifts of a breach one after another and comes back to the list', async () => {
    api()
    show()
    fireEvent.click(await screen.findByRole('heading', { name: 'Jak grafik trzyma się zasad' }))
    const row = screen.getByRole('button', { name: 'Pokaż w grafiku: Cel godzin: Anna Wróbel ma 8 h, a cel to 100 h.' })
    fireEvent.click(row)
    expect(chip('s1')).toHaveFocus()
    expect([chip('s1'), chip('s2'), chip('s3')].map((c) => c.classList.contains('ring-3'))).toEqual([true, true, false])
    const notes = screen.getAllByRole('status').map((note) => note.textContent)
    expect(notes.some((text) => text?.startsWith('Cel godzin: Anna Wróbel ma 8 h, a cel to 100 h.'))).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Następna zmiana (1 z 2)' }))
    expect(chip('s2')).toHaveFocus()
    fireEvent.click(screen.getByRole('button', { name: 'Wróć do listy' }))
    expect(row).toHaveFocus()
    expect(chip('s1')).not.toHaveClass('ring-3')
  })
})

describe('the days above the table', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('says how many shifts are empty on each day, is one stop of Tab and leads to the day', async () => {
    api({ version: { ...twoHoles, today: '2026-12-01' } })
    show()
    const days = within(await screen.findByRole('toolbar', { name: 'Dni grafiku' })).getAllByRole('button')
    expect(days.map((day) => day.getAttribute('aria-label'))).toEqual(['wt 1 grudnia', 'śr 2 grudnia, bez obsady: 2'])
    expect(days[0]).toHaveAttribute('aria-current', 'date')
    // The day on screen: the first one that needs somebody.
    expect(days.map((day) => day.tabIndex)).toEqual([-1, 0])
    days[1].focus()
    fireEvent.keyDown(days[1], { key: 'ArrowLeft' })
    expect(days[0]).toHaveFocus()
    fireEvent.click(days[0])
    expect(screen.getByRole('rowheader', { name: /^wt 1 grudnia/ })).toHaveFocus()
    expect(days.map((day) => day.tabIndex)).toEqual([0, -1])
    fireEvent.click(days[1])
    expect(chip('s3')).toHaveFocus()
  })

  it('has a plain table for a screen reader and "Zmiana" on every day of a draft', async () => {
    openInTable()
    api()
    show()
    const table = await screen.findByRole('table', { name: 'Zmiany dzień po dniu' })
    for (const name of ['Dzień', 'Ranna · Sprzedawca, 6:00–14:00', 'Nocna · Sprzedawca, 14:00–22:00']) {
      expect(within(table).getByRole('columnheader', { name })).toBeInTheDocument()
    }
    // One position in the whole schedule: nothing to tell apart.
    expect(within(table).queryByText('Sprzedawca')).not.toBeInTheDocument()
    expect(within(table).getAllByRole('rowheader')).toHaveLength(2)
    fireEvent.click(within(table).getByRole('button', { name: 'Dodaj zmianę, wt 1 grudnia' }))
    expect(await screen.findByRole('dialog', { name: 'Dodaj zmianę' })).toBeInTheDocument()
  })
})

describe('two views of the schedule', () => {
  afterEach(() => vi.unstubAllGlobals())

  const leader = { position_id: 'pos2', position_name: 'Kierownik zmiany' }
  const shifts = [
    ...twoHoles.shifts,
    // Before the morning shift, though its kind comes later in the table.
    shift('s5', '2026-12-02', ['e1', 'Anna Wróbel'], { ...leader, start_time: '05:00', shift_type_id: 'st2', shift_type_name: 'Nocna' }),
    shift('s6', '2026-12-02', null, { ...leader, start_time: '14:00', end_time: '22:00', shift_type_id: 'st2', shift_type_name: 'Nocna' }),
    shift('s7', '2026-12-01', null, { ...leader, start_time: '14:00', end_time: '22:00', shift_type_id: 'st2', shift_type_name: 'Nocna' }),
  ]
  const both = async () => {
    const views = within(await screen.findByRole('group', { name: 'Widok grafiku' }))
    return { table: views.getByRole('button', { name: 'Tabela' }), people: views.getByRole('button', { name: 'Ludzie i godziny' }) }
  }

  it('starts with people and their hours and remembers the view chosen last', async () => {
    api({ version: { ...twoHoles, shifts } })
    show()
    const views = await both()
    expect(views.people).toHaveAttribute('aria-pressed', 'true')
    expect(chip('s1')).toHaveTextContent(/^6:00–14:00Anna Wróbel$/)
    fireEvent.click(views.table)
    expect(views.table).toHaveAttribute('aria-pressed', 'true')
    expect(chip('s1')).toHaveTextContent(/^Anna Wróbel$/)
    expect(screen.getByRole('columnheader', { name: 'Ranna · Sprzedawca, 6:00–14:00' })).toBeInTheDocument()
    cleanup()
    show()
    expect((await both()).table).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click((await both()).people)
    expect(chip('s1')).toHaveTextContent(/^6:00–14:00Anna Wróbel$/)
  })

  it('shows people by their hours, and a position only where it is not the usual one or nobody is there', async () => {
    api({ version: { ...twoHoles, shifts } })
    show()
    fireEvent.click((await both()).people)
    const table = screen.getByRole('table', { name: 'Zmiany dzień po dniu' })
    expect(within(table).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(['Dzień', 'Rano', 'Po południu'])
    const day = screen.getByRole('rowheader', { name: /^śr 2 grudnia/ }).closest<HTMLElement>('[role="row"]')!
    const [morning, later] = within(day).getAllByRole('cell').map((cell) => within(cell).getAllByRole('button').map((b) => b.textContent))
    expect(morning).toEqual(['5:00–14:00Anna WróbelKierownik zmiany', '6:00–14:00Bez obsadySprzedawca'])
    expect(later).toEqual(['14:00–22:00Bez obsadyKierownik zmiany', '14:00–22:00Bez obsadySprzedawca'])
    expect(chip('s5')).toHaveAccessibleName('Anna Wróbel, 05:00–14:00, Kierownik zmiany')
    expect(screen.getByText('bez etykiety: Sprzedawca')).toBeInTheDocument()
    // No names of shifts; the kind of the shift is in its card.
    expect(within(table).queryByText('Ranna')).not.toBeInTheDocument()
  })

  it('leads from one empty shift to the next in the order on screen', async () => {
    api({ version: { ...twoHoles, shifts } })
    show()
    fireEvent.click((await both()).people)
    const next = screen.getAllByRole('button', { name: /^Następny brak/ })[0]
    const visited = ['s7', 's3', 's6', 's4', 's7'].map((id) => {
      fireEvent.click(next)
      return document.activeElement === chip(id)
    })
    expect(visited).toEqual([true, true, true, true, true])
  })
})

describe('the card of a shift beside the table', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('stays open after a change and goes on to the next empty shift', async () => {
    wideWindow()
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: '2 z 4 zmian bez obsady. Pokaż braki' }))
    fireEvent.click(chip('s3'))
    const panel = await screen.findByRole('dialog', { name: 'Ranna, śr 2 grudnia' })
    // The table is not covered: it can be read and pressed.
    expect(screen.getByRole('table', { name: 'Zmiany dzień po dniu' })).toBeInTheDocument()
    expect(chip('s3')).toHaveClass('ring-3')
    fireEvent.click(await within(panel).findByRole('button', { name: 'Wpisz: Anna Wróbel' }))
    expect(await within(panel).findByText('Zapisane.')).toBeInTheDocument()
    expect(calls.find((c) => c.method === 'PATCH')!.body).toMatchObject({ changes: [{ shift_id: 's3', employee_id: 'e1' }] })
    fireEvent.click(within(panel).getByRole('button', { name: 'Następny brak' }))
    expect(await screen.findByRole('dialog', { name: 'Nocna, śr 2 grudnia' })).toBeInTheDocument()
    expect(screen.queryByText('Zapisane.')).not.toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('group', { name: 'Nocna, śr 2 grudnia' })).toHaveFocus())
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    await waitFor(() => expect(chip('s4')).toHaveFocus())
  })

  it('opens over the table when the window is narrow or the assistant stands there', async () => {
    api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Anna Wróbel/ }))
    await screen.findByRole('dialog')
    expect(screen.queryByRole('table', { name: 'Zmiany dzień po dniu' })).not.toBeInTheDocument()
    cleanup()

    wideWindow()
    const chat = { open: true, openChat: vi.fn(), showLocation: vi.fn(), showPeriod: vi.fn() }
    renderScreen(
      <AsManager>
        <AssistantDrawerContext.Provider value={chat}>
          <ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} />
        </AssistantDrawerContext.Provider>
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: /^Anna Wróbel/ }))
    await screen.findByRole('dialog')
    expect(screen.queryByRole('table', { name: 'Zmiany dzień po dniu' })).not.toBeInTheDocument()
  })
})

describe('arranging again', () => {
  afterEach(() => vi.unstubAllGlobals())

  const run = {
    id: 'r1',
    status: 'running',
    different: false,
    period_ids: ['p1'],
    created_at: '2026-11-26T10:00:00+01:00',
    started_at: '2026-11-26T10:00:00+01:00',
    facts: { shifts: 4, people: 2, answered: 1, rules: 2 },
    error: '',
    versions: [],
  }
  /** Arranging goes on until `end` says how it ended. */
  const arranging = () => {
    let status = 'running'
    const arranged = { id: 'v2', number: 2, period_id: 'p1', location_id: 'l1', location_name: 'Rynek', scores: { ...scores, holes: 1, slots: 4 } }
    mockApi((method, path) => {
      if (method === 'POST' && path.endsWith('/cancel')) status = 'cancelled'
      const over = status !== 'running'
      if (path === '/api/generation-runs/r1') return [200, { ...run, status, versions: status === 'succeeded' ? [arranged] : [] }]
      if (path === '/api/versions/v1') return [200, { ...twoHoles, period: { ...period, active_run_id: over ? null : 'r1' } }]
      if (path === '/api/versions/v2') return [200, { ...twoHoles, id: 'v2', number: 2 }]
      const latest_version_id = status === 'succeeded' ? 'v2' : 'v1'
      return [200, [{ ...period, active_run_id: over ? null : 'r1', latest_version_id }]]
    })
    return (how: string) => (status = how)
  }

  it('shows the work in the card, without another way to start it, and then a slip with what came out', async () => {
    const end = arranging()
    show()
    expect(await screen.findByRole('button', { name: /^Anna Wróbel/ })).toBeInTheDocument()
    expect(screen.getByText('Układam grafik…')).toBeInTheDocument()
    expect(screen.getByText('2 osoby, z dyspozycjami: 1')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ułóż ponownie' })).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Widełki godzin' })).not.toBeInTheDocument()

    end('succeeded')
    const slip = (await screen.findByText('Ułożone.', undefined, { timeout: 5000 })).closest('[role="status"]')
    expect(slip).toHaveTextContent('3 z 4 zmian ma obsadę.')
    expect(slip).toHaveTextContent('To szkic. Pracownicy zobaczą go, gdy go opublikujesz.')
    expect(await screen.findByRole('button', { name: 'Ułóż ponownie' })).toBeInTheDocument()
  }, 10_000)

  it('says that nothing has changed after "Anuluj"', async () => {
    arranging()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Anuluj' }))
    const slip = await screen.findByText('Anulowane.', undefined, { timeout: 5000 })
    expect(slip.closest('[role="status"]')).toHaveTextContent('Nic się nie zmieniło.')
  }, 10_000)
})

describe('publishing', () => {
  afterEach(() => vi.unstubAllGlobals())

  const at = '2026-11-26T10:00:00+01:00'
  const publish = async (answer: Record<string, unknown>) => {
    let published = false
    const now = { status: 'published', published_version_id: 'v1', latest_version_status: 'published' }
    const calls = mockApi((method, path) => {
      if (method === 'POST') {
        published = true
        return [200, { ...version.history[0], status: 'published', published_at: at, ...answer }]
      }
      const state = published ? { ...period, ...now } : period
      if (path === '/api/versions/v1') {
        return [200, published ? { ...twoHoles, status: 'published', editable: false, published_at: at, period: state } : twoHoles]
      }
      return [200, [state]]
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Opublikuj' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Opublikuj mimo braków' }))
    await screen.findByRole('button', { name: 'Popraw grafik' })
    return calls
  }
  const slip = (word: string) => screen.getByText(word).closest<HTMLElement>('[role="status"]')!

  it('leaves a slip with what the server counted and who has to be told, through every later reading', async () => {
    const calls = await publish({ correction: false, seen_by: 23, notified: 23, not_joined: ['Ewa Lis', 'Jan Kot'] })
    expect(slip('Opublikowane.')).toHaveTextContent('23 osoby widzą już swoje zmiany.')
    expect(slip('Opublikowane.')).toHaveTextContent(
      'Grafiku jeszcze nie widzą: Ewa Lis, Jan Kot. Najpierw muszą przyjąć zaproszenie.',
    )
    // The screen reader goes on from the slip, not from the top of the page.
    await waitFor(() => expect(slip('Opublikowane.').parentElement).toHaveFocus())
    expect(calls.filter((c) => c.url === '/api/versions/v1').length).toBeGreaterThan(1)
    fireEvent.click(within(slip('Opublikowane.')).getByRole('button', { name: 'Zamknij' }))
    expect(screen.queryByText('Opublikowane.')).not.toBeInTheDocument()
  })

  it('says after a correction how many people have other shifts', async () => {
    await publish({ correction: true, seen_by: 23, changed_people: ['Anna Wróbel'], not_joined: ['Ewa Lis'] })
    expect(slip('Poprawione.')).toHaveTextContent('1 osoba ma inne zmiany.')
    expect(slip('Poprawione.')).toHaveTextContent('Grafiku jeszcze nie widzi: Ewa Lis. Najpierw musi przyjąć zaproszenie.')
  })

  it('gives the words for those who have not joined yet, without their names, and nothing when everybody has', async () => {
    const writeText = vi.fn(async () => {})
    vi.stubGlobal('navigator', Object.assign(Object.create(window.navigator), { clipboard: { writeText } }))
    await publish({ correction: false, seen_by: 23, not_joined: ['Ewa Lis'] })
    fireEvent.click(within(slip('Opublikowane.')).getByRole('button', { name: 'Skopiuj wiadomość dla pracowników' }))
    expect(await within(slip('Opublikowane.')).findByText(/^Skopiowane\./)).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith(expect.stringMatching(/^Cześć! Grafik na dni od 1 do \d+ grudnia jest gotowy\./))
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining('Lis'))
    cleanup()
    await publish({ correction: false, seen_by: 24, not_joined: [] })
    expect(slip('Opublikowane.')).toHaveTextContent('24 osoby widzą już swoje zmiany.')
    expect(screen.queryByRole('button', { name: 'Skopiuj wiadomość dla pracowników' })).not.toBeInTheDocument()
  })

  it('has one tag for a correction that waits, and says the same on the list of periods', async () => {
    const waiting = { ...period, status: 'published', published_version_id: 'v0', latest_version_status: 'draft' }
    const other = { ...period, id: 'p0', start: '2026-10-01', end: '2026-10-31', status: 'published', published_version_id: 'v9' }
    api({
      version: { ...twoHoles, period: waiting },
      more: (_, path) => (path === '/api/locations/l1/periods' ? [200, [other, waiting]] : undefined),
    })
    show()
    expect(await screen.findByText('Poprawki czekają na publikację')).toBeInTheDocument()
    expect(screen.getByText('Pracownicy widzą na razie wersję bez poprawek.')).toBeInTheDocument()
    expect(screen.queryByText('Opublikowany')).not.toBeInTheDocument()
    expect(screen.queryByText('Szkic')).not.toBeInTheDocument()
    expect(await findSelect('Okres grafiku')).toHaveTextContent('(poprawki czekają na publikację)')
    expect(await openMenu('Więcej')).toEqual(['Usuń szkic'])
  })
})
