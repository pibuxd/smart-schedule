import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { useRef, useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { Menu } from '../../components/ui/menu'
import { mockApi, renderScreen } from '../../test/render'
import type { ArrangeTarget } from './ArrangeSchedule'
import { useArrangeWays } from './ArrangeWays'
import { AsManager } from './test-utils'

const target: ArrangeTarget = {
  periodId: 'p1',
  locationId: 'l1',
  locationName: 'Rynek',
  missing: 0,
  deadlinePassed: true,
  manualChanges: 0,
  hasVersion: true,
  experiencedShort: [],
}

function Ways() {
  const [started, setStarted] = useState(false)
  const working = useRef<HTMLDivElement>(null)
  const ways = useArrangeWays({ target, onStarted: () => setStarted(true), working })
  return (
    <>
      <Menu label="Ułóż ponownie" items={ways.items} />
      {ways.sheets}
      {started && (
        <div ref={working} tabIndex={-1}>
          Układam grafik…
        </div>
      )}
    </>
  )
}

const choose = async (name: string) => {
  fireEvent.click(await screen.findByRole('button', { name: 'Ułóż ponownie' }))
  fireEvent.click(await screen.findByRole('menuitem', { name }))
  return within(await screen.findByRole('dialog'))
}

describe('the ways to arrange a schedule again', () => {
  afterEach(() => vi.unstubAllGlobals())

  it.each([
    ['Ułóż od nowa', 'Ułóż grafik', { period_ids: ['p1'] }],
    ['Ułóż inaczej', 'Ułóż inny grafik', { period_ids: ['p1'], different: true }],
    ['Ułóż z widełkami', 'Ułóż z widełkami', { period_ids: ['p1'], flex: expect.objectContaining({ minutes: expect.any(Number) }) }],
  ])('%s asks first and then sends its own request', async (way, confirm, body) => {
    const calls = mockApi(() => [200, [{ id: 'r1', status: 'queued', period_ids: ['p1'], versions: [] }]])
    renderScreen(
      <AsManager>
        <Ways />
      </AsManager>,
    )
    const sheet = await choose(way)
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
    fireEvent.click(sheet.getByRole('button', { name: confirm }))
    await waitFor(() => expect(calls.find((c) => c.method === 'POST')?.body).toEqual(body))
    // The focus goes on to the progress, or else the keyboard would start from the top of the page.
    await waitFor(() => expect(screen.getByText('Układam grafik…')).toHaveFocus())
  })

  it('says in one sentence what each way does, and comes back to the menu when nothing was started', async () => {
    mockApi(() => [200, []])
    renderScreen(
      <AsManager>
        <Ways />
      </AsManager>,
    )
    const opener = await screen.findByRole('button', { name: 'Ułóż ponownie' })
    fireEvent.click(opener)
    expect(await screen.findByRole('menuitem', { name: 'Ułóż inaczej' })).toHaveAccessibleDescription(
      'Co trzecia zmiana dostanie inną osobę niż w poprzednich wersjach.',
    )
    fireEvent.click(screen.getByRole('menuitem', { name: 'Ułóż inaczej' }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Zamknij' }))
    await waitFor(() => expect(opener).toHaveFocus())
  })
})
