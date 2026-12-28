import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { BalancesOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { ServiceBalances } from './ServiceBalances'

const BALANCES: BalancesOut = {
  sms: { state: 'ok', amount: 130.44, currency: 'PLN' },
  assistant: { state: 'ok', amount: 12.34, currency: 'USD' },
}

/** What the two entries say, spaces made plain ("130,44 zł" has a hard one). */
const entries = () => screen.getAllByRole('listitem').map((li) => li.textContent?.replace(/\s/g, ' '))

describe('ServiceBalances', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('is two small amounts', async () => {
    const calls = mockApi(() => [200, BALANCES])
    renderScreen(<ServiceBalances />)

    await screen.findByText('130,44 zł')
    expect(entries()).toEqual(['SMS 130,44 zł', 'OpenRouter 12,34 USD'])
    expect(calls.map((c) => c.url)).toEqual(['/api/support/balances'])
  })

  it('keeps its place until the answer comes', async () => {
    mockApi(() => [200, BALANCES])
    renderScreen(<ServiceBalances />)
    expect(await screen.findAllByText('sprawdzam')).toHaveLength(2)
    expect(await screen.findByText('130,44 zł')).toBeInTheDocument()
    expect(screen.queryByText('sprawdzam')).not.toBeInTheDocument()
  })

  it.each([
    ['failed', 'nie udało się sprawdzić'],
    ['refused', 'klucz na serwerze nie pokazuje salda'],
    ['off', 'nie podłączono'],
  ] as const)('shows a dash and says why when an amount is missing (%s)', async (state, why) => {
    mockApi(() => [200, { ...BALANCES, assistant: { state, amount: null, currency: 'USD' } }])
    renderScreen(<ServiceBalances />)

    await screen.findByText('130,44 zł')
    const entry = within(screen.getAllByRole('listitem')[1])
    expect(entry.getByText('–')).toHaveAttribute('title', why)
    expect(entry.getByText(why)).toHaveClass('sr-only')
  })

  it('shows dashes when our own server did not answer', async () => {
    mockApi(() => [500, {}])
    renderScreen(<ServiceBalances />)
    expect(await screen.findAllByText('nie udało się sprawdzić')).toHaveLength(2)
  })
})
