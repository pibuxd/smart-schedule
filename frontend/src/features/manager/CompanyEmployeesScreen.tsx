import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import type { EmployeeOut, LocationSummaryOut, ManagerOverviewOut } from '../../api/generated/model'
import { useLocationEmployees } from '../../api/generated/staffing/staffing'
import { useManagerOverview } from '../../api/generated/tenancy/tenancy'
import { Card } from '../../components/ui/card'
import { TextField } from '../../components/ui/field'
import { PageTitle, SectionTitle } from '../../components/ui/heading'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { searchable } from '../../lib/search'
import { prettyPhone } from '../auth/phone'
import { useManager } from './ManagerContext'

const fullName = (e: EmployeeOut) => `${e.first_name} ${e.last_name}`.trim() || 'Bez imienia'

/** Everyone in the company's locations on one page, with a search; changes are made in the person's location. */
export function CompanyEmployeesScreen() {
  const { companyId } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const [query, setQuery] = useState('')

  if (overview.isPending) return <Loading>Wczytuję lokale…</Loading>
  if (failedToRead(overview)) {
    return (
      <ErrorState onRetry={() => void overview.refetch()}>
        {errorMessage(overview.error, 'Nie udało się wczytać lokali. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = overview.data.data as ManagerOverviewOut
  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <PageTitle>Pracownicy</PageTitle>
        <p className="m-0 max-w-[62ch] text-ink-muted">
          Wszyscy z Twoich lokali. Żeby coś zmienić u osoby, otwórz jej lokal.
        </p>
      </div>
      {data.locations.length === 0 ? (
        <EmptyState title="Nie masz jeszcze żadnego lokalu">
          <p className="m-0">Dodaj lokal na stronie „Lokale”, potem zaproś do niego pracowników.</p>
        </EmptyState>
      ) : (
        <>
          <TextField
            label="Szukaj po imieniu, nazwisku albo numerze"
            type="search"
            className="max-w-md"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {data.locations.map((location) => (
            <LocationPeople key={location.id} location={location} query={query} />
          ))}
        </>
      )}
    </div>
  )
}

function matches(e: EmployeeOut, query: string): boolean {
  const words = searchable(query)
  if (!words) return true
  const digits = words.replace(/\D/g, '')
  return searchable(fullName(e)).includes(words) || (digits.length >= 3 && e.phone.includes(digits))
}

function LocationPeople({ location, query }: { location: LocationSummaryOut; query: string }) {
  const employees = useLocationEmployees(location.id)
  const list = ((employees.data?.data as EmployeeOut[] | undefined) ?? []).filter((e) => e.is_active && matches(e, query))
  return (
    <section className="grid gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b-2 border-ink pb-1.5">
        <SectionTitle>{location.name}</SectionTitle>
        <Link
          to="/kierownik/lokal/$locationId/pracownicy"
          params={{ locationId: location.id }}
          className="inline-flex min-h-(--touch) items-center font-semibold text-accent underline underline-offset-4"
        >
          Zmień albo zaproś w tym lokalu
        </Link>
      </div>
      {employees.isPending && <Loading>Wczytuję pracowników…</Loading>}
      {failedToRead(employees) && <InlineError>{errorMessage(employees.error, 'Nie udało się wczytać pracowników tego lokalu.')}</InlineError>}
      {employees.data && !failedToRead(employees) &&
        (list.length === 0 ? (
          <p className="m-0 text-ink-muted">{query ? 'Nikt tu nie pasuje do wyszukiwania.' : 'Nikogo jeszcze nie ma w grafiku.'}</p>
        ) : (
          <Card as="ul" kind="list" className="grid">
            {list.map((e) => (
              // The number right after the name: at the far edge of a wide screen nobody knew whose it was.
              <li
                key={e.id}
                className="grid gap-x-4 border-b border-grid px-4 py-2 last:border-b-0 md:grid-cols-[22rem_1fr]"
              >
                <span className="flex flex-wrap items-center gap-x-2">
                  <b>{fullName(e)}</b>
                  {e.invitation_id && <Tag tone="wait">Zaproszenie czeka</Tag>}
                </span>
                <span className="text-ink-muted">{prettyPhone(e.phone)}</span>
              </li>
            ))}
          </Card>
        ))}
    </section>
  )
}
