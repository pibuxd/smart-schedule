import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { HoursScreen } from './HoursScreen'
import { AsManager } from './test-utils'

const change = (over = {}) => ({
  id: 'h1',
  status: 'pending',
  employee_id: 'e1',
  employee_name: 'Anna Wróbel',
  location_id: 'l1',
  location_name: 'Rynek',
  position_name: 'Sprzedawca',
  date: '2026-11-20',
  planned_start_time: '06:00',
  planned_end_time: '14:00',
  planned_hours: 8,
  start_time: '06:00',
  end_time: '15:30',
  hours: 9.5,
  difference_minutes: 90,
  reason: 'Inwentaryzacja',
  by_manager: false,
  created_at: '2026-11-20T15:00:00Z',
  decided_at: null,
  decided_by_name: '',
  assignment_id: 'as1',
  ...over,
})

const report = (rows: unknown[] = [], pay: number | null = null, month = '2026-11', weeks: unknown[] = [], total = 0) => ({
  month,
  locations: [{ id: 'l1', name: 'Rynek' }],
  rows,
  weeks,
  total,
  latest_month: null,
  pay,
  supplements_pay: pay == null ? null : 36,
  unpriced_hours: 0,
})

const row = (over = {}) => ({
  employee_id: 'e1',
  name: 'Anna Wróbel',
  home_location_name: 'Rynek',
  shifts: 10,
  total: 81.5,
  longer: 1.5,
  shorter: 0,
  by_location: [{ location_id: 'l1', hours: 81.5 }],
  elsewhere: false,
  ...over,
})

const handoverShift = (over = {}) => ({
  id: 'as1',
  version_id: 'v1',
  shift: {
    date: '2026-11-20',
    start_time: '06:00',
    end_time: '14:00',
    hours: 8,
    location_id: 'l1',
    location_name: 'Rynek',
    position_name: 'Sprzedawca',
    shift_type_name: 'Ranna',
  },
  employee_id: 'e1',
  employee_name: 'Anna Wróbel',
  started: true,
  offer_id: null,
  changed_from: null,
  hours_report: null,
  ...over,
})

function api({
  pending = [change()],
  recent = [] as unknown[],
  rows = [row()],
  pay = null as number | null,
  month = '2026-11',
  weeks = [] as unknown[],
  total = 0,
  shifts = [handoverShift()],
  problems = [] as string[],
} = {}) {
  return mockApi((method, path) => {
    if (method === 'POST' && path === '/api/assignments/as1/hours/check') return [200, { problems }]
    if (path === '/api/manager/hours-changes') return [200, { pending, recent, waiting: pending.length }]
    if (method === 'POST' && path.endsWith('/approve')) return [200, change({ status: 'approved' })]
    if (method === 'POST' && path.endsWith('/reject')) return [200, change({ status: 'rejected' })]
    if (method === 'POST' && path === '/api/assignments/as1/hours')
      return [200, { assignment_id: 'as1', start_time: '06:00', end_time: '12:00', changed_from: null }]
    if (path === '/api/reports/hours') return [200, report(rows, pay, month, weeks, total)]
    if (path === '/api/manager/overview') return [200, { locations: [{ id: 'l1', name: 'Rynek' }] }]
    if (path === '/api/locations/l1/handover-shifts') return [200, shifts]
    return [404, { detail: 'Nie ma.' }]
  })
}

function show(readOnly = false) {
  renderScreen(
    <AsManager readOnly={readOnly}>
      <HoursScreen today={new Date(2026, 10, 21)} />
    </AsManager>,
  )
}

describe('HoursScreen: other hours', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists a waiting report with its reason and approves it', async () => {
    const calls = api()
    show()
    const item = (await screen.findByText('Anna Wróbel', { selector: 'b' })).closest('li')!
    expect(item).toHaveTextContent('6:00–15:30 zamiast 6:00–14:00: nadgodziny: +1 h 30 min')
    expect(item).toHaveTextContent('Powód: Inwentaryzacja')
    fireEvent.click(within(item).getByRole('button', { name: 'Zatwierdź: Anna Wróbel' }))
    await waitFor(() => expect(calls.find((c) => c.url === '/api/hours-changes/h1/approve')?.body).toEqual({ force: false }))
    expect(calls.find((c) => c.url === '/api/assignments/as1/hours/check')?.body).toEqual({ start_time: '06:00', end_time: '15:30' })
  })

  it('names what the reported hours break and approves them only after "Zatwierdź mimo to"', async () => {
    const problem = 'Anna Wróbel ma za mało odpoczynku.'
    const calls = api({ problems: [problem] })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Zatwierdź: Anna Wróbel' }))
    const question = await screen.findByRole('alertdialog', { name: 'Zatwierdzić mimo to?' })
    expect(question).toHaveTextContent(problem)
    fireEvent.click(within(question).getByRole('button', { name: 'Anuluj' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Zatwierdź: Anna Wróbel' }))
    expect(calls.some((c) => c.url === '/api/hours-changes/h1/approve')).toBe(false)
    fireEvent.click(await screen.findByRole('button', { name: 'Zatwierdź mimo to' }))
    await waitFor(() => expect(calls.find((c) => c.url === '/api/hours-changes/h1/approve')?.body).toEqual({ force: true }))
  })

  it('tells a changed plan from overtime among the decisions', async () => {
    const plan = { status: 'approved', by_manager: true, decided_by_name: 'Menedżer', start_time: '11:00', end_time: '18:00' }
    api({ recent: [change({ ...plan, id: 'h0', in_advance: true, difference_minutes: 0 })] })
    show()
    fireEvent.click(await screen.findByText('Ostatnie decyzje'))
    const row = (await screen.findByText('Zmienione przez kierownika (Menedżer)')).closest('li')!
    expect(row).toHaveTextContent('11:00–18:00 zamiast 6:00–14:00')
    expect(row).not.toHaveTextContent(/nadgodziny|krócej|tyle samo/)
  })

  it('rejects a report, and shows decisions in a fold', async () => {
    const calls = api({ recent: [change({ id: 'h0', status: 'rejected', decided_by_name: 'Menedżer', date: '2026-11-18' })] })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Odrzuć: Anna Wróbel' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/hours-changes/h1/reject')).toBe(true))
    fireEvent.click(screen.getByText('Ostatnie decyzje'))
    expect(await screen.findByText('Odrzucone (Menedżer)')).toBeInTheDocument()
  })

  it('says that someone else decided first when the report is gone from the list', async () => {
    let decided = false
    mockApi((_, path) => {
      if (path === '/api/hours-changes/h1/reject') {
        decided = true
        return [409, { detail: 'O tym zgłoszeniu ktoś już zdecydował.' }]
      }
      if (path === '/api/manager/hours-changes') {
        const recent = [change({ status: 'approved', decided_by_name: 'Drugi Kierownik' })]
        return [200, decided ? { pending: [], recent, waiting: 0 } : { pending: [change()], recent: [], waiting: 1 }]
      }
      if (path === '/api/reports/hours') return [200, report([row()], null, '2026-11')]
      if (path === '/api/manager/overview') return [200, { locations: [{ id: 'l1', name: 'Rynek' }] }]
      return [200, []]
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Odrzuć: Anna Wróbel' }))
    expect(await screen.findByText('Nikt nie czeka na decyzję o godzinach.')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('O tym zgłoszeniu ktoś już zdecydował.')
  })

  it('says when nobody waits and shows overtime in the table only when there is some', async () => {
    api({ pending: [] })
    show()
    expect(await screen.findByText('Nikt nie czeka na decyzję o godzinach.')).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: 'Nadgodziny' })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '+1,5' })).toBeInTheDocument()
    expect(screen.getByText(/nie nadgodziny z Kodeksu pracy/)).toBeInTheDocument()
  })

  it('keeps the table short without other hours', async () => {
    api({ pending: [], rows: [row({ longer: 0, shorter: 0 })] })
    show()
    await screen.findByRole('columnheader', { name: 'Razem godzin' })
    expect(screen.queryByRole('columnheader', { name: 'Nadgodziny' })).not.toBeInTheDocument()
    expect(screen.queryByText(/Kodeksu pracy/)).not.toBeInTheDocument()
  })

  it('shows the pay per person and in total once there are rates', async () => {
    api({
      pending: [],
      rows: [
        row({ longer: 0, pay: 2559.1, unpriced_hours: 0 }),
        row({ employee_id: 'e2', name: 'Ewa Nowak', longer: 0, pay: 120, unpriced_hours: 16, total: 20, elsewhere: true }),
      ],
      pay: 2679.1,
    })
    show()
    expect(await screen.findByRole('columnheader', { name: 'Wypłata brutto' })).toBeInTheDocument()
    const anna = screen.getByRole('rowheader', { name: 'Anna Wróbel' }).closest('tr')!
    expect(anna).toHaveTextContent(/2559,10\szł/)
    expect(anna).not.toHaveTextContent('bez innych lokali')
    const ewa = screen.getByText('Ewa Nowak').closest('tr')!
    expect(ewa).toHaveTextContent('16 h bez stawki')
    expect(ewa).toHaveTextContent('bez innych lokali') // next to the amount: the other locations are missing
    expect(screen.getByText('Razem').closest('tr')).toHaveTextContent(/2679,10\szł/)
    expect(screen.getByText('Razem').closest('tr')).toHaveTextContent(/w tym dodatki 36,00\szł/)
    expect(screen.getByText(/Miesiąc jeszcze trwa/)).toBeInTheDocument()
    expect(screen.queryByText(/szacunek/)).not.toBeInTheDocument()
    expect(screen.queryByText(/Wpisz stawki/)).not.toBeInTheDocument()
  })

  it('groups the people under their main location, in the order of the report', async () => {
    api({
      pending: [],
      rows: [
        row(),
        row({ employee_id: 'e2', name: 'Jan Lis' }),
        row({ employee_id: 'e3', name: 'Ola Kot', home_location_name: 'Skawina' }),
      ],
    })
    show()
    const table = await screen.findByRole('table', { name: 'Godziny w całym miesiącu' })
    const headings = [...table.querySelectorAll('tbody')].map((group) =>
      [...group.querySelectorAll('th')].map((heading) => heading.textContent),
    )
    expect(headings).toEqual([
      ['Rynek', 'Anna Wróbel', 'Jan Lis'],
      ['Skawina', 'Ola Kot'],
    ])
    for (const heading of within(table).getAllByRole('columnheader')) expect(heading).toHaveClass('sticky', 'top-0')
  })

  it('has no headings of groups when everybody works in one location', async () => {
    api({ pending: [] })
    show()
    const table = await screen.findByRole('table', { name: 'Godziny w całym miesiącu' })
    expect(within(table).queryByText('Rynek')).not.toBeInTheDocument()
  })

  it('starts with its title, before what waits for a decision', async () => {
    api()
    show()
    await screen.findByRole('heading', { name: 'Zgłoszone godziny' })
    const headings = screen.getAllByRole('heading').map((heading) => heading.textContent)
    expect(headings.slice(0, 2)).toEqual(['Godziny', 'Zgłoszone godziny'])
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Godziny')
  })

  it('switches between the whole month and every week apart, also after the month is changed', async () => {
    const weeks = [
      { start: '2026-11-01', end: '2026-11-01', hours: 0 },
      { start: '2026-11-02', end: '2026-11-08', hours: 53.5 },
      { start: '2026-11-09', end: '2026-11-15', hours: 48 },
      { start: '2026-11-16', end: '2026-11-22', hours: 0 },
      { start: '2026-11-23', end: '2026-11-29', hours: 0 },
      { start: '2026-11-30', end: '2026-11-30', hours: 0 },
    ]
    const anna = row({ by_week: [0, 33.5, 48, 0, 0, 0] })
    const ewa = row({ employee_id: 'e2', name: 'Ewa Nowak', total: 20, by_week: [0, 20, 0, 0, 0, 0], elsewhere: true })
    api({ pending: [], rows: [anna, ewa], pay: 2559.1, weeks, total: 101.5 })
    show()
    const month = await screen.findByRole('button', { name: 'Cały miesiąc' })
    expect(month).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText('Wypłata brutto')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Tygodnie' }))
    const table = screen.getByRole('table', { name: 'Godziny w tygodniach' })
    expect(within(table).getAllByRole('columnheader').map((th) => th.textContent)).toEqual([
      'Osoba',
      '1.11',
      '2–8.11',
      '9–15.11',
      '16–22.11',
      '23–29.11',
      '30.11',
      'Razem godzin',
    ])
    const cells = (name: string) =>
      [...within(table).getByText(name).closest('tr')!.querySelectorAll('td')].map((td) => td.textContent)
    expect(cells('Anna Wróbel')).toEqual(['–', '33,5', '48', '–', '–', '–', '81,5'])
    expect(cells('Razem')).toEqual(['–', '53,5', '48', '–', '–', '–', '101,5'])
    expect(within(table).getByText(/więc suma jest niepełna/)).toBeInTheDocument()
    expect(screen.getByText('Tydzień na przełomie miesięcy ma tu tylko dni z tego miesiąca.')).toBeInTheDocument()
    expect(screen.queryByText('Wypłata brutto')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Poprzedni miesiąc' }))
    expect(await screen.findByRole('table', { name: 'Godziny w tygodniach' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Cały miesiąc' }))
    expect(screen.queryByRole('table', { name: 'Godziny w tygodniach' })).not.toBeInTheDocument()
    expect(screen.getByText('Wypłata brutto')).toBeInTheDocument()
  })

  it('says nothing about cut weeks in a month of whole weeks', async () => {
    const weeks = [1, 8, 15, 22].map((day) => ({
      start: `2027-02-${String(day).padStart(2, '0')}`,
      end: `2027-02-${String(day + 6).padStart(2, '0')}`,
      hours: 8,
    }))
    api({ pending: [], rows: [row({ total: 32, by_week: [8, 8, 8, 8] })], weeks, month: '2027-02' })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Tygodnie' }))
    expect(screen.getByRole('columnheader', { name: '22–28.02' })).toBeInTheDocument()
    expect(screen.queryByText(/na przełomie miesięcy/)).not.toBeInTheDocument()
  })

  it('says nothing about shifts ahead in a month that has ended', async () => {
    api({ pending: [], rows: [row({ longer: 0, pay: 2559.1 })], pay: 2559.1, month: '2026-10' })
    show()
    expect(await screen.findByRole('columnheader', { name: 'Wypłata brutto' })).toBeInTheDocument()
    expect(screen.queryByText(/Miesiąc jeszcze trwa/)).not.toBeInTheDocument()
  })

  it('does not say that a month still ahead is under way', async () => {
    api({ pending: [], rows: [row({ longer: 0, pay: 2559.1 })], pay: 2559.1, month: '2026-12' })
    show()
    expect(await screen.findByText(/Ten miesiąc jeszcze się nie zaczął: wypłata liczy zmiany/)).toBeInTheDocument()
    expect(screen.queryByText(/Miesiąc jeszcze trwa/)).not.toBeInTheDocument()
  })

  it('says where to set rates when no shift has one', async () => {
    api({ pending: [], rows: [row({ longer: 0 })] })
    show()
    await screen.findByRole('columnheader', { name: 'Razem godzin' })
    expect(screen.queryByRole('columnheader', { name: 'Wypłata brutto' })).not.toBeInTheDocument()
    expect(screen.getByText(/Wpisz stawki w ustawieniach lokalu/)).toBeInTheDocument()
  })

  it('lets the manager set the hours of a published shift alone', async () => {
    const calls = api({ pending: [] })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień godziny: Anna Wróbel' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '12:00' } })
    fireEvent.change(within(sheet).getByLabelText('Powód (nie musisz pisać)'), { target: { value: 'źle się czuła' } })
    expect(within(sheet).getByRole('status')).toHaveTextContent('Krócej o 2 h')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz godziny' }))
    await waitFor(() =>
      expect(calls.find((c) => c.url === '/api/assignments/as1/hours')?.body).toEqual({
        employee_id: 'e1',
        start_time: '06:00',
        end_time: '12:00',
        reason: 'źle się czuła',
        force: false,
      }),
    )
  })

  it('asks before saving hours that break a rule, and forgets the question when they change', async () => {
    const problem = 'Anna Wróbel ma za mało odpoczynku.'
    const calls = api({ pending: [], problems: [problem] })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień godziny: Anna Wróbel' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '22:00' } })
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz godziny' }))
    expect(await within(sheet).findByRole('alertdialog', { name: 'Zapisać mimo to?' })).toHaveTextContent(problem)
    fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '21:00' } })
    expect(within(sheet).queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(calls.some((c) => c.url === '/api/assignments/as1/hours')).toBe(false)
    fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz godziny' }))
    fireEvent.click(await within(sheet).findByRole('button', { name: 'Zapisz mimo to' }))
    await waitFor(() =>
      expect(calls.find((c) => c.url === '/api/assignments/as1/hours')?.body).toMatchObject({ end_time: '21:00', force: true }),
    )
  })

  it('says a shift ahead gets longer or shorter, with no word of overtime', async () => {
    api({ pending: [], shifts: [handoverShift({ started: false })] })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień godziny: Anna Wróbel' }))
    const sheet = await screen.findByRole('dialog')
    fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '16:00' } })
    expect(within(sheet).getByRole('status')).toHaveTextContent('Zmiana dłuższa o 2 h.')
  })

  it('counts from the hours before the change and brings them back', async () => {
    const before = { start_time: '06:00', end_time: '14:00', difference_minutes: 60, by_manager: true }
    const changed = handoverShift({ changed_from: before })
    changed.shift = { ...changed.shift, end_time: '15:00', hours: 9 }
    const calls = api({ pending: [], shifts: [changed] })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    expect(await screen.findByText(/6:00–15:00 \(wcześniej 6:00–14:00\), Sprzedawca/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zmień godziny: Anna Wróbel' }))
    const sheet = await screen.findByRole('dialog')
    expect(sheet).toHaveTextContent('Teraz w grafiku 6:00–15:00. Wcześniej było 6:00–14:00.')
    fireEvent.change(within(sheet).getByLabelText('Do'), { target: { value: '16:00' } })
    expect(within(sheet).getByRole('status')).toHaveTextContent('Nadgodziny: +2 h')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Przywróć 6:00–14:00' }))
    await waitFor(() =>
      expect(calls.find((c) => c.url === '/api/assignments/as1/hours')?.body).toMatchObject({ start_time: '06:00', end_time: '14:00' }),
    )
  })

  it("says the person's report in the sheet with one full stop after their reason", async () => {
    api({
      pending: [],
      shifts: [
        handoverShift({
          hours_report: {
            id: 'h1',
            start_time: '06:00',
            end_time: '15:30',
            hours: 9.5,
            difference_minutes: 90,
            reason: 'Inwentaryzacja.',
          },
        }),
      ],
    })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    fireEvent.click(await screen.findByRole('button', { name: 'Zmień godziny: Anna Wróbel' }))
    const sheet = await screen.findByRole('dialog')
    expect(sheet).toHaveTextContent('Powód: Inwentaryzacja. Twoje godziny zastąpią to zgłoszenie')
  })

  it('reaches older shifts month by month', async () => {
    const calls = api({ pending: [] })
    show()
    fireEvent.click(await screen.findByText('Zmień godziny sam'))
    await screen.findByRole('button', { name: 'Zmień godziny: Anna Wróbel' })
    fireEvent.click(screen.getByRole('button', { name: 'Zmiany z poprzedniego miesiąca' }))
    const now = new Date()
    const before = new Date(now.getFullYear(), now.getMonth() - 1, 1)
    const month = `${before.getFullYear()}-${String(before.getMonth() + 1).padStart(2, '0')}`
    await waitFor(() =>
      expect(calls.some((c) => c.url === `/api/locations/l1/handover-shifts?month=${month}`)).toBe(true),
    )
  })

  it('offers the month with hours in plain words, also a month ahead', async () => {
    mockApi((_method, path) => {
      if (path === '/api/manager/hours-changes') return [200, { pending: [], recent: [], waiting: 0 }]
      if (path === '/api/reports/hours') return [200, { ...report([]), latest_month: '2026-12' }]
      if (path === '/api/manager/overview') return [200, { locations: [{ id: 'l1', name: 'Rynek' }] }]
      if (path === '/api/locations/l1/handover-shifts') return [200, []]
      return [404, { detail: 'Nie ma.' }]
    })
    show()
    expect(await screen.findByRole('button', { name: 'Pokaż godziny za grudzień 2026' })).toBeInTheDocument()
  })

  it('cannot decide in read-only mode', async () => {
    api()
    show(true)
    expect(await screen.findByRole('button', { name: 'Zatwierdź: Anna Wróbel' })).toBeDisabled()
  })
})
