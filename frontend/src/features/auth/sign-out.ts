import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'

import { useLogout } from '../../api/generated/auth/auth'
import { errorStatus } from '../../lib/api-error'

export type SignOut = {
  /** "Wyloguj": ask the server to end the session. */
  run: () => void
  pending: boolean
  /** The server did not confirm (no network, a server error): the session goes on, so the screen says so. */
  failed: boolean
  dismiss: () => void
}

/** A confirmed logout clears the cache. A failed request leaves the session available for another attempt. */
export function useSignOut(): SignOut {
  // Try at once even when the system says there is no network: TanStack Query would otherwise pause the logout
  // without a word (pending, no error) and finish it whenever the connection comes back.
  const logout = useLogout({ mutation: { networkMode: 'always' } })
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const finish = async () => {
    queryClient.clear()
    await navigate({ to: '/logowanie' })
  }
  return {
    run: () => {
      if (logout.isPending) return
      logout.mutate(undefined, {
        onSuccess: finish,
        // 401: the session had ended already, so this is a logout too.
        onError: (error) => {
          if (errorStatus(error) === 401) void finish()
        },
      })
    },
    pending: logout.isPending,
    failed: logout.isError && errorStatus(logout.error) !== 401,
    dismiss: () => logout.reset(),
  }
}
