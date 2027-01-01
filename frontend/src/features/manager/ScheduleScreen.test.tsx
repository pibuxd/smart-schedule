import { act, cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { chooseDate } from '../../test/date'
import { chooseOption, findSelect, openSelect } from '../../test/select'
import { ScheduleScreen } from './ScheduleScreen'
import { AsManager } from './test-utils'
import { UndoProvider } from './Undo'

const period = {
  id: 'p1',
  location_id: 'l1',
  start: '2026-12-01',
  end: '2026-12-02',
  status: 'draft',
  deadline: '2026-11-24',
  availability_requested_at: null,
  published_version_id: null,
  latest_version_id: 'v1',
  latest_version_status: 'draft',
  active_run_id: null,
  manual_changes: 0,
  experienced_short: [],
  missing_availability: 0,
}

const scores = {
  holes: 1,
  slots: 3,
  manager_rules: 91.25,
  employee_requests: 88,
  stability_changes: 0,
  hard_violations: 0,
  unmeasured_rules: 1,
  unscored_requests: 2,
  is_complete: false,
  is_valid: true,
  notes: [],
}

function shift(id: string, date: string, employee: [string, string] | null, extra = {}) {
  return {
    id,
    date,
    start_time: '06:00',
    end_time: '14:00',
    hours: 8,
    shift_type_id: 'st1',
    shift_type_name: 'Ranna',
    position_id: 'pos1',
    position_name: 'Sprzedawca',
    employee_id: employee?.[0] ?? null,
    employee_name: employee?.[1] ?? '',
    pinned: false,
    manual: false,
    borrowed: false,
    wish: employee ? 'neutral' : null,
    problems: [],
    past: false,
    forced: false,
    overridden: [],
    ...extra,
  }
}

const version = {
  id: 'v1',
  number: 1,
  status: 'draft',
  created_at: '2026-11-25T10:00:00+01:00',
  published_at: null,
  editable: true,
  period,
  location_id: 'l1',
  location_name: 'Wieliczka – Rynek',
  scores,
  shifts: [
    shift('s1', '2026-12-01', ['e1', 'Anna Wróbel'], { pinned: true }),
    shift('s2', '2026-12-01', ['e2', 'Marek Zając'], { wish: 'neutral', manual: true }),
    shift('s3', '2026-12-02', null),
  ],
  employees: [
    { id: 'e1', name: 'Anna Wróbel', position_ids: ['pos1'], hours: 8, shifts: 1, hours_total: 8, hours_missing: 92, target_hours: 100, max_hours: 120, active: true },
    { id: 'e2', name: 'Marek Zając', position_ids: ['pos1'], hours: 8, shifts: 1, hours_total: 8, hours_missing: 0, target_hours: null, max_hours: null, active: true },
  ],
  positions: [{ id: 'pos1', name: 'Sprzedawca' }],
  hard_problems: [],
  accepted_problems: [],
  rules: [
    { code: 'max_consecutive_days', label: 'Dni pracy z rzędu', hard: false, percent: 100, broken: 0, examples: [] },
    { code: 'fair_closings', label: 'Równy podział zamknięć', hard: false, percent: null, broken: 0, examples: [] },
  ],
  unmet_requests: [
    { employee_name: 'Marek Zając', text: 'Prosi o wolne 1 grudnia.', kind: 'text', percent_kept: 0 },
    { employee_name: 'Anna Wróbel', text: 'Nie chcę zamykać w piątki.', kind: 'unscored', percent_kept: null },
  ],
  unmet_request_count: 1,
  notes: ['Grafik ułożony w 12 s.'],
  changed_people: [] as string[],
  not_joined: [] as string[],
  restorable: false,
  today: '2026-11-26',
  history: [
    { id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, generated: true, created_by_name: 'Teresa Gawlik' },
  ],
}

const explanation = {
  shift: shift('s3', '2026-12-02', null),
  summary: 'Tę zmianę może wziąć 1 osoba z listy niżej.',
  candidates: [
    {
      employee_id: 'e1',
      name: 'Anna Wróbel',
      current: false,
      possible: true,
      can_force: false,
      problems: [],
      clash: false,
      notes: [],
      wish: 'prefer',
      hours: 16,
      target_hours: 100,
      max_hours: 120,
      holes: 0,
      manager_rules: 92,
      employee_requests: 90,
    },
    {
      employee_id: 'e2',
      name: 'Marek Zając',
      current: false,
      possible: false,
      can_force: true,
      problems: ['Marek Zając ma zaznaczone „nie mogę” (02.12 Ranna 06:00–14:00).'],
      clash: false,
      notes: [],
      wish: 'cannot',
      hours: 16,
      target_hours: null,
      max_hours: null,
      holes: 0,
      manager_rules: 91,
      employee_requests: 80,
    },
  ],
  history: [
    { at: '2026-11-20T10:00:00+01:00', reason: 'offer', from_name: 'Ola Kos', to_name: '', by_name: 'Piotr' },
  ],
}

const fine = { ok: true, problems: [], warnings: [], before: scores, after: scores, clashes: [], problems_if_removed: [], ok_if_removed: true }

// Marek works at Rynek at the same time; the explanation offers to move him here.
const busyElsewhere = {
  ...explanation,
  candidates: [
    {
      ...explanation.candidates[1],
      problems: ['Marek Zając ma dwie zmiany w tym samym czasie: wt. 02.12 Ranna i Rynek 06:00–14:00.'],
      clash: true,
      wish: 'neutral',
    },
  ],
}

function clashCheck(clash: Record<string, unknown> = {}) {
  const item = {
    shift_id: 'r1',
    employee_id: 'e2',
    kind: 'published',
    location_name: 'Rynek',
    text: 'Marek Zając ma w tym czasie zmianę w grafiku lokalu Rynek: wt. 02.12, 06:00–14:00.',
    can_remove: true,
    reason: '',
    ...clash,
  }
  return { ...fine, ok: false, problems: ['Marek Zając ma dwie zmiany w tym samym czasie.'], clashes: [item], ok_if_removed: item.can_remove }
}

function api(overrides: Record<string, unknown> = {}) {
  return mockApi((method, path) => {
    if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [overrides.period ?? period]]
    if (method === 'GET' && path === '/api/versions/v1') return [200, overrides.version ?? version]
    if (method === 'GET' && path.endsWith('/explain')) return [200, overrides.explanation ?? explanation]
    if (method === 'GET' && path === '/api/versions/v1/employees/e2/fit') {
      return [
        200,
        [
          { shift_id: 's1', fit: 'cannot', reason: 'ma inną zmianę w tym czasie' },
          { shift_id: 's3', fit: 'prefer', reason: 'chętnie' },
        ],
      ]
    }
    if (method === 'POST' && path.endsWith('/check')) return [200, overrides.check ?? fine]
    if (method === 'PATCH') return [200, fine]
    if (method === 'POST' && path.endsWith('/publish')) return [200, version.history[0]]
    if (method === 'POST' && path.endsWith('/pin')) return [200, { ok: true }]
    if (method === 'POST' && path.endsWith('/restore')) return [201, { ...version.history[0], id: 'v4', number: 4 }]
    if (method === 'POST' && path.endsWith('/seats')) return [201, shift('s4', '2026-12-02', null)]
    if (method === 'DELETE') return [204, null]
    return [404, { detail: 'Nie ma.' }]
  })
}

function show() {
  return renderScreen(
    <AsManager>
      <ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} />
    </AsManager>,
  )
}

describe('ScheduleScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the three scores, an incomplete schedule, the grid and what is left to the manager', async () => {
    api()
    show()
    expect(await screen.findByText('Wersja 1. Pracownicy jeszcze tego nie widzą.')).toBeInTheDocument()
    expect(screen.getByText(/^Brakuje ludzi: 1 zmiana bez obsady/)).toBeInTheDocument()
    const marks = within(screen.getByRole('region', { name: 'Ocena grafiku' }))
    expect(marks.getByText('1 z 3')).toHaveClass('text-cannot')
    expect(marks.getByText('91,3 %')).toBeInTheDocument()
    expect(marks.getByText('88 %')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Anna Wróbel, 06:00–14:00, przypięta/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Marek Zając.*zmieniona ręcznie/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Bez obsady/ })).toBeInTheDocument()
    expect(screen.getByText('nic do oceny')).toBeInTheDocument()
    expect(screen.getByText('Nie chcę zamykać w piątki.')).toBeInTheDocument()
  })

  it('sums up the hours under the grid and marks who has too few', async () => {
    const [anna, marek] = version.employees
    const employees = [
      { ...anna, hours: 100, hours_elsewhere: 40, hours_total: 140, job_fte: 100, job_hours: 152, hours_missing: 12, max_hours: null },
      { ...marek, hours: 90.5, hours_total: 90.5, hours_missing: 9.5, target_hours: 100 },
      { ...marek, id: 'e3', name: 'Ola Kos', hours: 130, hours_total: 130, hours_missing: 0, target_hours: 120, max_hours: 125 },
    ]
    api({ version: { ...version, employees } })
    show()
    const table = await screen.findByRole('table', { name: 'Godziny osób w tym grafiku' })

    expect(within(table).getByRole('columnheader', { name: 'Suma' })).toBeInTheDocument()
    const row = (name: string) => within(table).getByText(name).closest('tr')!
    expect(row('Anna Wróbel')).toHaveTextContent('brakuje 12 godz. do pełnego etatu')
    expect(row('Anna Wróbel')).toHaveTextContent('100+40 w innych lokalach140')
    expect(row('Marek Zając')).toHaveTextContent('brakuje 9,5 godz. do celu')
    expect(row('Ola Kos')).not.toHaveTextContent('brakuje')
    expect(row('Ola Kos')).toHaveTextContent('130ponad maks.')
    expect(row('Razem')).toHaveTextContent('Razem3320,5360,5')
    // Only a job is counted above the table: a manager's own target is not the law.
    expect(screen.getByText(/Mniej godzin, niż wynosi etat: 1 osoba/)).toBeInTheDocument()
  })

  it('folds the rules and the unmet requests, with what is inside said in the heading', async () => {
    api()
    show()
    const rules = (await screen.findByRole('heading', { name: 'Jak grafik trzyma się zasad' })).closest('details')
    expect(rules).not.toHaveAttribute('open')
    // One rule has nothing to measure, so the heading does not claim all are kept.
    expect(rules?.querySelector('summary')).toHaveTextContent('żadna nie jest złamana')
    const requests = screen.getByRole('heading', { name: 'Niespełnione prośby' }).closest('details')
    expect(requests).not.toHaveAttribute('open')
    expect(requests?.querySelector('summary')).toHaveTextContent('1 prośba · 1 do Twojej oceny')
    fireEvent.click(screen.getByRole('heading', { name: 'Niespełnione prośby' }))
    expect(requests).toHaveAttribute('open')
    expect(screen.getByText('Prosi o wolne 1 grudnia.')).toBeVisible()
  })

  it('says a rule kept in part is not fully kept, even with no counted break', async () => {
    const rules = [
      { code: 'hours_target', label: 'Cel godzin', hard: false, percent: 95, broken: 0, examples: [] },
      { code: 'fair_closings', label: 'Równy podział zamknięć', hard: false, percent: null, broken: 0, examples: [] },
    ]
    api({ version: { ...version, rules } })
    show()
    const heading = await screen.findByRole('heading', { name: 'Jak grafik trzyma się zasad' })
    expect(heading.closest('summary')).toHaveTextContent('1 spełniona częściowo')
    expect(heading.closest('summary')).not.toHaveTextContent('wszystkie spełnione')
  })

  it('does not call a rule "bez wyjątków" that the manager overruled kept', async () => {
    const examples = ['Anna Wróbel ma w tygodniu od 30.11 więcej niż 4 zmiany.']
    const rules = [
      { code: 'max_shifts_per_week', label: 'Zmiany w tygodniu', hard: true, percent: 87.5, broken: 1, examples },
      { code: 'max_hours_per_day', label: 'Godziny pracy w ciągu dnia', hard: true, percent: 100, broken: 0, examples: [] },
    ]
    api({ version: { ...version, rules } })
    show()
    fireEvent.click(await screen.findByRole('heading', { name: 'Jak grafik trzyma się zasad' }))
    expect(screen.getByText('Zmiany w tygodniu').closest('li')?.querySelector('summary')).toHaveTextContent(
      /^Zmiany w tygodniu \(bez wyjątków\)złamana 1×$/,
    )
    expect(screen.getByText('Godziny pracy w ciągu dnia').closest('li')).toHaveTextContent(/spełniona$/)
  })

  it('shows only "do Twojej oceny" when the app could not check the requests itself', async () => {
    const unmet_requests = [{ employee_name: 'Anna Wróbel', text: 'Nie chcę zamykać w piątki.', kind: 'unscored', percent_kept: null }]
    api({ version: { ...version, unmet_requests, unmet_request_count: 0 } })
    show()
    const heading = await screen.findByRole('heading', { name: 'Niespełnione prośby' })
    expect(heading.closest('summary')?.textContent).toMatch(/1 do Twojej oceny$/)
    expect(heading.closest('summary')).not.toHaveTextContent('wszystkie spełnione')
  })

  it('counts every unmet request from the server, not only the listed ones', async () => {
    api({ version: { ...version, unmet_request_count: 31 } })
    show()
    const heading = await screen.findByRole('heading', { name: 'Niespełnione prośby' })
    expect(heading.closest('summary')).toHaveTextContent('31 próśb · 1 do Twojej oceny')
    expect(screen.getByText('I jeszcze 30 innych.')).toBeInTheDocument()
  })

  it('shows what a replacement would change when the manager opens an assigned shift', async () => {
    const shift = version.shifts.find((item) => item.employee_id)!
    const reason = 'Po zamianie na osobę Ewa grafik gorzej spełnia polecenie kierownika „Praca 1 grudnia”.'
    mockApi((method, path) => {
      if (method === 'GET' && path.endsWith('/periods')) return [200, [period]]
      if (method === 'GET' && path === '/api/versions/v1') return [200, version]
      if (method === 'GET' && path.endsWith('/explain')) return [200, { ...explanation, shift, reasons: [reason] }]
      return [404, { detail: 'Nie ma.' }]
    })
    show()
    fireEvent.click((await screen.findAllByRole('button', { name: new RegExp(shift.employee_name) }))[0])
    expect(await screen.findByRole('heading', { name: 'Co uzasadnia ten przydział w obecnym grafiku?' })).toBeInTheDocument()
    expect(await screen.findByText(reason)).toBeInTheDocument()
  })

  it('explains an empty shift and puts a person in it', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    expect(await within(sheet).findByText('Tę zmianę może wziąć 1 osoba z listy niżej.')).toBeInTheDocument()
    expect(within(sheet).getByText(/Marek Zając ma zaznaczone „nie mogę”/)).toBeInTheDocument()
    expect(within(sheet).getByText('Historia tej zmiany (1)')).toBeInTheDocument()
    expect(within(sheet).getByText(/oddana zmiana/)).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Wpisz: Anna Wróbel' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    expect(calls.find((c) => c.method === 'PATCH')!).toMatchObject({
      url: '/api/versions/v1/assignments',
      body: { changes: [{ shift_id: 's3', employee_id: 'e1' }], remove_clashes: false },
    })
  })

  it('asks before taking a person off their shift in another location', async () => {
    const calls = api({ explanation: busyElsewhere, check: clashCheck() })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    expect(await within(sheet).findByText(/przenieść tutaj kogoś, kto ma w tym czasie inną zmianę/)).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Przenieś tutaj: Marek Zając' }))
    const question = await within(sheet).findByRole('alertdialog', { name: 'Ta osoba ma w tym czasie inną zmianę' })
    expect(within(question).getByText(/w grafiku lokalu Rynek: wt. 02.12/)).toBeInTheDocument()
    expect(within(question).getByText(/Ona i kierownik tamtego lokalu dostaną powiadomienie/)).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'PATCH')).toBe(false)
    fireEvent.click(within(question).getByRole('button', { name: 'Tak, przenieś tutaj' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({
      changes: [{ shift_id: 's3', employee_id: 'e2' }],
      force: false,
      remove_clashes: true,
    })
  })

  it('leaves a shift empty, asking first when a rule without exceptions objects', async () => {
    const problem = 'Na zamknięciu 02.12 Ranna 06:00–14:00 brakuje osoby ze stanowiska Zmianowy.'
    const marek = { ...explanation, shift: version.shifts[1], candidates: [{ ...explanation.candidates[1], current: true, possible: true, problems: [] }] }
    const calls = api({ explanation: marek, check: { ...fine, ok: false, can_force: true, problems: [problem] } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /Marek Zając/ }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Zostaw bez obsady' }))
    const question = await within(sheet).findByRole('alertdialog', { name: 'Zostawić zmianę bez obsady mimo to?' })
    expect(within(question).getByText(problem)).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'PATCH')).toBe(false)
    fireEvent.click(within(question).getByRole('button', { name: 'Zostaw bez obsady mimo to' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    expect(calls.find((c) => c.method === 'PATCH')!.body).toMatchObject({
      changes: [{ shift_id: version.shifts[1].id, employee_id: null }],
      force: true,
    })
  })

  it('takes a person off their other shift and saves anyway with one answer', async () => {
    const left = 'Marek Zając ma zaznaczone „nie mogę” (02.12 Ranna 06:00–14:00).'
    const check = { ...clashCheck(), ok_if_removed: false, problems_if_removed: [left], can_force_if_removed: true }
    const calls = api({ explanation: busyElsewhere, check })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Przenieś tutaj: Marek Zając' }))
    const question = await within(sheet).findByRole('alertdialog')
    expect(within(question).getByText(left)).toBeInTheDocument()
    fireEvent.click(within(question).getByRole('button', { name: 'Tak, przenieś mimo to' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({
      changes: [{ shift_id: 's3', employee_id: 'e2' }],
      force: true,
      remove_clashes: true,
    })
  })

  it('says why a person cannot be taken off a shift in a location the manager does not run', async () => {
    const reason = 'Nie prowadzisz lokalu Rynek, więc poproś jego kierownika o zmianę.'
    const calls = api({ explanation: busyElsewhere, check: clashCheck({ can_remove: false, reason }) })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Przenieś tutaj: Marek Zając' }))
    const question = await within(sheet).findByRole('alertdialog')
    expect(within(question).getByText(reason)).toBeInTheDocument()
    expect(within(question).queryByRole('button', { name: 'Tak, przenieś tutaj' })).not.toBeInTheDocument()
    fireEvent.click(within(question).getByRole('button', { name: 'Zamknij' }))
    expect(within(sheet).queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(calls.some((c) => c.method === 'PATCH')).toBe(false)
  })

  it('lets the manager put in a person who cannot work, as an override', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Wpisz mimo to: Marek Zając' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
    expect(calls.find((c) => c.method === 'PATCH')!.body).toEqual({
      changes: [{ shift_id: 's3', employee_id: 'e2' }],
      force: true,
      remove_clashes: false,
    })
  })

  it('lets the manager correct a day that has passed and marks an override', async () => {
    const past = shift('s3', '2026-12-02', ['e2', 'Marek Zając'], {
      past: true,
      forced: true,
      overridden: ['Marek Zając ma zaznaczone „nie mogę” (02.12 Ranna 06:00–14:00).'],
    })
    const calls = mockApi((method, path) => {
      if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [period]]
      if (method === 'GET' && path === '/api/versions/v1') return [200, { ...version, shifts: [past] }]
      if (method === 'GET' && path.endsWith('/explain')) {
        const current = { ...explanation.candidates[1], current: true }
        return [200, { ...explanation, shift: past, candidates: [current, explanation.candidates[0]] }]
      }
      if (method === 'POST' && path.endsWith('/check')) return [200, fine]
      if (method === 'PATCH') return [200, fine]
      return [404, { detail: 'Nie ma.' }]
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /Marek Zając.*wpisana mimo przeszkód/ }))
    const sheet = await screen.findByRole('dialog')
    expect(await within(sheet).findByText(/Ten dzień już minął. Popraw, jeśli pracował ktoś inny/)).toBeInTheDocument()
    expect(within(sheet).getByText('Wpisane mimo przeszkód')).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Wpisz: Anna Wróbel' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'PATCH')).toBe(true))
  })

  it('colours the grid for the picked person: where they want to, can and cannot work', async () => {
    api()
    show()
    await chooseOption('Pokaż, kiedy ta osoba chce i może pracować', 'Marek Zając')
    expect(await screen.findByRole('button', { name: /^Bez obsady.*wybrana osoba chętnie/ })).toHaveClass('avail-prefer')
    expect(screen.getByRole('button', { name: /^Anna Wróbel.*wybrana osoba nie może/ })).toHaveClass('fit-cannot')
    expect(screen.getByText('nie może')).toBeInTheDocument()
  })

  it('keeps an empty shift empty on purpose and shows what to do when nobody can take it', async () => {
    const calls = mockApi((method, path) => {
      if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [period]]
      if (method === 'GET' && path === '/api/versions/v1') return [200, version]
      if (method === 'GET' && path.endsWith('/explain')) {
        return [200, { ...explanation, candidates: explanation.candidates.filter((c) => !c.possible) }]
      }
      if (method === 'POST' && path.endsWith('/pin')) return [200, { ok: true }]
      return [404, { detail: 'Nie ma.' }]
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Bez obsady/ }))
    const sheet = await screen.findByRole('dialog')
    expect(await within(sheet).findByText('Nikt nie może wziąć tej zmiany.')).toBeInTheDocument()
    expect(within(sheet).getByText('usunąć to miejsce (przycisk niżej),')).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zostaw pustą na stałe' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url.endsWith('/pin'))).toBe(true))
    expect(calls.find((c) => c.url.endsWith('/pin'))!.body).toEqual({ pinned: true })
  })

  it('adds a place on a day without one and removes a place from the shift sheet', async () => {
    const calls = api({ version: { ...version, shifts: version.shifts.slice(0, 2) } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Dodaj miejsce: Ranna · Sprzedawca, śr 2 grudnia' }))
    await waitFor(() => expect(calls.find((c) => c.url === '/api/versions/v1/seats')?.body).toEqual({
      date: '2026-12-02', shift_type_id: 'st1', position_id: 'pos1',
    }))
    expect(await screen.findByText('Dodano miejsce. Wybierz je, żeby wpisać osobę.')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /^Marek Zając/ }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Usuń miejsce (Marek Zając traci zmianę)' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1/shifts/s2')).toBe(true))
  })

  it('does not offer new places on days that have passed', async () => {
    api({ version: { ...version, shifts: version.shifts.slice(0, 2), today: '2026-12-03' } })
    show()
    expect(await screen.findByText(/^Wersja 1/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Dodaj miejsce/ })).not.toBeInTheDocument()
  })

  it('lets the manager publish with fewer experienced people than the staffing asks', async () => {
    const problem = 'Na zmianie 01.12 Ranna na stanowisku Sprzedawca ma być doświadczona osoba, a miejsca zajmują: Marek Zając.'
    api({ version: { ...version, scores: { ...scores, hard_violations: 1 }, accepted_problems: [problem] } })
    show()
    expect(await screen.findByText(problem)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Opublikuj' })).toBeEnabled()
  })

  it('publishes after a warning about unfilled shifts', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Opublikuj' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/W grafiku są dziury: 1 zmiana bez obsady/)).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Opublikuj mimo braków' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/versions/v1/publish')).toBe(true))
  })

  it('pins all unpinned manual changes in one go', async () => {
    const calls = api()
    show()
    expect(await screen.findByText(/Ręczne poprawki bez przypięcia: 1\. Znikną, jeśli ułożysz grafik od nowa/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Przypnij poprawki (1)' }))
    await waitFor(() => expect(calls.some((c) => c.url === '/api/versions/v1/shifts/s2/pin')).toBe(true))
    expect(calls.find((c) => c.url.endsWith('/pin'))).toMatchObject({ body: { pinned: true } })
  })

  it('says when the corrections could not be pinned', async () => {
    api()
    const answered = globalThis.fetch
    vi.stubGlobal('fetch', vi.fn((url: string, init?: RequestInit) =>
      url.endsWith('/pin') ? Promise.resolve(new Response('', { status: 500 })) : answered(url, init)))
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Przypnij poprawki (1)' }))
    expect(await screen.findByText(/^To błąd po naszej stronie/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Przypnij poprawki (1)' })).toBeEnabled()
  })

  it('deletes the draft after asking, and the period collects availability again', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń szkic' }))
    const sheet = await screen.findByRole('dialog', { name: 'Usunąć szkic grafiku?' })
    expect(within(sheet).getByText(/okres wróci do zbierania dyspozycji/)).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń szkic' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1')).toBe(true))
  })

  it('offers "Cofnij" right after deleting, and it restores what the server wrote down', async () => {
    const calls = mockApi((method, path) => {
      if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [period]]
      if (method === 'GET' && path === '/api/versions/v1') return [200, version]
      if (method === 'DELETE' && path === '/api/versions/v1') return [200, { deletion_id: 'd1' }]
      if (method === 'POST' && path === '/api/deletions/d1/restore') return [200, { deletion: {}, notes: [] }]
      return [404, { detail: 'Nie ma.' }]
    })
    renderScreen(
      <AsManager>
        <UndoProvider>
          <ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} />
        </UndoProvider>
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń szkic' }))
    const sheet = await screen.findByRole('dialog', { name: 'Usunąć szkic grafiku?' })
    expect(within(sheet).getByText('Przez 24 godziny możesz to przywrócić w „Usunięte”.')).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń szkic' }))
    expect(await screen.findByText('Usunięto szkic grafiku.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    expect(await screen.findByText('Przywrócono.')).toBeInTheDocument()
    expect(calls.some((c) => c.method === 'POST' && c.url === '/api/deletions/d1/restore')).toBe(true)
  })

  it('says the attempt before the draft comes back', async () => {
    const h = version.history[0]
    api({
      version: {
        ...version,
        number: 3,
        history: [
          { ...h, number: 3 },
          { ...h, id: 'v2', number: 2, status: 'superseded' },
          { ...h, id: 'v1old', number: 1, status: 'superseded' },
        ],
      },
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń szkic' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Wróci poprzedni szkic, wersja 2 z .*, z jego poprawkami i przypięciami\./)).toBeInTheDocument()
    expect(within(sheet).queryByText(/okres wróci do zbierania dyspozycji/)).not.toBeInTheDocument()
    expect(within(sheet).getByText(/Obsada dni i zmiany w grafikach innych lokali zostają/)).toBeInTheDocument()
  })

  it('deletes the older version on screen, not the current draft', async () => {
    const h = version.history[0]
    const calls = api({
      version: {
        ...version,
        id: 'v1',
        number: 1,
        status: 'superseded',
        editable: false,
        history: [{ ...h, id: 'v2', number: 2 }, { ...h, number: 1, status: 'superseded' }],
      },
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń szkic' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Wersja 1 zniknie z historii\. Bieżący grafik zostaje bez zmian/)).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń szkic' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1')).toBe(true))
  })

  it('goes back to an older draft without deleting the newer ones', async () => {
    const h = version.history[0]
    const calls = api({
      version: {
        ...version,
        id: 'v1',
        number: 1,
        status: 'superseded',
        editable: false,
        restorable: true,
        history: [
          { ...h, id: 'v3', number: 3, restored_from: 2, generated: false },
          { ...h, id: 'v2', number: 2, status: 'superseded' },
          { ...h, number: 1, status: 'superseded' },
        ],
      },
    })
    show()
    expect(await screen.findByText('Możesz do niej wrócić.')).toBeInTheDocument()
    const versions = await openSelect('Wersje')
    expect(versions.map((o) => o.textContent)).toContain('Wersja 3: szkic, jak wersja 2')
    fireEvent.keyDown(versions[0]!, { key: 'Escape' })
    fireEvent.click(screen.getByRole('button', { name: 'Wróć do tej wersji' }))
    await waitFor(() =>
      expect(calls.some((c) => c.method === 'POST' && c.url === '/api/versions/v1/restore')).toBe(true),
    )
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
  })

  it('says the published schedule stays when deleting corrections', async () => {
    const h = version.history[0]
    api({
      version: {
        ...version,
        number: 2,
        period: { ...period, status: 'published', published_version_id: 'v0' },
        history: [
          { ...h, number: 2 },
          { ...h, id: 'v0', number: 1, status: 'published', published_at: '2026-11-26T10:00:00+01:00' },
        ],
      },
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń szkic' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Zostaje opublikowany grafik, który widzą pracownicy/)).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zostaw' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('names the people a correction changes before publishing', async () => {
    api({ version: { ...version, changed_people: ['Anna Wróbel', 'Marek Zając'] } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Opublikuj' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Zmieniasz zmiany tych osób: Anna Wróbel, Marek Zając/)).toBeInTheDocument()
  })

  it('names the people who will not see the schedule yet, because they have not accepted the invitation', async () => {
    api({ version: { ...version, not_joined: ['Ewa Lis', 'Jan Kot'] } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Opublikuj' }))
    const sheet = await screen.findByRole('dialog')
    expect(within(sheet).getByText(/Bez przyjętego zaproszenia: Ewa Lis, Jan Kot/)).toBeInTheDocument()
  })

  it('gives the version on screen as an Excel or CSV file, a draft too', async () => {
    api()
    show()
    const link = await screen.findByRole('link', { name: 'Pobierz do Excela' })
    expect(link).toHaveAttribute('href', '/api/versions/v1/schedule.xlsx')
    expect(link).toHaveAttribute('download')
    expect(screen.getByRole('link', { name: 'Pobierz CSV' })).toHaveAttribute('href', '/api/versions/v1/schedule.csv')
  })

  it('a published schedule can be looked at but corrected only through a new draft', async () => {
    api({
      version: {
        ...version,
        status: 'published',
        editable: false,
        published_at: '2026-11-26T10:00:00+01:00',
        history: [{ ...version.history[0], status: 'published', published_at: '2026-11-26T10:00:00+01:00' }],
      },
    })
    show()
    expect(await screen.findByRole('button', { name: 'Popraw grafik' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Opublikuj' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Usuń szkic' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Ten grafik widzą pracownicy/)).not.toBeInTheDocument()
  })

  describe('deleting the published schedule', () => {
    const at = '2026-11-26T10:00:00+01:00'
    const published = {
      ...version,
      status: 'published',
      editable: false,
      published_at: at,
      deletes: 'everything',
      period: { ...period, status: 'published', latest_version_status: 'published', published_version_id: 'v1' },
      history: [{ ...version.history[0], status: 'published', published_at: at }],
    }
    const ask = async () => {
      fireEvent.click(await screen.findByRole('button', { name: 'Usuń grafik' }))
      return within(await screen.findByRole('dialog', { name: 'Usunąć opublikowany grafik?' }))
    }

    it('asks first, says what employees see, and tells the server that it is the published one', async () => {
      const calls = api({ version: published })
      show()
      const sheet = await ask()
      expect(sheet.getByText('Grafik zniknie razem z poprawkami.')).toBeInTheDocument()
      expect(sheet.getByText('Przez 24 godziny możesz to przywrócić w „Usunięte”.')).toBeInTheDocument()
      expect(sheet.getByText(/Pracownicy nie zobaczą już usuniętych zmian .* i dostaną powiadomienie/)).toBeInTheDocument()
      expect(sheet.getByText(/Okres wróci do zbierania dyspozycji\. Potem możesz ułożyć nowy grafik/)).toBeInTheDocument()
      expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
      fireEvent.click(sheet.getByRole('button', { name: 'Tak, usuń grafik' }))
      await waitFor(() =>
        expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1?published=true')).toBe(true),
      )
    })

    it('says that the shifts that have started stay', async () => {
      api({ version: { ...published, deletes: 'not_started' } })
      show()
      expect((await ask()).getByText(/Pozostałe zostają, bo liczą się z nich godziny/)).toBeInTheDocument()
    })

    it('says which version is left', async () => {
      const [h] = published.history
      const older = { ...h, id: 'v0', number: 1, status: 'superseded' }
      api({ version: { ...published, number: 2, history: [{ ...h, number: 2 }, older] } })
      const { unmount } = show()
      expect((await ask()).getByText(/Wróci wersja 1 z .* jako szkic, którego pracownicy nie widzą/)).toBeInTheDocument()
      unmount()
      api({ version: { ...published, number: 2, history: [{ ...h, id: 'v3', number: 3, status: 'draft' }, { ...h, number: 2 }, older] } })
      show()
      expect((await ask()).getByText(/Zostaje szkic, wersja 3/)).toBeInTheDocument()
    })

    it('has no bin when all shifts have started', async () => {
      api({ version: { ...published, deletes: 'nothing' } })
      show()
      expect(await screen.findByRole('button', { name: 'Popraw grafik' })).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Usuń grafik' })).not.toBeInTheDocument()
    })

    it('shows what is left of a deleted schedule without calling it published or failed', async () => {
      const left = { ...period, latest_version_status: 'published', published_version_id: 'v1' }
      const problem = 'Zasada bez wyjątków złamana.'
      api({
        period: { ...left, status: 'collecting' },
        version: { ...published, deletes: 'nothing', period: { ...left, status: 'collecting' }, hard_problems: [problem] },
      })
      show()
      expect(await screen.findByText('Usunięty')).toBeInTheDocument()
      expect(screen.getByText(/Zostały zmiany, które już się zaczęły/)).toBeInTheDocument()
      expect(screen.queryByText('Opublikowany')).not.toBeInTheDocument()
      expect(screen.queryByText(problem)).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Usuń grafik' })).not.toBeInTheDocument()
      expect(screen.getByRole('button', { name: 'Ułóż od nowa' })).toBeInTheDocument()
    })

    it('an older version people saw once is only history', async () => {
      const [h] = published.history
      const calls = api({
        version: { ...published, status: 'superseded', history: [{ ...h, id: 'v2', number: 2 }, { ...h, status: 'superseded' }] },
      })
      show()
      fireEvent.click(await screen.findByRole('button', { name: 'Usuń wersję' }))
      const sheet = within(await screen.findByRole('dialog'))
      expect(sheet.getByText(/Bieżący grafik zostaje bez zmian/)).toBeInTheDocument()
      fireEvent.click(sheet.getByRole('button', { name: 'Tak, usuń wersję' }))
      await waitFor(() => expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1')).toBe(true))
    })
  })

  it('does not tell to fix a published schedule before publishing it', async () => {
    const problem = 'Marek Zając nie pracuje już w tym lokalu (01.12 Ranna 06:00–14:00).'
    const live = { ...period, status: 'published', latest_version_status: 'published' }
    api({ period: live, version: { ...version, status: 'published', editable: false, period: live, hard_problems: [problem] } })
    show()
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Złamane zasady:')
    expect(alert).toHaveTextContent(problem)
    expect(screen.getByText(/Wybierz „Popraw grafik”, żeby to zmienić\./)).toBeInTheDocument()
    expect(screen.queryByText(/opublikować|opublikujesz/)).not.toBeInTheDocument()
  })

  it('shows other hours on a published shift and lets the manager change them', async () => {
    const before = { start_time: '06:00', end_time: '13:00', difference_minutes: 60, by_manager: false }
    const anna = shift('s1', '2026-12-01', ['e1', 'Anna Wróbel'], { assignment_id: 'as1', changed_from: before })
    const marek = shift('s2', '2026-12-01', ['e2', 'Marek Zając'], {
      assignment_id: 'as2',
      hours_report: { id: 'h1', start_time: '06:00', end_time: '12:00', hours: 6, difference_minutes: -120, reason: '' },
    })
    const published = { ...version, status: 'published', editable: false, shifts: [anna, marek, version.shifts[2]] }
    const calls = mockApi((method, path) => {
      if (method === 'GET' && path.endsWith('/periods')) return [200, [{ ...period, status: 'published' }]]
      if (method === 'GET' && path === '/api/versions/v1') return [200, published]
      if (method === 'GET' && path.endsWith('/explain')) return [200, { ...explanation, shift: marek, candidates: [] }]
      if (method === 'POST' && path === '/api/assignments/as2/hours/check') return [200, { problems: [] }]
      if (method === 'POST' && path === '/api/assignments/as2/hours')
        return [200, { assignment_id: 'as2', start_time: '06:00', end_time: '12:30', changed_from: null }]
      return [404, { detail: 'Nie ma.' }]
    })
    show()
    expect(await screen.findByRole('button', { name: /Anna Wróbel, 06:00–14:00, .*wcześniej 06:00–13:00/ })).toBeInTheDocument()
    expect(screen.getByText('inne godziny (w karcie zmiany)')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Marek Zając, .*czeka zgłoszenie innych godzin/ }))
    const hours = await screen.findByRole('region', { name: 'Godziny pracy' })
    expect(hours).toHaveTextContent('06:00–14:00')
    expect(hours).toHaveTextContent('Marek Zając zgłasza 06:00–12:00 (krócej o 2 h)')
    fireEvent.click(within(hours).getByRole('button', { name: 'Zmień godziny' }))
    fireEvent.change(within(hours).getByLabelText('Do'), { target: { value: '12:30' } })
    expect(within(hours).getByRole('status')).toHaveTextContent('Krócej o 1 h 30 min')
    fireEvent.click(within(hours).getByRole('button', { name: 'Zapisz godziny' }))
    await waitFor(() =>
      expect(calls.find((c) => c.url === '/api/assignments/as2/hours')?.body).toEqual({
        employee_id: 'e2',
        start_time: '06:00',
        end_time: '12:30',
        reason: '',
        force: false,
      }),
    )
  })

  it('says what to do before anything is arranged', async () => {
    api({ period: { ...period, status: 'collecting', latest_version_id: null, latest_version_status: null } })
    show()
    expect(await screen.findByText('Grafik nie jest jeszcze ułożony')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ułóż grafik' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ułóż inaczej' })).not.toBeInTheDocument()
  })

  it('offers a clearly different schedule next to arranging again', async () => {
    api()
    show()
    expect(await screen.findByRole('button', { name: 'Ułóż od nowa' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Ułóż inaczej' }))
    expect(
      await screen.findByText('Przypięte zmiany, osoby wpisane mimo przeszkód i minione dni zostaną bez zmian.'),
    ).toBeInTheDocument()
  })

  it('suggests moved hours under a draft with a shift without a person', async () => {
    api()
    show()
    const notice = await screen.findByRole('region', { name: 'Widełki godzin' })
    expect(notice).toHaveTextContent('Bez obsady: 1 zmiana. Możesz spróbować ułożyć grafik z widełkami')
    fireEvent.click(within(notice).getByRole('button', { name: 'Ułóż z widełkami' }))
    expect(await screen.findByRole('dialog')).toHaveTextContent('Ułożyć grafik z widełkami?')
    // The same button stays among the others at the top.
    expect(screen.getAllByRole('button', { name: 'Ułóż z widełkami', hidden: true }).length).toBeGreaterThan(1)
  })

  it('does not suggest them again once the schedule was arranged that way, or when every shift has a person', async () => {
    api({ version: { ...version, with_flex: true } })
    const first = show()
    expect(await screen.findByRole('button', { name: 'Ułóż z widełkami' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Widełki godzin' })).not.toBeInTheDocument()
    first.unmount()

    api({ version: { ...version, scores: { ...scores, holes: 0, is_complete: true } } })
    show()
    expect(await screen.findByRole('button', { name: 'Ułóż z widełkami' })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Widełki godzin' })).not.toBeInTheDocument()
  })

  it('shows one day on a phone, first the one with an empty shift, chosen on the strip', async () => {
    api()
    show()
    const anna = await screen.findByRole('button', { name: /^Anna Wróbel/ })
    const hole = screen.getByRole('button', { name: /^Bez obsady/ })
    const hidden = (chip: HTMLElement) => chip.closest('[class*="max-lg:hidden"]') !== null
    expect([hidden(anna), hidden(hole)]).toEqual([true, false])
    const strip = within(screen.getByRole('group', { name: 'Dni tygodnia' }))
    // The week of a period that begins on Tuesday: only its own days can be chosen.
    expect(strip.getAllByRole('button').map((b) => b.getAttribute('aria-label'))).toEqual([
      'wt 1 grudnia',
      'śr 2 grudnia, bez obsady: 1',
    ])
    expect(strip.getByRole('button', { name: /^śr 2/ })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByRole('button', { name: 'Następny dzień bez pełnej obsady' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Następny dzień' })).toBeDisabled()

    fireEvent.click(screen.getByRole('button', { name: 'Poprzedni dzień' }))
    expect([hidden(anna), hidden(hole)]).toEqual([false, true])
    fireEvent.click(screen.getByRole('button', { name: 'Następny dzień bez pełnej obsady' }))
    expect([hidden(anna), hidden(hole)]).toEqual([true, false])
    await chooseDate('Dzień', '2026-12-01')
    expect([hidden(anna), hidden(hole)]).toEqual([false, true])
  })

  it('keeps saying why the schedule could not be arranged, also when the run fails at once', async () => {
    // The period never has an active run here: the worker ended it before the list was read again.
    const queued = { id: 'r1', status: 'queued', period_ids: ['p1'], error: '', versions: [], created_at: '2026-11-26T10:00:00+01:00' }
    const reason = 'W tym okresie nie ma żadnych zmian do obsadzenia. Ustaw obsadę w ustawieniach lokalu.'
    const calls = mockApi((method, path) => {
      if (method === 'POST') return [202, [queued]]
      if (path === '/api/generation-runs/r1') return [200, { ...queued, status: 'failed', error: reason }]
      return [200, [{ ...period, status: 'collecting', latest_version_id: null, latest_version_status: null }]]
    })
    renderScreen(<AsManager><ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} /></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Ułóż grafik' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Ułóż grafik' }))
    expect(await screen.findByText(reason)).toBeInTheDocument()
    await waitFor(() => expect(calls.filter((c) => c.url === '/api/locations/l1/periods').length).toBeGreaterThan(1))
    expect(screen.getByText('Nie udało się ułożyć grafiku.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ułóż grafik' })).toBeEnabled()
  })

  it('shows the published schedule when someone else published it while this draft was open', async () => {
    let elsewhere = false
    mockApi((method, path) => {
      if (method === 'POST' && path === '/api/versions/v1/publish') {
        elsewhere = true
        return [409, { detail: 'Opublikować można tylko najnowszy szkic grafiku.' }]
      }
      if (path === '/api/versions/v1') {
        return [200, elsewhere ? { ...version, status: 'published', published_at: '2026-11-26T09:00:00+01:00', editable: false } : version]
      }
      return [200, [elsewhere ? { ...period, status: 'published', published_version_id: 'v1' } : period]]
    })
    renderScreen(<AsManager><ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} /></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Opublikuj' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Opublikuj mimo braków' }))
    expect(await within(sheet).findByText('Opublikować można tylko najnowszy szkic grafiku.')).toBeInTheDocument()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zamknij' }))
    expect(await screen.findByRole('button', { name: 'Popraw grafik' })).toBeInTheDocument()
    expect(screen.queryByText('Pracownicy jeszcze tego nie widzą.')).not.toBeInTheDocument()
  })

  it('goes back to the current version when the older one on screen was deleted elsewhere', async () => {
    const history = [
      { ...version.history[0], id: 'v2', number: 2 },
      { ...version.history[0], status: 'superseded' },
    ]
    mockApi((_method, path) => {
      if (path === '/api/versions/v1') return [404, { detail: 'Nie znaleziono.' }]
      if (path === '/api/versions/v2') return [200, { ...version, id: 'v2', number: 2, history }]
      return [200, [{ ...period, latest_version_id: 'v2' }]]
    })
    renderScreen(<AsManager><ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} /></AsManager>)
    await chooseOption('Wersje', 'Wersja 1: starsza wersja')
    expect(await screen.findByText('Nie znaleziono.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Spróbuj jeszcze raz' }))
    expect(await findSelect('Wersje')).toHaveTextContent('Wersja 2: szkic')
  })

  it('gives every column room for a name when a hotel has more of them than fit, in a box that scrolls', async () => {
    let measure = () => {}
    vi.stubGlobal('ResizeObserver', class {
      constructor(changed: () => void) {
        measure = changed
      }
      observe() {}
      disconnect() {}
    })
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(1206)
    const grid = async (columns: number) => {
      const places = Array.from({ length: columns }, (_, i) =>
        shift(`s${i}`, '2026-12-01', ['e1', 'Aleksandra Wiśniewska'], { position_id: `pos${i}`, position_name: `Stanowisko ${i}` }),
      )
      api({ version: { ...version, shifts: places } })
      show()
      const [name] = await screen.findAllByTitle('Aleksandra Wiśniewska')
      act(() => measure())
      const box = name.closest<HTMLElement>('[style*="--grid-min"]')!
      const { tabIndex, style } = box
      cleanup()
      return { scrolls: tabIndex === 0, min: style.getPropertyValue('--grid-min') }
    }

    // One more than the shifts have: "Inne godziny".
    expect(await grid(14)).toEqual({ scrolls: true, min: 'calc(7.5rem + 15 * 8.5rem)' }) // 78 px a column before: "Alek…"
    expect(await grid(6)).toEqual({ scrolls: false, min: '0px' })
    vi.restoreAllMocks()
  })

  it('has an error state', async () => {
    mockApi(() => [500, { detail: 'Błąd serwera.' }])
    show()
    expect(await screen.findByText('Błąd serwera.')).toBeInTheDocument()
  })
})
