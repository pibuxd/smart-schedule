import { createFileRoute } from '@tanstack/react-router'

import { AvailabilityOverviewScreen } from '../../../features/manager/AvailabilityScreen'
import { useLocationTitle } from '../../../features/manager/location-title'

export const Route = createFileRoute('/kierownik/lokal/$locationId/dyspozycje')({
  component: Page,
})

function Page() {
  const { locationId } = Route.useParams()
  useLocationTitle('Dyspozycje', locationId)
  return <AvailabilityOverviewScreen locationId={locationId} />
}
