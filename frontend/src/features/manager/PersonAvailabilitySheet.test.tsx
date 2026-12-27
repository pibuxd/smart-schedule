import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { PeriodOut, PersonAvailabilityOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { AsManager } from './test-utils'
import { PersonAvailabilitySheet } from './PersonAvailabilitySheet'

const period = {
  id: 'p1',
  location_id: 'l1',
  start: '2027-01-04',
  end: '2027-01-10',
  status: 'collecting',
  deadline: '2026-12-31',
} as PeriodOut

const anna: PersonAvailabilityOut = {
  id: 'e1',
  name: 'Anna Wróbel',
  positions: ['Sprzedawca'],
  submitted_at: null,
  late_days: 0,
  days: [{ date: '2027-01-05', state: 'prefer', from_time: '06:00:00', to_time: '14:00:00', late: false }],
  locked: [],
}

function show({
  person = anna,
  of = period,
  saved = [200, anna],
}: { person?: PersonAvailabilityOut; of?: PeriodOut; saved?: [number, unknown] } = {}) {
  const calls = mockApi((method) => (method === 'PUT' ? saved : [200, person]))
  const onClose = vi.fn()
  renderScreen(
    <AsManager>
      <PersonAvailabilitySheet period={of} employeeId="e1" name="Anna Wróbel" today={new Date(2026, 11, 28)} onClose={onClose} />
    </AsManager>,
  )
  return { calls, onClose, sent: () => calls.filter((c) => c.method === 'PUT') }
}

const day = (name: RegExp) => screen.findByRole('button', { name })
const tap = async (name: RegExp) => fireEvent.click(await day(name), { detail: 0 })
const save = () => screen.getByRole('button', { name: 'Zapisz dyspozycje' })

describe('PersonAvailabilitySheet', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('saves all the changed days at once, and only them', async () => {
    const { sent, onClose } = show()
    await tap(/^środa 6 stycznia/)
    await tap(/^czwartek 7 stycznia/)
    // Marked and cleared again: nothing to send.
    await tap(/^piątek 8 stycznia/)
    fireEvent.click(screen.getByRole('button', { name: 'Mogę' }))
    await tap(/^piątek 8 stycznia/)
    expect(sent()).toHaveLength(0) // unlike the person's own calendar, nothing is saved by itself
    fireEvent.click(save())
    await waitFor(() => expect(onClose).toHaveBeenCalled())
    expect(sent()).toHaveLength(1)
    expect(sent()[0]).toMatchObject({
      url: '/api/periods/p1/availability/e1',
      body: {
        days: [
          { date: '2027-01-06', state: 'cannot', from_time: null, to_time: null },
          { date: '2027-01-07', state: 'cannot', from_time: null, to_time: null },
        ],
        complete: null,
      },
    })
  })

  it('opens the hours of a day in words about the person', async () => {
    const { sent } = show()
    fireEvent.click(await screen.findByRole('button', { name: /Godziny dnia/ }))
    await tap(/^sobota 9 stycznia/)
    expect(screen.getByText('Poza tymi godzinami tego dnia nie dostanie zmiany.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('radio', { name: /Może tylko w tych godzinach/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Zapisz ten dzień' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Zapisz dyspozycje' }))
    await waitFor(() => expect(sent()).toHaveLength(1))
    expect(sent()[0].body).toMatchObject({
      days: [{ date: '2027-01-09', state: 'neutral', from_time: '14:00', to_time: '22:00' }],
    })
  })

  it('answers for the person with "To już komplet", also without any change', async () => {
    const { sent } = show()
    const complete = await screen.findByRole('checkbox', { name: /To już komplet/ })
    expect(save()).toBeDisabled()
    fireEvent.click(complete)
    fireEvent.click(save())
    await waitFor(() => expect(sent()).toHaveLength(1))
    expect(sent()[0].body).toEqual({ days: [], complete: true })
  })

  it('does not touch the answer the person sent themselves', async () => {
    show({ person: { ...anna, submitted_at: '2026-12-20T10:00:00Z' } })
    await day(/^środa 6 stycznia/)
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('lets the manager take back their own "komplet"', async () => {
    const { sent } = show({ person: { ...anna, submitted_at: '2026-12-20T10:00:00Z', submitted_by_manager: true } })
    const complete = await screen.findByRole('checkbox', { name: /To już komplet/ })
    expect(complete).toBeChecked()
    fireEvent.click(complete)
    fireEvent.click(save())
    await waitFor(() => expect(sent()[0]?.body).toEqual({ days: [], complete: false }))
  })

  it('asks before leaving with changes that are not saved', async () => {
    const { onClose, sent } = show()
    await tap(/^środa 6 stycznia/)
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    expect(await screen.findByRole('heading', { name: 'Wyjść bez zapisu?' })).toBeInTheDocument()
    expect(onClose).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Tak, wyjdź bez zapisu' }))
    expect(onClose).toHaveBeenCalled()
    expect(sent()).toHaveLength(0)
  })

  it('closes at once when nothing changed', async () => {
    const { onClose } = show()
    await day(/^środa 6 stycznia/)
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    expect(onClose).toHaveBeenCalled()
  })

  it('says that an arranged schedule does not change with it', async () => {
    show({ of: { ...period, status: 'published' } })
    expect(await screen.findByText(/jest już opublikowany\. Zmiana dyspozycji go nie\s+poprawi/)).toBeInTheDocument()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('closes the days another manager has arranged', async () => {
    const { sent } = show({ person: { ...anna, locked: ['2027-01-06'] } })
    expect(await screen.findByText(/ułożył kierownik innego lokalu/)).toBeInTheDocument()
    await tap(/^środa 6 stycznia: mogę, nie da się zmienić/)
    expect(save()).toBeDisabled()
    expect(sent()).toHaveLength(0)
  })

  it('keeps the changes and says why the server refused them', async () => {
    const { onClose } = show({ saved: [409, { detail: 'Dni, które już minęły, nie da się zmienić.' }] })
    await tap(/^środa 6 stycznia/)
    fireEvent.click(save())
    expect(await screen.findByText('Dni, które już minęły, nie da się zmienić.')).toBeInTheDocument()
    expect(onClose).not.toHaveBeenCalled()
    expect(await day(/^środa 6 stycznia: nie mogę/)).toBeInTheDocument()
  })
})
