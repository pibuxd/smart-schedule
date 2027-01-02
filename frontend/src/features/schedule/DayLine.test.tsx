import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { DayLine } from './DayLine'

/** The filled parts of the line, as "from the left, how wide" in hours of the day. */
function filled(start: string, end: string): string[] {
  const { container } = render(<DayLine start={start} end={end} />)
  const hours = (value: string) => Math.round((parseFloat(value) / 100) * 24 * 100) / 100
  return [...container.querySelectorAll<HTMLElement>('.bg-ink')].map(
    ({ style }) => `${hours(style.left)}+${hours(style.width)}`,
  )
}

describe('DayLine', () => {
  it('fills in the hours of the shift', () => {
    expect(filled('06:00', '14:00')).toEqual(['6+8'])
    expect(filled('13:30', '21:00')).toEqual(['13.5+7.5'])
  })

  it('puts a night shift at both ends of the day', () => {
    expect(filled('22:00', '06:00')).toEqual(['22+2', '0+6'])
    // Until midnight there is nothing on the next day.
    expect(filled('16:00', '00:00')).toEqual(['16+8'])
    expect(filled('00:00', '08:00')).toEqual(['0+8'])
  })

  it('is only a picture of the hours written beside it', () => {
    const { container } = render(<DayLine start="06:00" end="14:00" hours />)
    expect(container.firstElementChild).toHaveAttribute('aria-hidden', 'true')
    expect(container).toHaveTextContent('61218')
  })
})
