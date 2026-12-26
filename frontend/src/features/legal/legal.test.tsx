import { cleanup, screen } from '@testing-library/react'
import { expect, test } from 'vitest'

import { renderScreen } from '../../test/render'
import { AccountDeletionInfo } from './AccountDeletionInfo'
import { OPERATOR } from './operator'
import { PrivacyPolicy } from './PrivacyPolicy'

test('the privacy policy names who runs Grafikomat, the AI service and how to delete the account', async () => {
  renderScreen(<PrivacyPolicy />)

  expect(await screen.findByRole('heading', { level: 1, name: 'Polityka prywatności' })).toBeInTheDocument()
  expect(screen.getByText(new RegExp(OPERATOR.address))).toBeInTheDocument()
  expect(screen.getAllByRole('link', { name: OPERATOR.email })[0]).toHaveAttribute('href', `mailto:${OPERATOR.email}`)
  // Apple 5.1.2(i): who gets the messages to the assistant, and that phone numbers never go there.
  expect(screen.getByText(/przez OpenRouter, Inc\. do dostawcy modelu/)).toBeInTheDocument()
  expect(screen.getByText(/Pola telefonu i rachunku pomijamy/)).toBeInTheDocument()
  // Where the copies of the database go (docs/deploy.md, "Kopia poza serwerem").
  expect(screen.getByText(/Cloudflare, Inc\.: zaszyfrowane kopie zapasowe bazy/)).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Usuwanie konta' })).toHaveAttribute('href', '/usuwanie-konta')
})

test('the account deletion page works without the app: the steps, an address to write to, what goes and stays', async () => {
  renderScreen(<AccountDeletionInfo />)

  expect(await screen.findByRole('heading', { level: 1, name: 'Usuwanie konta w Grafikomacie' })).toBeInTheDocument()
  expect(screen.getByText('Wybierz „Usuń konto”, a potem „Usuń konto na zawsze”.')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: OPERATOR.email }).getAttribute('href')).toMatch(/^mailto:/)
  expect(screen.getByRole('heading', { name: 'Co zostaje' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'polityce prywatności' })).toHaveAttribute('href', '/prywatnosc')
})

test('a public page has its own title while it is open', async () => {
  document.title = 'Grafikomat: grafik pracy, który układa się sam'
  renderScreen(<PrivacyPolicy />)

  await screen.findByRole('heading', { level: 1, name: 'Polityka prywatności' })
  expect(document.title).toBe('Polityka prywatności | Grafikomat')
  cleanup()
  expect(document.title).toBe('Grafikomat: grafik pracy, który układa się sam')
})
