import {
  DndContext,
  type DragEndEvent,
  type DragOverEvent,
  DragOverlay,
  type DragStartEvent,
  type Modifier,
  MouseSensor,
  pointerWithin,
  TouchSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  CalendarPlus,
  Clock,
  Download,
  Hand,
  Pin,
  Plus,
  RotateCcw,
  Send,
  ShieldAlert,
  SquarePen,
  Trash2,
} from 'lucide-react'
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from '@tanstack/react-router'

import type {
  CheckOut,
  DropCheckOut,
  GenerationRunOut,
  LocationOut,
  PeriodOut,
  ScoresOut,
  ShiftFitOut,
  VersionOut,
  VersionShiftOut,
  VersionSummaryOut,
} from '../../api/generated/model'
import {
  getLocationPeriodsQueryKey,
  getScheduleVersionQueryKey,
  getScheduleCsvUrl,
  getScheduleXlsxUrl,
  useAddScheduleSeat,
  useChangeAssignments,
  useCheckScheduleChanges,
  useDeleteScheduleVersion,
  useEmployeeFit,
  useLocationPeriods,
  usePinShift,
  usePublishSchedule,
  useRestoreVersion,
  useScheduleVersion,
  useShiftDropChecks,
  useStartCorrecting,
} from '../../api/generated/scheduling/scheduling'
import { useLocationDetail } from '../../api/generated/tenancy/tenancy'
import { ABOVE_BOTTOM_BAR } from '../../components/ui/bottom-bar'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { ConfirmSheet } from '../../components/ui/confirm'
import { Disclosure } from '../../components/ui/disclosure'
import { Section, Tag } from '../../components/ui/field'
import { Select, SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { EmptyState, ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, isOutdated, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { StateIcon } from '../availability/StateIcon'
import { dayAndMonth, parseDate, shortTime, weekdayIndex, weekdayShort } from '../../lib/dates'
import { dragWords } from '../../lib/drag-words'
import { useChatPeriod } from './assistant-drawer'
import { ArrangeButton, RunFailure, RunProgress } from './ArrangeSchedule'
import { FlexBroken, FlexButton, FlexNotice } from './ArrangeWithFlex'
import { useManager } from './ManagerContext'
import { noteRuns, pickPeriod, useChosenPeriod, useEndedRun } from './periods'
import { ClashQuestion } from './ClashQuestion'
import { DayStrip } from './DayStrip'
import { firstDay, nextHole, type StripDay } from './day-strip'
import { type DropCheck, dropWords, isDropTarget } from './drop-preview'
import { AddShiftSheet } from './OwnHours'
import { buildGrid, type GridColumn, isOwnShift, OWN_HOURS_COLUMN, percent, swapChanges } from './schedule-grid'
import { ShiftSheet } from './ShiftSheet'
import { CAN_RESTORE, deletionId, useUndo } from './undo'
import { verdict } from './verdict'
import { addedShift, countWords, daysUntil, people, PERIOD_STATUS, periodTitle, shifts as shiftsWord, shortDay } from './words'

const VERSION_STATUS: Record<VersionOut['status'], string> = {
  draft: 'Szkic',
  published: 'Opublikowany',
  superseded: 'Starsza wersja',
}

/** "Usuń grafik" on a schedule people already worked by: only the shifts that had started are left of it. */
const isDeleted = (status: VersionOut['status'], period: PeriodOut) =>
  status === 'published' && period.status !== 'published'

const versionStatus = (status: VersionOut['status'], period: PeriodOut) =>
  isDeleted(status, period) ? 'Usunięty' : VERSION_STATUS[status]

/** A list in the card at the top; its options say what it is about, so the label is only for screen readers. */
const PICKER = 'max-w-full max-sm:flex-1'

/** "Grafik" of one location: arrange it, look at the result with its scores, correct it and publish it. */
export function ScheduleScreen({
  locationId,
  periodId,
  today = new Date(),
}: {
  locationId: string
  /** The period a link is about (a push notification), until the manager picks another one. */
  periodId?: string
  today?: Date
}) {
  const periods = useLocationPeriods(locationId)
  const [chosen, setChosen] = useChosenPeriod(locationId)
  const [linked, setLinked] = useState(periodId)

  if (periods.isPending) return <Loading>Wczytuję okresy grafiku…</Loading>
  if (failedToRead(periods)) {
    return (
      <ErrorState onRetry={() => void periods.refetch()}>
        {errorMessage(periods.error, 'Nie udało się wczytać okresów grafiku. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const list = periods.data.data as PeriodOut[]
  const period = list.find((p) => p.id === linked) ?? list.find((p) => p.id === chosen) ?? pickPeriod(list, today)
  if (!period) {
    return (
      <EmptyState title="Nie ma jeszcze okresu grafiku">
        <p className="m-0">Najpierw ustal daty grafiku i termin dyspozycji w zakładce „Dyspozycje”.</p>
        <Link
          to="/kierownik/lokal/$locationId/dyspozycje"
          params={{ locationId }}
          className="inline-flex min-h-(--touch) items-center gap-2 font-semibold text-accent underline underline-offset-4"
        >
          <CalendarPlus aria-hidden="true" size={20} />
          Przejdź do dyspozycji
        </Link>
      </EmptyState>
    )
  }

  return (
    <PeriodSchedule
      key={period.id}
      period={period}
      locationId={locationId}
      today={today}
      picker={
        list.length > 1 && (
          <Select
            label="Okres grafiku"
            look="button"
            value={period.id}
            onChange={(id) => {
              setLinked(undefined)
              setChosen(id)
            }}
            className={PICKER}
            options={[...list]
              .sort((a, b) => b.start.localeCompare(a.start))
              .map((p) => ({
                value: p.id,
                label: `${periodTitle(p.start, p.end)} (${PERIOD_STATUS[p.status].toLowerCase()})`,
              }))}
          />
        )
      }
    />
  )
}

/**
 * True after a change of the draft was refused because someone else had just published, deleted or arranged it again.
 * The screen then reads the new version, and the sheet or the grid that asked is gone together with its own message:
 * it would look exactly like a change that was saved. Any later answer from the server ends it.
 */
function useLostChange({ latest_version_id: latest, latest_version_status: status }: PeriodOut): boolean {
  const mutations = useQueryClient().getMutationCache()
  const [refused, setRefused] = useState<string | null>(null)
  const draft = status === 'draft' ? latest : null
  useEffect(
    () =>
      mutations.subscribe((event) => {
        if (event.type !== 'updated' || !['success', 'error'].includes(event.action.type)) return
        const { error, variables } = event.mutation.state
        const versionId = (variables as { versionId?: string } | undefined)?.versionId
        setRefused(isOutdated(error) && versionId === draft ? draft : null)
      }),
    [mutations, draft],
  )
  return refused !== null && refused !== draft
}

/** What the card at the top shows whichever version is on screen. */
// `flex`: "Ułóż z widełkami" once more, for the note under a draft with shifts without a person.
type Head = { period: PeriodOut; picker: ReactNode; arrange: ReactNode; flex?: ReactNode }

/**
 * The card at the top of "Grafik", kept short so that the people are in view without scrolling: which schedule this
 * is and its lists in the first row, what it is worth and what to do with it in the second.
 */
function HeadCard({
  head,
  tags,
  versions,
  actions,
  children,
}: {
  head: Head
  tags?: ReactNode
  versions?: ReactNode
  actions?: ReactNode
  children?: ReactNode
}) {
  return (
    <section className="grid grid-cols-1 gap-3 rounded-md border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h2 className="m-0 text-xl font-extrabold">Grafik {periodTitle(head.period.start, head.period.end)}</h2>
          {tags}
        </div>
        <div className="flex min-w-0 flex-wrap gap-2 empty:hidden max-sm:w-full">
          {head.picker}
          {versions}
        </div>
      </div>
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="grid max-w-[75ch] gap-1 empty:hidden">{children}</div>
        <div className="flex flex-wrap gap-2 pb-[3px] max-sm:w-full sm:ml-auto sm:justify-end">
          {/* On a phone without their icons, so that both fit in one row. */}
          <div className="contents max-sm:[&_button>svg]:hidden">{head.arrange}</div>
          {actions}
        </div>
      </div>
    </section>
  )
}

function PeriodSchedule({
  period,
  locationId,
  today,
  picker,
}: {
  period: PeriodOut
  locationId: string
  today: Date
  picker: ReactNode
}) {
  const { readOnly } = useManager()
  useChatPeriod(period)
  const [viewing, setViewing] = useState<string | null>(null)
  const endedRun = useEndedRun(period)
  const lostChange = useLostChange(period)
  const [, setStarted] = useState(0)
  const onStarted = (runs: GenerationRunOut[]) => {
    noteRuns(runs, [period])
    setStarted((n) => n + 1) // a run that fails at once changes nothing else on this screen
    setViewing(null)
  }
  const versionId = viewing ?? period.latest_version_id
  // Read by the location's layout already, so no extra request.
  const location = useLocationDetail(locationId)
  const locationName = location.data?.status === 200 ? (location.data.data as LocationOut).name : ''
  const target = {
    periodId: period.id,
    locationId,
    locationName,
    missing: period.missing_availability,
    deadlinePassed: daysUntil(period.deadline, today) < 0,
    manualChanges: period.manual_changes,
    hasVersion: period.latest_version_id !== null,
    published: period.status === 'published',
    experiencedShort: period.experienced_short,
  }

  const head: Head = {
    period,
    picker,
    arrange: period.active_run_id ? (
      <RunProgress runId={period.active_run_id} />
    ) : (
      <>
        <ArrangeButton
          targets={[target]}
          disabled={readOnly}
          variant={period.latest_version_id ? 'secondary' : 'primary'}
          onStarted={onStarted}
        />
        {period.latest_version_id && (
          <>
            <ArrangeButton targets={[target]} disabled={readOnly} variant="secondary" different onStarted={onStarted} />
            <FlexButton target={target} disabled={readOnly} onStarted={onStarted} />
          </>
        )}
      </>
    ),
    flex: period.active_run_id ? null : <FlexButton target={target} disabled={readOnly} onStarted={onStarted} />,
  }

  return (
    <div className="grid gap-5">
      {!versionId && (
        <HeadCard head={head} tags={<Tag tone="muted">{PERIOD_STATUS[period.status]}</Tag>}>
          {period.status === 'collecting' && (
            <p className="m-0 text-sm text-ink-muted">
              Dyspozycji nie wysłało jeszcze: {period.missing_availability}.
            </p>
          )}
        </HeadCard>
      )}

      {endedRun && <RunFailure runId={endedRun} />}

      {versionId ? (
        <VersionView
          key={versionId}
          versionId={versionId}
          head={head}
          onShowVersion={(id) => setViewing(id && id !== period.latest_version_id ? id : null)}
        />
      ) : (
        !period.active_run_id && (
          <EmptyState title="Grafik nie jest jeszcze ułożony">
            <p className="m-0">
              Naciśnij „Ułóż grafik”, gdy minie termin dyspozycji albo wszyscy je wyślą.
            </p>
          </EmptyState>
        )
      )}

      {lostChange && (
        // At the bottom of the screen, like the grid's own messages (the assistant's button is in the right corner).
        <p role="alert" className={cn('sticky z-20 m-0 rounded-sm bg-cannot-soft p-3 text-cannot shadow-sheet md:pr-20', ABOVE_BOTTOM_BAR)}>
          Twoja ostatnia zmiana się nie zapisała. W tym czasie ten grafik został opublikowany, usunięty albo ułożony od
          nowa. Widzisz już aktualną wersję.
        </p>
      )}
    </div>
  )
}

function VersionView({
  versionId,
  head,
  onShowVersion,
}: {
  versionId: string
  head: Head
  onShowVersion: (id: string | null) => void
}) {
  const version = useScheduleVersion(versionId)
  const queryClient = useQueryClient()
  if (version.isPending) {
    return (
      <>
        {/* Without the buttons: a window opened from one would close as soon as the schedule is here. */}
        <HeadCard head={{ ...head, arrange: null }} />
        <Loading>Wczytuję grafik…</Loading>
      </>
    )
  }
  if (failedToRead(version)) {
    return (
      <>
        <HeadCard head={head} />
        {/* Another manager may have deleted this version: back to the current one, with the list read again. */}
        <ErrorState
          onRetry={() => {
            onShowVersion(null)
            void queryClient.invalidateQueries()
          }}
        >
          {errorMessage(version.error, 'Nie udało się wczytać grafiku. Spróbuj jeszcze raz.')}
        </ErrorState>
      </>
    )
  }
  const data = version.data.data as VersionOut
  if (isDeleted(data.status, data.period)) {
    // Scores, rules and requests are about a whole schedule: here they would call the days ahead a failure.
    return (
      <div className="grid gap-5">
        <VersionHeader data={data} head={head} onShowVersion={onShowVersion} />
        <ScheduleGrid data={data} />
        <PeopleHours data={data} />
      </div>
    )
  }
  return (
    <div className="grid gap-5">
      <VersionHeader data={data} head={head} onShowVersion={onShowVersion} />
      {data.hard_problems.length > 0 && (
        <div role="alert" className="grid gap-1 rounded-md border border-cannot bg-cannot-soft p-3 text-cannot">
          <span className="font-semibold">
            {data.editable ? 'Tego grafiku nie można opublikować, bo łamie zasady:' : 'Złamane zasady:'}
          </span>
          {data.hard_problems.map((p) => (
            <span key={p}>{p}</span>
          ))}
        </div>
      )}
      {data.accepted_problems.length > 0 && (
        <div className="grid gap-1 rounded-md border-l-4 border-prefer-not bg-prefer-not-soft px-3 py-2">
          <span className="font-semibold">Grafik odbiega od ustawień lokalu. Możesz go tak opublikować:</span>
          {data.accepted_problems.map((p) => (
            <span key={p}>{p}</span>
          ))}
        </div>
      )}
      {data.editable && !data.with_flex && data.scores.holes > 0 && head.flex && (
        <FlexNotice holes={data.scores.holes}>{head.flex}</FlexNotice>
      )}
      {data.editable && <UnpinnedChanges data={data} />}
      {/* Published on this screen: what the grid last said was about the draft. */}
      <ScheduleGrid key={data.status} data={data} />
      <div className="grid gap-6 lg:grid-cols-2">
        <PeopleHours data={data} />
        <div className="grid content-start gap-6">
          <FlexBroken data={data} />
          <UnmetOrders data={data} />
          <div className="grid gap-2">
            <RulesList data={data} />
            <UnmetRequests data={data} />
          </div>
          {data.notes.length > 0 && (
            <section className="grid gap-2">
              <h2 className="m-0 text-lg font-extrabold">Uwagi</h2>
              {data.notes.map((note) => (
                <p key={note} className="m-0 text-sm text-ink-muted">
                  {note}
                </p>
              ))}
            </section>
          )}
        </div>
      </div>
    </div>
  )
}

function VersionHeader({
  data,
  head,
  onShowVersion,
}: {
  data: VersionOut
  head: Head
  onShowVersion: (id: string | null) => void
}) {
  const { readOnly } = useManager()
  const correct = useStartCorrecting()
  const restore = useRestoreVersion()
  const queryClient = useQueryClient()
  const [publishing, setPublishing] = useState(false)
  const newest = data.history[0]
  const isNewest = newest?.id === data.id
  const deleted = isDeleted(data.status, data.period)
  // While a schedule is being arranged only an older version from the history can go.
  const deletable = data.deletes !== 'nothing' && !(data.period.active_run_id && (isNewest || data.status === 'published'))

  return (
    <HeadCard
      head={head}
      tags={
        <>
          <Tag tone={deleted || data.status === 'superseded' ? 'muted' : data.status === 'draft' ? 'warn' : 'accent'}>
            {versionStatus(data.status, data.period)}
          </Tag>
          <span className="text-sm text-ink-muted">
            {/* With more versions the list beside it says which one this is. */}
            {[
              data.history.length === 1 && `Wersja ${data.number}`,
              data.status === 'draft'
                ? 'Pracownicy jeszcze tego nie widzą.'
                : data.status === 'superseded' && (data.restorable ? 'Możesz do niej wrócić.' : 'Tylko do podglądu.'),
            ]
              .filter(Boolean)
              .join('. ')}
          </span>
        </>
      }
      versions={
        data.history.length > 1 && (
          <Select
            label="Wersje"
            look="button"
            value={data.id}
            onChange={onShowVersion}
            className={PICKER}
            options={data.history.map((v) => ({
              value: v.id,
              label: `Wersja ${v.number}: ${versionStatus(v.status, data.period).toLowerCase()}${versionOrigin(v)}`,
            }))}
          />
        )
      }
      actions={
        <>
          {data.restorable && !readOnly && (
            <Button
              variant="secondary"
              size="normal"
              disabled={restore.isPending}
              onClick={() =>
                restore.mutate(
                  { versionId: data.id },
                  {
                    onSuccess: () => {
                      void queryClient.invalidateQueries()
                      onShowVersion(null)
                    },
                  },
                )
              }
            >
              <RotateCcw aria-hidden="true" size={20} />
              Wróć do tej wersji
            </Button>
          )}
          {deletable && !readOnly && (
            <DeleteVersion data={data} current={isNewest} onDeleted={() => onShowVersion(null)} />
          )}
          {data.editable && (
            <Button
              size="normal"
              className="max-sm:order-first max-sm:w-full"
              onClick={() => setPublishing(true)}
              disabled={data.hard_problems.length > 0}
            >
              <Send aria-hidden="true" size={20} />
              Opublikuj
            </Button>
          )}
          {data.status === 'published' && isNewest && !readOnly && (
            <Button
              variant="secondary"
              size="normal"
              className="max-sm:order-first max-sm:w-full"
              disabled={correct.isPending}
              onClick={() =>
                correct.mutate(
                  { versionId: data.id },
                  {
                    onSuccess: () => {
                      void queryClient.invalidateQueries()
                      onShowVersion(null)
                    },
                  },
                )
              }
            >
              <SquarePen aria-hidden="true" size={20} />
              Popraw grafik
            </Button>
          )}
        </>
      }
    >
      {deleted ? (
        <p className="m-0">Zostały zmiany, które już się zaczęły. Resztę usunięto, więc pracownicy jej nie widzą.</p>
      ) : (
        <>
          <p className="m-0 font-semibold">{verdict(data)}</p>
          <Scores scores={data.scores} />
        </>
      )}
      {correct.isError && <InlineError>{errorMessage(correct.error, NETWORK_PROBLEM)}</InlineError>}
      {restore.isError && <InlineError>{errorMessage(restore.error, NETWORK_PROBLEM)}</InlineError>}
      <PublishSheet data={data} open={publishing} onOpenChange={setPublishing} />
    </HeadCard>
  )
}

const madeAt = (iso: string) =>
  new Date(iso).toLocaleString('pl-PL', { day: 'numeric', month: 'numeric', hour: '2-digit', minute: '2-digit' })

/** After the status on the "Wersje" list: a copy made by "Wróć do tej wersji", or a version changed by hand. */
function versionOrigin(v: VersionSummaryOut) {
  if (v.restored_from) return `, jak wersja ${v.restored_from}`
  return v.generated ? '' : ', poprawiona ręcznie'
}

/** What is current once this version is gone: the version just before it, if any. */
function versionBefore(data: VersionOut) {
  return data.history.filter((v) => v.number < data.number).sort((x, y) => y.number - x.number)[0]
}

/** What the bin calls the version on screen: the draft, the schedule people see now, or one they saw before. */
const BIN = {
  draft: { label: 'Usuń szkic', title: 'Usunąć szkic grafiku?', confirm: 'Tak, usuń szkic', done: 'Usunięto szkic grafiku.' },
  published: {
    label: 'Usuń grafik',
    title: 'Usunąć opublikowany grafik?',
    confirm: 'Tak, usuń grafik',
    done: 'Usunięto opublikowany grafik.',
  },
  old: { label: 'Usuń wersję', title: 'Usunąć starszą wersję?', confirm: 'Tak, usuń wersję', done: 'Usunięto starszą wersję grafiku.' },
}

/** The bin: only the version on screen goes. After the current draft or the published schedule the one before it is the
 * draft again (else the period collects availability); an older one just leaves the history. */
function DeleteVersion({ data, current, onDeleted }: { data: VersionOut; current: boolean; onDeleted: () => void }) {
  const undo = useUndo()
  const published = data.status === 'published'
  const words = BIN[published ? 'published' : data.published_at ? 'old' : 'draft']
  const remove = useDeleteScheduleVersion({
    // "Cofnij" also when this version's screen is gone by then.
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), words.done) },
  })
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label={words.label}
        title={words.label}
        className={cn(buttonLook({ variant: 'danger', size: 'normal' }), 'min-w-(--touch) px-2')}
      >
        <Trash2 aria-hidden="true" size={22} />
      </button>
      <ConfirmSheet
        open={open}
        onOpenChange={setOpen}
        title={words.title}
        confirmLabel={words.confirm}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          remove.mutate(
            // `published`: what this screen says, so that a schedule published meanwhile does not go as a draft.
            { versionId: data.id, params: published ? { published: true } : undefined },
            {
              onSuccess: async () => {
                onDeleted()
                // The periods first, so this version's view is gone before its own data is asked for again.
                await queryClient.invalidateQueries({ queryKey: getLocationPeriodsQueryKey(data.location_id) })
                void queryClient.invalidateQueries()
              },
            },
          )
        }
      >
        {published ? (
          <DeletingPublished data={data} />
        ) : current ? (
          <DeletingDraft data={data} />
        ) : (
          <p className="m-0">{`Wersja ${data.number} zniknie z historii. Bieżący grafik zostaje bez zmian.`}</p>
        )}
        <p className="m-0">{CAN_RESTORE}</p>
      </ConfirmSheet>
    </>
  )
}

function DeletingDraft({ data }: { data: VersionOut }) {
  const before = versionBefore(data)
  return (
    <>
      <p className="m-0">
        {!before || isDeleted(before.status, data.period)
          ? 'Szkic zniknie razem z poprawkami, a okres wróci do zbierania dyspozycji.'
          : before.status === 'published'
            ? 'Szkic zniknie razem z poprawkami. Zostaje opublikowany grafik, który widzą pracownicy.'
            : `Szkic zniknie razem z poprawkami. Wróci poprzedni szkic, wersja ${before.number} z ${madeAt(before.created_at)}, z jego poprawkami i przypięciami.`}
      </p>
      <p className="m-0">Obsada dni i zmiany w grafikach innych lokali zostają.</p>
    </>
  )
}

function DeletingPublished({ data }: { data: VersionOut }) {
  const started = data.deletes === 'not_started'
  const newer = data.history[0]?.status === 'draft' ? data.history[0] : undefined
  const before = versionBefore(data)
  return (
    <>
      <p className="m-0">
        {started
          ? 'Znikną zmiany, które się jeszcze nie zaczęły. Pozostałe zostają, bo liczą się z nich godziny.'
          : 'Grafik zniknie razem z poprawkami.'}
      </p>
      <p className="m-0">
        Pracownicy nie zobaczą już usuniętych zmian w „Mój grafik” i dostaną powiadomienie. Oddania i zgłoszone godziny
        tych zmian też znikną.
      </p>
      <p className="m-0">
        {newer
          ? `Zostaje szkic, wersja ${newer.number}.`
          : before && !started
            ? `Wróci wersja ${before.number} z ${madeAt(before.created_at)} jako szkic, którego pracownicy nie widzą.`
            : 'Okres wróci do zbierania dyspozycji.'}{' '}
        Potem możesz ułożyć nowy grafik.
      </p>
    </>
  )
}

/** Manual changes are dropped when the schedule is arranged again, unless pinned: say so and pin them in one go. */
function UnpinnedChanges({ data }: { data: VersionOut }) {
  const pin = usePinShift()
  const queryClient = useQueryClient()
  const [pinning, setPinning] = useState(false)
  const unpinned = data.shifts.filter((s) => s.manual && !s.pinned && s.employee_id)
  if (unpinned.length === 0) return null
  const pinAll = async () => {
    setPinning(true)
    try {
      for (const shift of unpinned) {
        await pin.mutateAsync({ versionId: data.id, shiftId: shift.id, data: { pinned: true } })
      }
    } catch {
      // `pin.isError` says it below; the shifts pinned so far stay pinned.
    } finally {
      setPinning(false)
      void queryClient.invalidateQueries()
    }
  }
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border-l-4 border-prefer-not bg-prefer-not-soft px-3 py-2">
      <p className="m-0">
        Ręczne poprawki bez przypięcia: {unpinned.length}. Znikną, jeśli ułożysz grafik od nowa. Przypięte zostaną na
        miejscu.
      </p>
      <Button variant="secondary" size="normal" disabled={pinning} onClick={() => void pinAll()}>
        <Pin aria-hidden="true" size={20} />
        {pinning ? 'Przypinam…' : `Przypnij poprawki (${unpinned.length})`}
      </Button>
      {pin.isError && <InlineError>{errorMessage(pin.error, NETWORK_PROBLEM)}</InlineError>}
    </div>
  )
}

function PublishSheet({ data, open, onOpenChange }: { data: VersionOut; open: boolean; onOpenChange: (o: boolean) => void }) {
  const publish = usePublishSchedule()
  const queryClient = useQueryClient()
  const holes = data.scores.holes
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Opublikować grafik?">
      <div className="grid gap-4">
        <p className="m-0">
          Pracownicy od razu zobaczą swoje zmiany w „Mój grafik”.
          {data.period.published_version_id ? ' Poprzednia wersja zostanie w historii.' : ''}
        </p>
        {data.changed_people.length > 0 && (
          <p className="m-0 rounded-sm border-l-4 border-prefer-not bg-prefer-not-soft px-3 py-2">
            Zmieniasz zmiany tych osób: {data.changed_people.join(', ')}. Dostaną powiadomienie, ale
            powiedz im też sam, bo mogły już coś zaplanować.
          </p>
        )}
        {data.not_joined.length > 0 && (
          <p className="m-0 rounded-sm border-l-4 border-prefer-not bg-prefer-not-soft px-3 py-2">
            Bez przyjętego zaproszenia: {data.not_joined.join(', ')}.{' '}
            {data.not_joined.length === 1
              ? 'Ta osoba zobaczy grafik dopiero, gdy się zaloguje, więc powiedz jej o zmianach.'
              : 'Te osoby zobaczą grafik dopiero, gdy się zalogują, więc powiedz im o zmianach.'}
          </p>
        )}
        {holes > 0 && (
          <p className="m-0 rounded-sm border-l-4 border-cannot bg-cannot-soft px-3 py-2">
            W grafiku są dziury: {shiftsWord(holes)} bez obsady. Możesz go opublikować i obsadzić te zmiany później.
          </p>
        )}
        {publish.isError && <InlineError>{errorMessage(publish.error, NETWORK_PROBLEM)}</InlineError>}
        <Button
          wide
          disabled={publish.isPending}
          onClick={() =>
            publish.mutate(
              { versionId: data.id },
              {
                onSuccess: () => {
                  void queryClient.invalidateQueries()
                  onOpenChange(false)
                },
              },
            )
          }
        >
          {publish.isPending ? 'Publikuję…' : holes > 0 ? 'Opublikuj mimo braków' : 'Opublikuj grafik'}
        </Button>
      </div>
    </Sheet>
  )
}

/** The three numbers: unfilled shifts, manager's rules, employees' requests. An incomplete schedule never looks good. */
function Scores({ scores }: { scores: ScoresOut }) {
  const incomplete = scores.holes > 0
  const rest = incomplete ? 'text-ink-muted' : 'text-ink'
  return (
    <section aria-label="Ocena grafiku">
      <dl className="m-0 flex flex-wrap gap-x-5 gap-y-0.5 text-sm">
        <Score label="Zmiany bez obsady" className={incomplete ? 'text-cannot' : 'text-ink'}>
          {incomplete && <AlertTriangle aria-hidden="true" size={16} className="shrink-0 self-center" />}
          {scores.holes} z {scores.slots}
        </Score>
        <Score label="Zasady kierownika" className={rest}>
          {percent(scores.manager_rules)}
        </Score>
        <Score label="Prośby pracowników" className={rest}>
          {percent(scores.employee_requests)}
        </Score>
      </dl>
    </section>
  )
}

function Score({ label, className, children }: { label: string; className: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <dt className="text-ink-muted">{label}</dt>
      <dd className={cn('m-0 flex items-baseline gap-1 text-base font-extrabold', className)}>{children}</dd>
    </div>
  )
}

// ----------------------------------------------------------------------------------------------- the grid

type Change = { shift_id: string; employee_id: string | null }
/** A change that breaks a hard rule, waiting for the manager's "save anyway". */
type Override = { changes: Change[]; problems: string[]; done: string }

const DAY_WIDTH_REM = 7.5
/** The narrowest column that still shows a first name and the beginning of a surname. */
const COLUMN_WIDTH_REM = 8.5

/** "+" in an empty cell of the grid. */
const PLUS =
  'flex min-h-(--touch) w-full cursor-pointer items-center justify-center rounded-sm border-2 border-dashed ' +
  'border-control text-ink-muted hover:border-accent hover:text-accent disabled:opacity-50'

const columnName = (column: GridColumn) =>
  [column.shiftTypeName || 'Zmiana', column.positionName].filter(Boolean).join(' · ')

/** The usual hours of a column; the shifts added by hand have none in common. */
const columnHours = (column: GridColumn) => (column.start ? `${shortTime(column.start)}–${shortTime(column.end)}` : '')

const remPixels = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16

/** The width of an element as it changes (unlimited until it is known). */
function useWidth(): [(element: HTMLElement | null) => (() => void) | undefined, number] {
  const [width, setWidth] = useState(Infinity)
  const ref = useCallback((element: HTMLElement | null) => {
    if (!element) return
    const observer = new ResizeObserver(() => setWidth(element.clientWidth))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  return [ref, width]
}

/** The dragged card is wider than a column, so over the last one it stops at the edge of the window. */
const withinWindow: Modifier = ({ transform, activeNodeRect, overlayNodeRect, windowRect }) => {
  if (!activeNodeRect || !overlayNodeRect || !windowRect) return transform
  const furthest = windowRect.width - overlayNodeRect.width - 8 - activeNodeRect.left
  return { ...transform, x: Math.min(transform.x, furthest) }
}

/** How long the answers for one dragged person are reused; every saved change marks them stale anyway. */
const DROPS_FRESH_MS = 30_000

function ScheduleGrid({ data }: { data: VersionOut }) {
  const { columns, rows } = useMemo(
    () => buildGrid(data.shifts, data.period.start, data.period.end, { ownHours: data.editable }),
    [data],
  )
  const byId = useMemo(() => new Map(data.shifts.map((s) => [s.id, s])), [data])
  const [open, setOpen] = useState<VersionShiftOut | null>(null)
  // The day for which "Dodaj zmianę" is open.
  const [addingOn, setAddingOn] = useState<string | null>(null)
  const [dragging, setDragging] = useState<VersionShiftOut | null>(null)
  const [overId, setOverId] = useState<string | null>(null)
  // Answers for single drops of this drag, used until the answer for all shifts arrives.
  const [singles, setSingles] = useState<Record<string, DropCheck>>({})
  const [message, setMessage] = useState<{ text: string; bad: boolean } | null>(null)
  const [picked, setPicked] = useState('')
  const [override, setOverride] = useState<Override | null>(null)
  // Dropped on a shift while the person works elsewhere at the same time: the question waits for the manager.
  const [question, setQuestion] = useState<{ changes: Change[]; done: string; check: CheckOut } | null>(null)
  const checker = useCheckScheduleChanges()
  // Its own request: the answer about a drop must not be lost when the next drag asks about other shifts.
  const dropChecker = useCheckScheduleChanges()
  const change = useChangeAssignments()
  const addSeat = useAddScheduleSeat()
  const queryClient = useQueryClient()
  // Until a drop is checked, saved and read back, the grid shows the people from before it. A drag started in that
  // second would write them back over the first change, and somebody would lose a shift without a word.
  const reloading = useIsFetching({ queryKey: getScheduleVersionQueryKey(data.id) }) > 0
  const settling = dropChecker.isPending || change.isPending || reloading
  // On a phone the chips fill the screen's width: a swipe that starts on one scrolls the page, and only a finger
  // held still picks the person up. Otherwise scrolling through the month would swap people.
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 8 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 300, tolerance: 8 } }),
  )
  const editable = data.editable
  // A phone shows one day; the strip above it chooses which.
  const days = useMemo<StripDay[]>(
    () => rows.map((row) => ({ date: row.date, holes: Object.values(row.cells).flat().filter((s) => !s.employee_id).length })),
    [rows],
  )
  const [picking, setDay] = useState<string | null>(null)
  const day = picking ?? firstDay(days, data.today, editable)
  const following = nextHole(days, day)
  const top = useRef<HTMLElement>(null)
  // The person whose calendar colours the grid: the one being dragged, else the one picked from the list.
  const personId = dragging?.employee_id ?? picked
  // While dragged, the person leaves their shift, so it does not block other shifts at that time.
  const fit = useEmployeeFit(data.id, personId, dragging ? { moving_shift_id: dragging.id } : undefined, {
    query: { enabled: editable && !!personId },
  })
  const fitByShift = useMemo(
    () => new Map(personId && fit.data ? (fit.data.data as ShiftFitOut[]).map((f) => [f.shift_id, f]) : []),
    [fit.data, personId],
  )
  // A hotel has fourteen columns and more. Below this width nobody could tell the people apart ("Krzy…", "Alek…"), so
  // the grid then scrolls in its own box, where the headings and the days stay in view.
  const minWidth = `calc(${DAY_WIDTH_REM}rem + ${columns.length} * ${COLUMN_WIDTH_REM}rem)`
  const [box, boxWidth] = useWidth()
  const wide = (DAY_WIDTH_REM + columns.length * COLUMN_WIDTH_REM) * remPixels() > boxWidth
  const gridStyle = {
    '--grid-cols': `${DAY_WIDTH_REM}rem repeat(${columns.length}, minmax(0, 1fr))`,
    '--grid-min': wide ? minWidth : '0px',
  } as React.CSSProperties

  // When a drag starts, one request works out every possible drop, so hovering over a shift needs no request.
  const drops = useShiftDropChecks(data.id, dragging?.id ?? '', {
    query: { enabled: !!dragging, staleTime: DROPS_FRESH_MS, retry: false },
  })
  const allDrops = useMemo(
    () => (drops.data ? new Map((drops.data.data as DropCheckOut[]).map((d) => [d.shift_id, d])) : null),
    [drops.data],
  )
  const target = overId ? byId.get(overId) : undefined
  const check: DropCheck = !dragging || !overId ? undefined : (allDrops?.get(overId) ?? singles[`${dragging.id}:${overId}`])

  // Until that answer is here, the shift under the pointer is checked on its own, right away.
  const known = check !== undefined
  useEffect(() => {
    if (!dragging || known || !isDropTarget(dragging, target)) return
    const key = `${dragging.id}:${target.id}`
    checker
      .mutateAsync({ versionId: data.id, data: { changes: swapChanges(dragging, target) } })
      .then((response) => setSingles((s) => ({ ...s, [key]: response.data as CheckOut })))
      .catch(() => setSingles((s) => ({ ...s, [key]: 'failed' })))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dragging, target, known])

  const onDragStart = (event: DragStartEvent) => {
    setMessage(null)
    setQuestion(null)
    setSingles({})
    setOverId(null)
    setDragging(byId.get(String(event.active.id)) ?? null)
  }
  const onDragOver = (event: DragOverEvent) => setOverId(event.over ? String(event.over.id) : null)
  const save = (changes: Change[], done: string, { force = false, removeClashes = false } = {}) =>
    change.mutate(
      { versionId: data.id, data: { changes, force, remove_clashes: removeClashes } },
      {
        onSuccess: () => {
          setMessage({ text: done, bad: false })
          setOverride(null)
          setQuestion(null)
          void queryClient.invalidateQueries()
        },
        onError: (error) => {
          setOverride(null)
          setQuestion(null)
          setMessage({ text: errorMessage(error, NETWORK_PROBLEM), bad: true })
        },
      },
    )
  const onDragEnd = (event: DragEndEvent) => {
    const from = byId.get(String(event.active.id))
    const to = event.over ? byId.get(String(event.over.id)) : undefined
    const known = to && overId === to.id && check && check !== 'failed' ? check : null
    setDragging(null)
    setOverId(null)
    if (!from || !to || from.id === to.id || from.employee_id === to.employee_id) return
    const changes = swapChanges(from, to)
    const done = to.employee_id ? `Zamienione: ${from.employee_name} i ${to.employee_name}.` : `Przeniesiono: ${from.employee_name}.`
    // Another shift at the same time: ask whether to take the person off it. A swap that breaks a hard rule is the
    // manager's call: ask once, then save it as an override.
    const decide = (result: CheckOut) => {
      if (result.clashes.length > 0) setQuestion({ changes, done, check: result })
      else if (result.ok) save(changes, done)
      else if (result.can_force) setOverride({ changes, problems: result.problems, done })
      else setMessage({ text: result.problems[0] ?? 'Tej zmiany nie można zapisać.', bad: true })
    }
    if (known) return decide(known)
    dropChecker.mutate(
      { versionId: data.id, data: { changes } },
      {
        onSuccess: (response) => decide(response.data as CheckOut),
        onError: (error) => setMessage({ text: errorMessage(error, NETWORK_PROBLEM), bad: true }),
      },
    )
  }

  const addPlace = (date: string, column: GridColumn) => {
    if (!column.shiftTypeId) return
    setMessage(null)
    addSeat.mutate(
      { versionId: data.id, data: { date, shift_type_id: column.shiftTypeId, position_id: column.positionId } },
      {
        onSuccess: () => {
          setMessage({ text: 'Dodano miejsce. Wybierz je, żeby wpisać osobę.', bad: false })
          void queryClient.invalidateQueries()
        },
        onError: (error) => setMessage({ text: errorMessage(error, NETWORK_PROBLEM), bad: true }),
      },
    )
  }

  const addShift = (date: string) => {
    setMessage(null)
    setAddingOn(date)
  }

  const empty = data.shifts.length === 0 && (
    <EmptyState title="W tym grafiku nie ma zmian">
      <p className="m-0">
        {editable && 'Dodaj zmiany sam albo ustaw'}
        {!editable && 'Ustaw'} obsadę w ustawieniach lokalu i ułóż grafik jeszcze raz.
      </p>
    </EmptyState>
  )
  if (empty && !editable) return empty

  return (
    <section ref={top} className="grid scroll-mt-2 grid-cols-1 gap-3" aria-label="Grafik">
      {empty}
      {/* On a phone under the day, so that the people come first. */}
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 max-lg:order-1">
        <div className="flex flex-wrap items-end gap-3 max-sm:w-full">
          {editable && (
            <Button variant="secondary" size="normal" className="mb-[3px] max-sm:w-full" onClick={() => addShift(day)}>
              <Plus aria-hidden="true" size={20} />
              Dodaj zmianę
            </Button>
          )}
          {/* The version on screen, a draft too. A plain link, like the CSV in "Godziny". */}
          <a
            href={getScheduleXlsxUrl(data.id)}
            download
            className={cn(buttonLook({ variant: 'secondary', size: 'normal' }), 'mb-[3px] no-underline max-sm:w-full')}
          >
            <Download aria-hidden="true" size={20} />
            Pobierz do Excela
          </a>
          <a
            href={getScheduleCsvUrl(data.id)}
            download
            className={cn(buttonLook({ variant: 'secondary', size: 'normal' }), 'mb-[3px] no-underline max-sm:w-full')}
          >
            <Download aria-hidden="true" size={20} />
            Pobierz CSV
          </a>
          {editable && (
            <SelectField
              label="Pokaż, kiedy ta osoba chce i może pracować"
              value={picked}
              onChange={setPicked}
              className="max-w-sm max-sm:w-full"
              options={[
                { value: '', label: 'Nikt nie jest wybrany' },
                ...data.employees.map((e) => ({ value: e.id, label: e.name })),
              ]}
            />
          )}
        </div>
        <Legend person={!!personId} hours={data.shifts.some((s) => s.changed_from || s.hours_report)} />
      </div>
      <DayStrip
        days={days}
        selected={day}
        onSelect={setDay}
        className={
          // Stays in view while the day scrolls; a phone lying on its side has no room for that.
          'sticky top-0 z-20 -mx-4 bg-paper px-4 pt-[calc(8px+env(safe-area-inset-top))] pb-1 lg:hidden [@media(max-height:500px)]:static'
        }
      />
      <DndContext
        sensors={sensors}
        // What is under the pointer, not under the middle of the dragged card (the card is wider than a cell).
        collisionDetection={pointerWithin}
        onDragStart={onDragStart}
        onDragOver={onDragOver}
        onDragEnd={onDragEnd}
        onDragCancel={() => {
          setDragging(null)
          setOverId(null)
        }}
        accessibility={dragWords((id) => {
          const shift = byId.get(String(id))
          return shift ? `${shift.employee_name || 'bez obsady'}, ${shortDay(shift.date)}, ${shift.start_time}` : ''
        })}
      >
        <div
          ref={box}
          className={cn('rounded-md border border-line bg-surface', wide && 'lg:max-h-[85dvh] lg:overflow-auto')}
          tabIndex={wide ? 0 : undefined}
          style={gridStyle}
        >
          <div
            className={cn(
              'sticky z-20 hidden min-w-(--grid-min) rounded-t-md border-b-2 border-ink bg-surface lg:grid lg:grid-cols-(--grid-cols)',
              wide ? 'top-0' : 'top-[env(safe-area-inset-top)]',
            )}
          >
            <span className="sticky left-0 rounded-tl-md bg-surface px-3 py-2 text-sm font-semibold text-ink-muted">Dzień</span>
            {columns.map((c) => (
              <span key={c.key} className="grid min-w-0 content-start px-2 py-2 wrap-anywhere">
                <span className="font-semibold">{columnName(c)}</span>
                <span className="text-sm text-ink-muted">{columnHours(c) || 'dodane ręcznie'}</span>
              </span>
            ))}
          </div>
          {rows.map((row) => {
            const date = parseDate(row.date)
            const weekend = weekdayIndex(date) >= 5
            return (
              <div
                key={row.date}
                className={cn(
                  'grid gap-3 rounded-md border-grid p-3 sm:max-lg:grid-cols-2 lg:rounded-none lg:min-w-(--grid-min) lg:grid-cols-(--grid-cols) lg:gap-0 lg:border-b lg:p-0 lg:last:rounded-b-md',
                  weekend ? 'lg:bg-paper' : 'bg-surface',
                  row.date !== day && 'max-lg:hidden',
                )}
              >
                <span className="sticky left-0 z-10 bg-inherit px-3 py-2 font-semibold max-lg:hidden">
                  {weekdayShort(date)} {dayAndMonth(date)}
                </span>
                {columns.map((column) => {
                  const cell = row.cells[column.key] ?? []
                  return (
                    <div
                      key={column.key}
                      className={cn('grid min-w-0 content-start gap-1 lg:p-1.5', cell.length === 0 && 'hidden lg:grid')}
                    >
                      {cell.length > 0 && (
                        <span className="text-sm text-ink-muted lg:hidden">
                          {[columnName(column), columnHours(column)].filter(Boolean).join(', ')}
                        </span>
                      )}
                      {cell.length === 0 && editable && column.shiftTypeId && row.date >= data.today && (
                        <button
                          type="button"
                          disabled={addSeat.isPending}
                          onClick={() => addPlace(row.date, column)}
                          aria-label={`Dodaj miejsce: ${column.shiftTypeName} · ${column.positionName}, ${weekdayShort(date)} ${dayAndMonth(date)}`}
                          className={PLUS}
                        >
                          <Plus aria-hidden="true" size={18} />
                        </button>
                      )}
                      {cell.map((shift) => (
                        <ShiftChip
                          key={shift.id}
                          shift={shift}
                          column={column}
                          editable={editable}
                          settling={settling}
                          dragging={dragging}
                          fit={fitByShift.get(shift.id)}
                          onOpen={() => {
                            setMessage(null)
                            setOpen(shift)
                          }}
                        />
                      ))}
                      {/* Also under the shifts of that day, and on days that have passed: somebody came to help. */}
                      {column.key === OWN_HOURS_COLUMN && editable && (
                        <button
                          type="button"
                          onClick={() => addShift(row.date)}
                          aria-label={`Dodaj zmianę w innych godzinach, ${weekdayShort(date)} ${dayAndMonth(date)}`}
                          className={cn(PLUS, 'max-lg:hidden')}
                        >
                          <Plus aria-hidden="true" size={18} />
                        </button>
                      )}
                    </div>
                  )
                })}
              </div>
            )
          })}
          {!days.some((d) => d.date === day && columns.some((c) => rows.find((r) => r.date === day)?.cells[c.key])) && (
            <p className="m-0 p-3 text-ink-muted lg:hidden">Tego dnia nie ma zmian.</p>
          )}
        </div>
        <DragOverlay dropAnimation={null} modifiers={[withinWindow]}>{dragging && <DragCard dragging={dragging} target={target} check={check} />}</DragOverlay>
      </DndContext>
      {following && (
        <Button
          variant="secondary"
          size="normal"
          className="lg:hidden"
          onClick={() => {
            setDay(following)
            top.current?.scrollIntoView?.()
          }}
        >
          <AlertTriangle aria-hidden="true" size={20} />
          Następny dzień bez pełnej obsady
        </Button>
      )}
      {message && (
        // A month is several screens long, so the answer to a tap or a drop stays at the bottom of the screen
        // (on the left: the assistant's button is in the right corner).
        <p
          role="status"
          className={cn(
            'sticky z-20 order-2 m-0 rounded-sm p-3 shadow-sheet md:pr-20',
            ABOVE_BOTTOM_BAR,
            message.bad ? 'bg-cannot-soft text-cannot' : 'bg-accent-soft',
          )}
        >
          {message.text}
        </p>
      )}
      <ShiftSheet
        versionId={data.id}
        locationId={data.location_id}
        shift={open}
        editable={editable}
        published={data.status === 'published'}
        onClose={() => setOpen(null)}
      />
      <AddShiftSheet
        data={data}
        date={addingOn}
        onClose={() => setAddingOn(null)}
        onAdded={(shift) => {
          setAddingOn(null)
          setDay(shift.date)
          setMessage({ text: addedShift(shift), bad: false })
        }}
      />
      <Sheet open={question !== null} onOpenChange={(o) => !o && setQuestion(null)} title="Przenieść tę osobę?">
        {question && (
          <ClashQuestion
            check={question.check}
            busy={change.isPending}
            onMove={(force) =>
              save(
                question.changes,
                `${question.done} ${question.check.clashes.length > 1 ? 'Tamte zmiany są teraz puste.' : 'Tamta zmiana jest teraz pusta.'}`,
                { force, removeClashes: true },
              )
            }
            onCancel={() => setQuestion(null)}
          />
        )}
      </Sheet>
      <Sheet open={override !== null} onOpenChange={(o) => !o && setOverride(null)} title="Zapisać mimo to?">
        {override && (
          <div className="grid gap-4">
            <div className="grid gap-1 rounded-sm border-l-4 border-prefer-not bg-prefer-not-soft px-3 py-2">
              {override.problems.map((problem) => (
                <span key={problem}>{problem}</span>
              ))}
            </div>
            <p className="m-0 text-sm text-ink-muted">
              Decyzja należy do Ciebie. Zmiana zostanie oznaczona i przypięta, więc ponowne układanie jej nie cofnie.
            </p>
            <Button wide disabled={change.isPending} onClick={() => save(override.changes, override.done, { force: true })}>
              {change.isPending ? 'Zapisuję…' : 'Zapisz mimo to'}
            </Button>
            <Button wide variant="secondary" onClick={() => setOverride(null)}>
              Anuluj
            </Button>
          </div>
        )}
      </Sheet>
    </section>
  )
}

/** The card under the pointer: who is dragged, what dropping here does and, as soon as it is known, the result. */
function DragCard({ dragging, target, check }: { dragging: VersionShiftOut; target?: VersionShiftOut; check: DropCheck }) {
  const words = dropWords(dragging, target, check)
  return (
    <div className="grid w-72 gap-1 rounded-sm border-2 border-accent bg-surface px-3 py-2 shadow-sheet">
      <span className="font-semibold">{dragging.employee_name}</span>
      <span className="text-sm text-ink-muted">{words.what}</span>
      <span role="status" className={cn('min-h-[1lh] text-sm', words.bad ? 'text-cannot' : 'text-ink-muted')}>
        {words.verdict}
      </span>
    </div>
  )
}

function ShiftChip({
  shift,
  column,
  editable,
  settling,
  dragging,
  fit,
  onOpen,
}: {
  shift: VersionShiftOut
  column: { start: string; end: string }
  editable: boolean
  /** The last drop is not on screen yet: no new drag for a moment. */
  settling: boolean
  dragging: VersionShiftOut | null
  /** How the picked (or dragged) person fits this shift; absent when nobody is picked or it is not their position. */
  fit?: ShiftFitOut
  onOpen: () => void
}) {
  const canDrag = editable && !settling && !!shift.employee_id
  const draggable = useDraggable({ id: shift.id, disabled: !canDrag })
  const droppable = useDroppable({ id: shift.id, disabled: !editable })
  const hole = !shift.employee_id
  // One column for all the shifts added by hand, so each says its position next to its hours.
  const own = isOwnShift(shift)
  const otherHours = shift.start_time !== column.start || shift.end_time !== column.end
  const bad = shift.problems.length > 0
  const label = hole ? 'Bez obsady' : shift.employee_name
  const describe = [
    label,
    `${shift.start_time}–${shift.end_time}`,
    own ? shift.position_name : '',
    shift.pinned ? 'przypięta' : '',
    shift.manual ? 'zmieniona ręcznie' : '',
    shift.forced ? 'wpisana mimo przeszkód' : '',
    shift.changed_from ? `wcześniej ${shift.changed_from.start_time}–${shift.changed_from.end_time}` : '',
    shift.hours_report ? 'czeka zgłoszenie innych godzin' : '',
    bad ? 'łamie regułę' : '',
    fit ? FIT_WORDS[fit.fit] : '',
  ]
    .filter(Boolean)
    .join(', ')

  const marks = (
    <>
      {(shift.changed_from || shift.hours_report) && (
        <Clock
          aria-hidden="true"
          size={16}
          className={cn('shrink-0', shift.hours_report ? 'text-prefer-not' : 'text-ink-muted')}
        />
      )}
      {shift.forced && <ShieldAlert aria-hidden="true" size={16} className="shrink-0 text-prefer-not" />}
      {shift.manual && !shift.forced && !own && <Hand aria-hidden="true" size={16} className="shrink-0 text-ink-muted" />}
      {shift.pinned && <Pin aria-hidden="true" size={16} className="shrink-0 text-accent" />}
    </>
  )

  return (
    <div ref={droppable.setNodeRef} className="relative min-w-0">
      <button
        ref={draggable.setNodeRef}
        type="button"
        // Without dnd-kit's `attributes`: they call it "draggable" in English and tell to use keys that do nothing here.
        {...(canDrag ? draggable.listeners : {})}
        onClick={onOpen}
        aria-label={describe}
        className={cn(
          'flex min-h-(--touch) w-full cursor-pointer items-center gap-1.5 rounded-sm border-2 px-2 text-left text-base',
          fit
            ? cn(FIT_CLASS[fit.fit], hole && 'border-dashed font-semibold')
            : hole
              ? 'border-dashed border-cannot bg-cannot-soft font-semibold text-cannot'
              : bad
                ? 'border-cannot bg-surface'
                : 'border-control bg-surface hover:border-accent',
          shift.past && !fit && 'opacity-70',
          draggable.isDragging && 'opacity-40',
          droppable.isOver && dragging && 'border-accent ring-3 ring-accent-soft',
          canDrag && 'touch-manipulation select-none [-webkit-touch-callout:none]',
          settling && 'cursor-progress',
        )}
      >
        {fit ? (
          <span className="shrink-0" title={fit.reason}>
            <StateIcon state={fit.fit === 'can' ? 'neutral' : fit.fit} size={18} />
          </span>
        ) : (
          hole && <AlertTriangle aria-hidden="true" size={18} className="shrink-0" />
        )}
        <span className={cn('grid min-w-0 flex-1 leading-tight', otherHours && 'py-1')}>
          <span className="line-clamp-3 wrap-anywhere" title={label}>
            {label}
          </span>
          {/* Under the name: beside it, in a narrow column, no room was left for the name itself. */}
          {otherHours && (
            <span className="text-sm font-normal text-ink-muted wrap-break-word [&>svg]:ml-1.5 [&>svg]:inline">
              {shortTime(shift.start_time)}–{shortTime(shift.end_time)}
              {own && `, ${shift.position_name}`}
              {marks}
            </span>
          )}
        </span>
        {!otherHours && marks}
      </button>
    </div>
  )
}

const FIT_CLASS: Record<ShiftFitOut['fit'], string> = {
  prefer: 'avail-prefer',
  can: 'avail-neutral',
  cannot: 'fit-cannot',
}

const FIT_WORDS: Record<ShiftFitOut['fit'], string> = {
  prefer: 'wybrana osoba chętnie',
  can: 'wybrana osoba może',
  cannot: 'wybrana osoba nie może',
}

function Legend({ person, hours = false }: { person: boolean; hours?: boolean }) {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-5 gap-y-1 p-0 text-sm text-ink-muted">
      {person && (
        <>
          <li className="avail-prefer flex items-center gap-1.5 rounded-sm border px-1.5 font-semibold">
            <StateIcon state="prefer" size={16} /> chętnie
          </li>
          <li className="avail-neutral flex items-center gap-1.5 rounded-sm border px-1.5 font-semibold">
            <StateIcon state="neutral" size={16} /> może
          </li>
          <li className="fit-cannot flex items-center gap-1.5 rounded-sm border px-1.5 font-semibold">
            <StateIcon state="cannot" size={16} /> nie może
          </li>
        </>
      )}
      <li className="flex items-center gap-1.5">
        <AlertTriangle aria-hidden="true" size={16} className="text-cannot" /> bez obsady
      </li>
      <li className="flex items-center gap-1.5">
        <Hand aria-hidden="true" size={16} /> zmienione ręcznie
      </li>
      <li className="flex items-center gap-1.5">
        <Pin aria-hidden="true" size={16} className="text-accent" /> przypięte
      </li>
      <li className="flex items-center gap-1.5">
        <ShieldAlert aria-hidden="true" size={16} className="text-prefer-not" /> wpisane mimo przeszkód
      </li>
      {hours && (
        <li className="flex items-center gap-1.5">
          <Clock aria-hidden="true" size={16} /> inne godziny (w karcie zmiany)
        </li>
      )}
    </ul>
  )
}

// ----------------------------------------------------------------------------------------------- below the grid

const hoursOrDash = (hours: number | null) => (hours === null ? '–' : String(hours).replace('.', ','))

const JOB_TO: Record<number, string> = { 100: 'pełnego etatu', 75: '3/4 etatu', 50: '1/2 etatu' }

const sumOf = (numbers: number[]) => Math.round(numbers.reduce((sum, n) => sum + n, 0) * 100) / 100

/** Each person's hours in this schedule and altogether; who has fewer than their job or target asks for is marked. */
function PeopleHours({ data }: { data: VersionOut }) {
  const underJob = data.employees.filter((e) => e.job_fte && (e.hours_missing ?? 0) > 0).length
  return (
    <Section
      title="Godziny osób w tym grafiku"
      description={
        'Suma to godziny z tego grafiku i z opublikowanych grafików innych lokali w tych samych dniach, także zmienione ' +
        'później (np. nadgodziny). Cel i maksimum są na dni tego grafiku. Etat to 8 godzin za każdy dzień ' +
        'od poniedziałku do piątku, minus 8 za każde święto poza niedzielą (Kodeks pracy, art. 130). Urlop i zwolnienie ' +
        'lekarskie zmniejszają te godziny, ale aplikacja ich nie odejmuje. Jeśli okres rozliczeniowy jest dłuższy niż ' +
        'ten grafik, brakujące godziny można zaplanować później w tym okresie.'
      }
    >
      {underJob > 0 && (
        <Note tone="wait" icon={AlertTriangle}>
          Mniej godzin, niż wynosi etat: {people(underJob)}. Urlopy i zwolnienia odejmij samodzielnie.
        </Note>
      )}
      <div className="overflow-x-auto rounded-md border border-line bg-surface">
        <table aria-label="Godziny osób w tym grafiku" className="w-full border-collapse text-left max-sm:[&_:is(td,th)]:px-1.5">
          <thead>
            <tr className="border-b-2 border-ink">
              <th className="px-3 py-2">Osoba</th>
              <th className="px-3 py-2 text-right">Zmiany</th>
              <th className="px-3 py-2 text-right">Godziny</th>
              <th className="px-3 py-2 text-right">Suma</th>
              <th className="px-3 py-2 text-right">Cel / maks.</th>
            </tr>
          </thead>
          <tbody>
            {data.employees.map((e) => {
              const elsewhere = e.hours_elsewhere ?? 0
              const total = e.hours_total ?? 0
              const missing = e.hours_missing ?? 0
              const over = e.max_hours !== null && total > e.max_hours
              return (
                <tr key={e.id} className="border-b border-grid">
                  <td className="px-3 py-2">
                    {e.name}
                    {e.home_location_name && (
                      <span className="block text-sm text-ink-muted">lokal główny: {e.home_location_name}</span>
                    )}
                    {!e.active && <span className="block text-sm text-ink-muted">wyłączony z grafiku</span>}
                    {missing > 0 && (
                      <span className="block">
                        <Tag tone={e.job_fte ? 'bad' : 'warn'}>
                          <AlertTriangle aria-hidden="true" size={14} className="shrink-0" />
                          brakuje {hoursOrDash(missing)} godz. do {e.job_fte ? JOB_TO[e.job_fte] : 'celu'}
                        </Tag>
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-right tabular-nums">{e.shifts}</td>
                  <td className="px-3 py-2 text-right tabular-nums">
                    {hoursOrDash(e.hours)}
                    {elsewhere > 0 && (
                      <span className="block text-sm text-ink-muted">+{hoursOrDash(elsewhere)} w innych lokalach</span>
                    )}
                  </td>
                  <td className={cn('px-3 py-2 text-right font-semibold tabular-nums', over && 'text-cannot')}>
                    {hoursOrDash(total)}
                    {over && <span className="block text-sm">ponad maks.</span>}
                  </td>
                  <td className="px-3 py-2 text-right text-ink-muted tabular-nums">
                    {hoursOrDash(e.target_hours)} / {hoursOrDash(e.max_hours)}
                  </td>
                </tr>
              )
            })}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-ink font-semibold">
              <th scope="row" className="px-3 py-2">
                Razem
              </th>
              <td className="px-3 py-2 text-right tabular-nums">{sumOf(data.employees.map((e) => e.shifts))}</td>
              <td className="px-3 py-2 text-right tabular-nums">{hoursOrDash(sumOf(data.employees.map((e) => e.hours)))}</td>
              <td className="px-3 py-2 text-right tabular-nums">
                {hoursOrDash(sumOf(data.employees.map((e) => e.hours_total ?? 0)))}
              </td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
    </Section>
  )
}

function RulesList({ data }: { data: VersionOut }) {
  if (data.rules.length === 0) return null
  return (
    <Section title="Jak grafik trzyma się zasad" collapsible status={<RulesStatus rules={data.rules} />}>
      <ul className="m-0 grid list-none gap-1 p-0">
        {data.rules.map((rule) => {
          const kept = rule.hard ? rule.broken === 0 && 'spełniona' : rule.percent !== null && percent(rule.percent)
          const head = (
            <span className="flex flex-1 flex-wrap justify-between gap-x-2 py-1">
              <span className="font-semibold">
                {rule.label}
                {rule.hard && <span className="font-normal text-ink-muted"> (bez wyjątków)</span>}
              </span>
              <span className={cn(rule.broken > 0 ? 'text-prefer-not' : 'text-ink-muted')}>
                {rule.percent === null
                  ? 'nic do oceny'
                  : [kept, rule.broken > 0 && `złamana ${rule.broken}×`].filter(Boolean).join(' · ')}
              </span>
            </span>
          )
          return (
            <li key={rule.code} className="rounded-sm border border-line bg-paper p-2">
              {rule.examples.length > 0 ? (
                <Disclosure summary={head}>
                  <ul className="mt-0 mb-2 grid gap-0.5 pl-5 text-sm text-ink-muted">
                    {rule.examples.map((example) => (
                      <li key={example}>{example}</li>
                    ))}
                  </ul>
                </Disclosure>
              ) : (
                // Nothing to unfold: the same line without a chevron, the label still in line with the others.
                <div className="flex min-h-(--touch) items-center gap-2 px-3.5">
                  <span aria-hidden="true" className="size-6 shrink-0" />
                  {head}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </Section>
  )
}

/** The manager's own orders come first and stay in view: they matter more than any employee's request. */
function UnmetOrders({ data }: { data: VersionOut }) {
  const orders = data.unmet_requests.filter((r) => r.kind === 'instruction')
  if (orders.length === 0) return null
  return (
    <section className="grid gap-2">
      <h2 className="m-0 text-lg font-extrabold">Twoje polecenia, których nie udało się spełnić w całości</h2>
      <ul className="m-0 grid list-none gap-1 p-0">
        {orders.map((r, i) => (
          <li key={`o${i}`} className="rounded-sm border border-prefer-not bg-prefer-not-soft px-3 py-2">
            {r.text}
          </li>
        ))}
      </ul>
    </section>
  )
}

/**
 * What the folded rules heading says. It claims "wszystkie spełnione" only when every rule is at 100 %:
 * a rule can be partly kept without a counted break (a soft hours target), and "nic do oceny" is not "spełniona".
 */
function RulesStatus({ rules }: { rules: VersionOut['rules'] }) {
  const broken = rules.filter((rule) => rule.broken > 0).length
  const partly = rules.filter((rule) => rule.broken === 0 && rule.percent !== null && rule.percent < 100).length
  const warn = [
    broken > 0 && countWords(broken, ['złamana', 'złamane', 'złamanych']),
    partly > 0 && countWords(partly, ['spełniona częściowo', 'spełnione częściowo', 'spełnionych częściowo']),
  ].filter(Boolean)
  if (warn.length > 0) return <span className="font-semibold text-prefer-not">{warn.join(' · ')}</span>
  const all = rules.every((rule) => rule.percent === 100)
  return <span className="text-ink-muted">{all ? 'wszystkie spełnione' : 'żadna nie jest złamana'}</span>
}

function UnmetRequests({ data }: { data: VersionOut }) {
  const scored = data.unmet_requests.filter((r) => r.kind !== 'unscored' && r.kind !== 'instruction')
  const yours = data.unmet_requests.filter((r) => r.kind === 'unscored')
  // The list is cut on the server; the count is not.
  const unmet = Math.max(data.unmet_request_count, scored.length)
  const shown = scored.slice(0, 12)
  return (
    <Section
      title="Niespełnione prośby"
      collapsible
      status={
        <>
          {unmet > 0 && (
            <span className="font-semibold text-prefer-not">{countWords(unmet, ['prośba', 'prośby', 'próśb'])}</span>
          )}
          {unmet > 0 && yours.length > 0 && <span className="text-ink-muted"> · </span>}
          {yours.length > 0 && <span className="text-ink-muted">{yours.length} do Twojej oceny</span>}
          {unmet === 0 && yours.length === 0 && <span className="text-ink-muted">wszystkie spełnione</span>}
        </>
      }
    >
      {unmet === 0 ? (
        <p className="m-0 text-ink-muted">Wszystkie prośby, które umiemy sprawdzić, są spełnione.</p>
      ) : (
        <ul className="m-0 grid list-none gap-1 p-0">
          {shown.map((r, i) => (
            <li key={`${r.employee_name}-${i}`} className="rounded-sm border border-line bg-paper px-3 py-2">
              <span className="font-semibold">{r.employee_name}: </span>
              {r.text}
            </li>
          ))}
        </ul>
      )}
      {unmet > shown.length && (
        <p className="m-0 text-sm text-ink-muted">I jeszcze {unmet - shown.length} innych.</p>
      )}
      {yours.length > 0 && (
        <>
          <h3 className="m-0 mt-2 text-base font-extrabold">Do Twojej oceny</h3>
          <p className="m-0 text-sm text-ink-muted">Tych próśb nie umiemy sprawdzić. Zobacz sam, czy są spełnione.</p>
          <ul className="m-0 grid list-none gap-1 p-0">
            {yours.map((r, i) => (
              <li key={`${r.employee_name}-u${i}`} className="rounded-sm border border-dashed border-line bg-paper px-3 py-2">
                <span className="font-semibold">{r.employee_name}: </span>
                {r.text}
              </li>
            ))}
          </ul>
        </>
      )}
    </Section>
  )
}
