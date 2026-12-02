import { createFileRoute } from '@tanstack/react-router'

import { payrollSearch } from '../../features/manager/payroll-search'
import { HoursScreen } from '../../features/manager/HoursScreen'

export const Route = createFileRoute('/kierownik/godziny')({
  validateSearch: payrollSearch,
  component: ReportPage,
})

function ReportPage() {
  const { firma, miesiac } = Route.useSearch()
  const navigate = Route.useNavigate()
  const changeMonth = firma && miesiac
    ? (month: string) => void navigate({ search: { firma, miesiac: month } })
    : undefined
  return <HoursScreen linkedMonth={miesiac} onMonthChange={changeMonth} />
}
