import { screen } from '@testing-library/react'
import { createHash } from 'node:crypto'
import { expect, test } from 'vitest'

import { renderScreen } from '../../test/render'
import { DataAgreement } from './DataAgreement'
import { DATA_AGREEMENT_VERSION, OPERATOR } from './operator'
import { STANDARD_CLAUSES } from './standard-clauses'

/** The text of each version, as a fingerprint: companies accepted exactly these words. */
const TEXTS: Record<string, string> = {
  '2026-12-25': '1b6c2da7e78e2724b982dddc7a8583eb04fd7f3cf1121ecd2380ee345cb06ef0',
}

test('the text of the agreement changes only together with its version', async () => {
  renderScreen(<DataAgreement />)
  const article = await screen.findByRole('article')
  const text = (article.textContent ?? '').replace(/\s+/g, ' ')
  // Different? Set a new DATA_AGREEMENT_VERSION (and CURRENT_VERSION in the backend) and add its fingerprint here.
  expect(createHash('sha256').update(text).digest('hex')).toBe(TEXTS[DATA_AGREEMENT_VERSION])
})

test('the agreement names both sides, has the clauses and the four annexes, and leaves nothing to fill in', async () => {
  renderScreen(<DataAgreement />)

  expect(await screen.findByRole('heading', { level: 1, name: 'Umowa powierzenia przetwarzania danych' })).toBeInTheDocument()
  expect(screen.getByText('Wersja z 25 grudnia 2026.')).toBeInTheDocument()
  expect(screen.getAllByText(new RegExp(OPERATOR.address)).length).toBeGreaterThan(0)
  for (const name of ['I. Wykaz stron', 'II. Opis przetwarzania', 'III. Zabezpieczenia i pomoc dla firmy', 'IV. Podmioty podprzetwarzające']) {
    expect(screen.getByRole('heading', { level: 2, name: `Załącznik ${name}` })).toBeInTheDocument()
  }
  // The template's options and gaps ("[OPCJA 1]", "[NALEŻY PODAĆ TERMIN]", "…") are all decided.
  expect(screen.getByRole('article').textContent).not.toMatch(/\[|\]|…|OPCJA/)
})

test('all ten clauses of the Commission are there, with 14 days to object to a new processor', () => {
  const clauses = STANDARD_CLAUSES.flatMap((section) => section.clauses)
  expect(clauses.map((clause) => clause.title)).toEqual(Array.from({ length: 10 }, (_, i) => `Klauzula ${i + 1}`))
  const subprocessors = clauses[6]!.parts.find((part) => part.text?.includes('ogólną zgodę administratora'))
  expect(subprocessors?.text).toContain('z wyprzedzeniem co najmniej 14 dni')
})
