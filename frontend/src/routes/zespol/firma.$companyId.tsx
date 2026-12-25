import { createFileRoute } from '@tanstack/react-router'

import { CompanySetupScreen } from '../../features/team/CompanySetupScreen'

export const Route = createFileRoute('/zespol/firma/$companyId')({
  component: CompanyPage,
})

function CompanyPage() {
  const { companyId } = Route.useParams()
  return <CompanySetupScreen key={companyId} companyId={companyId} />
}
