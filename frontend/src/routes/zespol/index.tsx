import { createFileRoute } from '@tanstack/react-router'

import { CompaniesScreen } from '../../features/team/CompaniesScreen'
import { ServiceBalances } from '../../features/team/ServiceBalances'

export const Route = createFileRoute('/zespol/')({
  component: () => (
    <>
      <ServiceBalances />
      <CompaniesScreen />
    </>
  ),
})
