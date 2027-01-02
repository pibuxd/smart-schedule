import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { GridEmployeeOut, PeriodOut } from '../../api/generated/model'
import { renderScreen } from '../../test/render'
import { AskAvailabilityButton, AskedForAvailability } from './AskAvailabilityButton'

const period = {
  id: 'p1', start: '2027-02-01', end: '2027-02-28', status: 'collecting', deadline: '2027-01-25',
  availability_requested_at: '2027-01-08T10:00:00+01:00',
} as PeriodOut
const person = (name: string, invited: boolean, submitted_at: string | null = null) =>
  ({ id: name, name, invited, submitted_at }) as GridEmployeeOut

describe('asking for availability', () => {
  it('does not say that a request was sent when nobody can see it yet', async () => {
    renderScreen(
      <>
        <AskedForAvailability period={period} employees={[person('Anna Wróbel', true), person('Marek Zając', true)]} />
        <AskAvailabilityButton period={period} missing={2} nobodyJoined />
      </>,
    )
    expect(await screen.findByText('Prośba czeka od pt 8 stycznia.')).toBeInTheDocument()
    expect(screen.getByText(/Prośby nikt jeszcze nie widzi/)).toBeInTheDocument()
    expect(screen.queryByText(/Prośba wysłana/)).not.toBeInTheDocument()
    expect(screen.getAllByRole('button')).toHaveLength(1)
    expect(screen.getByRole('button', { name: 'Skopiuj wiadomość dla pracowników' })).toBeInTheDocument()
  })

  it('still asks the first time, so the request waits for everybody who joins', async () => {
    renderScreen(<AskAvailabilityButton period={{ ...period, availability_requested_at: null }} missing={2} nobodyJoined />)
    expect(await screen.findByRole('button', { name: 'Poproś o dyspozycje' })).toBeInTheDocument()
  })

  it('names those who do not see it yet, without people whose days the manager wrote', async () => {
    renderScreen(
      <AskedForAvailability
        period={period}
        employees={[person('Anna Wróbel', true), person('Marek Zając', false), person('Ewa Lis', true, '2027-01-09T10:00:00Z')]}
      />,
    )
    expect(await screen.findByText('Prośba wysłana pt 8 stycznia.')).toBeInTheDocument()
    expect(screen.getByText('Prośby jeszcze nie widzi: Anna Wróbel. Najpierw musi przyjąć zaproszenie.')).toBeInTheDocument()
  })

  it('has nothing to add when everybody is in', async () => {
    renderScreen(<AskedForAvailability period={period} employees={[person('Marek Zając', false)]} />)
    expect(await screen.findByText('Prośba wysłana pt 8 stycznia.')).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
