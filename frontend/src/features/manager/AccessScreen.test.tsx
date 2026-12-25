import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { AccessScreen } from './AccessScreen'
import { AsManager } from './test-utils'

const trial = {
  source: 'trial',
  trial: true,
  starts_at: '2026-11-12T10:00:00+01:00',
  ends_at: '2026-11-26T10:00:00+01:00',
  days_left: 30,
  read_only: false,
  expiring_soon: false,
}

describe('AccessScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows the trial and redeems a code', async () => {
    const calls = mockApi((method) =>
      method === 'POST' ? [200, { ...trial, source: 'code', trial: false, days_left: 44 }] : [200, trial],
    )
    renderScreen(
      <AsManager>
        <AccessScreen />
      </AsManager>,
    )
    expect(await screen.findByText('Okres próbny: zostało 30 dni')).toBeInTheDocument()
    expect(screen.queryByText(/Ułożenia grafiku/)).not.toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Kod (12 znaków)'), { target: { value: 'ABCD-EFGH-JKMN' } })
    fireEvent.submit(screen.getByLabelText('Kod (12 znaków)').closest('form')!)
    await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
    expect(calls.find((c) => c.method === 'POST')).toMatchObject({
      url: '/api/companies/c1/subscription/redeem',
      body: { code: 'ABCD-EFGH-JKMN' },
    })
    expect(await screen.findByText('Kod przyjęty. Dostęp aktywny: zostały 44 dni.')).toBeInTheDocument()
  })

  it.each([
    [trial, 'Do 26 listopada, do godz. 10:00, możesz używać wszystkiego.'],
    [{ ...trial, source: 'code', trial: false }, 'Masz dostęp do 26 listopada, do godz. 10:00.'],
  ])('says at what hour access ends: on its last day it may be over in the morning', async (state, words) => {
    mockApi(() => [200, { ...state, ends_at: '2026-11-26T10:00:00' }]) // local time, wherever the tests run
    renderScreen(
      <AsManager>
        <AccessScreen />
      </AsManager>,
    )
    expect(await screen.findByText(words, { exact: false })).toBeInTheDocument()
  })

  it('has an error state', async () => {
    mockApi(() => [500, { detail: 'Błąd serwera.' }])
    renderScreen(
      <AsManager>
        <AccessScreen />
      </AsManager>,
    )
    expect(await screen.findByText('Błąd serwera.')).toBeInTheDocument()
  })
})
