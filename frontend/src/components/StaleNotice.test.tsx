import { useQuery } from '@tanstack/react-query'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { apiFetch } from '../api/http'
import { failedToRead } from '../lib/api-error'
import { ReadAgain } from '../test/ReadAgain'
import { mockApi, renderScreen } from '../test/render'
import { StaleNotice } from './StaleNotice'

afterEach(() => vi.unstubAllGlobals())

const NOTICE = 'Nie udało się odświeżyć danych. Widzisz wcześniejsze.'

function Name() {
  const read = useQuery({ queryKey: ['name'], queryFn: () => apiFetch<{ data: { name: string } }>('/api/name') })
  if (read.isPending) return <p>wczytuję</p>
  if (failedToRead(read)) return <p>błąd</p>
  return <p>{read.data.data.name}</p>
}

const show = () =>
  renderScreen(
    <>
      <ReadAgain />
      <Name />
      <StaleNotice />
    </>,
  )

it('says that the screen is out of date until reading again works', async () => {
  let answer: [number, unknown] = [200, { name: 'Rynek' }]
  const calls = mockApi(() => answer)
  show()
  expect(await screen.findByText('Rynek')).toBeInTheDocument()
  expect(screen.queryByText(NOTICE)).not.toBeInTheDocument()

  answer = [502, {}]
  fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
  expect(await screen.findByText(NOTICE)).toBeInTheDocument()
  expect(screen.getByText('Rynek')).toBeInTheDocument()

  // Still no answer: the button can be pressed again.
  fireEvent.click(screen.getByRole('button', { name: 'Odśwież' }))
  await waitFor(() => expect(calls).toHaveLength(3))
  expect(await screen.findByRole('button', { name: 'Odśwież' })).toBeEnabled()

  answer = [200, { name: 'Dworzec' }]
  fireEvent.click(screen.getByRole('button', { name: 'Odśwież' }))
  expect(await screen.findByText('Dworzec')).toBeInTheDocument()
  await waitFor(() => expect(screen.queryByText(NOTICE)).not.toBeInTheDocument())
})

it('leaves a refusal and a first failed read to the screen itself', async () => {
  let answer: [number, unknown] = [502, {}]
  mockApi(() => answer)
  show()
  expect(await screen.findByText('błąd')).toBeInTheDocument()
  expect(screen.queryByText(NOTICE)).not.toBeInTheDocument()

  answer = [200, { name: 'Rynek' }]
  fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
  expect(await screen.findByText('Rynek')).toBeInTheDocument()

  answer = [404, { detail: 'Nie znaleziono.' }]
  fireEvent.click(screen.getByRole('button', { name: 'czytaj' }))
  expect(await screen.findByText('błąd')).toBeInTheDocument()
  expect(screen.queryByText(NOTICE)).not.toBeInTheDocument()
})
