import { createFileRoute } from '@tanstack/react-router'

import { LeavesScreen } from '../../features/manager/LeavesScreen'
import { useManager } from '../../features/manager/ManagerContext'
import { useWaitingLeaves } from '../../features/manager/waiting-leaves'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/urlopy')({ component: Page })

function Page() {
  usePageTitle('Urlopy', useWaitingLeaves(useManager().companyId))
  return <LeavesScreen />
}
