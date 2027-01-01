import { render, screen } from '@testing-library/react'
import { createRef } from 'react'
import { expect, it } from 'vitest'

import { Card } from './card'

it('draws every kind as a sheet with the same corner, as the element asked for', () => {
  const ref = createRef<HTMLLIElement>()
  render(
    <ul>
      <Card as="li" ref={ref} aria-current="true">
        zwykła
      </Card>
      <Card as="li" kind="ask">
        pytanie
      </Card>
      <Card as="li" kind="aside">
        odłożona
      </Card>
    </ul>,
  )
  const [normal, ask, aside] = screen.getAllByRole('listitem')
  for (const card of [normal, ask, aside]) expect(card).toHaveClass('rounded-lg', 'p-4')
  expect(ref.current).toBe(normal)
  expect(normal).toHaveAttribute('aria-current', 'true')
  expect(normal).toHaveClass('border-line', 'shadow-card')
  // What waits for a decision and what is put aside differ by the frame, not only by its colour.
  expect(ask).toHaveClass('border-2', 'border-ink')
  expect(aside).toHaveClass('border-dashed')
  expect(aside).not.toHaveClass('shadow-card')
})

it('leaves the padding of a list to its rows', () => {
  render(
    <Card as="ul" kind="list" className="grid">
      <li>wiersz</li>
    </Card>,
  )
  expect(screen.getByRole('list')).toHaveClass('p-0', 'overflow-clip', 'grid')
})
