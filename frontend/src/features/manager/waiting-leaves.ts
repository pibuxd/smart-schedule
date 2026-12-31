import { useManagerLeaves } from '../../api/generated/leave/leave'
import type { ManagerLeavesOut } from '../../api/generated/model'

/** How often the list and the badge look for new requests for leave. */
export const LEAVES_REFRESH_MS = 60_000

/** Requests for leave waiting for the manager's decision, for the badge in the menu. */
export function useWaitingLeaves(companyId: string): number {
  const query = useManagerLeaves({ company_id: companyId }, { query: { refetchInterval: LEAVES_REFRESH_MS } })
  return query.data?.status === 200 ? (query.data.data as ManagerLeavesOut).waiting : 0
}
