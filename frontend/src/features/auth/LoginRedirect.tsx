import { useRouter } from '@tanstack/react-router'
import { useEffect } from 'react'

import { Loading } from '../../components/ui/status'
import { returnSearch } from './return-path'

/** Someone logged out opened a screen: the login page first, then back to that screen. */
export function LoginRedirect() {
  const router = useRouter()
  useEffect(() => {
    const { pathname, href } = router.latestLocation
    if (pathname === '/logowanie') return
    void router.navigate({ to: '/logowanie', search: returnSearch(href), replace: true })
  }, [router])
  return <Loading>Otwieram Grafikomat…</Loading>
}
