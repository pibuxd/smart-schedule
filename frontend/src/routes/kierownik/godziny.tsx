import { createFileRoute } from '@tanstack/react-router'

import { payrollSearch } from '../../features/manager/payroll-search'
import { HoursScreen } from '../../features/manager/HoursScreen'
import { useManager } from '../../features/manager/ManagerContext'
import { useWaitingHours } from '../../features/manager/waiting-hours'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/godziny')({
  validateSearch: payrollSearch,
  component: ReportPage,
})

function ReportPage() {
  usePageTitle('Godziny', useWaitingHours(useManager().companyId))
  const { firma, miesiac } = Route.useSearch()
  const navigate = Route.useNavigate()
  const changeMonth = firma && miesiac
    ? (month: string) => void navigate({ search: { firma, miesiac: month } })
    : undefined
  return <HoursScreen linkedMonth={miesiac} onMonthChange={changeMonth} />
}
