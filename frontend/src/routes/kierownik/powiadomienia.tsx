import { createFileRoute } from '@tanstack/react-router'

import { PageTitle } from '../../components/ui/heading'
import { useManager } from '../../features/manager/ManagerContext'
import { NotificationsScreen } from '../../features/notifications/NotificationsScreen'

export const Route = createFileRoute('/kierownik/powiadomienia')({
  component: ManagerNotificationsPage,
})

/** The manager reads notifications without leaving the manager's panel. */
function ManagerNotificationsPage() {
  const { companyId } = useManager()
  return (
    <div className="grid max-w-(--column) gap-4">
      <PageTitle>Powiadomienia</PageTitle>
      <NotificationsScreen companyId={companyId} forManager />
    </div>
  )
}
