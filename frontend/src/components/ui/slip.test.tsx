import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { Card } from './card'
import { Slip } from './slip'

it('says in one word that it is done, then one fact and what is still up to the person', () => {
  render(
    <Slip word="Opublikowane." more="Trzy osoby nie mają jeszcze konta.">
      23 osoby widzą już swoje zmiany.
    </Slip>,
  )
  const slip = screen.getByRole('status')
  expect(slip).toHaveTextContent('Opublikowane.23 osoby widzą już swoje zmiany.Trzy osoby nie mają jeszcze konta.')
  expect(screen.queryByRole('button')).not.toBeInTheDocument()
})

it('can be closed', () => {
  const onClose = vi.fn()
  render(<Slip word="Wysłane." onClose={onClose} />)
  fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
  expect(onClose).toHaveBeenCalledOnce()
})

it('is torn off the card above it, or lies alone with a torn edge of its own', () => {
  const { container, rerender } = render(
    <>
      <Card className="rounded-b-none border-b-0 shadow-none">Grafik w lutym</Card>
      <Slip word="Opublikowane." attached />
    </>,
  )
  expect(container.querySelector('.perforation')).toHaveAttribute('aria-hidden', 'true')
  rerender(<Slip word="Opublikowane." />)
  expect(container.querySelector('.perforation')).toBeNull()
  expect(screen.getByRole('status')).toHaveClass('border-t-control')
})
