import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'

import type { RulesOut } from '../../../api/generated/model'
import { useScopeRules } from '../../../api/generated/rules/rules'
import { DeleteGroup } from '../../../features/manager/DeleteGroup'
import { RulesScreen } from '../../../features/manager/RulesScreen'
import { usePageTitle } from '../../../lib/page-title'

export const Route = createFileRoute('/kierownik/grupa/$groupId/zasady')({
  component: Page,
})

function Page() {
  const { groupId } = Route.useParams()
  const navigate = useNavigate()
  // The same read as the screen's own.
  const rules = useScopeRules('group', groupId)
  usePageTitle(rules.data?.status === 200 ? `${(rules.data.data as RulesOut).name} · Zasady` : 'Zasady')
  return (
    <div className="grid gap-4">
      <Link
        to="/kierownik"
        className="inline-flex min-h-(--touch) w-fit items-center gap-1.5 font-semibold text-accent underline underline-offset-4"
      >
        <ArrowLeft aria-hidden="true" size={20} />
        Wszystkie lokale
      </Link>
      <RulesScreen scope="group" scopeId={groupId} />
      <DeleteGroup groupId={groupId} onDeleted={() => void navigate({ to: '/kierownik' })} />
    </div>
  )
}
