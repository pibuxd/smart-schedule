import { render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TableSheet } from './table-sheet'

/** jsdom has no layout, so the widths are given: the table's and the sheet's. */
function widths(table: number, sheet: number) {
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(function (this: HTMLElement) {
    return this.tagName === 'TABLE' ? table : sheet
  })
}

const sheet = () =>
  render(
    <TableSheet aria-label="Godziny">
      <table className="w-full" />
    </TableSheet>,
  )

describe('TableSheet', () => {
  afterEach(() => vi.restoreAllMocks())

  it('leaves a table that fits to the page, so the heading sticks to the window', () => {
    widths(900, 902)
    sheet()
    const box = screen.getByLabelText('Godziny')
    expect(box).not.toHaveClass('overflow-auto')
    expect(box).not.toHaveAttribute('tabindex')
  })

  it('scrolls a wider one in a box no higher than the screen, also with the keyboard', () => {
    widths(1200, 902)
    sheet()
    const box = screen.getByLabelText('Godziny')
    expect(box).toHaveClass('overflow-auto', 'max-h-[85dvh]')
    expect(box).toHaveAttribute('tabindex', '0')
  })
})
