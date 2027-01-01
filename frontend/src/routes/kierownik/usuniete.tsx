import { createFileRoute } from '@tanstack/react-router'

import { DeletedScreen } from '../../features/manager/DeletedScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/usuniete')({
  component: Page,
})

function Page() {
  usePageTitle('Usunięte')
  return <DeletedScreen />
}
