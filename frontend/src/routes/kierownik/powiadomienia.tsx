import { createFileRoute } from '@tanstack/react-router'

import { PageTitle } from '../../components/ui/heading'
import { useManager } from '../../features/manager/ManagerContext'
import { NotificationsScreen } from '../../features/notifications/NotificationsScreen'
import { useUnreadNotifications } from '../../features/notifications/unread'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/powiadomienia')({
  component: ManagerNotificationsPage,
})

/** The manager reads notifications without leaving the manager's panel. */
function ManagerNotificationsPage() {
  const { companyId } = useManager()
  usePageTitle('Powiadomienia', useUnreadNotifications(companyId))
  return (
    <div className="grid max-w-(--column) gap-4">
      <PageTitle>Powiadomienia</PageTitle>
      <NotificationsScreen companyId={companyId} forManager />
    </div>
  )
}
