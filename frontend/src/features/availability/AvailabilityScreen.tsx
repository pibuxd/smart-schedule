import { useBlocker } from '@tanstack/react-router'
import { Check } from 'lucide-react'
import { onlineManager, useIsMutating, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'

import {
  getMyCalendarQueryKey,
  useMyAvailability,
  useMyCalendar,
  useSaveMyCalendar,
  useSubmitMyAvailability,
} from '../../api/generated/availability/availability'
import type { MyAvailabilityOut, MyCalendarOut, MyLeaveOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM, shouldRetry } from '../../lib/api-error'
import { addDays, parseDate, shiftMonth, toIsoDate } from '../../lib/dates'
import { AvailabilityBar, SendToManager, WaitingForInternet } from './AvailabilityBar'
import { AvailabilityCalendar } from './AvailabilityCalendar'
import { BrushPicker } from './BrushPicker'
import { firstGridDay, firstShownDay } from '../../lib/calendar-weeks'
import { ClosedAnswer, ClosedNote, type WhyClosed } from './ClosedDays'
import { DayHoursSheet } from './DayHoursSheet'
import { DaysWithHours } from './DaysWithHours'
import {
  countStates,
  markOf,
  type Marks,
  marksFromServer,
  sameMark,
  toDayIn,
} from './marks'
import { isActiveLeave } from './leaves'
import { LeaveAnswer, LeaveQuestion, MyLeaves } from './MyLeaves'
import { MonthPager } from './MonthPager'
import { monthBounds, monthOf, MONTHS_AHEAD } from './months'
import type { SaveStatus } from './once-saved'
import { type Brush, FIRST_BRUSH, useDayPainting } from './painting'
import { PeriodNote } from './PeriodNote'
import { RequestsSection } from './RequestsSection'

const NO_DAYS: string[] = []

/** What stays in the strip after a tap, until the next one. */
type Answer = { leave: MyLeaveOut; expectedAtOnce: boolean } | { closed: string } | null
/** Marks the server does not have yet; `retry` sends the ones it did not take again. Null when everything is saved. */
type Unsaved = { retry?: () => void } | null

/** How far a notification may open the calendar (the server takes marks up to a year ahead). */
const LINK_MONTHS_AHEAD = 12
/** A save usually takes a moment; one still on its way after this long may fail, so leaving the calendar asks first. */
const SLOW_SAVE_MS = 2000
/** Why marks on days closed meanwhile were let go. */
const ARRANGED = 'Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi.'
const ON_LEAVE = 'Na te dni masz urlop. Żeby je zmienić, najpierw wycofaj urlop.'
const OVER = 'Dni, które już minęły, nie da się zmienić.'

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
  // Kept here, so the hours chosen in one month also mark the next one.
  const [brush, setBrush] = useState(FIRST_BRUSH)
  // Days just marked "nie mogę" that may be leave. Kept here, so a leave over two months is one question.
  const [maybeLeave, setMaybeLeave] = useState<{ company: string; days: string[] }>({ company: companyId, days: [] })
  const changeMaybeLeave = useCallback(
    (change: (days: string[]) => string[]) =>
      setMaybeLeave((now) => ({ company: companyId, days: change(now.company === companyId ? now.days : []) })),
    [companyId],
  )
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
    wanted && wanted > shiftMonth(thisMonth, MONTHS_AHEAD) && wanted <= shiftMonth(thisMonth, LINK_MONTHS_AHEAD)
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
    shiftMonth(thisMonth, MONTHS_AHEAD),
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
      <MonthPager
        month={month}
        onChange={unsaved ? setOtherMonth : setChosen}
        canGoBack={month > thisMonth}
        canGoForward={month < lastMonth}
        // A slow save (`unsaved`) is asked about instead.
        busy={saving && unsaved === null}
      />
      <MonthEditor
        key={`${companyId}:${month}`}
        companyId={companyId}
        month={month}
        readOnly={readOnly}
        today={today}
        assistantReads={data.assistant_reads ?? false}
        onUnsaved={setUnsaved}
        brush={brush}
        onBrush={setBrush}
        maybeLeave={maybeLeave.company === companyId ? maybeLeave.days : NO_DAYS}
        onMaybeLeave={changeMaybeLeave}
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

function MonthEditor(props: {
  companyId: string
  month: string
  readOnly: boolean
  today: Date
  assistantReads: boolean
  onUnsaved: (unsaved: Unsaved) => void
  brush: Brush
  onBrush: (brush: Brush) => void
  maybeLeave: string[]
  onMaybeLeave: (change: (days: string[]) => string[]) => void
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
  brush,
  onBrush,
  maybeLeave,
  onMaybeLeave,
  initial,
  readAt,
  today: now,
}: {
  companyId: string
  readOnly: boolean
  assistantReads: boolean
  onUnsaved: (unsaved: Unsaved) => void
  brush: Brush
  onBrush: (brush: Brush) => void
  /** Days marked "nie mogę" and not answered about yet ("Czy to urlop?"), also of other months. */
  maybeLeave: string[]
  onMaybeLeave: (change: (days: string[]) => string[]) => void
  initial: MyCalendarOut
  /** When `initial` came from the server. */
  readAt: number
  today: Date
}) {
  const period = initial.period
  const today = toIsoDate(now)
  const [submitted, setSubmitted] = useState<{ period: string; at: string | null } | null>(null)
  const submittedAt = submitted && submitted.period === period?.id ? submitted.at : initial.submitted_at
  const byManager = submittedAt === initial.submitted_at && Boolean(initial.submitted_by_manager)
  const online = useSyncExternalStore(
    useCallback((notify) => onlineManager.subscribe(notify), []),
    () => onlineManager.isOnline(),
  )
  const dates: string[] = []
  for (let d = parseDate(initial.start); d <= parseDate(initial.end); d = addDays(d, 1)) dates.push(toIsoDate(d))
  const locked = useMemo(() => new Set(initial.locked), [initial.locked])
  // Days of a schedule the manager has arranged but not published yet: "Mój grafik" does not show them.
  const unpublished = useMemo(() => new Set(initial.unpublished ?? []), [initial.unpublished])
  const leaveDays = useMemo(
    () => new Set((initial.leaves ?? []).filter(isActiveLeave).flatMap((leave) => leave.days)),
    [initial.leaves],
  )
  const fixed = useMemo(() => new Set([...locked, ...leaveDays]), [locked, leaveDays])
  const editable = !readOnly && locked.size < dates.length
  const onlyAnswer = !readOnly && nothingToMark(initial)
  const [marks, setMarks] = useState<Marks>(() => marksFromServer(initial.days))
  const marksRef = useRef(marks)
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
  const [answer, setAnswer] = useState<Answer>(null)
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

  const apply = useCallback((changes: Marks) => {
    marksRef.current = { ...marksRef.current, ...changes }
    setMarks(marksRef.current)
    setDropped(null)
    setAnswer(null)
  }, [])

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

  /** What the person has just marked: saved, and "nie mogę" on days nobody has asked about may be leave. */
  const changed = useCallback(
    (changes: Marks) => {
      send(changes)
      const askable = new Set(initial.leave_askable ?? [])
      const cannot = Object.keys(changes).filter((date) => changes[date].state === 'cannot' && askable.has(date))
      onMaybeLeave((days) => [...new Set([...days.filter((date) => !(date in changes)), ...cannot])].sort())
    },
    [send, onMaybeLeave, initial.leave_askable],
  )

  // A fresh read brings what was saved outside the calendar ("Zaznacz „nie mogę”" in "Twoje prośby"). Days still being
  // painted, on their way or not saved keep what the person chose.
  useEffect(() => {
    const fresh = marksFromServer(initial.days)
    // Except the days closed meanwhile (the manager has arranged them): the server would refuse those every time.
    // The same goes for days of a leave asked for or approved meanwhile (on another phone).
    const taken = [...leaveDays].filter((date) => date in failed.current && failed.current[date].state !== 'cannot')
    const closed = [...initial.locked.filter((date) => date in failed.current), ...taken]
    for (const date of closed) delete failed.current[date]
    for (const date of Object.keys({ ...sending.current, ...failed.current, ...stroke.current })) {
      fresh[date] = markOf(marksRef.current, date)
    }
    marksRef.current = fresh
    setMarks(fresh)
    if (closed.length === 0) return
    setDropped(taken.length > 0 ? ON_LEAVE : closed.some((date) => date >= today) ? ARRANGED : OVER)
    if (Object.keys(failed.current).length > 0) send({ ...failed.current })
    else if (pending.current === 0) setStatus('saved')
  }, [initial.days, initial.locked, leaveDays, readAt, send, today])

  useEffect(() => {
    if (status === 'failed') onUnsaved({ retry: () => send({ ...failed.current }) })
    const slow = status === 'saving' ? window.setTimeout(() => onUnsaved({}), SLOW_SAVE_MS) : undefined
    return () => {
      window.clearTimeout(slow)
      onUnsaved(null)
    }
  }, [status, onUnsaved, send])

  const { paint, endStroke } = useDayPainting({ brush, locked: fixed, marksRef, stroke, apply, onChanged: changed, onOpenDay: setOpenDay })
  const whyClosed = (date: string): WhyClosed => {
    if (readOnly) return 'access'
    if (date < today) return 'past'
    if (unpublished.has(date)) return 'preparing'
    return locked.has(date) ? 'published' : 'leave'
  }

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
        sentAt={submittedAt}
        byManager={byManager}
      />

      {initial.location_names.length > 1 && (
        <p className="m-0 text-sm text-ink-muted">
          Pracujesz w kilku lokalach ({initial.location_names.join(', ')}). Dyspozycje są wspólne: widzą je kierownicy
          każdego z nich, a „Wyślij kierownikowi” wysyła je do wszystkich, które o nie proszą w tych dniach.
        </p>
      )}

      <ClosedNote
        start={initial.start}
        end={initial.end}
        all={open.length === 0}
        published={arranged}
        preparing={preparing}
        readOnly={readOnly}
      />

      <AvailabilityCalendar
        start={initial.start}
        end={initial.end}
        from={from}
        marks={marks}
        disabled={!editable}
        locked={locked}
        leave={leaveDays}
        onPaint={paint}
        onStroke={endStroke}
        onClosed={(date) => setAnswer({ closed: date })}
      />

      <DaysWithHours marks={marks} dates={shown} locked={locked} editable={editable} onOpen={setOpenDay} />

      {open.length > 0 && (
        <div className="flex flex-wrap items-baseline gap-x-3.5 gap-y-1 text-sm text-ink-muted">
          <p className="m-0 flex flex-wrap gap-x-3.5 gap-y-1" aria-live="polite">
            <span>
              Chętnie: <b className="text-ink">{counts.prefer}</b>
            </span>
            <span>
              Mogę: <b className="text-ink">{counts.neutral}</b>
            </span>
            <span>
              Nie mogę: <b className="text-ink">{counts.cannot}</b>
            </span>
          </p>
          {editable && <SaveIndicator status={dropped && status === 'saved' ? 'failed' : status} />}
        </div>
      )}

      {(editable || onlyAnswer || answer) && (
        <AvailabilityBar>
          {!online && status === 'saving' && <WaitingForInternet />}
          {dropped && <InlineError>{dropped}</InlineError>}
          {status === 'failed' && <InlineError>{saveError ?? NETWORK_PROBLEM}</InlineError>}
          {answer && 'closed' in answer && <ClosedAnswer date={answer.closed} why={whyClosed(answer.closed)} />}
          {maybeLeave.length > 0 ? (
            <LeaveQuestion
              companyId={companyId}
              days={maybeLeave}
              needsApproval={initial.leave_needs_approval ?? true}
              status={status}
              onAnswered={(leave) => {
                onMaybeLeave(() => [])
                setAnswer(leave ? { leave, expectedAtOnce: initial.leave_needs_approval === false } : null)
              }}
            />
          ) : (
            answer && 'leave' in answer && <LeaveAnswer {...answer} />
          )}
          {editable && (
            <BrushPicker
              brush={brush}
              onChange={(next) => {
                setAnswer(null)
                onBrush(next)
              }}
            />
          )}
          {status === 'failed' ? (
            <Button variant="secondary" wide onClick={() => send({ ...failed.current })}>
              Zapisz jeszcze raz
            </Button>
          ) : (
            // One filled button at a time: first the question about leave.
            period &&
            (editable || onlyAnswer) &&
            maybeLeave.length === 0 && (
              <SendToManager
                period={period}
                sent={Boolean(submittedAt)}
                byManager={byManager}
                status={status}
                pending={submit.isPending}
                error={submit.isError ? errorMessage(submit.error, NETWORK_PROBLEM) : null}
                onSend={() =>
                  submit.mutate(
                    { data: { company_id: companyId, period_id: period.id } },
                    {
                      onSuccess: (r) =>
                        setSubmitted({ period: period.id, at: (r.data as MyAvailabilityOut).submitted_at ?? null }),
                    },
                  )
                }
              />
            )
          )}
        </AvailabilityBar>
      )}

      {editable && (
        <p className="m-0 text-sm text-ink-muted">
          Wszystko zapisuje się samo. Dni, których nie ruszysz, zostają jako „Mogę”.
        </p>
      )}

      <MyLeaves leaves={initial.leaves ?? []} readOnly={readOnly} />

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
              changed({ [openDay]: mark })
            }
            setOpenDay(null)
          }}
        />
      )}
    </div>
  )
}

/** Beside the counts, right above the strip: whether the server already has them. */
function SaveIndicator({ status }: { status: SaveStatus }) {
  if (status === 'failed') return <span className="ml-auto font-semibold text-cannot">Nie zapisano</span>
  return (
    <span role="status" className="ml-auto flex items-center gap-1 whitespace-nowrap">
      {status === 'saving' ? (
        'Zapisuję…'
      ) : (
        <b className="flex items-center gap-1 font-semibold text-prefer">
          <Check aria-hidden="true" size={16} />
          Zapisane
        </b>
      )}
    </span>
  )
}
