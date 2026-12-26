import { useRef, useState } from 'react'

import { useMe } from '../../api/generated/auth/auth'
import type { MeOut, MyCompanyOut } from '../../api/generated/model'
import { errorMessage, errorStatus, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'

const COMPANY_KEY = 'grafikomat.company'

function readStoredCompany(): string | null {
  try {
    return window.localStorage.getItem(COMPANY_KEY)
  } catch {
    return null
  }
}

/** Remember the company for the next screen, without changing the one that is open now. */
export function storeCompany(id: string) {
  try {
    window.localStorage.setItem(COMPANY_KEY, id)
  } catch {
    // Private mode or blocked storage: the first company is used next time, which is fine.
  }
}

export type Session =
  | { state: 'loading' }
  | { state: 'logged-out' }
  | { state: 'error'; retry: () => void; message: string }
  | {
      state: 'ready'
      me: MeOut
      company: MyCompanyOut | undefined
      /** The company chosen on this device, if it is still theirs (`company` falls back to the first one). */
      chosen: MyCompanyOut | undefined
      chooseCompany: (id: string) => void
    }

/** Who is logged in and which company the screens show (remembered on this device). */
export function useSession(): Session {
  const me = useMe({ query: { retry: false, staleTime: 60_000 } })
  const [companyId, setCompanyId] = useState<string | null>(readStoredCompany)
  // Asked again (the internet came back, a refused number re-read everything), someone logged out is still logged out:
  // "loading" would take the login form away together with the typed number and the answer about it.
  const loggedOut = useRef(false)

  if (me.isPending) return { state: loggedOut.current ? 'logged-out' : 'loading' }
  loggedOut.current = failedToRead(me) && errorStatus(me.error) === 401
  if (failedToRead(me)) {
    if (loggedOut.current) return { state: 'logged-out' }
    return { state: 'error', retry: () => void me.refetch(), message: errorMessage(me.error, NETWORK_PROBLEM) }
  }
  const data = me.data.data as MeOut
  const chosen = data.companies.find((c) => c.id === companyId)
  return {
    state: 'ready',
    me: data,
    company: chosen ?? data.companies[0],
    chosen,
    chooseCompany: (id: string) => {
      storeCompany(id)
      setCompanyId(id)
    },
  }
}
