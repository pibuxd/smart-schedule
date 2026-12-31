import type { ReactNode } from 'react'

import { ManagerContext } from './ManagerContext'

/** Manager screens read the company from the layout; tests wrap them the same way. */
export function AsManager({
  children,
  readOnly = false,
  support = false,
  role = 'owner',
}: {
  children: ReactNode
  readOnly?: boolean
  /** As the Grafikomat team's hidden owner. */
  support?: boolean
  role?: 'owner' | 'manager'
}) {
  return (
    <ManagerContext.Provider value={{ companyId: 'c1', role, readOnly, support }}>{children}</ManagerContext.Provider>
  )
}
