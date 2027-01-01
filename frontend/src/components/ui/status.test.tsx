import { render, screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { Button } from './button'
import { EmptyState, InlineError, Loading, Note } from './status'

it('says what is being read, with the squares of the mark filling in beside the words', () => {
  render(<Loading>Liczę godziny…</Loading>)
  const status = screen.getByRole('status')
  expect(status).toHaveTextContent(/^Liczę godziny…$/)
  const squares = within(status).getByTestId('mark-squares')
  expect(squares).toHaveAttribute('aria-hidden', 'true')
  expect(squares).toHaveAttribute('data-working')
})

it('shows an empty sheet with a title and what to do now', () => {
  render(
    <EmptyState title="Nie masz jeszcze zmian w grafiku">
      <p>Gdy kierownik opublikuje grafik, zobaczysz tu swoje zmiany.</p>
    </EmptyState>,
  )
  expect(screen.getByRole('heading', { name: 'Nie masz jeszcze zmian w grafiku' })).toBeInTheDocument()
  // Empty, so still: nothing is being worked on.
  expect(screen.getByTestId('mark-squares')).not.toHaveAttribute('data-working')
})

it('draws every note the same way: a stripe and an icon in the colour of its tone, words in ink', () => {
  const tones = { info: 'border-l-control', warn: 'border-l-prefer-not', error: 'border-l-cannot', done: 'border-l-prefer' } as const
  for (const [tone, stripe] of Object.entries(tones)) {
    const { unmount } = render(
      <Note role="status" tone={tone as keyof typeof tones}>
        Grafik jest już ułożony.
      </Note>,
    )
    expect(screen.getByRole('status')).toHaveClass('border-l-4', 'bg-surface', stripe)
    expect(screen.getByText('Grafik jest już ułożony.')).toHaveClass('text-ink')
    unmount()
  }
})

it('keeps the button of a note outside its words', () => {
  render(
    <Note tone="warn" action={<Button>Przypnij poprawki (2)</Button>}>
      Ręczne poprawki bez przypięcia: 2.
    </Note>,
  )
  expect(screen.getByText('Ręczne poprawki bez przypięcia: 2.')).not.toContainElement(screen.getByRole('button'))
})

it('reads an error out at once', () => {
  render(<InlineError>Nie udało się zapisać.</InlineError>)
  expect(screen.getByRole('alert')).toHaveTextContent('Nie udało się zapisać.')
})
