import { useEffect, useState } from 'react'

import type { MonthHoursOut, MyScheduleOut, MyShiftOut, PreparingOut } from '../../api/generated/model'
import { useMySchedule } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { Section } from '../../components/ui/field'
import { ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { addDays, dayAndMonth, weekdayGenitive, hoursText, inMonth, parseDate, toIsoDate } from '../../lib/dates'
import { FOCUSED, useScrollIntoViewOnce } from '../../lib/focus'
import { moneyText } from '../../lib/money'
import { GiveAwaySheet } from './GiveAwaySheet'
import { shiftLine, timeRange } from './hours'
import { HoursSheet } from './HoursSheet'
import { BlankTicket, NextShift } from './NextShift'
import { OffersToTake } from './OffersToTake'
import { DateCell, HoursNote } from './ShiftParts'
import { UpcomingList } from './UpcomingList'

/**
 * "Mój grafik". A tapped push notification opens it on what it is about: `focusDay` (a shift's day, or the first
 * day of a new schedule) outlines that day's shift, or the first day after it; `focusOffer` opens "Zmiany do
 * wzięcia" on a shift someone gives away.
 */
export function MyScheduleScreen({
  companyId,
  readOnly = false,
  today: fixedTime,
  focusDay,
  focusOffer,
}: {
  companyId: string
  readOnly?: boolean
  today?: Date
  focusDay?: string
  focusOffer?: string
}) {
  // A tab may stay open for days: coming back to it asks again, so a corrected schedule is not missed.
  const schedule = useMySchedule({ company_id: companyId }, { query: { refetchOnWindowFocus: true } })
  const [clock, setClock] = useState(() => new Date())
  const today = fixedTime ?? clock
  const shifts = (schedule.data?.data as MyScheduleOut | undefined)?.shifts
  useEffect(() => {
    if (fixedTime || !shifts) return
    const now = Date.now()
    const boundaries = shifts
      .flatMap((s) => [Date.parse(s.start_at), Date.parse(s.end_at)])
      .filter((t) => t > now)
    // Midnight as well: "jutro" becomes "dzisiaj".
    const delay = Math.min(addDays(new Date(now), 1).getTime(), ...boundaries) - now + 1
    const tick = () => setClock(new Date())
    const timer = window.setTimeout(tick, delay)
    // A sleeping phone stops the timer.
    window.addEventListener('visibilitychange', tick)
    return () => {
      window.clearTimeout(timer)
      window.removeEventListener('visibilitychange', tick)
    }
  }, [fixedTime, shifts, clock])
  const [giving, setGiving] = useState<string | null>(null)
  const [reporting, setReporting] = useState<string | null>(null)

  if (schedule.isPending) return <Loading>Wczytuję Twój grafik…</Loading>
  if (failedToRead(schedule)) {
    return (
      <ErrorState onRetry={() => void schedule.refetch()}>
        {errorMessage(schedule.error, 'Nie udało się wczytać grafiku. Sprawdź internet i spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = schedule.data.data as MyScheduleOut
  const ahead = (shift: MyShiftOut) => Date.parse(shift.end_at) > today.getTime()
  const [next, ...rest] = data.shifts.filter(ahead)
  // A shift that ended while the screen was open moves to "Minione zmiany" at once (newest first), so
  // "Zgłoś inne godziny" stays at hand right when the work ends.
  const known = new Set((data.recent ?? []).map((s) => s.id))
  const justEnded = data.shifts.filter((s) => !ahead(s) && s.can_report && !known.has(s.id)).reverse()
  const recent = [...justEnded, ...(data.recent ?? [])]
  const give = readOnly ? undefined : (shift: MyShiftOut) => setGiving(shift.id)
  const report = readOnly ? undefined : (shift: MyShiftOut) => setReporting(shift.id)
  const todayIso = toIsoDate(today)
  // "Zgłoś inne godziny" at today's or the running shift; earlier ones are in "Minione zmiany". A report of a later
  // shift (prepared by the assistant: "31.12 przyjdę później") can be changed or taken back at that shift.
  const reportNow = (shift: MyShiftOut) =>
    shift.can_report &&
    (shift.report != null || shift.date === todayIso || Date.parse(shift.start_at) <= today.getTime())
      ? report
      : undefined

  // Which part shows the day a notification is about: the nearest shift, a later day, or a past shift. A shift that
  // ended today is past too (the manager approved its hours after work), so it wins over the next day's shift.
  const pastOnDay = Boolean(focusDay && focusDay <= todayIso && recent.some((s) => s.date === focusDay))
  const focusNext = Boolean(
    focusDay && next && (next.date === focusDay || (!pastOnDay && todayIso <= focusDay && focusDay < next.date)),
  )
  const focusLater = focusDay && next && focusDay > next.date ? focusDay : undefined
  const focusPast = pastOnDay && !focusNext ? focusDay : undefined

  // "0 godz." tells nobody anything: a month counts from its first shift.
  const worked = data.months.filter((month) => month.hours > 0)

  return (
    <div className="grid gap-5">
      {readOnly && (
        // The buttons are gone then: say why, as in "Kiedy mogę".
        <p className="m-0 text-ink-muted">
          Firma ma teraz wstrzymany dostęp do aplikacji, więc nie oddasz zmiany ani nie zgłosisz innych godzin. Grafik
          nadal widać.
        </p>
      )}
      <OffersToTake companyId={companyId} readOnly={readOnly} focus={focusOffer} />
      {next ? (
        <NextShift
          shift={next}
          today={today}
          focused={focusNext}
          onGive={Date.parse(next.start_at) > today.getTime() ? give : undefined}
          onReport={reportNow(next)}
        />
      ) : (
        <NoShift data={data} today={today} recent={recent} readOnly={readOnly} />
      )}
      {next && (rest.length > 0 || (data.published_until ?? next.date) > next.date) ? (
        <UpcomingList
          first={next}
          shifts={rest}
          earlier={recent}
          publishedUntil={data.published_until}
          published={data.published}
          focusDay={focusLater}
          onGive={give}
          onReport={reportNow}
        />
      ) : (
        data.published_until && (
          <p className="m-0 text-ink-muted">
            Grafik jest opublikowany do {weekdayGenitive(parseDate(data.published_until))}{' '}
            {dayAndMonth(parseDate(data.published_until))}.
          </p>
        )
      )}
      {(data.preparing ?? []).length > 0 && (
        <p className="m-0 text-ink-muted">{preparingText(data.preparing ?? [], data.home_location_name)}</p>
      )}
      {worked.length > 0 && (
        <div className="grid gap-2">
          {worked.map((month) => (
            <MonthTotal key={month.month} month={month} />
          ))}
        </div>
      )}
      {recent.length > 0 && <PastShifts shifts={recent} onReport={report} focusDay={focusPast} />}
      <GiveAwaySheet shift={data.shifts.find((s) => s.id === giving) ?? null} onClose={() => setGiving(null)} />
      <HoursSheet
        shift={[...data.shifts, ...recent].find((s) => s.id === reporting) ?? null}
        now={today}
        onClose={() => setReporting(null)}
      />
    </div>
  )
}

/**
 * "Grafik od 1 grudnia jest w przygotowaniu": a schedule arranged but not published yet, so its days are locked
 * in "Kiedy mogę" while this screen shows nothing of it. Another location is named.
 */
function preparingText(preparing: PreparingOut[], home: string): string {
  const parts = preparing.map((p) => {
    const where = p.location_name === home ? '' : ` w lokalu ${p.location_name}`
    return `od ${dayAndMonth(parseDate(p.start))}${where}`
  })
  const when = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} i ${parts[parts.length - 1]}` : parts[0]
  return `Grafik ${when} jest w przygotowaniu. Zobaczysz tu swoje zmiany, gdy kierownik go opublikuje.`
}

/** No shift ahead: a new person sees where it will be, somebody who has worked here sees that there are no more now. */
function NoShift({
  data,
  today,
  recent,
  readOnly,
}: {
  data: MyScheduleOut
  today: Date
  recent: MyShiftOut[]
  readOnly: boolean
}) {
  const iso = toIsoDate(today)
  const worked = recent.length > 0
  const published = (data.published ?? []).some((days) => days.start <= iso && iso <= days.end)
  const state = recent.some((shift) => shift.date === iso) ? 'po pracy' : published ? 'wolne' : 'grafiku jeszcze nie ma'
  return (
    <BlankTicket
      today={today}
      state={state}
      title={worked ? 'Nie masz teraz kolejnej zmiany' : 'Tu będzie Twoja najbliższa zmiana'}
      readOnly={readOnly}
    >
      {data.published_until
        ? 'W opublikowanym grafiku jej nie ma. Zobaczysz ją, gdy kierownik doda ją do grafiku.'
        : 'Zobaczysz ją, gdy kierownik opublikuje grafik.'}
    </BlankTicket>
  )
}

/** "Razem w listopadzie" and, once the manager has set rates, the pay for the month's published shifts. */
function MonthTotal({ month }: { month: MonthHoursOut }) {
  const unpriced = month.unpriced_hours ?? 0
  return (
    <Card className="grid gap-1 px-4 py-3.5">
      <div className="flex flex-wrap items-center justify-between gap-x-3">
        <span>Razem {inMonth(month.month)}</span>
        <b className="text-xl">{hoursText(month.hours)}</b>
      </div>
      {month.pay != null && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-x-3">
            <span>Wypłata brutto</span>
            <b>{moneyText(month.pay)}</b>
          </div>
          {(month.supplements_pay ?? 0) > 0 && (
            <p className="m-0 text-sm text-ink-muted">{`W tym dodatki: ${moneyText(month.supplements_pay ?? 0)}.`}</p>
          )}
          {unpriced > 0 && (
            <p className="m-0 text-sm text-ink-muted">
              {`Bez ${hoursText(unpriced)}, bo kierownik nie ustawił dla nich stawki.`}
            </p>
          )}
        </>
      )}
    </Card>
  )
}

/** The last two weeks: the hours that counted, and "Inne godziny" while I may still report them. */
function PastShifts({
  shifts,
  onReport,
  focusDay,
}: {
  shifts: MyShiftOut[]
  onReport?: (shift: MyShiftOut) => void
  focusDay?: string
}) {
  const waiting = shifts.filter((s) => s.report).length
  const scrollTo = useScrollIntoViewOnce()
  const focusId = shifts.find((s) => s.date === focusDay)?.id
  return (
    <Section
      collapsible
      defaultOpen={focusId !== undefined}
      title="Minione zmiany"
      status={waiting > 0 ? <span className="font-semibold text-prefer-not">czeka: {waiting}</span> : undefined}
      description="Ostatnie dwa tygodnie. Gdy praca trwała dłużej albo krócej niż w grafiku, zgłoś to kierownikowi."
    >
      <Card as="ol" kind="list" className="grid">
        {shifts.map((shift) => (
          <li
            key={shift.id}
            ref={shift.id === focusId ? scrollTo : undefined}
            aria-current={shift.id === focusId || undefined}
            className={cn(
              'grid grid-cols-[52px_1fr_auto] items-center gap-x-3 border-t border-grid px-4 py-3 first:border-t-0',
              shift.id === focusId && FOCUSED,
            )}
          >
            <DateCell date={parseDate(shift.date)} />
            <div className="min-w-0">
              <div className="font-semibold">{timeRange(shift)}</div>
              <HoursNote shift={shift} />
              <div className="text-sm text-ink-muted">
                {shiftLine(shift)}
                {shift.away && `, ${shift.location_name}`}
              </div>
            </div>
            {onReport && shift.can_report ? (
              <Button variant="quiet" size="normal" className="px-2 text-sm" onClick={() => onReport(shift)}>
                Inne godziny
              </Button>
            ) : (
              <span />
            )}
          </li>
        ))}
      </Card>
    </Section>
  )
}
