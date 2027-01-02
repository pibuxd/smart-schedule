import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Legend } from './ShiftChip'

describe('Legend', () => {
  it('names only the marks this schedule has', () => {
    render(<Legend person={null} hours={false} broken={false} />)
    expect(screen.getAllByRole('listitem').map((item) => item.textContent?.trim())).toEqual([
      'bez obsady',
      'zmienione ręcznie',
      'przypięte',
      'wpisane mimo przeszkód',
    ])
  })

  it('says which position the shifts leave out', () => {
    render(<Legend person={null} hours={false} broken={false} unnamed="Sprzedawca" />)
    expect(screen.getByText('bez etykiety: Sprzedawca')).toBeInTheDocument()
  })

  it('keeps its room while a person is dragged, so the grid stays where it was', () => {
    const { rerender } = render(<Legend person="picked" hours broken />)
    expect(screen.getByText('chętnie').closest('ul')).not.toHaveClass('absolute')
    expect(screen.getByText('łamie zasadę').closest('ul')).not.toHaveClass('invisible')
    rerender(<Legend person="dragged" hours broken />)
    expect(screen.getByText('chętnie').closest('ul')).toHaveClass('absolute')
    expect(screen.getByText('łamie zasadę').closest('ul')).toHaveClass('invisible')
  })
})
