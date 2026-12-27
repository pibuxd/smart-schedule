import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import {
  type availabilityGridResponse,
  getAvailabilityGridQueryKey,
  usePersonAvailability,
  useSavePersonAvailability,
} from '../../api/generated/availability/availability'
import type { AvailabilityGridOut, PeriodOut, PersonAvailabilityOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { ConfirmSheet } from '../../components/ui/confirm'
import { CheckField } from '../../components/ui/field'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { firstGridDay, firstShownDay } from '../../lib/calendar-weeks'
import { addDays, parseDate, periodWords, shiftMonth, toIsoDate } from '../../lib/dates'
import { AvailabilityCalendar } from '../availability/AvailabilityCalendar'
import { DayHoursSheet } from '../availability/DayHoursSheet'
import { DaysWithHours } from '../availability/DaysWithHours'
import { HoursTool } from '../availability/HoursTool'
import { markOf, type Marks, marksFromServer, sameMark, toDayIn } from '../availability/marks'
import { MonthPager } from '../availability/MonthPager'
import { monthBounds, monthOf, MONTHS_AHEAD } from '../availability/months'
import { type Tool, useDayPainting } from '../availability/painting'
import { StatePicker } from '../availability/StatePicker'

/** The server takes marks up to a year ahead. */
const LAST_MONTH_AHEAD = 11

/**
 * The manager (or the Grafikomat team) enters or corrects a person's availability, month by month like the person does
 * in "Kiedy mogę", also in months without a period. Unlike there it is saved with a button: the person gets one
 * notification for all the days at once. `period` is the one on screen: "To już komplet" is about it.
 */
export function PersonAvailabilitySheet({
  period,
  employeeId,
  name,
  day,
  today,
  onClose,
  onSaved,
}: {
  period: PeriodOut
  employeeId: string
  name: string
  /** The day the manager tapped: the window opens on its month. */
  day?: string
  today: Date
  onClose: () => void
  onSaved: () => void
}) {
  // The months on screen stay the same however long the window is open.
  const [{ first, last, opened }] = useState(() => {
    const now = toIsoDate(today)
    const first = monthOf(now)
    const reach = [shiftMonth(first, MONTHS_AHEAD), monthOf(period.end)].sort()[1]
    const last = [reach, shiftMonth(first, LAST_MONTH_AHEAD)].sort()[0]
    const wanted = monthOf(day && day > now ? day : period.start > now ? period.start : now)
    return { first, last, opened: wanted > last ? last : wanted }
  })
  // All the months at once, so turning the page neither waits nor loses anything.
  const range = { start: monthBounds(first).start, end: monthBounds(last).end }
  // gcTime 0: opened again, it starts from what the person has marked since.
  const query = usePersonAvailability(period.id, employeeId, range, { query: { gcTime: 0 } })
  const [dirty, setDirty] = useState(false)
  const [leaving, setLeaving] = useState(false)
  return (
    <Sheet
      open
      onOpenChange={(open) => {
        if (open) return
        if (dirty) setLeaving(true)
        else onClose()
      }}
      title={name}
      description="Dyspozycje"
    >
      {query.isPending ? (
        <Loading>Wczytuję dyspozycje…</Loading>
      ) : failedToRead(query) ? (
        <ErrorState onRetry={() => void query.refetch()}>
          {errorMessage(query.error, 'Nie udało się wczytać dyspozycji. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : (
        <Editor
          period={period}
          person={query.data.data as PersonAvailabilityOut}
          firstMonth={first}
          lastMonth={last}
          openedMonth={opened}
          today={today}
          onDirty={setDirty}
          onSaved={onSaved}
        />
      )}
      <ConfirmSheet
        open={leaving}
        onOpenChange={setLeaving}
        title="Wyjść bez zapisu?"
        confirmLabel="Tak, wyjdź bez zapisu"
        onConfirm={onClose}
      >
        <p className="m-0">Zmiany w dyspozycjach tej osoby przepadną.</p>
      </ConfirmSheet>
    </Sheet>
  )
}

function Editor({
  period,
  person,
  firstMonth,
  lastMonth,
  openedMonth,
  today,
  onDirty,
  onSaved,
}: {
  period: PeriodOut
  person: PersonAvailabilityOut
  firstMonth: string
  lastMonth: string
  openedMonth: string
  today: Date
  onDirty: (dirty: boolean) => void
  onSaved: () => void
}) {
  const queryClient = useQueryClient()
  const save = useSavePersonAvailability({
    mutation: {
      onSuccess: ({ data }) => {
        // The answer is the person's row: the table under the window has the new days before it is read again.
        const row = data as PersonAvailabilityOut
        queryClient.setQueryData<availabilityGridResponse>(getAvailabilityGridQueryKey(period.id), (before) => {
          if (!before) return before
          const grid = before.data as AvailabilityGridOut
          const employees = grid.employees.map((each) => (each.id === row.id ? row : each))
          return { ...before, data: { ...grid, employees } } as availabilityGridResponse
        })
        void queryClient.invalidateQueries()
      },
    },
  })
  const [month, setMonth] = useState(openedMonth)
  const locked = useMemo(() => new Set(person.locked), [person.locked])
  const server = useMemo(() => marksFromServer(person.days), [person.days])
  // Only the manager's own changes are kept here and sent: what the person marks meanwhile is never undone.
  const [edits, setEdits] = useState<Marks>({})
  const [complete, setComplete] = useState(Boolean(person.submitted_at))
  const [tool, setTool] = useState<Tool>('cannot')
  const [openDay, setOpenDay] = useState<string | null>(null)
  const marks = useMemo(() => {
    const open = Object.entries(edits).filter(([date]) => !locked.has(date))
    return { ...server, ...Object.fromEntries(open) }
  }, [server, edits, locked])
  const marksRef = useRef(marks)
  const stroke = useRef<Marks | null>(null)
  useEffect(() => {
    marksRef.current = marks
  }, [marks])

  const apply = useCallback((changes: Marks) => {
    marksRef.current = { ...marksRef.current, ...changes }
    setEdits((before) => ({ ...before, ...changes }))
  }, [])
  const { paint, endStroke } = useDayPainting({ tool, locked, marksRef, stroke, apply, onOpenDay: setOpenDay })

  const { start, end } = monthBounds(month)
  const dates: string[] = []
  for (let d = parseDate(start); d <= parseDate(end); d = addDays(d, 1)) dates.push(toIsoDate(d))
  // From every month, not only the one on screen.
  const changed = Object.keys(marks)
    .filter((date) => !sameMark(markOf(marks, date), markOf(server, date)))
    .sort()
  // The person's own "Wyślij kierownikowi" stays; the manager only answers for them, or takes that back.
  const canComplete = period.status === 'collecting' && (!person.submitted_at || Boolean(person.submitted_by_manager))
  const completeChanged = canComplete && complete !== Boolean(person.submitted_at)
  const dirty = changed.length > 0 || completeChanged
  useEffect(() => onDirty(dirty), [dirty, onDirty])

  const now = toIsoDate(today)
  const from = firstShownDay(start, end, locked, now)
  const shown = dates.filter((date) => date >= firstGridDay(start, from))
  const open = dates.filter((date) => !locked.has(date))
  const allLocked = open.length === 0
  const closedLater = dates.some((date) => date >= now && locked.has(date))
  const arranged = open.filter((date) => person.arranged.includes(date)).length

  return (
    <div className="grid gap-4">
      <MonthPager
        month={month}
        onChange={setMonth}
        canGoBack={!save.isPending && month > firstMonth}
        canGoForward={!save.isPending && month < lastMonth}
      />
      {arranged > 0 && (
        <Note>
          Grafik na {arranged < open.length ? 'część tych dni' : 'te dni'} jest już ułożony. Zmiana dyspozycji go nie
          poprawi. Zrób to w zakładce „Grafik”.
        </Note>
      )}
      {closedLater && (
        <Note>
          Na szare dni grafik ułożył kierownik innego lokalu tej osoby. Zmianę dyspozycji uzgodnij z nim.
        </Note>
      )}

      {!allLocked && (
        <div className="sticky -top-4 z-10 -mx-4 -mt-3 grid gap-2 bg-paper px-4 pt-3 pb-2 [@media(max-height:500px)]:static">
          <p className="m-0 text-sm font-semibold">
            {tool === 'hours' ? 'Stuknij dzień, żeby ustawić godziny.' : 'Wybierz, a potem zaznacz dni:'}
          </p>
          <StatePicker label="Co zaznaczasz" value={tool === 'hours' ? null : tool} onChange={setTool} />
        </div>
      )}
      <AvailabilityCalendar
        key={month}
        start={start}
        end={end}
        from={from}
        marks={marks}
        disabled={allLocked || save.isPending}
        locked={locked}
        onPaint={paint}
        onStroke={endStroke}
        onOpenDay={tool === 'hours' ? setOpenDay : undefined}
      />
      {!allLocked && <HoursTool tool={tool} onChange={setTool} hint="Gdy może tylko przez część dnia" />}
      <DaysWithHours marks={marks} dates={shown} locked={locked} editable={!save.isPending} onOpen={setOpenDay} />

      {/* Always in sight: nothing here is saved by itself. */}
      <div className="sticky -bottom-(--below) z-10 -mx-4 -mb-(--below) grid gap-2 border-t border-line bg-paper px-4 pt-2 pb-(--below) [--below:max(24px,env(safe-area-inset-bottom))] [@media(max-height:500px)]:static">
        {canComplete && (
          // Ticked, the person is no longer among "Jeszcze nie wysłali".
          <CheckField
            label={`To już komplet dyspozycji tej osoby ${periodWords(period.start, period.end)}`}
            checked={complete}
            onChange={(event) => setComplete(event.target.checked)}
          />
        )}
        {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
        <Button
          wide
          disabled={!dirty || save.isPending}
          onClick={() =>
            save.mutate(
              {
                periodId: period.id,
                employeeId: person.id,
                data: {
                  days: changed.map((date) => toDayIn(date, markOf(marks, date))),
                  complete: completeChanged ? complete : null,
                },
              },
              { onSuccess: onSaved },
            )
          }
        >
          {save.isPending ? 'Zapisuję…' : 'Zapisz dyspozycje'}
        </Button>
      </div>

      {openDay && (
        <DayHoursSheet
          about="person"
          date={openDay}
          mark={markOf(marks, openDay)}
          onClose={() => setOpenDay(null)}
          onSave={(mark) => {
            apply({ [openDay]: mark })
            setOpenDay(null)
          }}
        />
      )}
    </div>
  )
}
