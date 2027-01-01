import { render, screen, within } from '@testing-library/react'
import { expect, test } from 'vitest'

import { AnswerText } from './AnswerText'

test('a list in the answer is a list, with the day in bold', () => {
  render(<AnswerText text={'Masz 2 zmiany.\n- sob. 2.01: 14:00–21:00\n- wt. 5.01: 6:00–14:00\nSprawdzisz to w „Mój grafik”.'} />)
  const items = within(screen.getByRole('list')).getAllByRole('listitem')
  expect(items.map((item) => item.textContent)).toEqual(['sob. 2.01: 14:00–21:00', 'wt. 5.01: 6:00–14:00'])
  expect(screen.getByText('sob. 2.01:').tagName).toBe('STRONG')
  expect(screen.getByText('Sprawdzisz to w „Mój grafik”.')).toBeInTheDocument()
})

test('words alone are no list', () => {
  render(<AnswerText text="Masz 95 godzin." />)
  expect(screen.queryByRole('list')).toBeNull()
  expect(screen.getByText('Masz 95 godzin.')).toBeInTheDocument()
})
