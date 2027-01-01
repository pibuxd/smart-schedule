import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { MessageCircle, Wand2 } from 'lucide-react'
import { type RefObject, useEffect, useState } from 'react'

import type { ExperiencedShortOut, GenerationRunOut, RunFactsOut } from '../../api/generated/model'
import { useCancelGenerationRun, useGenerateSchedule, useGenerationRun } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { MarkSquares } from '../../components/ui/squares'
import { InlineError, Note } from '../../components/ui/status'
import { errorMessage, errorStatus, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { useAssistantDrawer } from './assistant-drawer'
import { useManager } from './ManagerContext'
import { countWords, people, shifts, shortDay } from './words'

/** One location's period, as the "Ułóż grafik" sheet needs it. */
export type ArrangeTarget = {
  periodId: string
  locationId: string
  locationName: string
  // People without availability yet (they count as "obojętnie").
  missing: number
  deadlinePassed: boolean
  // Manual changes in the newest version that arranging again drops (pins stay).
  manualChanges: number
  hasVersion: boolean
  // A published period: its agreements are closed, so the chat cannot arrange it (only the buttons can).
  published?: boolean
  // Positions where one shift needs more experienced people than the location has.
  experiencedShort: ExperiencedShortOut[]
}

/**
 * "Ułóż grafik" (one location) or "Ułóż dla wszystkich" (each location arranged on its own). A deliberate action of
 * the manager: the sheet says who has not answered yet, that it is early when the deadline has not passed, and that
 * unpinned manual changes will be dropped. Nothing is ever arranged by itself. The ways to arrange a period that has a
 * schedule already are in `useArrangeWays`.
 */
export function ArrangeButton({
  targets,
  label,
  variant = 'primary',
  disabled,
  onStarted,
  returnFocus,
}: {
  targets: ArrangeTarget[]
  label?: string
  variant?: 'primary' | 'secondary'
  disabled?: boolean
  onStarted?: (runs: GenerationRunOut[]) => void
  /** What gets the focus once it has started, when this button goes away then. */
  returnFocus?: RefObject<HTMLElement | null>
}) {
  const [open, setOpen] = useState(false)
  if (targets.length === 0) return null
  const again = targets.length === 1 && targets[0].hasVersion
  return (
    <>
      <Button variant={variant} size="normal" onClick={() => setOpen(true)} disabled={disabled}>
        <Wand2 aria-hidden="true" size={20} />
        {label ?? (again ? 'Ułóż od nowa' : 'Ułóż grafik')}
      </Button>
      <ArrangeSheet open={open} onOpenChange={setOpen} targets={targets} onStarted={onStarted} returnFocus={returnFocus} />
    </>
  )
}

/**
 * `different` is "Ułóż inaczej": a new schedule that gives about every third shift to someone else than each earlier
 * version did (docs/plan.md section 36).
 */
export function ArrangeSheet({
  open,
  onOpenChange,
  targets,
  different = false,
  onStarted,
  returnFocus,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  targets: ArrangeTarget[]
  different?: boolean
  onStarted?: (runs: GenerationRunOut[]) => void
  returnFocus?: RefObject<HTMLElement | null>
}) {
  const generate = useGenerateSchedule()
  const queryClient = useQueryClient()
  const chat = useAssistantDrawer()
  const one = targets.length === 1
  const early = targets.filter((t) => !t.deadlinePassed && t.missing > 0)
  const missing = targets.filter((t) => t.missing > 0)
  const manual = targets.filter((t) => t.manualChanges > 0)
  const short = targets.filter((t) => t.experiencedShort.length > 0)

  const start = () =>
    generate.mutate(
      { data: { period_ids: targets.map((t) => t.periodId), ...(different ? { different: true } : {}) } },
      {
        onSuccess: (response) => {
          void queryClient.invalidateQueries()
          onStarted?.(response.data as GenerationRunOut[])
          onOpenChange(false)
        },
      },
    )

  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      returnFocus={returnFocus}
      title={
        different
          ? 'Ułożyć inny grafik?'
          : one
            ? targets[0].locationName
              ? `Ułożyć grafik dla lokalu ${targets[0].locationName}?`
              : 'Ułożyć grafik?'
            : `Ułożyć grafik dla ${targets.length} lokali?`
      }
      description={one ? 'Trwa do pół minuty.' : 'Każdy lokal trwa do pół minuty.'}
    >
      <div className="grid gap-4">
        {different && (
          <p className="m-0">
            Co trzecia zmiana dostanie inną osobę niż we wcześniejszych wersjach, o ile się da. Zmian bez obsady nie
            przybędzie, ale zasady i prośby mogą wyjść trochę słabiej.
          </p>
        )}
        {early.length > 0 && (
          <Note tone="warn">
            {one
              ? `Termin dyspozycji jeszcze nie minął. Czekasz jeszcze na: ${people(early[0].missing)}.`
              : `W ${early.length} lokalach termin jeszcze nie minął, a nie wszyscy wpisali dyspozycje.`}{' '}
            Możesz ułożyć grafik już teraz, a potem jeszcze raz.
          </Note>
        )}
        {missing.length > 0 && early.length === 0 && (
          <p className="m-0">
            Dyspozycji nie wysłali:{' '}
            {missing.map((t) => (one ? people(t.missing) : `${t.locationName} (${people(t.missing)})`)).join(', ')}.
            Przyjmiemy, że mogą pracować każdego dnia.
          </p>
        )}
        {manual.length > 0 && (
          <Note tone="error">
            Stracisz ręczne poprawki bez przypięcia:{' '}
            {manual.map((t) => (one ? t.manualChanges : `${t.locationName}: ${t.manualChanges}`)).join(', ')}.
          </Note>
        )}
        {short.length > 0 && (
          <Note tone="warn">
            <p className="m-0 font-semibold">Masz za mało doświadczonych osób.</p>
            <ul className="m-0 grid gap-1 pl-5">
              {short.flatMap((t) =>
                t.experiencedShort.map((row) => (
                  <li key={`${t.periodId}-${row.position_id}`}>
                    {one ? '' : `${t.locationName}, `}
                    {row.position_name}: zmiana {row.shift_name} ({shortDay(row.day)}) potrzebuje {row.needed}, a w tym lokalu {row.available === 0 ? 'nie masz żadnej' : `masz ${row.available}`}.
                  </li>
                )),
              )}
            </ul>
            <p className="m-0">
              Te miejsca w grafiku zostaną wolne. Możesz najpierw zmienić stopień w „Pracownicy” albo obsadę w
              „Ustawienia lokalu”.
            </p>
          </Note>
        )}
        {targets.some((t) => t.hasVersion) && (
          <p className="m-0">Przypięte zmiany, osoby wpisane mimo przeszkód i minione dni zostaną bez zmian.</p>
        )}
        <p className="m-0 text-sm text-ink-muted">
          Dostaniesz szkic do poprawek. Pracownicy zobaczą grafik dopiero, gdy go opublikujesz.
          {different &&
            ` Gdy nowy będzie gorszy, usuń go („Więcej”, „Usuń szkic”), a wróci obecny${manual.length > 0 ? ' razem z poprawkami' : ''}.`}
        </p>
        {generate.isError && <InlineError>{errorMessage(generate.error, NETWORK_PROBLEM)}</InlineError>}
        <Button wide onClick={start} disabled={generate.isPending}>
          {generate.isPending
            ? 'Zaczynam…'
            : different
              ? 'Ułóż inny grafik'
              : one
                ? 'Ułóż grafik'
                : `Ułóż dla ${targets.length} lokali`}
        </Button>
        {different && one && chat && !targets[0].published && (
          <Button
            variant="quiet"
            size="normal"
            onClick={() => {
              onOpenChange(false)
              chat.openChat({
                locationId: targets[0].locationId,
                periodId: targets[0].periodId,
                text: 'Ułóż inny grafik, żeby ',
              })
            }}
          >
            <MessageCircle aria-hidden="true" size={20} />
            Napisz asystentowi, co ma być inaczej
          </Button>
        )}
      </div>
    </Sheet>
  )
}

const POLL_MS = 1500

const ENDED = ['succeeded', 'failed', 'cancelled']

/** A generation run, read again and again until it ends. */
const useRunUntilEnd = (runId: string) =>
  useGenerationRun(runId, {
    query: {
      refetchInterval: (query) => {
        const data = query.state.data?.data as GenerationRunOut | undefined
        return data && ENDED.includes(data.status) ? false : POLL_MS
      },
    },
  })

function Failure({ error }: { error: string }) {
  return (
    <Note tone="error" role="alert">
      <p className="m-0 font-semibold">Nie udało się ułożyć grafiku.</p>
      {error.split('\n').map((line) => (
        <p key={line} className="m-0">{line}</p>
      ))}
    </Note>
  )
}

/** Why the last arranging gave no schedule, for as long as nothing newer was arranged (`useEndedRun`). */
export function RunFailure({ runId }: { runId: string }) {
  const data = useRunUntilEnd(runId).data?.data as GenerationRunOut | undefined
  return data?.status === 'failed' ? <Failure error={data.error} /> : null
}

// Arranging usually takes under half a minute; after this long the screen says so instead of waiting silently.
const SLOW_RUN_MS = 2 * 60 * 1000

/** The time now, read again every `every` milliseconds while `on`. */
function useNow(on: boolean, every: number): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!on) return
    const timer = window.setInterval(() => setNow(Date.now()), every)
    return () => window.clearInterval(timer)
  }, [on, every])
  return now
}

/** "0:12" since the work started. Not progress: nobody knows how much is left. */
function RunClock({ since }: { since: string }) {
  const [seen] = useState(() => Date.now())
  const now = useNow(true, 1000)
  // A computer whose clock is behind the server's counts from the moment it saw the work going on.
  const seconds = Math.max(0, Math.floor((now - Math.min(seen, new Date(since).getTime())) / 1000))
  return (
    <span role="timer" aria-label="Czas układania" className="text-lg font-semibold tabular-nums">
      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
    </span>
  )
}

/** What is being arranged, in three numbers counted by the server. */
function RunFacts({ facts }: { facts: RunFactsOut }) {
  return (
    <ul className="m-0 flex list-none flex-wrap gap-x-7 gap-y-1 p-0">
      {[
        `${shifts(facts.shifts)} do obsadzenia`,
        `${people(facts.people)}, z dyspozycjami: ${facts.answered}`,
        `${countWords(facts.rules, ['zasada', 'zasady', 'zasad'])} lokalu`,
      ].map((fact) => (
        <li key={fact} className="flex items-center gap-2">
          <span aria-hidden="true" className="size-3.5 shrink-0 rounded-[20%] bg-ink" />
          {fact}
        </li>
      ))}
    </ul>
  )
}

/**
 * How a generation is going, with "Anuluj"; polls until it ends, then refreshes the screen's data and calls `onEnded`.
 * In the card above the schedule it also says what is being arranged and for how long; `compact` is one line for a row
 * of a list and for the chat.
 */
export function RunProgress({
  runId,
  locationId,
  compact,
  onEnded,
}: {
  runId: string
  locationId?: string
  compact?: boolean
  onEnded?: (run: GenerationRunOut) => void
}) {
  const queryClient = useQueryClient()
  const { readOnly } = useManager()
  const cancel = useCancelGenerationRun()
  const run = useRunUntilEnd(runId)
  const data = run.data?.data as GenerationRunOut | undefined
  const finished = data !== undefined && ENDED.includes(data.status)
  const now = useNow(data !== undefined && !finished, 5000)
  const slow = data !== undefined && !finished && now - new Date(data.created_at).getTime() > SLOW_RUN_MS
  useEffect(() => {
    if (!finished) return
    void queryClient.invalidateQueries({ predicate: (q) => !String(q.queryKey[0]).includes('generation-runs') })
    onEnded?.(data)
    // Once, when it ends: the data of a run that is over does not change any more.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [finished, queryClient])

  // One failed read in between does not mean that arranging failed: the progress and "Anuluj" stay, the next read tells.
  if (failedToRead(run)) return <InlineError>{errorMessage(run.error, 'Nie udało się sprawdzić, czy grafik jest już ułożony.')}</InlineError>
  if (!data || data.status === 'queued' || data.status === 'running') {
    // A 409 means the run ended a moment ago: the next poll shows its result, so it is not an error to show.
    const cancelFailed = cancel.isError && errorStatus(cancel.error) !== 409
    const running = data?.status === 'running'
    return (
      <div className={cn('grid', compact ? 'justify-items-start gap-1' : 'gap-3')}>
        <div className={cn('flex flex-wrap items-center gap-y-1', compact ? 'gap-x-3' : 'gap-x-4')}>
          <p role="status" className={cn('m-0 flex items-center text-ink', compact ? 'gap-2 font-semibold' : 'gap-3 text-lg font-extrabold')}>
            <MarkSquares working large={!compact} />
            {cancel.isPending ? 'Anuluję…' : running ? 'Układam grafik…' : 'Grafik czeka w kolejce…'}
          </p>
          {!compact && running && data.started_at && <RunClock since={data.started_at} />}
          {!compact && !cancel.isPending && !slow && (
            <span className="text-ink-muted">{data?.flex ? 'Zwykle trwa to do minuty.' : 'Zwykle trwa to do pół minuty.'}</span>
          )}
          {!readOnly && (
            <Button
              variant="quiet"
              size="normal"
              className={cn(!compact && 'sm:ml-auto')}
              disabled={cancel.isPending || cancel.isSuccess}
              onClick={() =>
                cancel.mutate({ runId }, { onSettled: () => void queryClient.invalidateQueries() })
              }
            >
              Anuluj
            </Button>
          )}
        </div>
        {!compact && data?.facts && <RunFacts facts={data.facts} />}
        {slow && !cancel.isPending && (
          <p className="m-0 text-sm text-ink-muted">
            Trwa dłużej niż zwykle. Możesz poczekać albo nacisnąć „Anuluj” i spróbować za chwilę.
          </p>
        )}
        {cancelFailed && <InlineError>{errorMessage(cancel.error, NETWORK_PROBLEM)}</InlineError>}
        {!compact && (
          <Note className="bg-paper">
            Możesz przejść na inny ekran. Gotowy szkic będzie czekał tutaj i na liście „Lokale”.
          </Note>
        )}
      </div>
    )
  }
  if (data.status === 'cancelled') {
    return (
      <p role="status" className="m-0 font-semibold">
        Anulowane. Nic się nie zmieniło.
      </p>
    )
  }
  if (data.status === 'failed') return <Failure error={data.error} />
  const version = data.versions[0]
  return (
    <p role="status" className="m-0 font-semibold">
      Grafik ułożony
      {version &&
        (version.scores.holes > 0 ? `, ale bez obsady: ${shifts(version.scores.holes)}.` : '.')}{' '}
      {locationId && (
        <Link
          to="/kierownik/lokal/$locationId/grafik"
          params={{ locationId }}
          className="text-accent underline underline-offset-4"
        >
          Zobacz szkic
        </Link>
      )}
    </p>
  )
}
