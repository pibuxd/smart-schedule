import { createFileRoute } from '@tanstack/react-router'

import { EmployeesScreen } from '../../../features/manager/EmployeesScreen'
import { useLocationTitle } from '../../../features/manager/location-title'

export const Route = createFileRoute('/kierownik/lokal/$locationId/pracownicy')({
  component: Page,
})

function Page() {
  const { locationId } = Route.useParams()
  useLocationTitle('Pracownicy', locationId)
  return <EmployeesScreen locationId={locationId} />
}
