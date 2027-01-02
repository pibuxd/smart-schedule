import { createFileRoute } from '@tanstack/react-router'

import { AccessScreen } from '../../features/manager/AccessScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/dostep')({
  component: Page,
})

function Page() {
  usePageTitle('Dostęp')
  return <AccessScreen />
}
