import { createFileRoute } from '@tanstack/react-router'

import { OverviewScreen } from '../../features/manager/OverviewScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/')({
  component: Page,
})

function Page() {
  usePageTitle('Lokale')
  return <OverviewScreen />
}
