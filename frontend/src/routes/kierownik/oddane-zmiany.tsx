import { createFileRoute } from '@tanstack/react-router'

import { useManager } from '../../features/manager/ManagerContext'
import { OffersScreen } from '../../features/manager/OffersScreen'
import { useWaitingClaims } from '../../features/manager/waiting-claims'
import { searchId } from '../../lib/focus'
import { usePageTitle } from '../../lib/page-title'

export const Route = createFileRoute('/kierownik/oddane-zmiany')({
  // From a push notification: ?oferta=<id> is the given-away shift it is about.
  validateSearch: (search: Record<string, unknown>): { oferta?: string } => ({ oferta: searchId(search.oferta) }),
  component: Page,
})

function Page() {
  usePageTitle('Oddane zmiany', useWaitingClaims(useManager().companyId))
  const { oferta } = Route.useSearch()
  return <OffersScreen key={oferta} focusOffer={oferta} />
}
