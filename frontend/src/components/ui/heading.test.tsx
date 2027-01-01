import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { CardTitle, PageTitle, SectionTitle } from './heading'

it('gives a page one title and two levels of headings under it, each with one size', () => {
  render(
    <>
      <PageTitle>Lokale</PageTitle>
      <SectionTitle>Piekarnie pod Krakowem</SectionTitle>
      <CardTitle as="h3">Ustalenia z asystentem</CardTitle>
    </>,
  )
  expect(screen.getByRole('heading', { level: 1 })).toHaveClass('text-2xl')
  expect(screen.getByRole('heading', { level: 2 })).toHaveClass('text-xl')
  expect(screen.getByRole('heading', { level: 3 })).toHaveClass('text-lg')
})
