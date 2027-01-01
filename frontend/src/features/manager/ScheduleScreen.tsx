import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { CalendarPlus, Pin } from 'lucide-react'
import { type ReactNode, useEffect, useRef, useState } from 'react'

import type { GenerationRunOut, LocationOut, PeriodOut, VersionOut } from '../../api/generated/model'
import { useLocationPeriods, usePinShift, useScheduleVersion } from '../../api/generated/scheduling/scheduling'
import { useLocationDetail } from '../../api/generated/tenancy/tenancy'
import { ABOVE_BOTTOM_BAR } from '../../components/ui/bottom-bar'
import { Button } from '../../components/ui/button'
import { SectionTitle } from '../../components/ui/heading'
import { Select } from '../../components/ui/select'
import { EmptyState, ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, isOutdated, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { useChatPeriod } from './assistant-drawer'
import { ArrangeButton, RunFailure } from './ArrangeSchedule'
import { FlexBroken, FlexButton, FlexNotice } from './ArrangeWithFlex'
import { useManager } from './ManagerContext'
import { noteRuns, pickPeriod, useChosenPeriod, useEndedRun } from './periods'
import { type Done, DoneSlip } from './PublishSchedule'
import { ArrangeAgain, type Head, type LeadTo, PICKER, ScheduleCard, VersionCard } from './ScheduleCard'
import { type GridHandle, ScheduleGrid } from './ScheduleGrid'
import { openFold } from './schedule-leading'
import { ORDERS_LIST, PeopleHours, REQUESTS_LIST, RULES_LIST, RulesList, UnmetOrders, UnmetRequests } from './ScheduleResults'
import { isOver } from './verdict'
import { isDeleted } from './version-words'
import { CORRECTION_WAITS, correctionWaits, daysUntil, PERIOD_STATUS, periodTitle, STATUS_TONE } from './words'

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
                label: `${periodTitle(p.start, p.end)} (${(correctionWaits(p) ? CORRECTION_WAITS : PERIOD_STATUS[p.status]).toLowerCase()})`,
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
  const [started, setStarted] = useState(0)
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

  // What has just been done, until the slip is closed or another version comes on screen.
  const [done, setDone] = useState<Done | null>(null)
  const working = useRef<HTMLDivElement>(null)
  const head: Head = {
    period,
    picker,
    target,
    onStarted,
    startedHere: started > 0,
    working,
    onEnded: (run) => {
      const version = run.versions.find((v) => v.period_id === period.id)
      if (run.status !== 'failed') setDone({ kind: 'arranged', run, versionId: version?.id ?? period.latest_version_id })
    },
    done: done?.versionId === versionId ? done : null,
    onDone: setDone,
  }

  return (
    <div className="grid gap-5">
      {!versionId && (
        <ScheduleCard
          head={head}
          tag={{ words: PERIOD_STATUS[period.status], tone: STATUS_TONE[period.status] }}
          slip={head.done && <DoneSlip done={head.done} onClose={() => setDone(null)} />}
        >
          {!period.active_run_id && (
            <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 pb-[3px]">
              {period.status === 'collecting' && (
                <p className="m-0 text-sm text-ink-muted">
                  Dyspozycji nie wysłało jeszcze: {period.missing_availability}.
                </p>
              )}
              <ArrangeButton targets={[target]} disabled={readOnly} onStarted={onStarted} returnFocus={working} />
            </div>
          )}
        </ScheduleCard>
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
        // At the bottom of the screen, like the grid's own messages.
        <Note tone="error" role="alert" className={cn('sticky z-20 shadow-sheet', ABOVE_BOTTOM_BAR)}>
          Twoja ostatnia zmiana się nie zapisała. W tym czasie ten grafik został opublikowany, usunięty albo ułożony od
          nowa. Widzisz już aktualną wersję.
        </Note>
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
  const { readOnly } = useManager()
  const grid = useRef<GridHandle>(null)
  if (version.isPending) {
    return (
      <>
        {/* Without the buttons: a window opened from one would close as soon as the schedule is here. */}
        <ScheduleCard head={head} />
        <Loading>Wczytuję grafik…</Loading>
      </>
    )
  }
  if (failedToRead(version)) {
    return (
      <>
        <ScheduleCard head={head}>{!head.period.active_run_id && <ArrangeAgain head={head} />}</ScheduleCard>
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
        <VersionCard data={data} head={head} onShowVersion={onShowVersion} onLead={() => {}} />
        <ScheduleGrid data={data} />
        <PeopleHours data={data} />
      </div>
    )
  }
  const lists: Record<Exclude<LeadTo, 'holes'>, string> = { rules: RULES_LIST, orders: ORDERS_LIST, requests: REQUESTS_LIST }
  const onLead = (to: LeadTo) => (to === 'holes' ? grid.current?.showHole() : openFold(lists[to]))
  const show: GridHandle['show'] = (lead, from) => grid.current?.show(lead, from)
  return (
    <div className="grid gap-5">
      <VersionCard data={data} head={head} onShowVersion={onShowVersion} onLead={onLead} />
      {data.hard_problems.length > 0 && (
        <Note tone="error" role="alert">
          <p className="m-0 font-semibold">
            {data.editable ? 'Tego grafiku nie można opublikować, bo łamie zasady:' : 'Złamane zasady:'}
          </p>
          {data.hard_problems.map((p) => (
            <p key={p} className="m-0">{p}</p>
          ))}
        </Note>
      )}
      {/* On a phone these notes stand under the day, so that the people come first. */}
      {data.accepted_problems.length > 0 && (
        <Note tone="warn" className="max-lg:order-1">
          <p className="m-0 font-semibold">Grafik odbiega od ustawień lokalu. Możesz go tak opublikować:</p>
          {data.accepted_problems.map((p) => (
            <p key={p} className="m-0">{p}</p>
          ))}
        </Note>
      )}
      {data.editable && !isOver(data) && !data.with_flex && data.scores.holes > 0 && !head.period.active_run_id && (
        <FlexNotice holes={data.scores.holes}>
          <FlexButton target={head.target} disabled={readOnly} onStarted={head.onStarted} returnFocus={head.working} />
        </FlexNotice>
      )}
      {data.editable && <UnpinnedChanges data={data} />}
      {/* Published on this screen: what the grid last said was about the draft. */}
      <ScheduleGrid key={data.status} ref={grid} data={data} />
      <div className="grid gap-6 max-lg:order-1 lg:grid-cols-2">
        <PeopleHours data={data} />
        <div className="grid content-start gap-6">
          <FlexBroken data={data} />
          <UnmetOrders data={data} onShow={show} />
          <div className="grid gap-2">
            <RulesList data={data} onShow={show} />
            <UnmetRequests data={data} onShow={show} />
          </div>
          {data.notes.length > 0 && (
            <section className="grid gap-2">
              <SectionTitle>Uwagi</SectionTitle>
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
    <div className="grid gap-2 max-lg:order-1">
      <Note
        tone="warn"
        action={
          <Button variant="secondary" size="normal" disabled={pinning} onClick={() => void pinAll()}>
            <Pin aria-hidden="true" size={20} />
            {pinning ? 'Przypinam…' : `Przypnij poprawki (${unpinned.length})`}
          </Button>
        }
      >
        Ręczne poprawki bez przypięcia: {unpinned.length}. Znikną, jeśli ułożysz grafik od nowa. Przypięte zostaną na
        miejscu.
      </Note>
      {pin.isError && <InlineError>{errorMessage(pin.error, NETWORK_PROBLEM)}</InlineError>}
    </div>
  )
}
