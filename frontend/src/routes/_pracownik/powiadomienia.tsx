import { createFileRoute } from '@tanstack/react-router'

import { useEmployee } from '../../features/auth/EmployeeContext'
import { NotificationsScreen } from '../../features/notifications/NotificationsScreen'

export const Route = createFileRoute('/_pracownik/powiadomienia')({
  component: NotificationsPage,
})

function NotificationsPage() {
  const { companyId } = useEmployee()
  return <NotificationsScreen companyId={companyId} />
}
