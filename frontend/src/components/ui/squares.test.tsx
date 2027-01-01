import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { PeopleSquares } from './squares'

it('has a square for each person, ticked for those who are done, and the numbers for a screen reader', () => {
  render(<PeopleSquares done={20} total={23} label="Ile osób wysłało dyspozycje" />)
  const squares = screen.getByRole('progressbar', { name: 'Ile osób wysłało dyspozycje' })
  expect(squares).toHaveAttribute('aria-valuenow', '20')
  expect(squares).toHaveAttribute('aria-valuemax', '23')
  expect(squares).toHaveAttribute('aria-valuetext', '20 z 23')
  expect(squares.children).toHaveLength(23)
  expect(squares.querySelectorAll('svg')).toHaveLength(20)
})

it('is a bar when nobody would count the squares', () => {
  render(<PeopleSquares done={31} total={62} label="Ile osób wysłało dyspozycje" />)
  const bar = screen.getByRole('progressbar')
  expect(bar.children).toHaveLength(1)
  expect(bar.firstElementChild).toHaveStyle({ width: '50%' })
})

it('does not divide by nobody', () => {
  render(<PeopleSquares done={0} total={0} label="Ile osób wysłało dyspozycje" />)
  expect(screen.getByRole('progressbar').firstElementChild).toHaveStyle({ width: '0%' })
})
