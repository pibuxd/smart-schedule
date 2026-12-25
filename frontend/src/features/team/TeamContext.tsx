import { createContext, useContext } from 'react'

/** A screen of a company's panel that the team's panel opens (always after choosing that company). */
export type CompanyPlace =
  | { to: '/kierownik' }
  | {
      to:
        | '/kierownik/lokal/$locationId/ustawienia'
        | '/kierownik/lokal/$locationId/pracownicy'
        | '/kierownik/lokal/$locationId/dyspozycje'
      locationId: string
    }

export type TeamContextValue = {
  /** Choose the company in the manager's panel and go to one of its screens. */
  openCompany: (companyId: string, place?: CompanyPlace) => void
}

export const TeamContext = createContext<TeamContextValue | null>(null)

/** The team's panel (`/zespol`); available inside its layout. */
export function useTeam(): TeamContextValue {
  const value = useContext(TeamContext)
  if (!value) throw new Error('useTeam must be used inside the team panel layout')
  return value
}
