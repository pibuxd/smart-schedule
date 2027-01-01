import { Link } from '@tanstack/react-router'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { expect, it } from 'vitest'

import { renderScreen } from '../../test/render'
import { Anchor } from './anchor'
import { Section } from './field'

it('opens the folded section a link leads to and moves the keyboard there', async () => {
  renderScreen(
    <>
      <Link to="/" hash="dane">
        Zmień adres
      </Link>
      <Anchor id="dane">
        <Section title="Dane lokalu" collapsible>
          Adres
        </Section>
      </Anchor>
    </>,
  )
  const fold = (await screen.findByText('Dane lokalu')).closest('details')!
  expect(fold).not.toHaveAttribute('open')
  fireEvent.click(screen.getByRole('link', { name: 'Zmień adres' }))
  await waitFor(() => expect(fold).toHaveAttribute('open'))
  expect(document.activeElement).toHaveAttribute('id', 'dane')
})
