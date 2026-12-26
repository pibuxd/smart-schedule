import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { DeleteGroup } from './DeleteGroup'
import { AsManager } from './test-utils'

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
    const calls = mockApi((method) => (method === 'DELETE' ? [204, null] : [200, overview]))
    const onDeleted = vi.fn()
    renderScreen(<AsManager><DeleteGroup groupId="g1" onDeleted={onDeleted} /></AsManager>)
    fireEvent.click(await screen.findByRole('button', { name: 'Usuń grupę' }))
    expect(await screen.findByRole('dialog', { name: 'Usunąć grupę „Pod Krakowem”?' })).toHaveTextContent('Lokale zostają')
    expect(calls.some((c) => c.method === 'DELETE')).toBe(false)
    fireEvent.click(screen.getByRole('button', { name: 'Tak, usuń grupę' }))
    await waitFor(() => expect(onDeleted).toHaveBeenCalled())
    expect(calls.find((c) => c.method === 'DELETE')!.url).toBe('/api/groups/g1')
  })
})
