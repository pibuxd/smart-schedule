import { createFileRoute } from '@tanstack/react-router'

import { CompaniesScreen } from '../../features/team/CompaniesScreen'

export const Route = createFileRoute('/zespol/')({
  component: () => <CompaniesScreen />,
})
