import { cleanup, screen } from '@testing-library/react'
import { expect, test } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { LocationLayout } from './LocationLayout'
import { AsManager } from './test-utils'

test('the browser tab starts with the name of the location while its screens are open', async () => {
  document.title = 'Grafikomat'
  mockApi(() => [200, { id: 'l1', name: 'Bibice', group_name: null, archived: false }])
  renderScreen(
    <AsManager>
      <LocationLayout locationId="l1" />
    </AsManager>,
  )

  expect(document.title).toBe('Grafikomat')
  await screen.findByRole('heading', { level: 1, name: 'Bibice' })
  expect(document.title).toBe('Bibice | Grafikomat')
  cleanup()
  expect(document.title).toBe('Grafikomat')
})
