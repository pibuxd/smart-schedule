import { createFileRoute } from '@tanstack/react-router'

import { PageTitle } from '../../components/ui/heading'
import { useEmployee } from '../../features/auth/EmployeeContext'
import { NotificationsScreen } from '../../features/notifications/NotificationsScreen'

export const Route = createFileRoute('/_pracownik/powiadomienia')({
  component: NotificationsPage,
})

function NotificationsPage() {
  const { companyId } = useEmployee()
  return (
    <div className="grid gap-4">
      <PageTitle>Powiadomienia</PageTitle>
      <NotificationsScreen companyId={companyId} />
    </div>
  )
}
