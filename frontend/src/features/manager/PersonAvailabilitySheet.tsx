import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { usePersonAvailability, useSavePersonAvailability } from '../../api/generated/availability/availability'
import type { PeriodOut, PersonAvailabilityOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { ConfirmSheet } from '../../components/ui/confirm'
import { CheckField } from '../../components/ui/field'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { firstGridDay, firstShownDay } from '../../lib/calendar-weeks'
import { addDays, parseDate, toIsoDate } from '../../lib/dates'
import { AvailabilityCalendar } from '../availability/AvailabilityCalendar'
import { DayHoursSheet } from '../availability/DayHoursSheet'
import { DaysWithHours } from '../availability/DaysWithHours'
import { HoursTool } from '../availability/HoursTool'
import { markOf, type Marks, marksFromServer, sameMark, toDayIn } from '../availability/marks'
import { type Tool, useDayPainting } from '../availability/painting'
import { StatePicker } from '../availability/StatePicker'
import { periodTitle } from './words'

/**
 * The manager (or the Grafikomat team) enters or corrects a person's availability for the period on screen. Unlike the
 * person's own calendar it is saved with a button: the person gets one notification for all the days at once.
 */
export function PersonAvailabilitySheet({
  period,
  employeeId,
  name,
  today,
  onClose,
}: {
  period: PeriodOut
  employeeId: string
  name: string
  today: Date
  onClose: () => void
}) {
  // gcTime 0: opened again, it starts from what the person has marked since.
  const query = usePersonAvailability(period.id, employeeId, { query: { gcTime: 0 } })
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
      description={`Dyspozycje ${periodTitle(period.start, period.end)}`}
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
          today={today}
          onDirty={setDirty}
          onSaved={onClose}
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
  today,
  onDirty,
  onSaved,
}: {
  period: PeriodOut
  person: PersonAvailabilityOut
  today: Date
  onDirty: (dirty: boolean) => void
  onSaved: () => void
}) {
  const queryClient = useQueryClient()
  const save = useSavePersonAvailability({
    mutation: { onSuccess: () => void queryClient.invalidateQueries() },
  })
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

  const dates: string[] = []
  for (let d = parseDate(period.start); d <= parseDate(period.end); d = addDays(d, 1)) dates.push(toIsoDate(d))
  const changed = dates.filter((date) => !sameMark(markOf(marks, date), markOf(server, date)))
  // The person's own "Wyślij kierownikowi" stays; the manager only answers for them, or takes that back.
  const canComplete = period.status === 'collecting' && (!person.submitted_at || Boolean(person.submitted_by_manager))
  const completeChanged = canComplete && complete !== Boolean(person.submitted_at)
  const dirty = changed.length > 0 || completeChanged
  useEffect(() => onDirty(dirty), [dirty, onDirty])

  const from = firstShownDay(period.start, period.end, locked, toIsoDate(today))
  const shown = dates.filter((date) => date >= firstGridDay(period.start, from))
  const allLocked = locked.size === dates.length
  const closedLater = person.locked.some((date) => date >= toIsoDate(today))

  return (
    <div className="grid gap-4">
      {period.status !== 'collecting' && !allLocked && (
        <Note>
          Grafik na ten okres jest już {period.status === 'draft' ? 'ułożony' : 'opublikowany'}. Zmiana dyspozycji go nie
          poprawi. Zrób to w zakładce „Grafik”.
        </Note>
      )}
      {allLocked && !closedLater && <Note>Te dni już minęły, więc nic tu nie zmienisz.</Note>}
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
        start={period.start}
        end={period.end}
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

      {(!allLocked || canComplete) && (
        // Always in sight: nothing here is saved by itself.
        <div className="sticky -bottom-(--below) z-10 -mx-4 -mb-(--below) grid gap-2 border-t border-line bg-paper px-4 pt-2 pb-(--below) [--below:max(24px,env(safe-area-inset-bottom))] [@media(max-height:500px)]:static">
          {canComplete && (
            // Ticked, the person is no longer among "Jeszcze nie wysłali".
            <CheckField
              label="To już komplet dyspozycji tej osoby"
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
      )}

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
