import { cleanup, screen } from '@testing-library/react'
import { expect, test } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { useLocationTitle } from './location-title'
import { LocationLayout } from './LocationLayout'
import { AsManager } from './test-utils'

/** What a route file of a location does. */
function Schedule() {
  useLocationTitle('Grafik', 'l1')
  return null
}

test('the browser tab starts with the name of the location, then the screen that is open', async () => {
  document.title = 'Grafikomat'
  mockApi(() => [200, { id: 'l1', name: 'Bibice', group_name: null, archived: false }])
  renderScreen(
    <AsManager>
      <Schedule />
      <LocationLayout locationId="l1" />
    </AsManager>,
  )

  expect(document.title).toBe('Grafikomat')
  await screen.findByRole('heading', { level: 1, name: 'Bibice' })
  expect(document.title).toBe('Bibice · Grafik | Grafikomat')
  cleanup()
  expect(document.title).toBe('Grafikomat')
})
