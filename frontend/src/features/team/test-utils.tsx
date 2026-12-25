import type { ReactNode } from 'react'

import { TeamContext, type TeamContextValue } from './TeamContext'

/** Team panel screens get `openCompany` from the layout; tests pass a spy. */
export function AsTeam({ children, openCompany }: { children: ReactNode; openCompany: TeamContextValue['openCompany'] }) {
  return <TeamContext.Provider value={{ openCompany }}>{children}</TeamContext.Provider>
}
