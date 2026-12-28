import type { MeOut, MyInvitationOut } from '../../api/generated/model'
import { useMyInvitations } from '../../api/generated/tenancy/tenancy'

/** How often an open screen looks for new invitations: no SMS or push says that one has come. */
export const INVITATIONS_REFRESH_MS = 60_000

/** Invitations waiting for this phone number, read again every minute and when the person comes back to the tab. */
export function useWaitingInvitations() {
  return useMyInvitations({ query: { refetchInterval: INVITATIONS_REFRESH_MS, refetchOnWindowFocus: true } })
}

/** How many invitations wait, for the layouts. `GET /me` answers until the list itself is read. */
export function useWaitingInvitationsCount(me: MeOut): number {
  const query = useWaitingInvitations()
  return query.data?.status === 200 ? (query.data.data as MyInvitationOut[]).length : me.pending_invitations
}
