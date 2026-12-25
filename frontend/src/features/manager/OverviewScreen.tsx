import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import type { GenerationRunOut, LocationSummaryOut, ManagerOverviewOut } from '../../api/generated/model'
import {
  useCreateGroup,
  useCreateLocation,
  useDeleteGroup,
  useManagerOverview,
  useUpdateLocation,
} from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { ConfirmSheet } from '../../components/ui/confirm'
import { SelectField, Tag, TextField } from '../../components/ui/field'
import { Sheet } from '../../components/ui/sheet'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { ArrangeButton, RunFailure, RunProgress } from './ArrangeSchedule'
import { AskAvailabilityButton } from './AskAvailabilityButton'
import { useManager } from './ManagerContext'
import { arrangeTarget, noteRuns, useEndedRun } from './periods'
import { countWords, daysUntil, deadlineWords, namesList, PERIOD_STATUS, people, periodTitle, shortDay } from './words'

/** The manager's start screen: every location in one list, where its availability collection stands. */
export function OverviewScreen({ today = new Date() }: { today?: Date }) {
  const { companyId, role } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const [addingGroup, setAddingGroup] = useState(false)
  const [adding, setAdding] = useState(false)
  const [, setStarted] = useState(0)
  const [removingGroup, setRemovingGroup] = useState<{ id: string; name: string; locations: number } | null>(null)

  if (overview.isPending) return <Loading>Wczytuję lokale…</Loading>
  if (failedToRead(overview)) {
    return (
      <ErrorState onRetry={() => void overview.refetch()}>
        {errorMessage(overview.error, 'Nie udało się wczytać lokali. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = overview.data.data as ManagerOverviewOut
  // "Ułóż dla wszystkich": locations still collecting or with a draft, not being arranged right now.
  const arrangeAll = data.locations
    .filter((l) => l.period && l.period.status !== 'published' && !l.period.active_run_id)
    .map((l) => arrangeTarget(l, today))
  // Noted here, so a location whose run fails at once can still say why.
  const onStarted = (runs: GenerationRunOut[]) => {
    noteRuns(runs, data.locations.flatMap((l) => l.period ?? []))
    setStarted((n) => n + 1)
  }
  const byGroup = new Map<string, { name: string; id: string | null; locations: LocationSummaryOut[] }>()
  if (role === 'owner') {
    for (const group of data.groups) byGroup.set(group.id, { ...group, locations: [] })
  }
  for (const location of data.locations) {
    const key = location.group_id ?? ''
    if (!byGroup.has(key)) byGroup.set(key, { id: location.group_id, name: location.group_name ?? 'Bez grupy', locations: [] })
    byGroup.get(key)!.locations.push(location)
  }

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h1 className="m-0 text-2xl font-extrabold">Lokale</h1>
          <p className="m-0 max-w-[62ch] text-ink-muted">
            Grafik układasz, gdy minie termin albo wszyscy wyślą dyspozycje.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {arrangeAll.length > 1 && (
            <ArrangeButton
              targets={arrangeAll}
              label="Ułóż dla wszystkich"
              variant="secondary"
              disabled={data.subscription.read_only}
              onStarted={onStarted}
            />
          )}
          {role === 'owner' && (
            <Button variant="secondary" size="normal" onClick={() => setAddingGroup(true)} disabled={data.subscription.read_only}>
              Nowa grupa
            </Button>
          )}
          {role === 'owner' && (
            <Button variant="secondary" size="normal" onClick={() => setAdding(true)} disabled={data.subscription.read_only}>
              <Plus aria-hidden="true" size={20} />
              Nowy lokal
            </Button>
          )}
        </div>
      </div>

      {data.locations.length === 0 && (
        <EmptyState title="Nie masz jeszcze żadnego lokalu">
          <p className="m-0">
            {role === 'owner'
              ? 'Dodaj pierwszy lokal przyciskiem „Nowy lokal”. Potem ustawisz w nim stanowiska, zmiany i to, ile osób potrzeba.'
              : 'Właściciel firmy nie przypisał Ci jeszcze lokalu. Poproś go o to.'}
          </p>
        </EmptyState>
      )}

      {[...byGroup.values()].map((group) => (
        <section key={group.id ?? 'none'} className="grid gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b-2 border-ink pb-1.5">
            <h2 className="m-0 text-lg font-extrabold">{group.name}</h2>
            {group.id && (
              <span className="flex flex-wrap items-center gap-x-4">
                <Link
                  to="/kierownik/grupa/$groupId/zasady"
                  params={{ groupId: group.id }}
                  className="inline-flex min-h-(--touch) items-center font-semibold text-accent underline underline-offset-4"
                >
                  Zasady wspólne dla grupy
                </Link>
                {role === 'owner' && (
                  <Button
                    variant="quiet"
                    size="normal"
                    aria-label={`Usuń grupę ${group.name}`}
                    disabled={data.subscription.read_only}
                    onClick={() => setRemovingGroup({ id: group.id!, name: group.name, locations: group.locations.length })}
                  >
                    <Trash2 aria-hidden="true" size={18} />
                    Usuń grupę
                  </Button>
                )}
              </span>
            )}
          </div>
          <ul className="m-0 grid list-none gap-3 p-0">
            {group.locations.map((location) => (
              <LocationRow
                key={location.id}
                location={location}
                today={today}
                readOnly={data.subscription.read_only}
                onStarted={onStarted}
              />
            ))}
          </ul>
        </section>
      ))}

      {data.archived.length > 0 && <ArchivedList data={data} />}
      {removingGroup && <DeleteGroupSheet group={removingGroup} onClose={() => setRemovingGroup(null)} />}
      {addingGroup && <NewGroupSheet companyId={companyId} onClose={() => setAddingGroup(false)} />}
      <NewLocationSheet open={adding} onOpenChange={setAdding} data={data} />
    </div>
  )
}

function readiness(location: LocationSummaryOut, today: Date): { text: string; tone: 'accent' | 'muted' } | null {
  const period = location.period
  if (!period || period.status !== 'collecting') return null
  if (location.employees > 0 && period.missing.length === 0) {
    return { text: 'Wszyscy wysłali dyspozycje. Możesz układać grafik.', tone: 'accent' }
  }
  if (daysUntil(period.deadline, today) < 0) {
    return {
      text: `Termin minął. Możesz układać grafik. Dyspozycji nie wysłali: ${people(period.missing.length)}.`,
      tone: 'accent',
    }
  }
  return null
}

function LocationRow({
  location,
  today,
  readOnly,
  onStarted,
}: {
  location: LocationSummaryOut
  today: Date
  readOnly: boolean
  onStarted: (runs: GenerationRunOut[]) => void
}) {
  const period = location.period
  const endedRun = useEndedRun(period)
  const ready = readiness(location, today)
  const linkClass =
    'inline-flex min-h-(--touch) items-center rounded-sm px-2 font-semibold text-accent underline underline-offset-4 hover:bg-accent-soft'
  return (
    <li className="grid gap-4 rounded-md border border-line bg-surface p-4 lg:grid-cols-[minmax(200px,1.1fr)_minmax(220px,1.2fr)_minmax(240px,1.5fr)_auto]">
      <div className="grid content-start gap-1">
        <Link
          to="/kierownik/lokal/$locationId/dyspozycje"
          params={{ locationId: location.id }}
          // Underlined in blue with an arrow, as a link: black words read as a plain heading.
          className="inline-flex w-fit items-center gap-1 text-lg font-extrabold text-accent underline underline-offset-4"
        >
          {location.name}
          <ChevronRight aria-hidden="true" size={20} className="shrink-0" />
        </Link>
        {location.address && <span className="text-sm text-ink-muted">{location.address}</span>}
        <span className="text-sm text-ink-muted">
          {people(location.employees)} w grafiku
          {location.pending_invitations > 0 && `, zaproszenia bez odpowiedzi: ${location.pending_invitations}`}
        </span>
      </div>

      <div className="grid content-start gap-1">
        {period ? (
          <>
            <span className="font-semibold">Grafik {periodTitle(period.start, period.end)}</span>
            <span>
              <Tag tone={period.status === 'collecting' ? 'accent' : 'muted'}>{PERIOD_STATUS[period.status]}</Tag>
            </span>
            {period.status === 'collecting' && (
              <span className="text-sm text-ink-muted">
                Termin: {shortDay(period.deadline)} ({deadlineWords(period.deadline, today)})
              </span>
            )}
          </>
        ) : location.setup_missing.length > 0 ? (
          <SetupSteps location={location} />
        ) : (
          <>
            <span className="font-semibold">Nie ma jeszcze dat grafiku</span>
            <Link
              to="/kierownik/lokal/$locationId/dyspozycje"
              params={{ locationId: location.id }}
              className="w-fit font-semibold text-accent underline underline-offset-4"
            >
              Ustal, na jakie dni układasz grafik
            </Link>
          </>
        )}
      </div>

      <div className="grid content-start gap-1.5">
        {period && period.status === 'collecting' && (
          <>
            <Progress done={period.submitted} total={location.employees} />
            {period.missing.length > 0 && (
              <span className="text-sm">
                <span className="text-ink-muted">Jeszcze nie: </span>
                {namesList(period.missing)}
              </span>
            )}
            {period.late_days > 0 && (
              <span>
                <Tag tone="warn">Zmiany po terminie: {countWords(period.late_days, ['dzień', 'dni', 'dni'])}</Tag>
              </span>
            )}
            {ready && <span className="font-semibold">{ready.text}</span>}
          </>
        )}
        {period?.active_run_id && <RunProgress runId={period.active_run_id} locationId={location.id} compact />}
        {endedRun && <RunFailure runId={endedRun} />}
        {period && !period.active_run_id && period.latest_version_status === 'draft' && (
          <span className="text-sm">
            <Tag tone="warn">Pracownicy jeszcze nie widzą grafiku</Tag>
          </span>
        )}
      </div>

      <div className="flex flex-wrap content-start items-start gap-2 lg:grid lg:justify-items-end">
        {period && !period.active_run_id && (
          <ArrangeButton
            targets={[arrangeTarget(location, today)]}
            variant={ready || period.status !== 'collecting' ? 'primary' : 'secondary'}
            disabled={readOnly}
            onStarted={onStarted}
          />
        )}
        {period?.status === 'collecting' && (
          <AskAvailabilityButton
            periodId={period.id}
            missing={period.missing.length}
            asked={period.availability_requested_at !== null}
            disabled={readOnly}
          />
        )}
        <div className="flex flex-wrap gap-x-1 lg:justify-end">
          {period?.latest_version_id && (
            <Link to="/kierownik/lokal/$locationId/grafik" params={{ locationId: location.id }} className={linkClass}>
              Grafik
            </Link>
          )}
          <Link to="/kierownik/lokal/$locationId/dyspozycje" params={{ locationId: location.id }} className={linkClass}>
            Dyspozycje
          </Link>
          <Link to="/kierownik/lokal/$locationId/pracownicy" params={{ locationId: location.id }} className={linkClass}>
            Pracownicy
          </Link>
          <Link to="/kierownik/lokal/$locationId/ustawienia" params={{ locationId: location.id }} className={linkClass}>
            Ustawienia
          </Link>
          <Link to="/kierownik/lokal/$locationId/zasady" params={{ locationId: location.id }} className={linkClass}>
            Zasady
          </Link>
        </div>
      </div>
    </li>
  )
}

const SETUP_STEPS: { step: LocationSummaryOut['setup_missing'][number]; text: string; to: 'ustawienia' | 'pracownicy' }[] = [
  { step: 'positions', text: 'Dodaj stanowiska', to: 'ustawienia' },
  { step: 'shift_types', text: 'Dodaj zmiany i ich godziny', to: 'ustawienia' },
  { step: 'staffing', text: 'Ustaw, ile osób potrzeba w każdy dzień', to: 'ustawienia' },
  { step: 'employees', text: 'Zaproś pracowników', to: 'pracownicy' },
]

/** A new location: the steps before its first schedule, each with a link to the screen where it is done. */
function SetupSteps({ location }: { location: LocationSummaryOut }) {
  const missing = new Set(location.setup_missing)
  return (
    <div className="grid gap-1">
      <span className="font-semibold">Zanim ułożysz pierwszy grafik</span>
      <ol className="m-0 grid gap-0.5 pl-5">
        {SETUP_STEPS.map(({ step, text, to }) => (
          <li key={step} className={missing.has(step) ? '' : 'text-ink-muted line-through'}>
            {missing.has(step) ? (
              <Link
                to={to === 'ustawienia' ? '/kierownik/lokal/$locationId/ustawienia' : '/kierownik/lokal/$locationId/pracownicy'}
                params={{ locationId: location.id }}
                className="font-semibold text-accent underline underline-offset-4"
              >
                {text}
              </Link>
            ) : (
              <>
                {text} <span className="sr-only">(zrobione)</span>
              </>
            )}
          </li>
        ))}
        <li>
          <Link
            to="/kierownik/lokal/$locationId/dyspozycje"
            params={{ locationId: location.id }}
            className="font-semibold text-accent underline underline-offset-4"
          >
            Ustal, na jakie dni układasz grafik
          </Link>
        </li>
      </ol>
    </div>
  )
}

/** "12 z 18 wpisało" with a bar made of squares, like boxes ticked on paper. */
export function Progress({ done, total }: { done: number; total: number }) {
  const share = total ? Math.round((done / total) * 100) : 0
  return (
    <div className="grid gap-1">
      <span className="font-semibold">
        Dyspozycje wysłało: {done} z {total}
      </span>
      <div
        role="progressbar"
        aria-label="Ile osób wysłało dyspozycje"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        className="h-3 overflow-hidden rounded-sm border border-ink bg-surface"
      >
        <div className="h-full bg-accent" style={{ width: `${share}%` }} />
      </div>
    </div>
  )
}

function ArchivedList({ data }: { data: ManagerOverviewOut }) {
  const { role } = useManager()
  const update = useUpdateLocation()
  const queryClient = useQueryClient()
  return (
    <section className="grid gap-2">
      <h2 className="m-0 text-lg font-extrabold">Archiwum</h2>
      <p className="m-0 text-sm text-ink-muted">
        Dawne grafiki zostają. Nowego grafiku tu nie ułożysz.
      </p>
      <ul className="m-0 grid list-none gap-2 p-0">
        {data.archived.map((location) => (
          <li key={location.id} className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-dashed border-line bg-surface px-4 py-2">
            <span>{location.name}</span>
            {role === 'owner' && (
              <Button
                variant="quiet"
                size="normal"
                disabled={update.isPending || data.subscription.read_only}
                onClick={() =>
                  update.mutate(
                    { locationId: location.id, data: { archived: false } },
                    { onSuccess: () => void queryClient.invalidateQueries() },
                  )
                }
              >
                Przywróć
              </Button>
            )}
          </li>
        ))}
      </ul>
      {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
    </section>
  )
}

function DeleteGroupSheet({ group, onClose }: { group: { id: string; name: string; locations: number }; onClose: () => void }) {
  const remove = useDeleteGroup()
  const queryClient = useQueryClient()
  return (
    <ConfirmSheet
      open
      onOpenChange={(open) => { if (!open) onClose() }}
      title={`Usunąć grupę „${group.name}”?`}
      confirmLabel="Tak, usuń grupę"
      pending={remove.isPending}
      error={remove.error}
      onConfirm={() =>
        remove.mutate({ groupId: group.id }, { onSuccess: async () => { await queryClient.invalidateQueries(); onClose() } })
      }
    >
      <p className="m-0">
        {group.locations > 0
          ? 'Lokale zostają, już bez grupy. Każdy zachowa zasady, które miał z grupy, jako własne. Od teraz zasady zmieniasz w każdym lokalu osobno.'
          : 'W tej grupie nie ma lokali. Zniknie razem ze swoimi zasadami.'}
      </p>
    </ConfirmSheet>
  )
}

function NewGroupSheet({ companyId, onClose }: { companyId: string; onClose: () => void }) {
  const [name, setName] = useState('')
  const create = useCreateGroup()
  const queryClient = useQueryClient()
  return (
    <Sheet open onOpenChange={(open) => { if (!open) onClose() }} title="Nowa grupa lokali"
      description="Potem wybierz grupę w ustawieniach lokali.">
      <form className="grid gap-4" onSubmit={(event) => {
        event.preventDefault()
        create.mutate({ data: { company_id: companyId, name: name.trim() } }, {
          onSuccess: async () => { await queryClient.invalidateQueries(); onClose() },
        })
      }}>
        <TextField label="Nazwa grupy" value={name} required maxLength={200} onChange={(event) => setName(event.target.value)} />
        {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
        <Button type="submit" disabled={!name.trim() || create.isPending}>Utwórz grupę</Button>
      </form>
    </Sheet>
  )
}

function NewLocationSheet({
  open,
  onOpenChange,
  data,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  data: ManagerOverviewOut
}) {
  const create = useCreateLocation()
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [address, setAddress] = useState('')
  // One group in the company: a new location most likely belongs to it too.
  const [groupId, setGroupId] = useState(data.groups.length === 1 ? data.groups[0].id : '')
  const [period, setPeriod] = useState<'month' | 'week'>('month')

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    create.mutate(
      {
        data: {
          company_id: data.company_id,
          name,
          address,
          group_id: groupId || null,
          schedule_period: period,
        },
      },
      {
        onSuccess: () => {
          void queryClient.invalidateQueries()
          setName('')
          setAddress('')
          onOpenChange(false)
        },
      },
    )
  }

  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Nowy lokal">
      <form onSubmit={submit} className="grid gap-4">
        <TextField label="Nazwa" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        <TextField label="Adres (nieobowiązkowo)" value={address} onChange={(e) => setAddress(e.target.value)} maxLength={300} />
        {data.groups.length > 0 && (
          <SelectField
            label="Grupa lokali"
            value={groupId}
            onChange={(e) => setGroupId(e.target.value)}
            hint={
              groupId
                ? 'Lokal w grupie używa zasad tej grupy. Wybierz „Bez grupy”, jeśli ma mieć własne zasady.'
                : 'Lokal bez grupy ma własne zasady.'
            }
          >
            <option value="">Bez grupy (własne zasady)</option>
            {data.groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </SelectField>
        )}
        <SelectField label="Grafik układasz na" value={period} onChange={(e) => setPeriod(e.target.value as 'month' | 'week')}>
          <option value="month">miesiąc</option>
          <option value="week">tydzień</option>
        </SelectField>
        {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
        <Button type="submit" wide disabled={create.isPending}>
          Dodaj lokal
        </Button>
      </form>
    </Sheet>
  )
}
