import { createFileRoute } from '@tanstack/react-router'

import { RulesScreen } from '../../../features/manager/RulesScreen'
import { useLocationTitle } from '../../../features/manager/location-title'

export const Route = createFileRoute('/kierownik/lokal/$locationId/zasady')({
  component: Page,
})

function Page() {
  const { locationId } = Route.useParams()
  useLocationTitle('Zasady', locationId)
  return <RulesScreen scope="location" scopeId={locationId} />
}
