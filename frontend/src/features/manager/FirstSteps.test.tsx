import { screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { FirstStepsStrip, NextStepLink } from './FirstSteps'
import { AsManager } from './test-utils'

const collecting = {
  id: 'p1', start: '2027-02-01', end: '2027-02-28', status: 'collecting', deadline: '2027-01-25',
  availability_requested_at: null, submitted: 0, missing: ['Anna Wróbel'], latest_version_status: null, active_run_id: null,
}
const TODAY = new Date(2027, 0, 10)

function show({ missing = [], period = null, periods = [], readOnly = false, next = false }: {
  missing?: string[]
  period?: object | null
  periods?: object[]
  readOnly?: boolean
  next?: boolean
} = {}) {
  const calls = mockApi((_method, path) =>
    path.endsWith('/periods')
      ? [200, periods]
      : [200, { locations: [{ id: 'l1', name: 'Rynek', setup_missing: missing, period }] }],
  )
  renderScreen(
    <AsManager readOnly={readOnly} role="manager">
      <p>Ekran lokalu</p>
      {next ? <NextStepLink locationId="l1" after="staffing" /> : <FirstStepsStrip locationId="l1" today={TODAY} />}
    </AsManager>,
  )
  return calls
}

describe('FirstStepsStrip', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('goes with the manager through the screens of a new location', async () => {
    show({ missing: ['staffing', 'employees'] })
    expect(await screen.findByRole('status')).toHaveTextContent('Krok 3 z 5: Obsada')
    expect(screen.getByRole('link', { name: 'Ustaw obsadę' })).toHaveAttribute('href', '/kierownik/lokal/l1/ustawienia#obsada')
  })

  it('leads on after the five steps', async () => {
    show({ period: collecting, periods: [{ ...collecting, published_version_id: null }] })
    expect(await screen.findByRole('status')).toHaveTextContent('Teraz poproś pracowników o dyspozycje.')
    expect(screen.getByRole('link', { name: 'Zobacz dyspozycje' })).toHaveAttribute('href', '/kierownik/lokal/l1/dyspozycje')
  })

  it.each([
    ['is published', { status: 'published', published_version_id: 'v1' }],
    ['was taken back, but its started shifts stay', { status: 'collecting', published_version_id: 'v1' }],
  ])('is gone once the first schedule %s', async (_name, published) => {
    const calls = show({ missing: ['employees'], period: collecting, periods: [{ ...collecting, ...published }] })
    await waitFor(() => expect(calls.some((c) => c.url.includes('/periods'))).toBe(true))
    await new Promise((done) => setTimeout(done, 50))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    // Nothing more to ask about: the location works already.
    expect(calls.some((c) => c.url.includes('/overview'))).toBe(false)
  })

  it('is not there when the company can only look', async () => {
    const calls = show({ missing: ['staffing'], readOnly: true })
    expect(await screen.findByText('Ekran lokalu')).toBeInTheDocument()
    expect(calls).toEqual([])
  })
})

describe('NextStepLink', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('leads to the step after the one just done', async () => {
    show({ missing: ['employees'], next: true })
    expect(await screen.findByRole('link', { name: 'Dalej: zaproś pracowników' })).toHaveAttribute(
      'href',
      '/kierownik/lokal/l1/pracownicy#zapros',
    )
  })

  it('does not send back to an earlier step', async () => {
    const calls = show({ missing: ['staffing', 'employees'], next: true })
    await waitFor(() => expect(calls.some((c) => c.url.includes('/overview'))).toBe(true))
    await new Promise((done) => setTimeout(done, 50))
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})
