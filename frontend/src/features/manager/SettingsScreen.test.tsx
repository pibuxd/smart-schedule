import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { ReadAgain } from '../../test/ReadAgain'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
import { LocationSettingsScreen } from './SettingsScreen'
import { StaffingCalendar } from './StaffingCalendar'
import { AsManager } from './test-utils'
import { UndoProvider } from './Undo'

afterEach(() => vi.unstubAllGlobals())

it('keeps each weekday’s hours and experience quota when saving the staffing form', async () => {
  const base = { shift_type_id: 's', position_id: 'p', count: 3 }
  const monday = { ...base, weekday: 0, experienced: 0, start_time: '06:00:00', end_time: '08:00:00' }
  const saturday = { ...base, weekday: 5, experienced: 2, start_time: '10:00:00', end_time: '12:00:00' }
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Dostawa', kind: 'flexible', start_time: null, end_time: null }],
    staffing: [monday, saturday], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  fireEvent.click(await screen.findByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({ cells: [monday, saturday], spare: [] }))
  fireEvent.change(screen.getByRole('spinbutton', { name: 'Dostawa, Kasa, sob: w tym doświadczonych' }), { target: { value: '1' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')[1]?.body)
    .toEqual({ cells: [monday, { ...saturday, experienced: 1 }], spare: [] }))
})

it('shows the staffing as one table, with the rarer fields only where they are used', async () => {
  const cell = { shift_type_id: 's', position_id: 'p', experienced: 0, start_time: null, end_time: null }
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }, { id: 'q', name: 'Piec', employees: 1 }],
    shift_types: [
      { id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' },
      { id: 'd', name: 'Dostawa', kind: 'flexible', start_time: null, end_time: null },
    ],
    staffing: [{ ...cell, weekday: 0, count: 2, experienced: 1 }, { ...cell, shift_type_id: 'd', weekday: 2, count: 1 }],
    closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  const morning = within(await screen.findByRole('region', { name: 'Obsada: Ranna' }))
  const delivery = within(screen.getByRole('region', { name: 'Obsada: Dostawa' }))
  // Two positions with seven days, and the experienced people only of the one that has them.
  expect(morning.getAllByRole('spinbutton')).toHaveLength(14 + 7)
  expect(delivery.getAllByRole('spinbutton')).toHaveLength(14)
  // Hours only of a shift without fixed ones, on the days somebody works it.
  expect(morning.queryByLabelText(/: od$/)).not.toBeInTheDocument()
  expect(delivery.getAllByLabelText(/: od$/).map((field) => field.getAttribute('aria-label'))).toEqual(['Dostawa, Kasa, śr: od'])
  expect(delivery.getByText('Uzupełnij początek i koniec zmiany, zanim ułożysz grafik.')).toBeInTheDocument()

  // An emptied field keeps its row, so the number can be typed again.
  for (const field of morning.getAllByRole('spinbutton', { name: /doświadczonych$/ })) fireEvent.change(field, { target: { value: '' } })
  expect(morning.getAllByRole('spinbutton', { name: /doświadczonych$/ })).toHaveLength(7)
  fireEvent.click(screen.getByRole('button', { name: 'Ustaw, ilu ma być doświadczonych' }))
  expect(morning.getAllByRole('spinbutton')).toHaveLength(28)
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PUT')).toBeDefined())
  const saved = (calls.find((c) => c.method === 'PUT')!.body as { cells: { count: number; experienced: number }[] }).cells
  expect(saved).toHaveLength(2)
  expect(saved.every((c) => c.experienced === 0)).toBe(true)
})

describe('spare sets of shifts', () => {
  const cell = { position_id: 'p', count: 1, experienced: 0, start_time: null, end_time: null }
  const shift = (id: string, name: string) => ({ id, name, kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' })
  const morning = { ...cell, shift_type_id: 's', weekday: 0 }
  const long = { ...cell, shift_type_id: 'd', weekday: 0 }
  const open = async (spare: object[]) => {
    const setup = {
      positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
      shift_types: [shift('s', 'Ranna'), shift('d', 'Długa')],
      staffing: [morning], spare_staffing: spare, closures: [], exceptions: [], day_sets: [], arranged: [],
    }
    const calls = mockApi((_method, path) => {
      if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
      if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
      if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
      return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
    })
    renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)
    await screen.findByRole('button', { name: 'Zapisz obsadę' })
    return calls
  }
  const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
  const field = (name: string) => screen.getByRole('spinbutton', { name })
  const sent = async (calls: Awaited<ReturnType<typeof open>>) => {
    press('Zapisz obsadę')
    await waitFor(() => expect(calls.some((c) => c.method === 'PUT')).toBe(true))
    return calls.find((c) => c.method === 'PUT')?.body
  }

  it('says under both sets that each day gets its set on its own', async () => {
    await open([])
    const words = /Grafikomat wybiera zestaw dla każdego dnia osobno\. Zapasowy wchodzi tylko w te dni, w które przy głównym zostałaby zmiana bez obsady albo ktoś miałby dwie zmiany lub za krótki odpoczynek\./
    expect(screen.queryByText(words)).toBeNull() // one set: nothing to choose
    press('Dodaj zapasowy zestaw zmian')
    expect(screen.getByText(words)).toBeInTheDocument()
    press('Zestaw główny')
    expect(screen.getByText(words)).toBeInTheDocument()
  })

  it('starts a day of a new set as a copy of the main one and saves it next to it', async () => {
    const calls = await open([])
    expect(screen.queryByRole('group', { name: 'Zestaw zmian' })).toBeNull()
    press('Dodaj zapasowy zestaw zmian')
    expect(screen.getByRole('button', { name: 'Zestaw zapasowy 1' })).toHaveAttribute('aria-pressed', 'true')
    expect(field('Ranna, Kasa, pon')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'wt' })).toBeDisabled() // nobody works on Tuesdays in the main set

    press('pon')
    expect(field('Ranna, Kasa, pon')).toHaveValue(1)
    expect(screen.getByText(/Taki sam jak główny: pon/)).toBeInTheDocument()
    // Emptying the only number of the day does not switch the day off under the cursor.
    fireEvent.change(field('Ranna, Kasa, pon'), { target: { value: '' } })
    expect(field('Ranna, Kasa, pon')).toBeEnabled()
    fireEvent.change(field('Długa, Kasa, pon'), { target: { value: '1' } })
    expect(screen.queryByText(/Taki sam jak główny/)).toBeNull()

    expect(await sent(calls)).toEqual({ cells: [morning], spare: [{ ...long, staffing_set: 2 }] })
  })

  it('makes a spare set the main one', async () => {
    const calls = await open([{ ...long, staffing_set: 2 }])
    press('Zestaw zapasowy 1')
    press('Ustaw jako główny')
    expect(field('Długa, Kasa, pon')).toHaveValue(1)
    expect(screen.getByText(/Zestawy zamienione/)).toBeInTheDocument()
    expect(await sent(calls)).toEqual({ cells: [long], spare: [{ ...morning, staffing_set: 2 }] })
  })

  it('warns when a spare set has fewer places than the main one', async () => {
    await open([{ ...long, staffing_set: 2 }])
    const warning = () => screen.queryByText(/ma mniej miejsc niż główny/)
    expect(warning()).toBeNull()
    fireEvent.change(field('Ranna, Kasa, pon'), { target: { value: '3' } })
    expect(warning()).toHaveTextContent('Zestaw zapasowy 1 ma mniej miejsc niż główny: pon.')
    press('Zestaw zapasowy 1')
    expect(warning()).toBeInTheDocument()
    fireEvent.change(field('Długa, Kasa, pon'), { target: { value: '2' } })
    fireEvent.change(field('Ranna, Kasa, pon'), { target: { value: '1' } })
    expect(warning()).toBeNull() // as many places on other shifts
  })

  it('removes a spare set', async () => {
    const calls = await open([{ ...long, staffing_set: 2 }])
    press('Zestaw zapasowy 1')
    press('Usuń ten zestaw')
    expect(screen.queryByRole('button', { name: 'Zestaw zapasowy 1' })).toBeNull()
    expect(await sent(calls)).toEqual({ cells: [morning], spare: [] })
  })
})

it('says that the staffing is saved, and keeps numbers typed but not saved when a position is removed', async () => {
  const cell = { shift_type_id: 's', experienced: 0, start_time: null, end_time: null }
  let setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }, { id: 'q', name: 'Piec', employees: 0 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [{ ...cell, position_id: 'q', weekday: 0, count: 1 }], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
  }
  mockApi((method, path, body) => {
    if (method === 'PUT') setup = { ...setup, staffing: (body as { cells: typeof setup.staffing }).cells }
    if (method === 'DELETE') {
      setup = { ...setup, positions: [setup.positions[0]], staffing: setup.staffing.filter((c) => c.position_id !== 'q') }
      return [200, { deletion_id: 'd1' }]
    }
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><UndoProvider><LocationSettingsScreen locationId="l" /></UndoProvider></AsManager>)

  const people = (day: string) => screen.getByRole('spinbutton', { name: `Ranna, Kasa, ${day}` })
  fireEvent.change(await screen.findByRole('spinbutton', { name: 'Ranna, Kasa, pon' }), { target: { value: '2' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  // The calendar below shows the new number once the settings are read again.
  await waitFor(() => expect(screen.getAllByRole('button', { name: /^poniedziałek .*: 3 os\./ }).length).toBeGreaterThan(0))
  expect(screen.getByText('Zapisane. 3 miejsca w tygodniu.')).toBeInTheDocument()

  fireEvent.change(people('wt'), { target: { value: '4' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zmień stanowisko Piec' }))
  const sheet = await screen.findByRole('dialog', { name: 'Piec' })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń to stanowisko' }))
  expect(within(sheet).getByRole('alert')).toHaveTextContent('Przez 24 godziny możesz to przywrócić w „Usunięte”.')
  fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń stanowisko' }))
  await waitFor(() => expect(screen.queryByRole('spinbutton', { name: 'Ranna, Piec, pon' })).not.toBeInTheDocument())
  expect(people('pon')).toHaveValue(2)
  expect(people('wt')).toHaveValue(4)
  expect(screen.getByText('Usunięto stanowisko „Piec”.')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Cofnij' })).toBeInTheDocument()
})

it('offers "Cofnij" after deleting a kind of shift and a closed day', async () => {
  let setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
    closures: [{ id: 'c', date: '2027-01-01', note: 'Nowy Rok' }],
  }
  const calls = mockApi((method, path) => {
    if (method === 'DELETE' && path === '/api/shift-types/s') {
      setup = { ...setup, shift_types: [] }
      return [200, { deletion_id: 'd-shift' }]
    }
    if (method === 'DELETE' && path === '/api/closures/c') {
      setup = { ...setup, closures: [] }
      return [200, { deletion_id: 'd-day' }]
    }
    if (method === 'POST' && path.endsWith('/restore')) return [200, { deletion: {}, notes: [] }]
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><UndoProvider><LocationSettingsScreen locationId="l" /></UndoProvider></AsManager>)

  const day = (await screen.findByText(/Nowy Rok/)).closest('li')!
  fireEvent.click(within(day).getByRole('button', { name: /^Usuń dzień zamknięcia: / }))
  expect(await screen.findByText('Usunięto dzień zamknięcia.')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
  await waitFor(() => expect(calls.some((c) => c.url === '/api/deletions/d-day/restore')).toBe(true))

  const shift = screen.getAllByText('Ranna').map((found) => found.closest('li')).find(Boolean)!
  fireEvent.click(within(shift).getByRole('button', { name: /^Zmień zmianę / }))
  const sheet = await screen.findByRole('dialog')
  fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń tę zmianę' }))
  expect(within(sheet).getByRole('alert')).toHaveTextContent('Przez 24 godziny możesz to przywrócić w „Usunięte”.')
  fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń zmianę' }))
  expect(await screen.findByText('Usunięto zmianę „Ranna”.')).toBeInTheDocument()
})

it('keeps numbers typed but not saved when reading the settings again fails', async () => {
  let down = false
  const calls = mockApi((_method, path) => {
    if (down) return [503, {}]
    if (path.endsWith('/setup')) {
      return [200, {
        positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
        shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
        staffing: [], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
      }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><ReadAgain /><LocationSettingsScreen locationId="l" /></AsManager>)
  fireEvent.change(await screen.findByRole('spinbutton', { name: 'Ranna, Kasa, pon' }), { target: { value: '2' } })

  down = true
  const asked = calls.length
  fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
  await waitFor(() => expect(calls.length).toBeGreaterThan(asked))
  await new Promise((resolve) => setTimeout(resolve, 30))
  expect(screen.getByRole('spinbutton', { name: 'Ranna, Kasa, pon' })).toHaveValue(2)
  expect(screen.getByRole('button', { name: 'Zmień stanowisko Kasa' })).toBeEnabled()
})

it('asks for the availability deadline instead of saving an empty field as 0 days', async () => {
  mockApi((_method, path) => {
    if (path.endsWith('/setup')) {
      return [200, { positions: [], shift_types: [], staffing: [], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [] }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  const days = await screen.findByLabelText('Termin dyspozycji (dni przed okresem)')
  expect(days).toBeValid()
  fireEvent.change(days, { target: { value: '' } })
  expect(days).toBeInvalid()
})

it('does not say that a shift until midnight lasts till the morning', async () => {
  mockApi((_method, path) => {
    if (path.endsWith('/setup')) {
      return [200, {
        positions: [], staffing: [], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
        shift_types: [
          { id: 's', name: 'Wieczorna', kind: 'fixed', start_time: '16:00:00', end_time: '00:00:00' },
          { id: 't', name: 'Nocna', kind: 'fixed', start_time: '22:00:00', end_time: '06:00:00' },
        ],
      }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  const evening = (await screen.findByText('Wieczorna')).closest('li')!
  expect(evening).not.toHaveTextContent('do rana')
  expect(screen.getByText('Nocna').closest('li')).toHaveTextContent('do rana')
  fireEvent.click(within(evening).getByRole('button', { name: /^Zmień zmianę / }))
  const sheet = await screen.findByRole('dialog', { name: 'Wieczorna' })
  expect(within(sheet).queryByText(/następnego dnia/)).not.toBeInTheDocument()
  fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '02:00' } })
  expect(within(sheet).getByText(/następnego dnia/)).toBeInTheDocument()
})

it('shows each day’s staffing in a calendar and saves one day with other numbers', async () => {
  const cell = { shift_type_id: 's', position_id: 'p', experienced: 0, start_time: null, end_time: null }
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [0, 1, 2, 3, 4].map((weekday) => ({ ...cell, weekday, count: 2 })),
    exceptions: [{ ...cell, id: 'x', date: '2026-12-24', count: 1, note: 'Wigilia' }],
    closures: [{ id: 'c', date: '2026-12-25', note: 'Boże Narodzenie', in_draft: false, in_published: false }],
    spare_staffing: [], day_sets: [], arranged: [{ start: '2026-12-21', end: '2026-12-27' }],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.includes('/staffing-days/')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><StaffingCalendar locationId="l" setup={setup as never} today={new Date(2026, 11, 1)} /></AsManager>)

  expect(await screen.findByRole('heading', { name: 'Grudzień 2026' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'czwartek 24 grudnia: 1 os., inaczej niż zwykle' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'piątek 25 grudnia: lokal zamknięty' })).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'środa 23 grudnia: 2 os.' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Więcej osób: Ranna, Kasa' }))
  expect(screen.getByText(/Ten dzień jest już w ułożonym grafiku/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę dnia' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PUT')).toMatchObject({
    url: '/api/locations/l/staffing-days/2026-12-23',
    body: { cells: [{ shift_type_id: 's', position_id: 'p', count: 3, experienced: 0, start_time: null, end_time: null }], note: '' },
  }))

  fireEvent.click(screen.getByRole('button', { name: 'czwartek 24 grudnia: 1 os., inaczej niż zwykle' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Wróć do zwykłej obsady' }))
  await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')[1]?.body).toEqual({ cells: [], note: '' }))
})

it('chooses the set of shifts of one date', async () => {
  const cell = { shift_type_id: 's', position_id: 'p', experienced: 0, start_time: null, end_time: null }
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [1, 2].map((weekday) => ({ ...cell, weekday, count: 2 })),
    spare_staffing: [{ ...cell, weekday: 2, count: 3, staffing_set: 2 }],
    exceptions: [{ ...cell, id: 'x', date: '2026-12-09', count: 1, note: '' }], closures: [], arranged: [],
    day_sets: [
      { date: '2026-12-09', staffing_set: 2 }, { date: '2026-12-16', staffing_set: 1 }, { date: '2026-12-30', staffing_set: 2 },
    ],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.includes('/staffing-days/')) return [200, setup]
    return [200, { groups: [] }]
  })
  renderScreen(<AsManager><StaffingCalendar locationId="l" setup={setup as never} today={new Date(2026, 11, 1)} /></AsManager>)
  const sent = () => calls.filter((c) => c.method === 'PUT').map((c) => c.body)

  // The calendar says which dates have a set chosen, and counts the people of a chosen spare set.
  expect(await screen.findByRole('button', { name: 'środa 16 grudnia: 2 os., wybrany zestaw główny' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'środa 30 grudnia: 3 os., wybrany zestaw zapasowy 1' })).toBeInTheDocument()
  expect(screen.getByText('wybrany zestaw zmian')).toBeInTheDocument()
  // A date with staffing of its own is the main set with changes, whatever spare set was chosen for it.
  expect(screen.getByRole('button', { name: 'środa 9 grudnia: 1 os., inaczej niż zwykle' })).toBeInTheDocument()

  // A weekday without spare sets has nothing to choose, and sends no choice.
  fireEvent.click(screen.getByRole('button', { name: 'wtorek 22 grudnia: 2 os.' }))
  await screen.findByRole('button', { name: 'Zapisz obsadę dnia' })
  expect(screen.queryByRole('combobox', { name: 'Zestaw zmian tego dnia' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę dnia' }))
  await waitFor(() => expect(sent()).toHaveLength(1))
  expect(sent()[0]).not.toHaveProperty('day_set')

  fireEvent.click(screen.getByRole('button', { name: 'środa 23 grudnia: 2 os.' }))
  expect(await findSelect('Zestaw zmian tego dnia')).toHaveTextContent('Wybiera Grafikomat')
  await chooseOption('Zestaw zmian tego dnia', 'Zestaw główny')
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę dnia' }))
  await waitFor(() => expect(sent()).toHaveLength(2))
  expect(sent()[1]).toMatchObject({ cells: [{ count: 2 }], day_set: 1 })

  // A spare set comes whole: no numbers of the date with it.
  fireEvent.click(screen.getByRole('button', { name: 'środa 23 grudnia: 2 os.' }))
  await chooseOption('Zestaw zmian tego dnia', 'Zestaw zapasowy 1')
  expect(screen.getByText(/Tego dnia obowiązuje cały zestaw zapasowy 1/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Więcej osób: Ranna, Kasa' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę dnia' }))
  await waitFor(() => expect(sent()).toHaveLength(3))
  expect(sent()[2]).toEqual({ cells: [], note: '', day_set: 2 })

  fireEvent.click(screen.getByRole('button', { name: 'środa 16 grudnia: 2 os., wybrany zestaw główny' }))
  await chooseOption('Zestaw zmian tego dnia', 'Wybiera Grafikomat')
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę dnia' }))
  await waitFor(() => expect(sent()).toHaveLength(4))
  expect(sent()[3]).toMatchObject({ day_set: 0 })
})

it('keeps “Doświadczeni i inne godziny” open while a number in it is being changed', async () => {
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [0, 1, 2, 3, 4].map((weekday) => ({
      shift_type_id: 's', position_id: 'p', weekday, count: 3, experienced: 1, start_time: null, end_time: null,
    })),
    exceptions: [], day_sets: [], closures: [], arranged: [], spare_staffing: [],
  }
  renderScreen(<AsManager><StaffingCalendar locationId="l" setup={setup as never} today={new Date(2026, 11, 1)} /></AsManager>)

  fireEvent.click(await screen.findByRole('button', { name: 'środa 23 grudnia: 3 os.' }))
  const experienced = await screen.findByLabelText('W tym doświadczonych: Ranna, Kasa')
  expect(experienced.closest('details')).toHaveAttribute('open')
  fireEvent.change(experienced, { target: { value: '' } })
  expect(experienced.closest('details')).toHaveAttribute('open')
})

it('shows each position’s rate in “Stanowiska i stawki” and changes it behind one “Zmień”', async () => {
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 2 }, { id: 'q', name: 'Piec', employees: 1 }],
    shift_types: [], staffing: [], closures: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
  }
  const pay = {
    positions: [
      { position_id: 'p', name: 'Kasa', rates: [{ id: 'r', valid_from: null, hourly_rate: 31.4 }] },
      { position_id: 'q', name: 'Piec', rates: [] },
    ],
    supplements: [],
  }
  const calls = mockApi((method, path) => {
    if (path.endsWith('/setup')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
    if (path.endsWith('/periods')) return [200, []]
    if (path.endsWith('/pay-settings')) return [200, pay]
    if (method === 'POST') return [200, pay.positions[1]]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  expect(await screen.findByRole('heading', { name: 'Stanowiska i stawki' })).toBeInTheDocument()
  const till = (await screen.findByRole('button', { name: 'Zmień stanowisko Kasa' })).closest('li')!
  expect(till).toHaveTextContent(/^Kasa2 os\.31,40\szł\/hZmień$/)
  const oven = screen.getByText('Piec', { selector: 'b' }).closest('li')!
  expect(oven).toHaveTextContent('bez stawki')
  expect(screen.getByText('bez dodatków')).toBeInTheDocument()

  fireEvent.click(within(oven).getByRole('button', { name: 'Zmień stanowisko Piec' }))
  const sheet = await screen.findByRole('dialog', { name: 'Piec' })
  expect(within(sheet).getByLabelText('Nazwa')).toHaveValue('Piec')
  fireEvent.change(within(sheet).getByLabelText('Stawka, zł/h'), { target: { value: '36' } })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz stanowisko' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'POST')).toMatchObject({
    url: '/api/positions/q/rates',
    body: { hourly_rate: 36, valid_from: null },
  }))
})


describe('what stands out on the screen', () => {
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [], exceptions: [], day_sets: [], arranged: [], spare_staffing: [],
    closures: [{ id: 'c', date: '2027-01-01', note: 'Nowy Rok' }, { id: 'd', date: '2027-01-06', note: '' }],
  }
  const show = () => {
    mockApi((_method, path) => {
      if (path.endsWith('/setup')) return [200, setup]
      if (path.endsWith('/overview')) return [200, { groups: [], locations: [] }]
      if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
      return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
    })
    renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)
  }

  it('has one main button, and only once there is something to save', async () => {
    show()
    const save = await screen.findByRole('button', { name: 'Zapisz obsadę' })
    const main = () => screen.getAllByRole('button').filter((button) => button.classList.contains('bg-accent'))
    expect(main()).toEqual([])
    const monday = screen.getByRole('spinbutton', { name: 'Ranna, Kasa, pon' })
    fireEvent.change(monday, { target: { value: '2' } })
    expect(screen.getByText('Masz niezapisane zmiany.')).toBeInTheDocument()
    expect(main()).toEqual([save])
    fireEvent.change(monday, { target: { value: '' } })
    expect(screen.queryByText('Masz niezapisane zmiany.')).not.toBeInTheDocument()
  })

  it('folds what is rarely needed, with a few words about what is inside', async () => {
    show()
    await screen.findByRole('button', { name: 'Zapisz obsadę' })
    const folds = () => [...document.querySelectorAll('summary')].map((line) => line.textContent)
    await waitFor(() =>
      expect(folds()).toEqual([
        'Dodatki do stawekbez dodatków',
        'Obsada w wybrane dnijak co tydzień',
        'Dni zamknięcia2 dni',
        'Dane lokalugrafik na miesiąc',
        'Archiwum i usuwanie',
      ]),
    )
  })

  it('keeps red for deleting: the archive can be undone at any time', async () => {
    show()
    expect(await screen.findByRole('button', { name: 'Przenieś lokal do archiwum' })).not.toHaveClass('text-cannot')
    expect(screen.getByRole('button', { name: 'Usuń lokal' })).toHaveClass('text-cannot')
  })
})
