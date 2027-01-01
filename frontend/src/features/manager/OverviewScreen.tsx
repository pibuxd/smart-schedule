import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { ChevronRight, Plus } from 'lucide-react'
import { useState } from 'react'

import type { GenerationRunOut, LocationSummaryOut, ManagerOverviewOut, PeriodSummaryOut } from '../../api/generated/model'
import {
  useCreateGroup,
  useCreateLocation,
  useManagerOverview,
  useUpdateLocation,
} from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { TextField } from '../../components/ui/field'
import { PageTitle, SectionTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { PeopleSquares } from '../../components/ui/squares'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { ArrangeButton, RunFailure, RunProgress } from './ArrangeSchedule'
import { AskAvailabilityButton } from './AskAvailabilityButton'
import { useManager } from './ManagerContext'
import { inOrder, overviewSentence, standingOf, waitsForManager, type Stage, type Standing } from './overview-stage'
import { arrangeTarget, choosePeriod, noteRuns, useEndedRun } from './periods'
import { countWords, daysUntil, deadlineWords, namesList, PERIOD_STATUS, people, periodTitle, shortDay, STATUS_TONE } from './words'

type Row = Standing & { location: LocationSummaryOut }

/** The manager's start screen: what waits for them today in one sentence, then every location and its next step. */
export function OverviewScreen({ today = new Date() }: { today?: Date }) {
  const { companyId, role } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const [addingGroup, setAddingGroup] = useState(false)
  const [adding, setAdding] = useState(false)
  const [, setStarted] = useState(0)
  // The order of the rows is settled once, when the list has been read on this visit: a step that is done (a reminder
  // sent, the last person's answer) must not move the row from under the manager's finger. The next visit sorts again.
  const [order, setOrder] = useState<string[] | null>(null)

  if (overview.isPending) return <Loading>Wczytuję lokale…</Loading>
  if (failedToRead(overview)) {
    return (
      <ErrorState onRetry={() => void overview.refetch()}>
        {errorMessage(overview.error, 'Nie udało się wczytać lokali. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = overview.data.data as ManagerOverviewOut
  const rows: Row[] = data.locations.map((location) => ({ location, ...standingOf(location, today) }))
  const byStage = inOrder(rows)
  if (!order && overview.isFetchedAfterMount) setOrder(byStage.map((row) => row.location.id))
  // A location added since stands at the end of its group.
  const place = ({ location }: Row) => (order!.includes(location.id) ? order!.indexOf(location.id) : order!.length)
  const sorted = order ? [...byStage].sort((a, b) => place(a) - place(b)) : byStage
  const sentence = overviewSentence(rows)
  // "Ułóż dla wszystkich": locations still collecting or with a draft, not being arranged right now.
  const arrangeAll = rows.flatMap(({ location, period }) =>
    period && period.status !== 'published' && !period.active_run_id ? [arrangeTarget(location, period, today)] : [],
  )
  // Noted here, so a location whose run fails at once can still say why.
  const onStarted = (runs: GenerationRunOut[]) => {
    noteRuns(runs, rows.flatMap((row) => row.period ?? []))
    setStarted((n) => n + 1)
  }
  const byGroup = new Map<string, { name: string; id: string | null; rows: Row[] }>()
  if (role === 'owner') {
    for (const group of data.groups) byGroup.set(group.id, { ...group, rows: [] })
  }
  // The groups in the server's order (by name), whatever waits in them.
  for (const { location } of rows) {
    const key = location.group_id ?? ''
    if (!byGroup.has(key)) byGroup.set(key, { id: location.group_id, name: location.group_name ?? 'Bez grupy', rows: [] })
  }
  for (const row of sorted) byGroup.get(row.location.group_id ?? '')!.rows.push(row)

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <PageTitle>Lokale</PageTitle>
          {sentence && <p className="m-0 max-w-[62ch]">{sentence}</p>}
        </div>
        {arrangeAll.length > 1 && (
          <ArrangeButton
            targets={arrangeAll}
            label="Ułóż dla wszystkich"
            variant="secondary"
            disabled={data.subscription.read_only}
            onStarted={onStarted}
          />
        )}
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
            <SectionTitle>{group.name}</SectionTitle>
            {group.id && (
              // "Usuń grupę" is on that screen too: rare, so not at the top of the list.
              <Link
                to="/kierownik/grupa/$groupId/zasady"
                params={{ groupId: group.id }}
                className="inline-flex min-h-(--touch) items-center font-semibold text-accent underline underline-offset-4"
              >
                Zasady wspólne dla grupy
              </Link>
            )}
          </div>
          <ul className="m-0 grid list-none gap-3 p-0">
            {group.rows.map((row) => (
              <LocationRow
                key={row.location.id}
                row={row}
                today={today}
                readOnly={data.subscription.read_only}
                onStarted={onStarted}
              />
            ))}
          </ul>
        </section>
      ))}

      {role === 'owner' && (
        <div className="flex flex-wrap gap-2">
          <Button
            variant={data.locations.length === 0 ? 'primary' : 'quiet'}
            size="normal"
            onClick={() => setAdding(true)}
            disabled={data.subscription.read_only}
          >
            <Plus aria-hidden="true" size={20} />
            Nowy lokal
          </Button>
          <Button variant="quiet" size="normal" onClick={() => setAddingGroup(true)} disabled={data.subscription.read_only}>
            <Plus aria-hidden="true" size={20} />
            Nowa grupa
          </Button>
        </div>
      )}

      {data.archived.length > 0 && <ArchivedList data={data} />}
      {addingGroup && <NewGroupSheet companyId={companyId} onClose={() => setAddingGroup(false)} />}
      <NewLocationSheet open={adding} onOpenChange={setAdding} data={data} />
    </div>
  )
}

/** What a period that still collects availability waits for, when it is not the employees. */
const WAITS_FOR: Partial<Record<Stage, string>> = {
  arrange: 'Czeka na ułożenie',
  ask: 'Czeka na prośbę o dyspozycje',
  invite: 'Czeka na pracowników',
}

/**
 * The one tag of a row, in the words of the sentence at the top (`overviewSentence`): `status` alone would say "Zbieranie
 * dyspozycji" beside "Komplet.". Nothing while the schedule is being arranged (`RunProgress` says so).
 */
function stateTag(stage: Stage, period: PeriodSummaryOut) {
  if (stage === 'arranging') return null
  if (WAITS_FOR[stage]) return <Tag tone="wait">{WAITS_FOR[stage]}</Tag>
  // `status` alone says "Grafik opublikowany" also when corrections of it wait to be published.
  if (stage === 'publish') {
    return <Tag tone="wait">{period.status === 'published' ? 'Poprawki czekają na publikację' : 'Szkic czeka na publikację'}</Tag>
  }
  return <Tag tone={STATUS_TONE[period.status]}>{PERIOD_STATUS[period.status]}</Tag>
}

function LocationRow({
  row,
  today,
  readOnly,
  onStarted,
}: {
  row: Row
  today: Date
  readOnly: boolean
  onStarted: (runs: GenerationRunOut[]) => void
}) {
  const { location, stage, period, other } = row
  const endedRun = useEndedRun(period)
  const collecting = period?.status === 'collecting'
  const daysLeft = period ? daysUntil(period.deadline, today) : 0
  return (
    <Card
      as="li"
      className={cn(
        'grid gap-4 lg:grid-cols-[minmax(200px,1.3fr)_minmax(180px,1fr)_minmax(200px,1.4fr)_minmax(0,215px)]',
        // The dark edge: the next step here is the manager's.
        waitsForManager(stage) && 'border-l-4 border-l-ink pl-[13px]',
      )}
    >
      <div className="grid content-start gap-1">
        <Link
          to="/kierownik/lokal/$locationId/dyspozycje"
          params={{ locationId: location.id }}
          onClick={() => period && choosePeriod(location.id, period.id)}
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
            <span className="empty:hidden">{stateTag(stage, period)}</span>
            {collecting && (
              <span className={cn('text-sm', daysLeft >= 0 && daysLeft <= 3 ? 'font-semibold' : 'text-ink-muted')}>
                Termin: {shortDay(period.deadline)} ({deadlineWords(period.deadline, today)})
              </span>
            )}
            {stage === 'plan' && <span className="text-sm">Ten grafik już się skończył. Wybierz dni następnego.</span>}
          </>
        ) : stage === 'setup' ? (
          <SetupSteps location={location} />
        ) : (
          <span className="font-semibold">Nie ma jeszcze dat grafiku</span>
        )}
        {other && (
          <span className="text-sm text-ink-muted">
            {/* The published schedule that goes on now, or the dates that come after this one. */}
            Grafik {periodTitle(other.start, other.end)}: {PERIOD_WORDS[other.status]}
          </span>
        )}
      </div>

      <div className="grid content-start gap-1.5 max-lg:empty:hidden">
        {collecting && (
          <>
            <Progress done={period.submitted} total={location.employees} />
            {period.missing.length > 0 && (
              <span className="text-sm">
                <span className="text-ink-muted">Jeszcze nie: </span>
                {namesList(period.missing)}
              </span>
            )}
            {period.late_days > 0 && (
              <span className="text-sm">Zmiany po terminie: {countWords(period.late_days, ['dzień', 'dni', 'dni'])}</span>
            )}
            {stage === 'arrange' &&
              (period.missing.length === 0 ? (
                <span>
                  <b>Komplet.</b> Wszyscy wysłali dyspozycje.
                </span>
              ) : (
                <span className="font-semibold">Termin minął. Możesz układać grafik.</span>
              ))}
          </>
        )}
        {period?.active_run_id && <RunProgress runId={period.active_run_id} locationId={location.id} compact />}
        {endedRun && <RunFailure runId={endedRun} />}
        {stage === 'publish' && (
          <span className="text-sm">
            {period?.status === 'published'
              ? 'Pracownicy widzą na razie wersję bez poprawek.'
              : 'Pracownicy jeszcze nie widzą grafiku.'}
          </span>
        )}
      </div>

      <div className="flex flex-wrap content-start items-start gap-2 empty:hidden lg:grid lg:justify-items-end">
        <NextStep row={row} today={today} readOnly={readOnly} onStarted={onStarted} />
      </div>
    </Card>
  )
}

/** A period's state at the end of a sentence. */
const PERIOD_WORDS: Record<PeriodSummaryOut['status'], string> = {
  collecting: 'zbieranie dyspozycji',
  draft: 'szkic',
  published: 'opublikowany',
}

/**
 * The one thing to do next in this location, decided by its stage; everything else is behind the location's name.
 * Only after the deadline are there two: arranging, and a reminder for those who have not answered.
 */
function NextStep({
  row: { location, stage, period },
  today,
  readOnly,
  onStarted,
}: {
  row: Row
  today: Date
  readOnly: boolean
  onStarted: (runs: GenerationRunOut[]) => void
}) {
  // The location's tabs open on the period this row is about, which need not be the current one.
  const link = {
    params: { locationId: location.id },
    onClick: () => period && choosePeriod(location.id, period.id),
  }
  // A location being set up has its steps listed instead.
  if (stage === 'setup' || stage === 'arranging') return null
  if (stage === 'plan') {
    return (
      <Link to="/kierownik/lokal/$locationId/dyspozycje" {...link} className={buttonLook({ size: 'normal' })}>
        Wybierz dni grafiku
      </Link>
    )
  }
  if (stage === 'publish') {
    return (
      <Link to="/kierownik/lokal/$locationId/grafik" {...link} className={buttonLook({ size: 'normal' })}>
        Sprawdź i opublikuj
      </Link>
    )
  }
  if (stage === 'published') {
    return (
      <Link
        to="/kierownik/lokal/$locationId/grafik"
        {...link}
        className={buttonLook({ variant: 'secondary', size: 'normal' })}
      >
        Zobacz grafik
      </Link>
    )
  }
  if (stage === 'invite') {
    return (
      <Link to="/kierownik/lokal/$locationId/pracownicy" {...link} className={buttonLook({ size: 'normal' })}>
        Zaproś pracowników
      </Link>
    )
  }
  if (!period) return null
  const ready = stage === 'arrange'
  return (
    <>
      {ready && (
        <ArrangeButton targets={[arrangeTarget(location, period, today)]} disabled={readOnly} onStarted={onStarted} />
      )}
      {period.missing.length > 0 && (
        <AskAvailabilityButton
          periodId={period.id}
          missing={period.missing.length}
          asked={period.availability_requested_at !== null}
          secondary={ready}
          disabled={readOnly}
        />
      )}
    </>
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

/** "12 z 18 wpisało" with a square for each person, like boxes ticked on paper. */
export function Progress({ done, total }: { done: number; total: number }) {
  return (
    <div className="grid gap-1.5">
      <span className="font-semibold">
        Dyspozycje wysłało: {done} z {total}
      </span>
      <PeopleSquares done={done} total={total} label="Ile osób wysłało dyspozycje" />
    </div>
  )
}

function ArchivedList({ data }: { data: ManagerOverviewOut }) {
  const { role } = useManager()
  const update = useUpdateLocation()
  const queryClient = useQueryClient()
  return (
    <section className="grid gap-2">
      <SectionTitle>Archiwum</SectionTitle>
      <p className="m-0 text-sm text-ink-muted">
        Dawne grafiki zostają. Nowego grafiku tu nie ułożysz.
      </p>
      <ul className="m-0 grid list-none gap-2 p-0">
        {data.archived.map((location) => (
          <Card as="li" kind="aside" key={location.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-2">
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
          </Card>
        ))}
      </ul>
      {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
    </section>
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
            onChange={setGroupId}
            hint={
              groupId
                ? 'Lokal w grupie używa zasad tej grupy. Wybierz „Bez grupy”, jeśli ma mieć własne zasady.'
                : 'Lokal bez grupy ma własne zasady.'
            }
            options={[
              { value: '', label: 'Bez grupy (własne zasady)' },
              ...data.groups.map((g) => ({ value: g.id, label: g.name })),
            ]}
          />
        )}
        <SelectField<'month' | 'week'>
          label="Grafik układasz na"
          value={period}
          onChange={setPeriod}
          options={[
            { value: 'month', label: 'miesiąc' },
            { value: 'week', label: 'tydzień' },
          ]}
        />
        {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
        <Button type="submit" wide disabled={create.isPending}>
          Dodaj lokal
        </Button>
      </form>
    </Sheet>
  )
}
