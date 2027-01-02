import { createFileRoute } from '@tanstack/react-router'

import { HistoryScreen } from '../../features/manager/HistoryScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/historia')({
  // From a notification: only the changes of this location.
  validateSearch: (search: Record<string, unknown>): { lokal?: string } =>
    typeof search.lokal === 'string' ? { lokal: search.lokal } : {},
  component: HistoryPage,
})

function HistoryPage() {
  usePageTitle('Historia zmian')
  const { lokal } = Route.useSearch()
  const navigate = Route.useNavigate()
  return (
    <HistoryScreen
      locationId={lokal ?? null}
      onLocationChange={(id) => void navigate({ search: id ? { lokal: id } : {}, replace: true })}
    />
  )
}
