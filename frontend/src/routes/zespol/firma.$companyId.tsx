import { createFileRoute } from '@tanstack/react-router'

import type { SupportCompanyDetailOut } from '../../api/generated/model'
import { useSupportCompany } from '../../api/generated/support/support'
import { CompanySetupScreen } from '../../features/team/CompanySetupScreen'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/zespol/firma/$companyId')({
  component: CompanyPage,
})

function CompanyPage() {
  const { companyId } = Route.useParams()
  // The same read as the screen's own.
  const detail = useSupportCompany(companyId)
  const name = detail.data?.status === 200 ? (detail.data.data as SupportCompanyDetailOut).company.name : 'Firma'
  usePageTitle(`${name} · Panel zespołu`)
  return <CompanySetupScreen key={companyId} companyId={companyId} />
}
