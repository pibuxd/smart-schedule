import { Link, useBlocker } from '@tanstack/react-router'
import { CalendarDays, Check, ChevronLeft, ChevronRight, Clock } from 'lucide-react'
import { onlineManager, useIsMutating, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'

import {
  getMyCalendarQueryKey,
  useMyAvailability,
  useMyCalendar,
  useSaveMyCalendar,
  useSubmitMyAvailability,
} from '../../api/generated/availability/availability'
import type { AvailabilityPeriodOut, MyAvailabilityOut, MyCalendarOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM, shouldRetry } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import {
  addDays,
  dayAndMonth,
  dayTitle,
  monthName,
  parseDate,
  periodWords,
  toIsoDate,
  weekdayGenitive,
} from '../../lib/dates'
import { AvailabilityCalendar } from './AvailabilityCalendar'
import { firstGridDay, firstShownDay } from '../../lib/calendar-weeks'
import { DayHoursSheet } from './DayHoursSheet'
import {
  type AvailabilityState,
  countStates,
  describeMark,
  hasHours,
  markOf,
  STATE_LABEL,
  STATES,
  type Marks,
  marksFromServer,
  sameMark,
  toDayIn,
} from './marks'
import { RequestsSection } from './RequestsSection'
import { StateIcon } from './StateIcon'

type Tool = AvailabilityState | 'hours'
type SaveStatus = 'saved' | 'saving' | 'failed'
/** Marks the server does not have yet; `retry` sends the ones it did not take again. Null when everything is saved. */
type Unsaved = { retry?: () => void } | null

/** How many months ahead of the current one the calendar reaches. */
const MONTHS_AHEAD = 3
/** How far a notification may open the calendar (the server takes marks up to a year ahead). */
const LINK_MONTHS_AHEAD = 12
/** A save usually takes a moment; one still on its way after this long may fail, so leaving the calendar asks first. */
const SLOW_SAVE_MS = 2000
/** Why marks on days closed meanwhile were let go. */
const ARRANGED = 'Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi.'
const OVER = 'Dni, które już minęły, nie da się zmienić.'

const monthOf = (iso: string) => iso.slice(0, 7)

function monthBounds(month: string): { start: string; end: string } {
  const first = parseDate(`${month}-01`)
  return { start: toIsoDate(first), end: toIsoDate(new Date(first.getFullYear(), first.getMonth() + 1, 0)) }
}

function addMonths(month: string, count: number): string {
  const first = parseDate(`${month}-01`)
  return monthOf(toIsoDate(new Date(first.getFullYear(), first.getMonth() + count, 1)))
}

/**
 * "Kiedy mogę" is always open: the employee marks days month by month, also before the manager asks.
 * When the manager has asked for a period, the screen opens on it and shows the deadline and "Wyślij kierownikowi".
 */
export function AvailabilityScreen({
  companyId,
  readOnly,
  month: wanted,
  today = new Date(),
}: {
  companyId: string
  readOnly: boolean
  /** "2026-12": open on this month (from a notification) instead of the requested period's or today's. */
  month?: string
  today?: Date
}) {
  // gcTime 0: the editor keeps its own copy while open, so a visit later always starts from the server.
  const query = useMyAvailability({ company_id: companyId }, { query: { gcTime: 0 } })
  const saving = useIsMutating({ predicate: (mutation) => mutation.options.scope?.id === `availability:${companyId}` }) > 0
  const [chosen, setChosen] = useState<string | null>(null)
  // Days the server does not have: leaving the calendar (another tab, another month) could lose them.
  const [unsaved, setUnsaved] = useState<Unsaved>(null)
  const [otherMonth, setOtherMonth] = useState<string | null>(null)
  const leaving = useBlocker({
    // The login screen after a session that ended must still open.
    shouldBlockFn: ({ next }) => unsaved !== null && next.pathname !== '/logowanie',
    enableBeforeUnload: false,
    withResolver: true,
  })
  useEffect(() => {
    // The save came through while the question was open: nothing to ask about any more.
    if (unsaved === null) leaving.proceed?.()
  }, [unsaved, leaving])
  const thisMonth = monthOf(toIsoDate(today))
  // A notification about a later period (March while December is still open) links past the usual reach:
  // the month opens when the employee has an open period there, else the screen falls back as usual.
  const far =
    wanted && wanted > addMonths(thisMonth, MONTHS_AHEAD) && wanted <= addMonths(thisMonth, LINK_MONTHS_AHEAD)
      ? wanted
      : null
  const farBounds = monthBounds(far ?? thisMonth)
  const farCalendar = useMyCalendar(
    { company_id: companyId, ...farBounds },
    { query: { enabled: Boolean(far), gcTime: 0 } },
  )

  if (query.isPending || (far && farCalendar.isPending)) return <Loading>Wczytuję kalendarz…</Loading>
  if (failedToRead(query)) {
    return (
      <ErrorState onRetry={() => void query.refetch()}>
        {errorMessage(query.error, 'Nie udało się wczytać kalendarza. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = query.data.data as MyAvailabilityOut
  const period = data.period ?? null
  const farPeriod = far && farCalendar.data ? ((farCalendar.data.data as MyCalendarOut).period ?? null) : null
  const requested = period ? monthOf(period.start < toIsoDate(today) ? toIsoDate(today) : period.start) : null
  const lastMonth = [
    addMonths(thisMonth, MONTHS_AHEAD),
    period ? monthOf(period.end) : thisMonth,
    farPeriod ? monthOf(farPeriod.end) : thisMonth,
  ]
    .sort()
    .pop()!
  const linked = wanted && wanted >= thisMonth && wanted <= lastMonth ? wanted : null
  const month = chosen ?? linked ?? requested ?? thisMonth
  // The month the screen opened on stays: reading again (another period, one just sent) must not turn the page.
  if (chosen === null) setChosen(month)

  return (
    <div className="grid gap-4">
      <h1 className="m-0 text-xl font-extrabold">Kiedy mogę pracować</h1>
      <MonthPager
        month={month}
        onChange={unsaved ? setOtherMonth : setChosen}
        canGoBack={!saving && month > thisMonth}
        canGoForward={!saving && month < lastMonth}
      />
      <MonthEditor
        key={`${companyId}:${month}`}
        companyId={companyId}
        month={month}
        readOnly={readOnly}
        today={today}
        assistantReads={data.assistant_reads ?? false}
        onUnsaved={setUnsaved}
      />
      <Sheet
        open={leaving.status === 'blocked' || otherMonth !== null}
        onOpenChange={(open) => {
          if (open) return
          setOtherMonth(null)
          leaving.reset?.()
        }}
        title={unsaved?.retry ? 'Zmiany się nie zapisały' : 'Zmiany jeszcze się nie zapisały'}
      >
        <div className="grid gap-4">
          <p className="m-0">Jeśli stąd wyjdziesz, te zaznaczenia {unsaved?.retry ? 'przepadną' : 'mogą przepaść'}.</p>
          <Button
            wide
            onClick={() => {
              setOtherMonth(null)
              leaving.reset?.()
              unsaved?.retry?.()
            }}
          >
            {unsaved?.retry ? 'Zapisz jeszcze raz' : 'Poczekaj na zapis'}
          </Button>
          <Button
            variant="secondary"
            wide
            onClick={() => {
              setUnsaved(null)
              if (otherMonth) setChosen(otherMonth)
              setOtherMonth(null)
              leaving.proceed?.()
            }}
          >
            {unsaved?.retry ? 'Wyjdź bez zapisu' : 'Wyjdź mimo to'}
          </Button>
        </div>
      </Sheet>
    </div>
  )
}

/** What the manager is waiting for, if anything. */
function PeriodNote({
  period,
  readOnly,
  today,
  onlyAnswer,
  sent,
}: {
  period: AvailabilityPeriodOut | null
  readOnly: boolean
  today: Date
  onlyAnswer: boolean
  sent: boolean
}) {
  let text: React.ReactNode
  if (readOnly) {
    text = 'Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz. Grafik nadal widać.'
  } else if (!period) {
    // Nothing to say before the manager asks: marking days needs no explanation (Piotr, 30.11.2026).
    return null
  } else if (onlyAnswer) {
    text = (
      <>
        Kierownik pyta, kiedy możesz pracować {periodWords(period.start, period.end)}, ale na szare dni grafik jest już
        ułożony.{!sent && ' Wyślij mu odpowiedź bez zaznaczania.'}
      </>
    )
  } else {
    // One sentence: the deadline is what the person needs.
    const deadline = parseDate(period.deadline)
    const when = periodWords(period.start, period.end)
    text =
      toIsoDate(today) > period.deadline ? (
        <>
          Termin minął {dayAndMonth(deadline)}, ale do ułożenia grafiku możesz jeszcze zmieniać dni {when}.
        </>
      ) : (
        <>
          Zaznacz, kiedy możesz pracować {when}, do{' '}
          <b className="text-base">
            {weekdayGenitive(deadline)} {dayAndMonth(deadline)}
          </b>
          .
        </>
      )
  }
  // A note with a stripe: a pale blue box looked like a button that says "Zaznacz…".
  return (
    <Note icon={CalendarDays} className="text-sm">
      {text}
    </Note>
  )
}

function MonthPager({
  month,
  onChange,
  canGoBack,
  canGoForward,
}: {
  month: string
  onChange: (month: string) => void
  canGoBack: boolean
  canGoForward: boolean
}) {
  const arrow =
    'grid size-(--touch) flex-none cursor-pointer place-items-center rounded-md border-2 border-control bg-surface text-accent shadow-edge ' +
    'active:translate-y-[3px] active:shadow-none disabled:cursor-default disabled:opacity-40 disabled:shadow-none'
  return (
    <div className="flex items-center justify-between gap-2">
      <button
        type="button"
        className={arrow}
        aria-label="Poprzedni miesiąc"
        disabled={!canGoBack}
        onClick={() => onChange(addMonths(month, -1))}
      >
        <ChevronLeft aria-hidden="true" size={26} />
      </button>
      <h2 className="m-0 text-lg font-extrabold" aria-live="polite">
        {monthName(month)}
      </h2>
      <button
        type="button"
        className={arrow}
        aria-label="Następny miesiąc"
        disabled={!canGoForward}
        onClick={() => onChange(addMonths(month, 1))}
      >
        <ChevronRight aria-hidden="true" size={26} />
      </button>
    </div>
  )
}

function MonthEditor(props: {
  companyId: string
  month: string
  readOnly: boolean
  today: Date
  assistantReads: boolean
  onUnsaved: (unsaved: Unsaved) => void
}) {
  const { start, end } = monthBounds(props.month)
  const calendar = useMyCalendar({ company_id: props.companyId, start, end }, { query: { gcTime: 0 } })
  if (calendar.isPending) return <Loading>Wczytuję kalendarz…</Loading>
  if (failedToRead(calendar)) {
    return (
      <ErrorState onRetry={() => void calendar.refetch()}>
        {errorMessage(calendar.error, 'Nie udało się wczytać kalendarza. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const initial = calendar.data.data as MyCalendarOut
  return <AvailabilityEditor {...props} initial={initial} readAt={calendar.dataUpdatedAt} />
}

/** Another of my locations has arranged every asked day on this screen: nothing to mark, but the one that asks still
 *  waits for "Wyślij kierownikowi". */
function nothingToMark({ period, start, end, locked }: MyCalendarOut): boolean {
  if (!period) return false
  const closed = new Set(locked)
  const last = parseDate(period.end < end ? period.end : end)
  for (let d = parseDate(period.start > start ? period.start : start); d <= last; d = addDays(d, 1)) {
    if (!closed.has(toIsoDate(d))) return false
  }
  return true
}

function AvailabilityEditor({
  companyId,
  readOnly,
  assistantReads,
  onUnsaved,
  initial,
  readAt,
  today: now,
}: {
  companyId: string
  readOnly: boolean
  assistantReads: boolean
  onUnsaved: (unsaved: Unsaved) => void
  initial: MyCalendarOut
  /** When `initial` came from the server. */
  readAt: number
  today: Date
}) {
  const period = initial.period
  const today = toIsoDate(now)
  const [submitted, setSubmitted] = useState<{ period: string; at: string | null } | null>(null)
  const submittedAt = submitted && submitted.period === period?.id ? submitted.at : initial.submitted_at
  const online = useSyncExternalStore(
    useCallback((notify) => onlineManager.subscribe(notify), []),
    () => onlineManager.isOnline(),
  )
  const dates: string[] = []
  for (let d = parseDate(initial.start); d <= parseDate(initial.end); d = addDays(d, 1)) dates.push(toIsoDate(d))
  const locked = useMemo(() => new Set(initial.locked), [initial.locked])
  // Days of a schedule the manager has arranged but not published yet: "Mój grafik" does not show them.
  const unpublished = useMemo(() => new Set(initial.unpublished ?? []), [initial.unpublished])
  const editable = !readOnly && locked.size < dates.length
  const onlyAnswer = !readOnly && nothingToMark(initial)
  const [marks, setMarks] = useState<Marks>(() => marksFromServer(initial.days))
  const marksRef = useRef(marks)
  const [tool, setTool] = useState<Tool>('cannot')
  const [openDay, setOpenDay] = useState<string | null>(null)
  const [status, setStatus] = useState<SaveStatus>('saved')
  const [saveError, setSaveError] = useState<string | null>(null)
  /** Why the last marks were let go: their days got closed before they were saved. */
  const [dropped, setDropped] = useState<string | null>(null)
  const pending = useRef(0)
  /** Days with a save on its way (how many). */
  const sending = useRef<Record<string, number>>({})
  const failed = useRef<Marks>({})
  const stroke = useRef<Marks | null>(null)
  const queryClient = useQueryClient()

  useEffect(() => {
    if (status === 'saved') return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [status])

  // One after another, and without internet they wait for it (the screen says so). The same days can be sent twice
  // without harm, so a passing failure (a new version going live) is tried again like a read.
  const { mutateAsync: save } = useSaveMyCalendar({
    mutation: { scope: { id: `availability:${companyId}` }, networkMode: 'online', retry: shouldRetry },
  })
  const submit = useSubmitMyAvailability()

  const apply = (changes: Marks) => {
    marksRef.current = { ...marksRef.current, ...changes }
    setMarks(marksRef.current)
    setDropped(null)
  }

  const send = useCallback(
    (changes: Marks) => {
      const changed = Object.keys(changes)
      if (changed.length === 0) return
      pending.current += 1
      for (const date of changed) sending.current[date] = (sending.current[date] ?? 0) + 1
      setStatus('saving')
      void save({ data: { company_id: companyId, days: changed.map((date) => toDayIn(date, changes[date])) } })
        .then(() => {
          for (const date of changed) delete failed.current[date]
        })
        .catch((error) => {
          for (const date of changed) failed.current[date] = markOf(marksRef.current, date)
          setSaveError(errorMessage(error, NETWORK_PROBLEM))
        })
        .finally(() => {
          for (const date of changed) if (--sending.current[date] === 0) delete sending.current[date]
          // A read that began before this save may still answer with the old days, so it starts again.
          const calendar = getMyCalendarQueryKey({ company_id: companyId, start: initial.start, end: initial.end })
          if (queryClient.isFetching({ queryKey: calendar })) void queryClient.invalidateQueries({ queryKey: calendar })
          pending.current -= 1
          if (pending.current === 0) setStatus(Object.keys(failed.current).length ? 'failed' : 'saved')
        })
    },
    [companyId, save, queryClient, initial.start, initial.end],
  )

  // A fresh read brings what was saved outside the calendar ("Zaznacz „nie mogę”" in "Twoje prośby"). Days still being
  // painted, on their way or not saved keep what the person chose.
  useEffect(() => {
    const fresh = marksFromServer(initial.days)
    // Except the days closed meanwhile (the manager has arranged them): the server would refuse those every time.
    const closed = initial.locked.filter((date) => date in failed.current)
    for (const date of closed) delete failed.current[date]
    for (const date of Object.keys({ ...sending.current, ...failed.current, ...stroke.current })) {
      fresh[date] = markOf(marksRef.current, date)
    }
    marksRef.current = fresh
    setMarks(fresh)
    if (closed.length === 0) return
    setDropped(closed.some((date) => date >= today) ? ARRANGED : OVER)
    if (Object.keys(failed.current).length > 0) send({ ...failed.current })
    else if (pending.current === 0) setStatus('saved')
  }, [initial.days, initial.locked, readAt, send, today])

  useEffect(() => {
    if (status === 'failed') onUnsaved({ retry: () => send({ ...failed.current }) })
    const slow = status === 'saving' ? window.setTimeout(() => onUnsaved({}), SLOW_SAVE_MS) : undefined
    return () => {
      window.clearTimeout(slow)
      onUnsaved(null)
    }
  }, [status, onUnsaved, send])

  const paint = useCallback(
    (date: string) => {
      if (tool === 'hours' || locked.has(date)) return
      stroke.current ??= {}
      if (date in stroke.current) return
      const before = markOf(marksRef.current, date)
      stroke.current[date] = before
      // A day that already has this state keeps its hours; a tap on it opens the day instead (see endStroke).
      if (before.state !== tool) apply({ [date]: { state: tool, from: null, to: null } })
    },
    [tool, locked],
  )

  const endStroke = useCallback(() => {
    const touched = stroke.current ?? {}
    stroke.current = null
    const changes: Marks = {}
    for (const date of Object.keys(touched)) {
      if (!sameMark(touched[date], markOf(marksRef.current, date))) changes[date] = markOf(marksRef.current, date)
    }
    const touchedDates = Object.keys(touched)
    if (touchedDates.length === 1 && Object.keys(changes).length === 0) {
      // Tapping a day that already shows the chosen state opens it: its hours can be seen and changed.
      setOpenDay(touchedDates[0])
      return
    }
    send(changes)
  }, [send])

  const open = dates.filter((date) => !locked.has(date))
  const counts = countStates(marks, open)
  // The calendar starts at the first day that can still be marked (the requested period, or today).
  const from = firstShownDay(initial.start, initial.end, locked, today)
  const shown = dates.filter((date) => date >= firstGridDay(initial.start, from))
  const arranged = shown.some((date) => locked.has(date) && date >= today && !unpublished.has(date))
  const preparing = shown.some((date) => unpublished.has(date))

  return (
    <div className="grid gap-4">
      <PeriodNote
        period={period}
        readOnly={readOnly}
        today={now}
        onlyAnswer={onlyAnswer}
        sent={Boolean(submittedAt)}
      />

      {editable && (
        <div className="flex justify-end">
          {!online && status === 'saving'
            ? <span role="status">Brak internetu. Zapiszę zmiany po połączeniu. Zostaw tę stronę otwartą.</span>
            : <SaveIndicator status={dropped && status === 'saved' ? 'failed' : status} />}
        </div>
      )}

      {initial.location_names.length > 1 && (
        <p className="m-0 text-sm text-ink-muted">
          Pracujesz w kilku lokalach ({initial.location_names.join(', ')}). Dyspozycje są wspólne: widzą je kierownicy
          każdego z nich, a „Wyślij kierownikowi” wysyła je do wszystkich, które o nie proszą w tych dniach.
        </p>
      )}

      {preparing && (
        <p className="m-0 text-sm text-ink-muted">
          Grafik na {arranged ? 'część szarych dni' : 'szare dni'} jest w przygotowaniu. Zobaczysz go w{' '}
          <Link to="/grafik" className="font-semibold text-accent underline">Moim grafiku</Link>, gdy kierownik go
          opublikuje.
          {!arranged && ' Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.'}
        </p>
      )}

      {arranged && (
        <p className="m-0 text-sm text-ink-muted">
          {preparing ? 'Na pozostałe szare dni grafik jest już opublikowany.' : 'Na szare dni grafik jest już opublikowany.'}{' '}
          {readOnly ? 'Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.' : <>
            Jeśli masz opublikowaną zmianę, która jeszcze się nie zaczęła, możesz ją oddać w{' '}
            <Link to="/grafik" className="font-semibold text-accent underline">Moim grafiku</Link>.
            W pozostałych przypadkach skontaktuj się z kierownikiem.
          </>}
        </p>
      )}

      {dropped && <InlineError>{dropped}</InlineError>}
      {status === 'failed' && (
        <div className="grid gap-2">
          <InlineError>{saveError ?? NETWORK_PROBLEM}</InlineError>
          <Button variant="secondary" size="normal" onClick={() => send({ ...failed.current })}>
            Zapisz jeszcze raz
          </Button>
        </div>
      )}

      <AvailabilityCalendar
        start={initial.start}
        end={initial.end}
        from={from}
        marks={marks}
        disabled={!editable}
        locked={locked}
        onPaint={paint}
        onStroke={endStroke}
        onOpenDay={tool === 'hours' ? setOpenDay : undefined}
      />

      <DaysWithHours marks={marks} dates={shown} locked={locked} editable={editable} onOpen={setOpenDay} />

      {open.length > 0 && (
        <p className="m-0 flex flex-wrap gap-x-3.5 gap-y-1 text-sm text-ink-muted" aria-live="polite">
          <span>
            Chętnie: <b className="text-ink tabular-nums">{counts.prefer}</b>
          </span>
          <span>
            Mogę: <b className="text-ink tabular-nums">{counts.neutral}</b>
          </span>
          <span>
            Nie mogę: <b className="text-ink tabular-nums">{counts.cannot}</b>
          </span>
        </p>
      )}

      {editable && (
        <>
          <ToolBar tool={tool} onChange={setTool} />
          <button
            type="button"
            aria-pressed={tool === 'hours'}
            onClick={() => setTool(tool === 'hours' ? 'cannot' : 'hours')}
            className={cn(
              'choice flex min-h-(--touch-main) cursor-pointer items-center gap-2.5 rounded-md border-2 border-control bg-surface px-3 text-left font-semibold',
              tool === 'hours' && 'border-accent bg-accent-soft ring-3 ring-accent-soft',
            )}
          >
            <Clock aria-hidden="true" size={26} className="flex-none text-accent" />
            <span>
              Godziny dnia
              <span className="block text-sm font-normal text-ink-muted">
                {tool === 'hours' ? 'Stuknij dzień w kalendarzu. Stuknij tu, żeby wrócić.' : 'Gdy możesz tylko przez część dnia'}
              </span>
            </span>
          </button>
        </>
      )}

      {(editable || onlyAnswer) &&
        (!period ? (
          <p className="m-0 text-sm text-ink-muted">
            Wszystko zapisuje się samo. Dni, których nie ruszysz, zostają jako „Mogę”.
          </p>
        ) : submittedAt ? (
          <p className="m-0 flex items-start gap-2 rounded-md border-2 border-prefer bg-prefer-soft px-3.5 py-3 text-prefer">
            <Check aria-hidden="true" size={22} className="mt-0.5 flex-none" />
            <span>
              Wysłane do kierownika {dayAndMonth(new Date(submittedAt))}.
              {!onlyAnswer &&
                ' Dopóki kierownik nie ułoży grafiku, możesz jeszcze coś zmienić. Zapisuje się samo.'}
            </span>
          </p>
        ) : (
          <div className="grid gap-2">
            <Button
              wide
              disabled={submit.isPending || status !== 'saved'}
              onClick={() =>
                submit.mutate(
                  { data: { company_id: companyId, period_id: period.id } },
                  { onSuccess: (r) => setSubmitted({ period: period.id, at: (r.data as MyAvailabilityOut).submitted_at ?? null }) },
                )
              }
            >
              Wyślij kierownikowi
            </Button>
            {editable && (
              <p className="m-0 text-sm text-ink-muted">
                Wszystko zapisuje się samo. Dni, których nie ruszysz, zostają jako „Mogę”.
              </p>
            )}
            {submit.isError && <InlineError>{errorMessage(submit.error, NETWORK_PROBLEM)}</InlineError>}
          </div>
        ))}

      {period && period.start <= initial.end && period.end >= initial.start ? (
        <RequestsSection
          companyId={companyId}
          periodId={period.id}
          span={{ start: period.start, end: period.end }}
          editable={!readOnly && period.editable}
          assistantReads={assistantReads}
        />
      ) : (
        <RequestsSection
          companyId={companyId}
          month={initial.start}
          span={{ start: initial.start, end: initial.end }}
          editable={!readOnly && initial.end >= today}
          assistantReads={assistantReads}
        />
      )}

      {openDay && (
        <DayHoursSheet
          date={openDay}
          mark={markOf(marks, openDay)}
          onClose={() => setOpenDay(null)}
          onSave={(mark) => {
            const before = markOf(marksRef.current, openDay)
            if (!sameMark(before, mark)) {
              apply({ [openDay]: mark })
              send({ [openDay]: mark })
            }
            setOpenDay(null)
          }}
        />
      )}
    </div>
  )
}

function SaveIndicator({ status }: { status: SaveStatus }) {
  if (status === 'saving') {
    return (
      <span role="status" className="pt-1 text-sm whitespace-nowrap text-ink-muted">
        Zapisuję…
      </span>
    )
  }
  if (status === 'failed') {
    return <span className="pt-1 text-sm font-semibold whitespace-nowrap text-cannot">Nie zapisano</span>
  }
  return (
    <span role="status" className="flex items-center gap-1 pt-1 text-sm font-semibold whitespace-nowrap text-prefer">
      <Check aria-hidden="true" size={16} />
      Zapisane
    </span>
  )
}

/**
 * What a tap or a drag marks. Stays at the bottom of the screen while scrolling,
 * so the chosen state is always in sight.
 */
function ToolBar({ tool, onChange }: { tool: Tool; onChange: (tool: Tool) => void }) {
  return (
    <div
      className={
        'sticky bottom-[calc(65px+env(safe-area-inset-bottom))] z-20 -mx-4 border-t border-line bg-paper px-4 pt-2 pb-2.5 md:bottom-0 ' +
        // A short phone screen keeps more of the calendar in sight; lying on its side, the bar scrolls with the page.
        '[@media(max-height:800px)]:pt-1.5 [@media(max-height:800px)]:pb-1.5 [@media(max-height:500px)]:static'
      }
    >
      <p
        className={cn('m-0 mb-1.5 text-sm font-semibold', tool !== 'hours' && '[@media(max-height:800px)]:sr-only')}
        id="tool-label"
      >
        {tool === 'hours' ? 'Stuknij dzień, żeby ustawić godziny.' : 'Wybierz, a potem zaznacz dni:'}
      </p>
      <div role="group" aria-labelledby="tool-label" className="grid grid-cols-3 gap-1.5">
        {STATES.map((t) => (
          <button
            key={t}
            type="button"
            aria-pressed={tool === t}
            onClick={() => onChange(t)}
            className={cn(
              'choice grid min-h-16 min-w-0 cursor-pointer place-items-center gap-0.5 rounded-md border-2 border-control bg-surface px-0.5 py-1.5 text-sm font-semibold',
              '[@media(max-height:800px)]:flex [@media(max-height:800px)]:min-h-(--touch) [@media(max-height:800px)]:justify-center [@media(max-height:800px)]:gap-1.5 [@media(max-height:800px)]:py-1',
              tool === t && 'border-accent bg-accent-soft ring-3 ring-accent-soft',
            )}
          >
            <i className={cn(`avail-${t}`, 'grid size-7 place-items-center rounded-sm border-2')}>
              <StateIcon state={t} size={16} />
            </i>
            {STATE_LABEL[t]}
          </button>
        ))}
      </div>
    </div>
  )
}

/** Days marked with hours, written out, so the hours can be read and changed without hunting in the grid. */
function DaysWithHours({
  marks,
  dates,
  locked,
  editable,
  onOpen,
}: {
  marks: Marks
  dates: string[]
  locked: Set<string>
  editable: boolean
  onOpen: (date: string) => void
}) {
  const withHours = dates.filter((date) => hasHours(markOf(marks, date)))
  if (withHours.length === 0) return null
  return (
    <section aria-labelledby="hours-days" className="grid gap-2">
      <h2 id="hours-days" className="m-0 text-base font-extrabold">
        Dni z godzinami
      </h2>
      <ul className="m-0 grid list-none overflow-hidden rounded-md border border-line bg-surface p-0">
        {withHours.map((date) => (
          <li key={date} className="flex items-center justify-between gap-3 border-t border-grid px-3.5 py-1.5 first:border-t-0">
            <span className="min-w-0">
              <span className="font-semibold">{dayTitle(parseDate(date))}</span>
              <span className="block text-sm text-ink-muted">{describeMark(markOf(marks, date))}</span>
            </span>
            {editable && !locked.has(date) && (
              <Button variant="quiet" size="normal" className="px-2" onClick={() => onOpen(date)}>
                Zmień
              </Button>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
