import { useState } from 'react'

import { useCompanyChanges } from '../../api/generated/history/history'
import type { ChangeRecordOut, ChangesOut, ManagerOverviewOut } from '../../api/generated/model'
import { useManagerOverview } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { PageTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { EmptyState, ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { whenText } from '../notifications/unread'
import { useManager } from './ManagerContext'

const EVERYWHERE = 'all'
const ROLES: Record<string, string> = { owner: ' (właściciel)', manager: ' (kierownik)' }

/**
 * "Historia zmian" (docs/plan.md, section 91): who changed the rules, the rates and the schedules, when, and what they
 * were before. A manager sees their locations, the owner the whole company. Only for reading.
 */
export function HistoryScreen({
  locationId,
  onLocationChange,
  now = new Date(),
}: {
  locationId: string | null
  onLocationChange: (id: string | null) => void
  now?: Date
}) {
  const { companyId } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const locations = (overview.data?.data as ManagerOverviewOut | undefined)?.locations ?? []
  // The list opens also when the names of the locations could not be read: then without the choice.
  const chosen = locations.length > 0 && !locations.some((l) => l.id === locationId) ? null : locationId

  return (
    <div className="grid max-w-(--column) gap-4">
      <div className="grid gap-1">
        <PageTitle>Historia zmian</PageTitle>
        <p className="m-0 text-ink-muted">Kto i kiedy zmienił zasady, stawki, role i grafik albo coś usunął.</p>
      </div>
      {locations.length > 1 && (
        <SelectField
          label="Lokal"
          value={chosen ?? EVERYWHERE}
          onChange={(value) => onLocationChange(value === EVERYWHERE ? null : value)}
          options={[
            { value: EVERYWHERE, label: 'Wszystkie lokale' },
            ...locations.map((l) => ({ value: l.id, label: l.name })),
          ]}
        />
      )}
      <Pages key={chosen} locationId={chosen} showLocation={chosen === null && locations.length > 1} now={now} />
    </div>
  )
}

/** The newest changes, and below them each older page the person asked for. */
function Pages({ locationId, showLocation, now }: { locationId: string | null; showLocation: boolean; now: Date }) {
  const [older, setOlder] = useState<string[]>([])
  const starts = [undefined, ...older]
  return (
    <div className="grid gap-2">
      {starts.map((before, n) => (
        <Page
          key={before ?? 'newest'}
          before={before}
          locationId={locationId}
          showLocation={showLocation}
          now={now}
          onOlder={n === starts.length - 1 ? (next) => setOlder([...older, next]) : null}
        />
      ))}
    </div>
  )
}

function Page({
  before,
  locationId,
  showLocation,
  now,
  onOlder,
}: {
  before: string | undefined
  locationId: string | null
  showLocation: boolean
  now: Date
  /** null: an older page is already open below. */
  onOlder: ((before: string) => void) | null
}) {
  const { companyId } = useManager()
  const changes = useCompanyChanges(companyId, { location_id: locationId ?? undefined, before })
  if (changes.isPending) return <Loading>Wczytuję historię zmian…</Loading>
  if (failedToRead(changes)) {
    return (
      <ErrorState onRetry={() => void changes.refetch()}>
        {errorMessage(changes.error, 'Nie udało się wczytać historii zmian. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const { items, older_before: next } = changes.data.data as ChangesOut
  if (items.length === 0) {
    return (
      <EmptyState title="Nie ma jeszcze żadnych zmian">
        <p className="m-0">
          Pojawi się tu każda zmiana zasad, stawek i ról, publikacja grafiku i to, co ktoś usunął albo przywrócił.
        </p>
      </EmptyState>
    )
  }
  return (
    <>
      <ul className="m-0 grid list-none gap-2 p-0">
        {items.map((row) => (
          <Change key={row.id} row={row} now={now} showLocation={showLocation} />
        ))}
      </ul>
      {next && onOlder && (
        <div>
          <Button variant="quiet" size="normal" onClick={() => onOlder(next)}>
            Pokaż starsze
          </Button>
        </div>
      )}
    </>
  )
}

function Change({ row, now, showLocation }: { row: ChangeRecordOut; now: Date; showLocation: boolean }) {
  return (
    <Card as="li" className="grid gap-2">
      <div className="grid gap-0.5">
        <b>{row.title}</b>
        <span className="text-sm text-ink-muted">{whoAndWhen(row, now, showLocation)}</span>
      </div>
      {row.changes.length > 0 && (
        <ul className="m-0 grid list-none gap-2 p-0">
          {row.changes.map((line) => (
            <li key={line.what} className="grid gap-0.5 border-t border-line pt-2">
              <span>{line.what}</span>
              {line.before && <span className="text-sm text-ink-muted">Przed: {line.before}</span>}
              {line.after && <span className="text-sm">Po: {line.after}</span>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

/** "dzisiaj, 14:05 · Teresa Gawlik (właściciel), przez asystenta · Rynek" */
function whoAndWhen(row: ChangeRecordOut, now: Date, showLocation: boolean): string {
  const at = new Date(row.at)
  const when = at.getFullYear() === now.getFullYear() ? whenText(at, now) : `${whenText(at, now)} (${at.getFullYear()})`
  const who = `${row.by_name || 'Osoba usunięta'}${ROLES[row.by_role] ?? ''}${row.via === 'assistant' ? ', przez asystenta' : ''}`
  return [when, who, showLocation ? row.location_name : ''].filter(Boolean).join(' · ')
}
