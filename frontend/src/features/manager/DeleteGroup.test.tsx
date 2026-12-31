import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { DeleteGroup } from './DeleteGroup'
import { AsManager } from './test-utils'
import { UndoProvider } from './Undo'

const overview = {
  company_id: 'c1',
  company_name: 'Złoty Kłos',
  role: 'owner',
  subscription: { read_only: false },
  groups: [{ id: 'g1', name: 'Pod Krakowem' }],
  locations: [{ id: 'l1', name: 'Skawina', group_id: 'g1' }],
  archived: [],
}

describe('DeleteGroup', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('asks first, says what happens to the locations, then leaves the screen', async () => {
    const calls = mockApi((method) => (method === 'DELETE' ? [200, { deletion_id: 'd1' }] : [200, overview]))
    const onDeleted = vi.fn()
    renderScreen(<AsManager><UndoProvider><DeleteGroup groupId="g1" onDeleted={onDeleted} /></UndoProvider></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń grupę' }))
    const question = await screen.findByRole('dialog', { name: 'Usunąć grupę „Pod Krakowem”?' })
    expect(question).toHaveTextContent('Lokale zostają')
    expect(question).toHaveTextContent('Przez 24 godziny możesz to przywrócić w „Usunięte”.')
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Tak, usuń grupę' }))
    await waitFor(() => expect(onDeleted).toHaveBeenCalled())
    expect(calls.find((c) => c.method === 'DELETE')!.url).toBe('/api/groups/g1')
    // The group can come back at once: "Cofnij" is offered for what the server wrote down.
    expect(await screen.findByText('Usunięto grupę lokali.')).toBeInTheDocument()
    // (In this test the question stays open over it: leaving the screen is what closes it.)
    fireEvent.click(screen.getByRole('button', { name: 'Cofnij', hidden: true }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST' && c.url === '/api/deletions/d1/restore')).toBe(true))
  })
})
