import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { chooseDate } from '../../test/date'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, openSelect } from '../../test/select'
import { ScheduleScreen } from './ScheduleScreen'
import { openInTable } from './schedule-test-data'
import { AsManager } from './test-utils'

const period = {
  id: 'p1', location_id: 'l1', start: '2026-12-01', end: '2026-12-02', status: 'draft', deadline: '2026-11-24',
  availability_requested_at: null, published_version_id: null, latest_version_id: 'v1', latest_version_status: 'draft',
  active_run_id: null, manual_changes: 0, experienced_short: [], missing_availability: 0,
}

const scores = {
  holes: 0, slots: 2, manager_rules: 90, employee_requests: 90, stability_changes: 0, hard_violations: 0,
  unmeasured_rules: 0, unscored_requests: 0, is_complete: true, is_valid: true, notes: [],
}

const shift = (id: string, date: string, extra = {}) => ({
  id, date, start_time: '06:00', end_time: '14:00', hours: 8, shift_type_id: 'st1', shift_type_name: 'Ranna',
  position_id: 'pos1', position_name: 'Sprzedawca', employee_id: 'e1', employee_name: 'Anna Wróbel', pinned: false,
  manual: false, borrowed: false, wish: 'neutral', problems: [], past: false, forced: false, overridden: [], own_hours: false,
  ...extra,
})

const helping = shift('s2', '2026-12-02', {
  start_time: '15:00', end_time: '19:30', hours: 4.5, shift_type_id: null, shift_type_name: '', pinned: true, manual: true,
  own_hours: true,
})

const person = (id: string, name: string, position_ids: string[], active = true) => ({
  id, name, position_ids, hours: 8, shifts: 1, target_hours: null, max_hours: null, active,
})

const version = {
  id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, editable: true, period,
  location_id: 'l1', location_name: 'Rynek', scores, shifts: [shift('s1', '2026-12-01')],
  employees: [
    person('e1', 'Anna Wróbel', ['pos1']),
    person('e2', 'Marek Zając', ['pos1', 'pos2']),
    person('e3', 'Ola Kos', []),
    person('e4', 'Jan Dawny', ['pos1'], false),
  ],
  positions: [{ id: 'pos1', name: 'Sprzedawca' }], hard_problems: [], accepted_problems: [], rules: [], unmet_requests: [],
  unmet_request_count: 0, notes: [], flex_broken: [], flex_broken_elsewhere: [], changed_people: [], not_joined: [], restorable: false, today: '2026-11-26',
  history: [{ id: 'v1', number: 1, status: 'draft', created_at: '2026-11-25T10:00:00+01:00', published_at: null, generated: true, created_by_name: '' }],
}

// "Piekarz" is on no shift of this schedule, only in the location's settings.
const setup = {
  positions: [{ id: 'pos1', name: 'Sprzedawca', employees: 2 }, { id: 'pos2', name: 'Piekarz', employees: 1 }],
  shift_types: [], staffing: [], exceptions: [], day_sets: [], closures: [], arranged: [], spare_staffing: [],
}

const fine = {
  ok: true, can_force: false, problems: [], warnings: [], before: scores, after: scores, clashes: [], ok_if_removed: true,
  can_force_if_removed: false, problems_if_removed: [],
}
const NOT_THEN = 'Marek Zając ma zaznaczone „nie mogę” (02.12 15:00–19:30).'
const forceable = { ...fine, ok: false, can_force: true, problems: [NOT_THEN] }
const clash = {
  ...fine,
  ok: false,
  problems: ['Anna Wróbel ma dwie zmiany w tym samym czasie.'],
  clashes: [{
    shift_id: 's1', employee_id: 'e1', kind: 'draft', location_name: 'Rynek', can_remove: true, reason: '',
    text: 'Anna Wróbel ma w tym czasie inną zmianę: wt. 01.12, 06:00–14:00.',
  }],
}

function api({ data = version as unknown, check = fine as unknown, saved = [201, helping] as [number, unknown] } = {}) {
  return mockApi((method, path) => {
    if (method === 'GET' && path === '/api/locations/l1/periods') return [200, [period]]
    if (method === 'GET' && path === '/api/versions/v1') return [200, data]
    if (method === 'GET' && path === '/api/locations/l1/setup') return [200, setup]
    if (method === 'GET' && path.endsWith('/explain')) {
      return [200, { shift: shift('s1', '2026-12-01'), summary: 'Anna Wróbel ma dyspozycję „mogę”.', candidates: [], history: [] }]
    }
    if (path.endsWith('/check')) return [200, check]
    if (method === 'POST' && path.endsWith('/shifts')) return saved
    if (method === 'PUT' && path.endsWith('/hours')) return [200, shift('s1', '2026-12-01')]
    if (method === 'DELETE') return [204, null]
    return [404, { detail: 'Nie ma.' }]
  })
}

function show() {
  renderScreen(
    <AsManager>
      <ScheduleScreen locationId="l1" today={new Date(2026, 10, 26)} />
    </AsManager>,
  )
}

const inside = async () => within(await screen.findByRole('dialog'))
const type = (field: HTMLElement, value: string) => fireEvent.change(field, { target: { value } })

/** "Dodaj zmianę" for Wednesday, filled in for a person. */
async function addShift(name: string, start = '15:00', end = '19:30') {
  fireEvent.click(await screen.findByRole('button', { name: 'Dodaj zmianę, śr 2 grudnia' }))
  const sheet = await inside()
  await chooseOption('Osoba', name)
  type(sheet.getByLabelText('Od'), start)
  type(sheet.getByLabelText('Do'), end)
  return sheet
}

const added = { date: '2026-12-02', start_time: '15:00', end_time: '19:30', position_id: 'pos1' }

describe('Shifts in any hours', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('adds a shift for a person, with nothing to set up in the location', async () => {
    const calls = api()
    show()
    const sheet = await addShift('Anna Wróbel')
    expect(sheet.getByText('Razem 4 h 30 min.')).toBeInTheDocument()
    // The only position Anna has is chosen already.
    expect(sheet.getByRole('combobox', { name: 'Stanowisko' })).toHaveTextContent('Sprzedawca')
    fireEvent.click(sheet.getByRole('button', { name: 'Dodaj zmianę' }))

    expect(await screen.findByText('Dodano zmianę: Anna Wróbel, śr 2 grudnia, 15:00–19:30.')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    const sent = calls.filter((c) => c.method === 'POST')
    expect(sent.map((c) => c.url)).toEqual(['/api/versions/v1/shifts/check', '/api/versions/v1/shifts'])
    expect(sent[1].body).toEqual({ ...added, employee_id: 'e1' })
  })

  it('opens for the day on screen and takes any position of the location, also for nobody yet', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Dodaj zmianę' }))
    const sheet = await inside()
    const save = sheet.getByRole('button', { name: 'Dodaj zmianę' })
    // Only people who work here; a night shift ends the next day.
    expect((await openSelect('Osoba')).map((o) => o.textContent)).toEqual([
      'Wybierz osobę', 'Anna Wróbel', 'Marek Zając', 'Ola Kos', 'Na razie nikt (zmiana bez obsady)',
    ])
    fireEvent.keyDown(screen.getByRole('option', { name: /^Na razie nikt/ }), { key: 'Enter' })
    type(sheet.getByLabelText('Od'), '22:00')
    type(sheet.getByLabelText('Do'), '22:00')
    expect(sheet.getByText('Początek i koniec są takie same.')).toBeInTheDocument()
    type(sheet.getByLabelText('Do'), '02:00')
    expect(sheet.getByText('Razem 4 h, do następnego dnia.')).toBeInTheDocument()
    expect(save).toBeDisabled()
    await chooseOption('Stanowisko', 'Piekarz')
    await chooseDate('Dzień', '2026-12-02')
    fireEvent.click(save)
    await waitFor(() => expect(calls.filter((c) => c.method === 'POST')).toHaveLength(2))
    expect(calls.find((c) => c.url === '/api/versions/v1/shifts')!.body).toEqual({
      date: '2026-12-02', start_time: '22:00', end_time: '02:00', position_id: 'pos2', employee_id: null,
    })
  })

  it('asks before saving a shift that breaks a rule, and forgets the answer when a field changes', async () => {
    const calls = api({ check: forceable })
    show()
    const sheet = await addShift('Marek Zając')
    await chooseOption('Stanowisko', 'Sprzedawca')
    fireEvent.click(sheet.getByRole('button', { name: 'Dodaj zmianę' }))
    expect(await sheet.findByRole('alertdialog', { name: 'Zapisać mimo to?' })).toHaveTextContent(NOT_THEN)
    type(sheet.getByLabelText('Od'), '16:00')
    expect(sheet.queryByRole('alertdialog')).not.toBeInTheDocument()
    type(sheet.getByLabelText('Od'), '15:00')
    fireEvent.click(sheet.getByRole('button', { name: 'Dodaj zmianę' }))
    fireEvent.click(await sheet.findByRole('button', { name: 'Zapisz mimo to' }))
    await waitFor(() => expect(calls.find((c) => c.url === '/api/versions/v1/shifts')?.body).toEqual({
      ...added, employee_id: 'e2', force: true,
    }))
  })

  it('says what stands in the way when nobody may overrule it', async () => {
    const calls = api({ check: { ...forceable, can_force: false, problems: ['Tego dnia Marek Zając nie pracuje już w lokalu.'] } })
    show()
    const sheet = await addShift('Anna Wróbel')
    fireEvent.click(sheet.getByRole('button', { name: 'Dodaj zmianę' }))
    expect(await sheet.findByText('Tego dnia Marek Zając nie pracuje już w lokalu.')).toBeInTheDocument()
    expect(sheet.queryByRole('button', { name: 'Zapisz mimo to' })).not.toBeInTheDocument()
    expect(calls.some((c) => c.url === '/api/versions/v1/shifts')).toBe(false)
  })

  it('says a person has no position here, and keeps the form when saving is refused', async () => {
    api({ saved: [409, { detail: 'Lokal jest tego dnia zamknięty.' }] })
    show()
    const sheet = await addShift('Ola Kos')
    expect(sheet.getByText(/^Ola Kos nie ma żadnego stanowiska w tym lokalu/)).toBeInTheDocument()
    expect(sheet.getByRole('button', { name: 'Dodaj zmianę' })).toBeDisabled()
    await chooseOption('Osoba', 'Anna Wróbel')
    fireEvent.click(sheet.getByRole('button', { name: 'Dodaj zmianę' }))
    expect(await sheet.findByText('Lokal jest tego dnia zamknięty.')).toBeInTheDocument()
    expect(sheet.getByLabelText('Od')).toHaveValue('15:00')
  })

  it('shows them in a column of their own, each with its hours and position, and removes one', async () => {
    openInTable()
    const calls = api({ data: { ...version, shifts: [...version.shifts, helping] } })
    show()
    const chip = await screen.findByRole('button', { name: /^Anna Wróbel, 15:00–19:30, Sprzedawca, przypięta/ })
    expect(chip).toHaveTextContent('15:00–19:30, Sprzedawca')
    expect(screen.getAllByText('Inne godziny')).toHaveLength(2) // the column's heading and the phone's label
    fireEvent.click(chip)
    const sheet = await inside()
    expect(await sheet.findByText('15:00–19:30, wpisane ręcznie')).toBeInTheDocument()
    expect(sheet.queryByRole('button', { name: 'Dodaj miejsce' })).not.toBeInTheDocument()
    fireEvent.click(sheet.getByRole('button', { name: 'Usuń zmianę: Anna Wróbel' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'DELETE' && c.url === '/api/versions/v1/shifts/s2')).toBe(true))
  })

  it('has no way to add one, nor an empty column, in a published schedule', async () => {
    openInTable()
    api({ data: { ...version, status: 'published', editable: false } })
    show()
    await screen.findByRole('button', { name: /^Anna Wróbel/ })
    expect(screen.queryByText('Inne godziny')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Dodaj zmianę/ })).not.toBeInTheDocument()
  })

  it('lets the manager fill a draft that has no shifts at all', async () => {
    api({ data: { ...version, shifts: [] } })
    show()
    expect(await screen.findByText('W tym grafiku nie ma zmian')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Dodaj zmianę, / })).toHaveLength(2)
  })
})

describe('Other hours of one shift', () => {
  afterEach(() => vi.unstubAllGlobals())

  async function open() {
    fireEvent.click(await screen.findByRole('button', { name: /^Anna Wróbel, 06:00/ }))
    const sheet = await inside()
    fireEvent.click(await sheet.findByRole('button', { name: 'Zmień godziny' }))
    return sheet
  }

  it('tells hours moved by "Ułóż z widełkami" from hours written by hand', async () => {
    const moved = shift('s1', '2026-12-01', { end_time: '15:00', hours: 9, own_hours: true, moved_hours: true })
    api({ data: { ...version, shifts: [moved] } })
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Anna Wróbel, 06:00/ }))
    expect(await (await inside()).findByText('06:00–15:00, przesunięte widełkami')).toBeInTheDocument()
  })

  it('saves them for this place only', async () => {
    const calls = api()
    show()
    const sheet = await open()
    const save = sheet.getByRole('button', { name: 'Zapisz godziny' })
    expect(save).toBeDisabled() // nothing changed yet
    type(sheet.getByLabelText('Do'), '12:30')
    expect(sheet.getByText('Razem 6 h 30 min.')).toBeInTheDocument()
    fireEvent.click(save)
    await waitFor(() => expect(calls.find((c) => c.method === 'PUT')).toMatchObject({
      url: '/api/versions/v1/shifts/s1/hours', body: { start_time: '06:00', end_time: '12:30' },
    }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('asks before taking the person off another shift at that time', async () => {
    const calls = api({ check: clash })
    show()
    const sheet = await open()
    type(sheet.getByLabelText('Do'), '18:00')
    fireEvent.click(sheet.getByRole('button', { name: 'Zapisz godziny' }))
    expect(await sheet.findByRole('alertdialog', { name: 'Ta osoba ma w tym czasie inną zmianę' })).toBeInTheDocument()
    fireEvent.click(sheet.getByRole('button', { name: 'Tak, przenieś tutaj' }))
    await waitFor(() => expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({
      start_time: '06:00', end_time: '18:00', force: false, remove_clashes: true,
    }))
  })
})
