import { useQueryClient } from '@tanstack/react-query'
import { Check, ChevronLeft, ChevronRight, ShieldAlert, X } from 'lucide-react'
import { useId, useState, type ReactNode } from 'react'

import { useHandoverShifts } from '../../api/generated/marketplace/marketplace'
import type {
  ChangedFromOut,
  CheckHoursOut,
  HoursChangeOut,
  ManagerHoursChangesOut,
  ManagerOverviewOut,
  ManagerShiftOut,
  WaitingHoursOut,
} from '../../api/generated/model'
import { useManagerOverview } from '../../api/generated/tenancy/tenancy'
import {
  useApproveHoursChange,
  useCheckPublishedHours,
  useManagerHoursChanges,
  useRejectHoursChange,
  useSetShiftHours,
} from '../../api/generated/worktime/worktime'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { DateField } from '../../components/ui/date-picker'
import { Section, TextField } from '../../components/ui/field'
import { SectionTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, GoneRefusal, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { monthName, shiftMonth, shortTime, toIsoDate } from '../../lib/dates'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { differenceSentence, differenceText, isTime, minutesBetween, planSentence } from '../schedule/hours'
import { useManager } from './ManagerContext'
import { HOURS_REFRESH_MS } from './waiting-hours'
import { shortDay } from './words'

const REASON_MAX = 300

const range = (start: string, end: string) => `${shortTime(start)}–${shortTime(end)}`

/** The person's reason as the end of a sentence: no second full stop after their own. */
const withStop = (text: string) => (/[.!?…]$/.test(text.trim()) ? text.trim() : `${text.trim()}.`)

// ----------------------------------------------------------------------------------------------- reports

/** "Zgłoszone godziny": overtime and shorter shifts waiting for a decision, and what was decided lately. */
export function HoursReports() {
  const { companyId, readOnly } = useManager()
  const changes = useManagerHoursChanges({ company_id: companyId }, { query: { refetchInterval: HOURS_REFRESH_MS } })
  const pending = (changes.data?.data as ManagerHoursChangesOut | undefined)?.pending ?? []
  const { refusal, watch } = useRefusal(pending.map((change) => change.id))
  if (changes.isPending) return <Loading>Wczytuję zgłoszone godziny…</Loading>
  if (failedToRead(changes)) {
    return (
      <ErrorState onRetry={() => void changes.refetch()}>
        {errorMessage(changes.error, 'Nie udało się wczytać zgłoszonych godzin. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = changes.data.data as ManagerHoursChangesOut
  const many = new Set([...data.pending, ...data.recent].map((c) => c.location_id)).size > 1
  return (
    <section aria-labelledby="hours-reports" className="grid gap-3">
      <SectionTitle id="hours-reports">
        Zgłoszone godziny
      </SectionTitle>
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {data.pending.length === 0 ? (
        <p className="m-0 text-ink-muted">Nikt nie czeka na decyzję o godzinach.</p>
      ) : (
        <ul className="m-0 grid list-none gap-2 p-0">
          {data.pending.map((change) => (
            <PendingReport
              key={change.id}
              change={change}
              showLocation={many}
              readOnly={readOnly}
              decision={watch(change.id)}
            />
          ))}
        </ul>
      )}
      {data.recent.length > 0 && (
        <Section collapsible title="Ostatnie decyzje" status={`${data.recent.length}`}>
          <ul className="m-0 grid list-none gap-2 p-0">
            {data.recent.map((change) => (
              <Card as="li" key={change.id} className="grid gap-0.5 text-sm">
                <span>
                  <b>{change.employee_name}</b>, {shortDay(change.date)}: {range(change.start_time, change.end_time)}{' '}
                  zamiast {range(change.planned_start_time, change.planned_end_time)}
                  {!change.in_advance && ` (${differenceText(change.difference_minutes)})`}
                </span>
                <span className={change.status === 'approved' ? 'text-prefer' : 'text-ink-muted'}>
                  {decisionWords(change)}
                  {many && ` · ${change.location_name}`}
                </span>
              </Card>
            ))}
          </ul>
        </Section>
      )}
    </section>
  )
}

function decisionWords(change: HoursChangeOut): string {
  const who = change.decided_by_name ? ` (${change.decided_by_name})` : ''
  if (change.by_manager) return `Zmienione przez kierownika${who}`
  return change.status === 'approved' ? `Zatwierdzone${who}` : `Odrzucone${who}`
}

function PendingReport({
  change,
  showLocation,
  readOnly,
  decision,
}: {
  change: HoursChangeOut
  showLocation: boolean
  readOnly: boolean
  decision: RowOptions
}) {
  const approve = useApproveHoursChange({ mutation: decision })
  // On the hook, so that the approval also goes out when the card is gone meanwhile.
  const check = useCheckPublishedHours({
    mutation: { onSuccess: (answer) => (answer.data as CheckHoursOut).problems.length === 0 && save(false) },
  })
  const reject = useRejectHoursChange({ mutation: decision })
  const queryClient = useQueryClient()
  const done = { onSuccess: () => void queryClient.invalidateQueries() }
  const busy = readOnly || check.isPending || approve.isPending || reject.isPending
  const problems = check.isSuccess ? (check.data.data as CheckHoursOut).problems : []
  const save = (force: boolean) => approve.mutate({ changeId: change.id, data: { force } }, done)
  // The hours go straight into the schedule, so what they break is said first.
  const ask = () =>
    change.assignment_id
      ? check.mutate({
          assignmentId: change.assignment_id,
          data: { start_time: change.start_time, end_time: change.end_time },
        })
      : save(false)
  return (
    <Card as="li" kind="ask" className="grid gap-2">
      <div className="grid gap-0.5">
        <b>{change.employee_name}</b>
        <span className="text-sm text-ink-muted">
          {shortDay(change.date)}, {change.position_name}
          {showLocation && `, ${change.location_name}`}
        </span>
      </div>
      <p className="m-0">
        <span className="font-semibold">{range(change.start_time, change.end_time)}</span> zamiast{' '}
        {range(change.planned_start_time, change.planned_end_time)}:{' '}
        <b>{differenceText(change.difference_minutes)}</b>
      </p>
      {change.reason && <p className="m-0 text-sm">Powód: {change.reason}</p>}
      {problems.length > 0 && (
        <BrokenRules title="Zatwierdzić mimo to?" problems={problems}>
          <Button size="normal" disabled={busy} onClick={() => save(true)}>
            <ShieldAlert aria-hidden="true" size={20} />
            Zatwierdź mimo to
          </Button>
          <Button variant="secondary" size="normal" disabled={busy} onClick={() => check.reset()}>
            Anuluj
          </Button>
        </BrokenRules>
      )}
      <div className="flex flex-wrap gap-2">
        {problems.length === 0 && (
          <Button size="normal" disabled={busy} onClick={ask}>
            <Check aria-hidden="true" size={20} />
            Zatwierdź<span className="sr-only">: {change.employee_name}</span>
          </Button>
        )}
        <Button variant="secondary" size="normal" disabled={busy} onClick={() => reject.mutate({ changeId: change.id }, done)}>
          <X aria-hidden="true" size={20} />
          Odrzuć<span className="sr-only">: {change.employee_name}</span>
        </Button>
      </div>
      {(check.isError || approve.isError || reject.isError) && (
        <InlineError>{errorMessage(check.error ?? approve.error ?? reject.error, NETWORK_PROBLEM)}</InlineError>
      )}
    </Card>
  )
}

/** What hours break, and the manager's last word (as "Zapisać mimo to?" in "Grafik"). */
function BrokenRules({ title, problems, children }: { title: string; problems: string[]; children: ReactNode }) {
  const titleId = useId()
  return (
    <Card kind="ask" role="alertdialog" aria-labelledby={titleId} className="grid gap-2">
      <span id={titleId} className="font-semibold">
        {title}
      </span>
      {problems.map((problem) => (
        <InlineError key={problem}>{problem}</InlineError>
      ))}
      <div className="flex flex-wrap gap-2">{children}</div>
    </Card>
  )
}

// ----------------------------------------------------------------------------------------------- the manager's own change

/** One person on one published shift: its hours, what they were before a change, a waiting report. */
export type HoursTarget = {
  assignmentId: string
  // The person shown: saving fails (409) when the shift went to someone else meanwhile.
  employeeId: string
  name: string
  date: string
  start: string
  end: string
  // Before it starts, other hours are a new plan; afterwards the difference counts as overtime or a shorter shift.
  started: boolean
  changedFrom?: ChangedFromOut | null
  report?: WaitingHoursOut | null
}

/**
 * "Zmień godziny": other hours of a published shift, saved in the schedule at once (also after the fact). What they
 * break is asked about first. A waiting report of the shift is answered by this.
 */
export function WorkedHoursForm({ target, onDone }: { target: HoursTarget; onDone: () => void }) {
  const { readOnly } = useManager()
  const before = target.changedFrom
  const [start, setStart] = useState(target.start)
  const [end, setEnd] = useState(target.end)
  const [reason, setReason] = useState('')
  const [obstacles, setObstacles] = useState<{ start: string; end: string; problems: string[] } | null>(null)
  const queryClient = useQueryClient()
  const save = useSetShiftHours({ mutation: { onSuccess: () => void queryClient.invalidateQueries() } })
  // On the hook, so that hours that break nothing are also saved when the sheet was closed meanwhile.
  const check = useCheckPublishedHours({
    mutation: {
      onSuccess: (answer, { data }) => {
        const { problems } = answer.data as CheckHoursOut
        if (problems.length === 0) submit(data.start_time, data.end_time, false)
        else setObstacles({ start: data.start_time, end: data.end_time, problems })
      },
    },
  })
  const valid = isTime(start) && isTime(end)
  const planned = target.started && before ? minutesBetween(before.start_time, before.end_time) : minutesBetween(target.start, target.end)
  const difference = valid ? minutesBetween(start, end) - planned : 0
  const same = valid && start === target.start && end === target.end && !target.report
  const busy = check.isPending || save.isPending
  const edit = (set: (value: string) => void) => (value: string) => {
    set(value)
    setObstacles(null)
    check.reset()
    save.reset()
  }
  const submit = (from: string, to: string, force: boolean) =>
    save.mutate(
      {
        assignmentId: target.assignmentId,
        data: { employee_id: target.employeeId, start_time: from, end_time: to, reason: reason.trim(), force },
      },
      { onSuccess: onDone, onError: () => setObstacles(null) },
    )
  const ask = (from: string, to: string) => {
    save.reset()
    check.mutate({ assignmentId: target.assignmentId, data: { start_time: from, end_time: to } })
  }
  const error = check.error ?? save.error

  return (
    <form
      className="grid gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (valid && !same && !busy) ask(start, end)
      }}
    >
      <p className="m-0">
        Teraz w grafiku {range(target.start, target.end)}.
        {before && ` Wcześniej było ${range(before.start_time, before.end_time)}.`}
      </p>
      {target.report && (
        <p className="m-0 rounded-sm bg-paper-deep p-3">
          {target.name} zgłasza {range(target.report.start_time, target.report.end_time)} (
          {differenceText(target.report.difference_minutes)})
          {target.report.reason ? `. Powód: ${withStop(target.report.reason)}` : '.'} Twoje godziny zastąpią to zgłoszenie, a te same godziny je zatwierdzą.
        </p>
      )}
      <div className="grid grid-cols-2 gap-3">
        <TextField label="Od" type="time" required value={start} readOnly={busy} onChange={(event) => edit(setStart)(event.target.value)} />
        <TextField label="Do" type="time" required value={end} readOnly={busy} onChange={(event) => edit(setEnd)(event.target.value)} />
      </div>
      <TextField
        label="Powód (nie musisz pisać)"
        value={reason}
        maxLength={REASON_MAX}
        onChange={(event) => setReason(event.target.value)}
      />
      <p role="status" className="m-0 font-semibold">
        {!valid
          ? 'Wpisz godziny od i do.'
          : same
            ? 'To te same godziny, które są w grafiku.'
            : target.started
              ? differenceSentence(difference)
              : planSentence(difference)}
      </p>
      {error && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
      {obstacles ? (
        <BrokenRules title="Zapisać mimo to?" problems={obstacles.problems}>
          <Button size="normal" disabled={readOnly || busy} onClick={() => submit(obstacles.start, obstacles.end, true)}>
            <ShieldAlert aria-hidden="true" size={20} />
            Zapisz mimo to
          </Button>
          <Button variant="secondary" size="normal" disabled={busy} onClick={() => setObstacles(null)}>
            Anuluj
          </Button>
        </BrokenRules>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button type="submit" size="normal" disabled={readOnly || busy || !valid || same}>
            {busy ? 'Zapisuję…' : 'Zapisz godziny'}
          </Button>
          {before && (
            <Button
              variant="secondary"
              size="normal"
              disabled={readOnly || busy}
              onClick={() => ask(before.start_time, before.end_time)}
            >
              Przywróć {range(before.start_time, before.end_time)}
            </Button>
          )}
        </div>
      )}
      <p className="m-0 text-sm text-ink-muted">
        Godziny zmienią się od razu w opublikowanym grafiku. {target.name} dostanie powiadomienie.
      </p>
    </form>
  )
}

export function WorkedHoursSheet({ target, onClose }: { target: HoursTarget | null; onClose: () => void }) {
  return (
    <Sheet
      open={target !== null}
      onOpenChange={(open) => !open && onClose()}
      title={target ? `Godziny: ${target.name}` : ''}
      description={target ? shortDay(target.date) : undefined}
    >
      {target && <WorkedHoursForm key={target.assignmentId} target={target} onDone={onClose} />}
    </Sheet>
  )
}

function managerShiftTarget(row: ManagerShiftOut): HoursTarget {
  return {
    assignmentId: row.id,
    employeeId: row.employee_id!,
    name: row.employee_name,
    date: row.shift.date,
    start: row.shift.start_time,
    end: row.shift.end_time,
    started: row.started,
    changedFrom: row.changed_from,
    report: row.hours_report,
  }
}

/** "Zmień godziny sam": pick a location, a day and a person on a published shift. */
export function ChangeHours() {
  const { companyId } = useManager()
  const overview = useManagerOverview({ company_id: companyId })
  const locations = overview.data ? (overview.data.data as ManagerOverviewOut).locations : []
  const [chosen, setChosen] = useState('')
  const locationId = chosen || locations[0]?.id || ''
  return (
    <Section
      collapsible
      title="Zmień godziny sam"
      description="Zmieniasz godziny w opublikowanym grafiku, od razu i także po fakcie. Widzi je cały zespół i z nich liczą się godziny i wypłata."
    >
      {overview.isPending ? (
        <Loading>Wczytuję lokale…</Loading>
      ) : failedToRead(overview) ? (
        <ErrorState onRetry={() => void overview.refetch()}>
          {errorMessage(overview.error, 'Nie udało się wczytać lokali. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : locations.length === 0 ? (
        <p className="m-0 text-ink-muted">Nie masz jeszcze żadnego lokalu.</p>
      ) : (
        // No wider than a form: a list across the whole page is far from its words.
        <div className="grid max-w-(--column) gap-2">
          {locations.length > 1 && (
            <SelectField
              label="Lokal"
              value={locationId}
              onChange={setChosen}
              options={locations.map((l) => ({ value: l.id, label: l.name }))}
            />
          )}
          <LocationShifts key={locationId} locationId={locationId} />
        </div>
      )}
    </Section>
  )
}

function LocationShifts({ locationId }: { locationId: string }) {
  const today = toIsoDate(new Date())
  const [month, setMonth] = useState(today.slice(0, 7))
  const move = (by: number) => setMonth(shiftMonth(month, by))
  return (
    <>
      <div className="flex items-center gap-2">
        <Button variant="quiet" size="normal" onClick={() => move(-1)} aria-label="Zmiany z poprzedniego miesiąca">
          <ChevronLeft aria-hidden="true" size={24} />
        </Button>
        <span className="min-w-0 flex-1 text-center font-semibold sm:min-w-40 sm:flex-none">{monthName(month)}</span>
        <Button variant="quiet" size="normal" onClick={() => move(1)} aria-label="Zmiany z następnego miesiąca">
          <ChevronRight aria-hidden="true" size={24} />
        </Button>
      </div>
      <MonthShifts key={month} locationId={locationId} month={month} today={today} />
    </>
  )
}

/** The published shifts of one month (older ones too: the manager corrects hours with no time limit). */
function MonthShifts({ locationId, month, today }: { locationId: string; month: string; today: string }) {
  const { readOnly } = useManager()
  const shifts = useHandoverShifts(locationId, { month })
  const [day, setDay] = useState('')
  const [target, setTarget] = useState<HoursTarget | null>(null)
  if (shifts.isPending) return <Loading>Wczytuję zmiany…</Loading>
  if (failedToRead(shifts)) {
    return (
      <ErrorState onRetry={() => void shifts.refetch()}>
        {errorMessage(shifts.error, 'Nie udało się wczytać zmian. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const rows = (shifts.data.data as ManagerShiftOut[]).filter((s) => s.employee_id)
  const days = [...new Set(rows.map((s) => s.shift.date))].sort()
  if (days.length === 0) {
    return <p className="m-0 text-ink-muted">W tym miesiącu ten lokal nie ma opublikowanego grafiku.</p>
  }
  const shown = day || (days.includes(today) ? today : days.filter((d) => d < today).pop() ?? days[0])
  return (
    <>
      <DateField label="Dzień" value={shown} onChange={setDay} days={days} />
      <ul className="m-0 grid list-none gap-2 p-0">
        {rows
          .filter((s) => s.shift.date === shown)
          .map((s) => (
            <Card as="li" key={s.id} className="flex flex-wrap items-center justify-between gap-2">
              <div className="grid gap-0.5">
                <b>{s.employee_name}</b>
                <span className="text-sm text-ink-muted">
                  {range(s.shift.start_time, s.shift.end_time)}
                  {s.changed_from && ` (wcześniej ${range(s.changed_from.start_time, s.changed_from.end_time)})`},{' '}
                  {s.shift.position_name}
                </span>
                {s.hours_report && (
                  <span className="text-sm font-semibold text-prefer-not">
                    Zgłasza {range(s.hours_report.start_time, s.hours_report.end_time)}: czeka na decyzję
                  </span>
                )}
              </div>
              <Button variant="secondary" size="normal" disabled={readOnly} onClick={() => setTarget(managerShiftTarget(s))}>
                Zmień godziny<span className="sr-only">: {s.employee_name}</span>
              </Button>
            </Card>
          ))}
      </ul>
      <WorkedHoursSheet target={target} onClose={() => setTarget(null)} />
    </>
  )
}
