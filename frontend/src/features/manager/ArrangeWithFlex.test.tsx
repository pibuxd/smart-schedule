import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { VersionOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
import { RunProgress } from './ArrangeSchedule'
import { FlexBroken, FlexButton, FlexNotice } from './ArrangeWithFlex'
import { AsManager } from './test-utils'

const run = {
  id: 'r1',
  status: 'running',
  different: false,
  flex: true,
  solver_status: '',
  period_ids: ['p1'],
  created_at: '2026-11-13T10:00:00+01:00',
  started_at: '2026-11-13T10:00:01+01:00',
  finished_at: null,
  time_ms: null,
  error: '',
  versions: [],
}

const target = {
  periodId: 'p1',
  locationId: 'l1',
  locationName: 'Rynek',
  missing: 0,
  deadlinePassed: true,
  manualChanges: 0,
  hasVersion: true,
  experiencedShort: [],
}

const show = (extra = {}) =>
  renderScreen(
    <AsManager>
      <FlexButton target={{ ...target, ...extra }} />
    </AsManager>,
  )

async function open() {
  fireEvent.click(await screen.findByRole('button', { name: 'Ułóż z widełkami' }))
  return screen.findByRole('dialog')
}

describe('FlexButton', () => {
  beforeEach(() => window.localStorage.clear())
  afterEach(() => vi.unstubAllGlobals())

  it('asks for the limits and arranges within them', async () => {
    const calls = mockApi(() => [202, [run]])
    show({ manualChanges: 2 })
    const sheet = await open()
    expect(sheet).toHaveTextContent('Ułożyć grafik z widełkami?')
    expect(sheet).toHaveTextContent('Trwa do minuty.')
    expect(sheet).toHaveTextContent('Zasad „bez wyjątków” nie złamiemy')
    expect(sheet).toHaveTextContent('które godziny się przesunęły i co ten grafik łamie')
    expect(sheet).toHaveTextContent('Stracisz ręczne poprawki bez przypięcia: 2.')
    expect(await findSelect('O ile najwyżej przesunąć godziny')).toHaveTextContent('2 godziny')
    expect(await findSelect('Najkrótsza zmiana')).toHaveTextContent('4 godziny')
    expect(await findSelect('Najdłuższa zmiana')).toHaveTextContent('10 godzin')

    await chooseOption('O ile najwyżej przesunąć godziny', '2,5 godziny')
    await chooseOption('Najdłuższa zmiana', '9 godzin')
    await chooseOption('Stanowiska', 'Wszystkie stanowiska razem')
    expect(sheet).toHaveTextContent('Tego dnia godziny przesuną się tak samo na każdym stanowisku.')
    fireEvent.click(within(sheet).getByRole('button', { name: 'Ułóż z widełkami' }))

    await waitFor(() => {
      const post = calls.find((c) => c.method === 'POST' && c.url.endsWith('/api/periods/generate'))
      expect(post?.body).toEqual({
        period_ids: ['p1'],
        flex: { minutes: 150, shortest: 240, longest: 540, together: true },
      })
    })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('starts from the limits chosen last time in this location', async () => {
    mockApi(() => [202, [run]])
    const first = show()
    await open()
    await chooseOption('Najkrótsza zmiana', '6 godzin')
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Ułóż z widełkami' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    first.unmount()

    show()
    await open()
    expect(await findSelect('Najkrótsza zmiana')).toHaveTextContent('6 godzin')
    first.unmount()
  })

  it('does not start with a shortest shift longer than the longest', async () => {
    const calls = mockApi(() => [202, [run]])
    show()
    const sheet = await open()
    await chooseOption('Najkrótsza zmiana', '8 godzin')
    await chooseOption('Najdłuższa zmiana', '6 godzin')
    expect(within(sheet).getByRole('alert')).toHaveTextContent('Najkrótsza zmiana nie może być dłuższa niż najdłuższa.')
    expect(within(sheet).getByRole('button', { name: 'Ułóż z widełkami' })).toBeDisabled()
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('shows what the server refused', async () => {
    mockApi(() => [409, { detail: 'Grafik tego okresu jest właśnie układany.' }])
    show()
    const sheet = await open()
    fireEvent.click(within(sheet).getByRole('button', { name: 'Ułóż z widełkami' }))
    expect(await within(sheet).findByRole('alert')).toHaveTextContent('Grafik tego okresu jest właśnie układany.')
  })
})

describe('FlexNotice', () => {
  it('says how many shifts have nobody and how long trying takes', async () => {
    renderScreen(
      <FlexNotice holes={3}>
        <button type="button">Ułóż z widełkami</button>
      </FlexNotice>,
    )
    const notice = await screen.findByRole('region', { name: 'Widełki godzin' })
    expect(notice).toHaveTextContent(
      'Bez obsady: 3 zmiany. Możesz spróbować ułożyć grafik z widełkami, czyli z przesuniętymi godzinami zmian. To może potrwać do minuty.',
    )
    expect(within(notice).getByRole('button', { name: 'Ułóż z widełkami' })).toBeInTheDocument()
  })
})

describe('FlexBroken', () => {
  const shifts = (moved: boolean) => [{ moved_hours: moved }] as VersionOut['shifts']
  const sentence = (n: number) => `Ewa Nowak pracuje ${String(n).padStart(2, '0')}.12 9 h; najwyżej 8 h w ciągu dnia.`
  const sentences = (count: number) => Array.from({ length: count }, (_, i) => sentence(i + 1))
  const title = 'Co łamie ten grafik z widełkami'

  it('lists what the moved shifts break, folds a long list and what the other shifts break', async () => {
    const other = 'Jan Lis: tylko 9 h przerwy między zmianami.'
    renderScreen(
      <FlexBroken data={{ shifts: shifts(true), flex_broken: sentences(10), flex_broken_elsewhere: [other] }} />,
    )
    const section = await screen.findByRole('region', { name: title })
    expect(within(section).getByText(sentence(8)).closest('details')).toBeNull()
    expect(within(section).getByText(sentence(10)).closest('details')).toHaveTextContent('Pokaż pozostałe (2)')
    expect(within(section).getByText(other).closest('details')).toHaveTextContent('Pozostałe zmiany (1)')
  })

  it('does not say that nothing is broken when only other shifts break something', async () => {
    renderScreen(
      <FlexBroken data={{ shifts: shifts(true), flex_broken: [], flex_broken_elsewhere: sentences(1) }} />,
    )
    const section = await screen.findByRole('region', { name: title })
    expect(section).toHaveTextContent('Zmiany z przesuniętymi godzinami trzymają się zasad.')
    expect(section).toHaveTextContent('Pozostałe zmiany:')
    expect(within(section).getByText(sentence(1)).closest('details')).toBeNull()
    expect(section).not.toHaveTextContent('Nic.')
  })

  it('says so when nothing is broken', async () => {
    renderScreen(<FlexBroken data={{ shifts: shifts(true), flex_broken: [], flex_broken_elsewhere: [] }} />)
    expect(
      await screen.findByText('Nic. Ten grafik trzyma się zasad o czasie pracy i odpoczynku.'),
    ).toBeInTheDocument()
  })

  it('stays away from a schedule without moved hours', async () => {
    renderScreen(
      <>
        <p>Grafik</p>
        <FlexBroken data={{ shifts: shifts(false), flex_broken: [], flex_broken_elsewhere: [] }} />
      </>,
    )
    await screen.findByText('Grafik')
    expect(screen.queryByText(title)).not.toBeInTheDocument()
  })
})

describe('RunProgress of arranging with moved hours', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('says that it takes up to a minute', async () => {
    mockApi(() => [200, { ...run, created_at: new Date().toISOString() }])
    renderScreen(
      <AsManager>
        <RunProgress runId="r1" />
      </AsManager>,
    )
    expect(await screen.findByText('To trwa do minuty.')).toBeInTheDocument()
  })
})
