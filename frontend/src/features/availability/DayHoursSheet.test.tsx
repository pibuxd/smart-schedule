import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { DayHoursSheet } from './DayHoursSheet'
import { openSelect } from '../../test/select'

describe('DayHoursSheet', () => {
  it('shows saved hours between the half hours as they are', async () => {
    // Tests of PR #82 (26.11.2026): "nie mogę 9:15–11:45" saved windows the lists could not show, so they read 0:00.
    render(
      <DayHoursSheet
        date="2026-12-07"
        mark={{ state: 'neutral', from: '00:00', to: '09:15', from2: '11:45', to2: '00:00' }}
        onClose={() => {}}
        onSave={() => {}}
      />,
    )
    expect(screen.getAllByRole('combobox').map((list) => list.textContent)).toEqual(['0:00', '9:15', '11:45', '0:00 (północ)'])
    const times = (await openSelect('Do')).map((option) => option.textContent)
    expect(times.slice(times.indexOf('9:00'), times.indexOf('9:00') + 3)).toEqual(['9:00', '9:15', '9:30'])
  })
  it.each([
    ['do 15:00', null, '15:00', '0:00', '15:00'],
    ['od 14:00', '14:00', null, '14:00', '0:00 (północ)'],
  ])('opens hours saved with one end only ("%s") as from or to midnight', (_words, from, to, shownFrom, shownTo) => {
    render(<DayHoursSheet date="2027-01-17" mark={{ state: 'neutral', from, to }} onClose={() => {}} onSave={() => {}} />)
    expect(screen.getByLabelText('Od')).toHaveTextContent(shownFrom)
    expect(screen.getByLabelText('Do')).toHaveTextContent(shownTo)
  })
  it('asks about swapped hours with a Polish number', () => {
    render(
      <DayHoursSheet
        date="2027-01-17"
        mark={{ state: 'prefer', from: '20:00', to: '08:30' }}
        onClose={() => {}}
        onSave={() => {}}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('To 12,5 godz.: od 20:00 do 8:30 następnego dnia.')
  })
})
