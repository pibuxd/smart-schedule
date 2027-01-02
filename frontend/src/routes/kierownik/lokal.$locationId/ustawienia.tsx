import { createFileRoute } from '@tanstack/react-router'

import { LocationSettingsScreen } from '../../../features/manager/SettingsScreen'
import { useLocationTitle } from '../../../features/manager/location-title'

export const Route = createFileRoute('/kierownik/lokal/$locationId/ustawienia')({
  component: Page,
})

function Page() {
  const { locationId } = Route.useParams()
  useLocationTitle('Ustawienia lokalu', locationId)
  return <LocationSettingsScreen locationId={locationId} />
}
