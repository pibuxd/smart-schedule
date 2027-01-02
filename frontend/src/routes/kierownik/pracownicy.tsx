import { createFileRoute } from '@tanstack/react-router'

import { CompanyEmployeesScreen } from '../../features/manager/CompanyEmployeesScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/pracownicy')({
  component: Page,
})

function Page() {
  usePageTitle('Pracownicy')
  return <CompanyEmployeesScreen />
}
