import { Link } from '@tanstack/react-router'
import { Plus } from 'lucide-react'
import { useState } from 'react'

import type { SupportCompanyOut } from '../../api/generated/model'
import { useSupportCompanies } from '../../api/generated/support/support'
import { Button } from '../../components/ui/button'
import { Tag, TextField } from '../../components/ui/field'
import { SelectField } from '../../components/ui/select'
import { EmptyState, ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { fullDate } from '../../lib/dates'
import { people } from '../manager/words'
import { useTeam } from './TeamContext'
import { accessWords, type CompanyFilter, dayWords, FILTERS, inFilter, matches, nextStepWords } from './words'

export const PRIMARY_LINK =
  'inline-flex min-h-(--touch-main) items-center justify-center gap-2 rounded-md border-2 border-accent bg-accent px-4 ' +
  'font-semibold text-accent-ink no-underline shadow-edge-main hover:border-accent-strong hover:bg-accent-strong ' +
  'active:translate-y-[3px] active:shadow-none'

/** The team's start screen: every company, the newest first, what its setup still lacks and its access. */
export function CompaniesScreen({ today = new Date() }: { today?: Date }) {
  const companies = useSupportCompanies()
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<CompanyFilter>('all')

  if (companies.isPending) return <Loading>Wczytuję firmy…</Loading>
  if (failedToRead(companies)) {
    return (
      <ErrorState onRetry={() => void companies.refetch()}>
        {errorMessage(companies.error, 'Nie udało się wczytać firm. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const all = companies.data.data as SupportCompanyOut[]
  const shown = all.filter((c) => inFilter(c, filter) && matches(c, query))

  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="m-0 text-2xl font-extrabold">Firmy</h1>
        <Link to="/rejestracja" className={PRIMARY_LINK}>
          <Plus aria-hidden="true" size={20} />
          Załóż firmę
        </Link>
      </div>
      {all.length === 0 ? (
        <EmptyState title="Nie ma jeszcze żadnej firmy">Załóż pierwszą i ustaw jej lokale.</EmptyState>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-[1fr_16rem]">
            <TextField
              label="Szukaj"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Firma, lokal, właściciel albo telefon"
            />
            <SelectField
              label="Pokaż"
              value={filter}
              onChange={setFilter}
              options={FILTERS.map(({ value, label }) => ({
                value,
                label: `${label} (${all.filter((c) => inFilter(c, value)).length})`,
              }))}
            />
          </div>
          {shown.length === 0 ? (
            <EmptyState title="Żadna firma nie pasuje">Zmień wyszukiwanie albo pokaż wszystkie firmy.</EmptyState>
          ) : (
            <ul className="m-0 grid list-none gap-3 p-0">
              {shown.map((company) => (
                <CompanyRow key={company.id} company={company} today={today} />
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  )
}

function CompanyRow({ company, today }: { company: SupportCompanyOut; today: Date }) {
  const { openCompany } = useTeam()
  const locations = company.location_names.length
  const [owner] = company.owners
  const [invited] = company.owner_invitations
  return (
    <li className="grid gap-3 rounded-md border border-line bg-surface p-4 lg:grid-cols-[minmax(14rem,1.2fr)_1fr_1fr_auto] lg:items-start">
      <div className="grid content-start gap-1">
        <Link
          to="/zespol/firma/$companyId"
          params={{ companyId: company.id }}
          className="w-fit text-lg font-extrabold text-ink underline-offset-4 hover:underline"
        >
          {company.name}
        </Link>
        <span className="flex flex-wrap gap-1.5">
          <Tag tone={company.next_step ? 'warn' : 'accent'}>{nextStepWords(company.next_step)}</Tag>
          {company.access.read_only && <Tag tone="bad">Bez dostępu</Tag>}
        </span>
        <span className="text-ink-muted">{`Założona ${fullDate(new Date(company.created_at))}`}</span>
      </div>
      <div className="grid content-start gap-0.5">
        <span>{locations === 0 ? 'Bez lokali' : `Gotowe lokale: ${company.ready_locations} z ${locations}`}</span>
        <span className="text-ink-muted">
          {`W grafiku: ${people(company.people)}`}
          {company.pending_invitations > 0 && `, zaproszenia bez odpowiedzi: ${company.pending_invitations}`}
        </span>
      </div>
      <div className="grid content-start gap-0.5">
        <span>
          {owner
            ? `Właściciel: ${owner.name}`
            : invited
              ? `Zaproszony właściciel: ${invited.name || 'bez imienia'}`
              : 'Bez właściciela'}
        </span>
        <span className="text-ink-muted">
          {accessWords(company.access, today)}
          {company.published_until && ` · grafik do ${dayWords(company.published_until, today)}`}
        </span>
      </div>
      <div className="flex flex-wrap items-center gap-2 lg:justify-end">
        <Link
          to="/zespol/firma/$companyId"
          params={{ companyId: company.id }}
          className="inline-flex min-h-(--touch) items-center rounded-sm px-2 font-semibold text-accent underline underline-offset-4 hover:bg-accent-soft"
        >
          Wdrożenie
        </Link>
        <Button variant="secondary" size="normal" onClick={() => openCompany(company.id)}>
          Otwórz firmę
        </Button>
      </div>
    </li>
  )
}
