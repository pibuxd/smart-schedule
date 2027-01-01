import { createFileRoute } from '@tanstack/react-router'

import { CompaniesScreen } from '../../features/team/CompaniesScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/zespol/')({
  component: CompaniesPage,
})

function CompaniesPage() {
  usePageTitle('Firmy · Panel zespołu')
  return <CompaniesScreen />
}
