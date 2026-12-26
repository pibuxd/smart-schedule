import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { ReadAgain } from '../../test/ReadAgain'
import { mockApi, renderScreen } from '../../test/render'
import { LocationSettingsScreen } from './SettingsScreen'
import { StaffingCalendar } from './StaffingCalendar'
import { AsManager } from './test-utils'

afterEach(() => vi.unstubAllGlobals())

it('keeps each weekday’s hours and experience quota when saving the staffing form', async () => {
  const base = { shift_type_id: 's', position_id: 'p', count: 3 }
  const monday = { ...base, weekday: 0, experienced: 0, start_time: '06:00:00', end_time: '08:00:00' }
  const saturday = { ...base, weekday: 5, experienced: 2, start_time: '10:00:00', end_time: '12:00:00' }
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Dostawa', kind: 'flexible', start_time: null, end_time: null }],
    staffing: [monday, saturday], closures: [], exceptions: [], arranged: [],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [] }]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  fireEvent.click(await screen.findByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PUT')?.body).toEqual({ cells: [monday, saturday] }))
  fireEvent.change(screen.getByRole('spinbutton', { name: 'Dostawa, Kasa, sob: w tym doświadczonych' }), { target: { value: '1' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.filter((c) => c.method === 'PUT')[1]?.body)
    .toEqual({ cells: [monday, { ...saturday, experienced: 1 }] }))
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
    closures: [], exceptions: [], arranged: [],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [] }]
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

  // Copying Monday is offered where a day differs from it.
  expect(morning.queryByRole('button', { name: 'Cały tydzień jak pon.: Ranna, Piec' })).not.toBeInTheDocument()
  fireEvent.click(morning.getByRole('button', { name: 'Cały tydzień jak pon.: Ranna, Kasa' }))
  expect(morning.getByRole('spinbutton', { name: 'Ranna, Kasa, niedz' })).toHaveValue(2)
  expect(morning.getByRole('spinbutton', { name: 'Ranna, Kasa, niedz: w tym doświadczonych' })).toHaveValue(1)
  expect(morning.queryByRole('button', { name: /^Cały tydzień jak pon/ })).not.toBeInTheDocument()

  // An emptied field keeps its row, so the number can be typed again.
  for (const field of morning.getAllByRole('spinbutton', { name: /doświadczonych$/ })) fireEvent.change(field, { target: { value: '' } })
  expect(morning.getAllByRole('spinbutton', { name: /doświadczonych$/ })).toHaveLength(7)
  fireEvent.click(screen.getByRole('button', { name: 'Ustaw, ilu ma być doświadczonych' }))
  expect(morning.getAllByRole('spinbutton')).toHaveLength(28)
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PUT')).toBeDefined())
  const saved = (calls.find((c) => c.method === 'PUT')!.body as { cells: { count: number; experienced: number }[] }).cells
  expect(saved).toHaveLength(8)
  expect(saved.every((c) => c.experienced === 0)).toBe(true)
})

it('says that the staffing is saved, and keeps numbers typed but not saved when a position is removed', async () => {
  const cell = { shift_type_id: 's', experienced: 0, start_time: null, end_time: null }
  let setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }, { id: 'q', name: 'Piec', employees: 0 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [{ ...cell, position_id: 'q', weekday: 0, count: 1 }], closures: [], exceptions: [], arranged: [],
  }
  mockApi((method, path, body) => {
    if (method === 'PUT') setup = { ...setup, staffing: (body as { cells: typeof setup.staffing }).cells }
    if (method === 'DELETE') {
      setup = { ...setup, positions: [setup.positions[0]], staffing: setup.staffing.filter((c) => c.position_id !== 'q') }
      return [204, null]
    }
    if (path.endsWith('/setup') || path.endsWith('/staffing')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [] }]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  const people = (day: string) => screen.getByRole('spinbutton', { name: `Ranna, Kasa, ${day}` })
  fireEvent.change(await screen.findByRole('spinbutton', { name: 'Ranna, Kasa, pon' }), { target: { value: '2' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zapisz obsadę' }))
  // The calendar below shows the new number once the settings are read again.
  await waitFor(() => expect(screen.getAllByRole('button', { name: /^poniedziałek .*: 3 os\./ }).length).toBeGreaterThan(0))
  expect(screen.getByText('Obsada zapisana.')).toBeInTheDocument()

  fireEvent.change(people('wt'), { target: { value: '4' } })
  fireEvent.click(screen.getByRole('button', { name: 'Zmień stanowisko Piec' }))
  const sheet = await screen.findByRole('dialog', { name: 'Piec' })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń to stanowisko' }))
  fireEvent.click(within(sheet).getByRole('button', { name: 'Tak, usuń stanowisko' }))
  await waitFor(() => expect(screen.queryByRole('spinbutton', { name: 'Ranna, Piec, pon' })).not.toBeInTheDocument())
  expect(people('pon')).toHaveValue(2)
  expect(people('wt')).toHaveValue(4)
})

it('keeps numbers typed but not saved when reading the settings again fails', async () => {
  let down = false
  const calls = mockApi((_method, path) => {
    if (down) return [503, {}]
    if (path.endsWith('/setup')) {
      return [200, {
        positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
        shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
        staffing: [], closures: [], exceptions: [], arranged: [],
      }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [] }]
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
      return [200, { positions: [], shift_types: [], staffing: [], closures: [], exceptions: [], arranged: [] }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [] }]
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
        positions: [], staffing: [], closures: [], exceptions: [], arranged: [],
        shift_types: [
          { id: 's', name: 'Wieczorna', kind: 'fixed', start_time: '16:00:00', end_time: '00:00:00' },
          { id: 't', name: 'Nocna', kind: 'fixed', start_time: '22:00:00', end_time: '06:00:00' },
        ],
      }]
    }
    if (path.endsWith('/overview')) return [200, { groups: [] }]
    if (path.endsWith('/pay-settings')) return [200, { positions: [], supplements: [] }]
    return [200, { id: 'l', name: 'Lokal', address: '', schedule_period: 'month', availability_deadline_days: 7 }]
  })
  renderScreen(<AsManager><LocationSettingsScreen locationId="l" /></AsManager>)

  const evening = (await screen.findByText('Wieczorna')).closest('li')!
  expect(evening).not.toHaveTextContent('do rana')
  expect(screen.getByText('Nocna').closest('li')).toHaveTextContent('do rana')
  fireEvent.click(within(evening).getByRole('button', { name: 'Zmień' }))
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
    arranged: [{ start: '2026-12-21', end: '2026-12-27' }],
  }
  const calls = mockApi((_method, path) => {
    if (path.endsWith('/setup') || path.includes('/staffing-days/')) return [200, setup]
    if (path.endsWith('/overview')) return [200, { groups: [] }]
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

it('keeps “Doświadczeni i inne godziny” open while a number in it is being changed', async () => {
  const setup = {
    positions: [{ id: 'p', name: 'Kasa', employees: 1 }],
    shift_types: [{ id: 's', name: 'Ranna', kind: 'fixed', start_time: '06:00:00', end_time: '14:00:00' }],
    staffing: [0, 1, 2, 3, 4].map((weekday) => ({
      shift_type_id: 's', position_id: 'p', weekday, count: 3, experienced: 1, start_time: null, end_time: null,
    })),
    exceptions: [], closures: [], arranged: [],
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
    shift_types: [], staffing: [], closures: [], exceptions: [], arranged: [],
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
    if (path.endsWith('/overview')) return [200, { groups: [] }]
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

