import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { DATA_AGREEMENT_VERSION } from '../legal/operator'
import { AgreementPrompt, AgreementSection } from './CompanyAgreement'
import { AsManager } from './test-utils'

const waiting = { current_version: DATA_AGREEMENT_VERSION, needed: true, acceptance: null }
const accepted = {
  current_version: DATA_AGREEMENT_VERSION,
  needed: false,
  acceptance: {
    version: DATA_AGREEMENT_VERSION,
    accepted_at: '2026-12-28T10:00:00+01:00',
    accepted_by_name: 'Marta Zając',
    company_name: 'Pod Lipą',
  },
}

describe('AgreementPrompt', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('asks the owner for one click, then says where the agreement is', async () => {
    const calls = mockApi((method) => [200, method === 'POST' ? accepted : waiting])
    renderScreen(
      <AsManager>
        <AgreementPrompt needed />
      </AsManager>,
    )
    expect(await screen.findByRole('link', { name: 'Przeczytaj umowę' })).toHaveAttribute('href', '/umowa-powierzenia')
    fireEvent.click(screen.getByRole('button', { name: 'Akceptuję umowę' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Umowa zaakceptowana. Znajdziesz ją w „Dostęp”.')
    expect(calls.find((c) => c.method === 'POST')).toMatchObject({
      url: '/api/companies/c1/data-agreement',
      body: { version: DATA_AGREEMENT_VERSION },
    })
  })

  it('can wait until the next visit', async () => {
    mockApi(() => [200, waiting])
    renderScreen(
      <AsManager>
        <AgreementPrompt needed />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Później' }))
    expect(screen.queryByRole('button', { name: 'Akceptuję umowę' })).not.toBeInTheDocument()
  })

  it('shows why the agreement was not accepted', async () => {
    mockApi((method) => (method === 'POST' ? [400, { detail: 'Najpierw uzupełnij imię i nazwisko.' }] : [200, waiting]))
    renderScreen(
      <AsManager>
        <AgreementPrompt needed />
      </AsManager>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Akceptuję umowę' }))
    expect(await screen.findByText('Najpierw uzupełnij imię i nazwisko.')).toBeInTheDocument()
  })

  it('stays away when nothing is needed', async () => {
    const calls = mockApi(() => [200, accepted])
    renderScreen(
      <AsManager>
        <AgreementPrompt needed={false} />
        <p>Lokale</p>
      </AsManager>,
    )
    await screen.findByText('Lokale')
    expect(screen.queryByText('Umowa powierzenia danych')).not.toBeInTheDocument()
    expect(calls).toEqual([])
  })
})

describe('AgreementSection', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('shows who accepted, when, for which company and which version', async () => {
    mockApi(() => [200, accepted])
    renderScreen(
      <AsManager>
        <AgreementSection />
      </AsManager>,
    )
    expect(await screen.findByText('Zaakceptowana 28 grudnia 2026.')).toBeInTheDocument()
    expect(
      screen.getByText('Marta Zając w imieniu firmy „Pod Lipą”. Wersja z 25 grudnia 2026.'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Akceptuję umowę' })).not.toBeInTheDocument()
  })

  it('lets the owner accept a new version', async () => {
    const calls = mockApi((method) => [
      200,
      method === 'POST'
        ? accepted
        : { ...waiting, acceptance: { ...accepted.acceptance, version: '2026-01-01', accepted_by_name: 'Jan Kot' } },
    ])
    renderScreen(
      <AsManager>
        <AgreementSection />
      </AsManager>,
    )
    expect(await screen.findByText(/Umowa ma nową wersję/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Akceptuję umowę' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
    expect(await screen.findByText('Zaakceptowana 28 grudnia 2026.')).toBeInTheDocument()
  })

  it('only tells the Grafikomat team that the owner has not accepted yet', async () => {
    mockApi(() => [200, waiting])
    renderScreen(
      <AsManager support>
        <AgreementSection />
      </AsManager>,
    )
    expect(await screen.findByText('Właściciel jeszcze jej nie zaakceptował.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Akceptuję umowę' })).not.toBeInTheDocument()
  })

  it('has an error state', async () => {
    mockApi(() => [500, { detail: 'Błąd serwera.' }])
    renderScreen(
      <AsManager>
        <AgreementSection />
      </AsManager>,
    )
    expect(await screen.findByRole('button', { name: /Spróbuj/ })).toBeInTheDocument()
  })
})
