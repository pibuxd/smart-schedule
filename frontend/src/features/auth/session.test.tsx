import { useQueryClient } from '@tanstack/react-query'
import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { useSession } from './session'

const me = {
  id: 'u1',
  phone: '+48600100001',
  first_name: 'Dorota',
  last_name: 'Kucharska',
  companies: [{ id: 'c1', name: 'Piekarnia', role: 'employee', read_only: false }],
  pending_invitations: 0,
}

function Who() {
  const session = useSession()
  const queryClient = useQueryClient()
  return (
    <>
      <p>{session.state === 'ready' ? session.me.first_name : session.state}</p>
      <button onClick={() => void queryClient.invalidateQueries()}>odśwież</button>
    </>
  )
}

describe('useSession', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('keeps the screens open when asking again fails, and ends with the session', async () => {
    let status = 200
    const calls = mockApi(() => [status, status === 200 ? me : {}])
    renderScreen(<Who />)
    expect(await screen.findByText('Dorota')).toBeInTheDocument()

    // The connection came back shaky: whatever the person has not saved yet must stay on the screen.
    status = 502
    fireEvent.click(screen.getByRole('button', { name: 'odśwież' }))
    await waitFor(() => expect(calls).toHaveLength(2))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(screen.getByText('Dorota')).toBeInTheDocument()

    status = 401
    fireEvent.click(screen.getByRole('button', { name: 'odśwież' }))
    expect(await screen.findByText('logged-out')).toBeInTheDocument()
  })

  it('says so when the person could not be read at all', async () => {
    mockApi(() => [502, {}])
    renderScreen(<Who />)
    expect(await screen.findByText('error')).toBeInTheDocument()
  })
})
