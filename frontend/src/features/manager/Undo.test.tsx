import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { UndoProvider } from './Undo'
import { deletionId, useUndo } from './undo'

/** A screen that has just deleted something. */
function Deleter({ answer }: { answer: { data: unknown } }) {
  const undo = useUndo()
  return (
    <button type="button" onClick={() => undo.offer(deletionId(answer), 'Usunięto szkic grafiku.')}>
      Usuń
    </button>
  )
}

const show = (answer: { data: unknown } = { data: { deletion_id: 'd1' } }) =>
  renderScreen(
    <UndoProvider>
      <Deleter answer={answer} />
    </UndoProvider>,
  )

describe('"Cofnij" after a deletion', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('offers to undo and restores the thing', async () => {
    const calls = mockApi((method, path) =>
      method === 'POST' && path === '/api/deletions/d1/restore' ? [200, { deletion: {}, notes: [] }] : [404, {}],
    )
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń' }))
    expect(screen.getByRole('status')).toHaveTextContent('Usunięto szkic grafiku.')
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Przywrócono.'))
    expect(screen.queryByRole('button', { name: 'Cofnij' })).not.toBeInTheDocument()
    expect(calls.map((c) => `${c.method} ${c.url}`)).toEqual(['POST /api/deletions/d1/restore'])
  })

  it('says what did not come back and keeps it on screen until closed', async () => {
    const note = '2 miejsca wróciły bez osoby: kto je miał, nie pracuje już w firmie.'
    mockApi(() => [200, { deletion: {}, notes: [note] }])
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    expect(await screen.findByText(note)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('says why it cannot be undone and points to the list', async () => {
    mockApi(() => [409, { detail: 'Od usunięcia grafik tego okresu się zmienił. Nowszy zostaje.' }])
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń' }))
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nowszy zostaje.')
    expect(screen.getByRole('link', { name: 'Usunięte' })).toHaveAttribute('href', '/kierownik/usuniete')
  })

  it('goes away by itself after half a minute; the thing still waits in "Usunięte"', async () => {
    mockApi(() => [404, {}])
    show()
    const button = await screen.findByRole('button', { name: 'Usuń' })
    vi.useFakeTimers()
    fireEvent.click(button)
    expect(screen.getByRole('status')).toBeInTheDocument()
    act(() => void vi.advanceTimersByTime(29_000))
    expect(screen.getByRole('status')).toBeInTheDocument()
    act(() => void vi.advanceTimersByTime(2_000))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('shows how long it stays: one of six squares goes out every five seconds', async () => {
    mockApi(() => [409, { detail: 'Nowszy zostaje.' }])
    show()
    const button = await screen.findByRole('button', { name: 'Usuń' })
    vi.useFakeTimers()
    fireEvent.click(button)
    const filled = () => screen.getByTestId('mark-squares').querySelectorAll('[data-filled]').length
    expect(filled()).toBe(6)
    act(() => void vi.advanceTimersByTime(5_000))
    expect(filled()).toBe(5)
    act(() => void vi.advanceTimersByTime(15_000))
    expect(filled()).toBe(2)
    // Only for the eye: the strip is read once, when it appears.
    expect(screen.getByTestId('mark-squares')).toHaveAttribute('aria-hidden', 'true')
    vi.useRealTimers()
    // A refusal stays until closed, so there is nothing to count.
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij' }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.queryByTestId('mark-squares')).not.toBeInTheDocument()
  })

  it('offers nothing when nothing was deleted, or the server is a version behind', async () => {
    mockApi(() => [404, {}])
    show({ data: { deletion_id: null } })
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń' }))
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
    expect(deletionId({ data: undefined })).toBeNull()
  })
})
