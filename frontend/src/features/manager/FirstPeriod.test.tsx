import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { AvailabilityOverviewScreen } from './AvailabilityScreen'
import { AsManager } from './test-utils'

afterEach(() => vi.unstubAllGlobals())

it('has one button while the location has no period yet, with the words of the fifth step', async () => {
  mockApi((_method, path) =>
    path.endsWith('/periods')
      ? [200, []]
      : [200, { id: 'l1', name: 'Rynek', schedule_period: 'month', availability_deadline_days: 7 }],
  )
  renderScreen(<AsManager><AvailabilityOverviewScreen locationId="l1" today={new Date(2027, 0, 10)} /></AsManager>)
  expect(await screen.findByText('Nie ma jeszcze okresu grafiku')).toBeInTheDocument()
  expect(screen.getAllByRole('button')).toHaveLength(1)
  fireEvent.click(screen.getByRole('button', { name: 'Wybierz okres grafiku' }))
  expect(await screen.findByRole('button', { name: 'Zapisz okres grafiku' })).toBeInTheDocument()
})
