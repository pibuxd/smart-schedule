import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { BalancesOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { ServiceBalances } from './ServiceBalances'

const BALANCES: BalancesOut = {
  sms: { state: 'ok', amount: 130.44, currency: 'PLN', key_left: null },
  assistant: { state: 'ok', amount: 12.34, currency: 'USD', key_left: null },
}

const row = (service: string) => within(screen.getByText(service).closest('li')!)

describe('ServiceBalances', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows what is left on both accounts and where to top them up', async () => {
    const calls = mockApi(() => [200, BALANCES])
    renderScreen(<ServiceBalances />)

    await screen.findByText('130,44 zł')
    expect(row('Szybki SMS').getByText('130,44 zł')).toBeInTheDocument()
    expect(row('Szybki SMS').getByRole('link', { name: 'Doładuj Szybki SMS' })).toHaveAttribute(
      'href',
      'https://panel.szybkisms.pl',
    )
    expect(row('OpenRouter').getByText('12,34 USD')).toBeInTheDocument()
    expect(row('OpenRouter').getByRole('link', { name: 'Doładuj OpenRouter' })).toHaveAttribute(
      'href',
      'https://openrouter.ai/settings/credits',
    )
    expect(screen.queryByText(/Limit klucza/)).not.toBeInTheDocument()
    expect(calls.map((c) => c.url)).toEqual(['/api/support/balances'])
  })

  it('says it is checking until the answer comes', async () => {
    mockApi(() => [200, BALANCES])
    renderScreen(<ServiceBalances />)
    expect(await screen.findAllByText('Sprawdzam…')).toHaveLength(2)
    await waitFor(() => expect(screen.queryByText('Sprawdzam…')).not.toBeInTheDocument())
  })

  it('shows the limit of the key when it has one', async () => {
    mockApi(() => [200, { ...BALANCES, assistant: { ...BALANCES.assistant, key_left: 1.2 } }])
    renderScreen(<ServiceBalances />)
    expect(await screen.findByText('Limit klucza: zostało 1,20 USD')).toBeInTheDocument()
  })

  it('says why an amount is missing', async () => {
    mockApi(() => [
      200,
      {
        sms: { state: 'failed', amount: null, currency: 'PLN', key_left: null },
        assistant: { state: 'refused', amount: null, currency: 'USD', key_left: null },
      },
    ])
    renderScreen(<ServiceBalances />)
    expect(await screen.findByText('Nie udało się sprawdzić')).toBeInTheDocument()
    expect(row('OpenRouter').getByText('Klucz na serwerze nie pokazuje salda')).toBeInTheDocument()
    expect(row('OpenRouter').getByRole('link', { name: 'Doładuj OpenRouter' })).toBeInTheDocument()
  })

  it('has nothing to top up where the server has no key', async () => {
    mockApi(() => [200, { ...BALANCES, sms: { state: 'off', amount: null, currency: 'PLN', key_left: null } }])
    renderScreen(<ServiceBalances />)
    expect(await screen.findByText('Nie podłączono')).toBeInTheDocument()
    expect(row('Szybki SMS').queryByRole('link')).not.toBeInTheDocument()
  })

  it('says when our own server did not answer and asks again on request', async () => {
    let answer: [number, unknown] = [500, {}]
    mockApi(() => answer)
    renderScreen(<ServiceBalances />)
    expect(await screen.findAllByText('Nie udało się sprawdzić')).toHaveLength(2)

    answer = [200, BALANCES]
    fireEvent.click(screen.getByRole('button', { name: 'Sprawdź jeszcze raz' }))
    expect(await screen.findByText('130,44 zł')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Sprawdź jeszcze raz' })).not.toBeInTheDocument()
  })
})
