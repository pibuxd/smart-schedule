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
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import { useIsFetching, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Download, Plus } from 'lucide-react'
import {
  type CSSProperties,
  type Ref,
  type RefObject,
  useCallback,
  useEffect,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from 'react'
import { flushSync } from 'react-dom'

import type { CheckOut, DropCheckOut, ShiftFitOut, VersionOut, VersionShiftOut } from '../../api/generated/model'
import {
  getScheduleCsvUrl,
  getScheduleVersionQueryKey,
  getScheduleXlsxUrl,
  useAddScheduleSeat,
  useChangeAssignments,
  useCheckScheduleChanges,
  useEmployeeFit,
  useShiftDropChecks,
} from '../../api/generated/scheduling/scheduling'
import { ABOVE_BOTTOM_BAR } from '../../components/ui/bottom-bar'
import { Button } from '../../components/ui/button'
import { HELPER_BUTTON, SMALL_BUTTON } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { Menu } from '../../components/ui/menu'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { EmptyState, Note } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { parseDate, shortTime, weekdayIndex } from '../../lib/dates'
import { dragWords } from '../../lib/drag-words'
import { goTo } from '../../lib/focus'
import { useAssistantDrawer } from './assistant-drawer'
import { ClashQuestion } from './ClashQuestion'
import { DayStrip } from './DayStrip'
import { firstDay, type StripDay } from './day-strip'
import { type DropCheck, dropWords, isDropTarget } from './drop-preview'
import { AddShiftSheet } from './OwnHours'
import { buildGrid, type GridColumn, swapChanges } from './schedule-grid'
import { breachesByShift, inGridOrder, type Lead, nextHole } from './schedule-leading'
import { ScheduleRibbon } from './ScheduleRibbon'
import { Legend, ShiftChip } from './ShiftChip'
import { ShiftSheet } from './ShiftSheet'
import { addedShift, shortDay } from './words'

type Change = { shift_id: string; employee_id: string | null }
/** A change that breaks a hard rule, waiting for the manager's "save anyway". */
type Override = { changes: Change[]; problems: string[]; done: string }

const DAY_WIDTH_REM = 7.5
/** The narrowest column that still shows a first name and the beginning of a surname. */
const COLUMN_WIDTH_REM = 8.5
/** As wide as the panel of a shift beside the grid (`Drawer`), and the window from which both fit. */
const PANEL_WIDTH = 420
const WIDE_WINDOW = '(min-width: 80rem)'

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

/** Leading to a shift from outside the grid: a number of the card, a row of the lists under it. */
export type GridHandle = {
  showHole: () => void
  /** `from` is the button that leads there: "Wróć do listy" goes back to it. */
  show: (lead: Lead, from: HTMLElement) => void
}

/** The shifts a button led to; `text` is what is wrong there, `from` the button. */
type Led = { shiftIds: string[]; at: number; text?: string; from?: HTMLElement }

/**
 * The schedule: days in rows, kinds of shift in columns, a phone shows one day. People are dragged between shifts; a shift
 * opens its card, beside the grid where the window has room for both.
 */
export function ScheduleGrid({ data, ref }: { data: VersionOut; ref?: Ref<GridHandle> }) {
  const grid = useMemo(() => buildGrid(data.shifts, data.period.start, data.period.end), [data])
  const { columns, rows } = grid
  const inOrder = useMemo(() => inGridOrder(grid), [grid])
  const byId = useMemo(() => new Map(data.shifts.map((s) => [s.id, s])), [data])
  const breaches = useMemo(() => breachesByShift(data.rules), [data])
  // `side`: where its card opens beside the grid; null = over it.
  const [open, setOpen] = useState<{ id: string; side: 'left' | 'right' | null } | null>(null)
  const opened = open ? (byId.get(open.id) ?? null) : null
  const chip = useRef<HTMLElement | null>(null)
  const chatOpen = useAssistantDrawer()?.open ?? false
  const [led, setLed] = useState<Led | null>(null)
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
  const holes = days.some((d) => d.holes > 0)
  const section = useRef<HTMLElement>(null)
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
    '--grid-cols': `${DAY_WIDTH_REM}rem repeat(${Math.max(columns.length, 1)}, minmax(0, 1fr))`,
    '--grid-min': wide ? minWidth : '0px',
  } as CSSProperties
  // Then the headings and the days under them are two boxes that scroll sideways together: one box would need a
  // scroll bar of its own up and down as well, next to the page's.
  const headings = useRef<HTMLDivElement>(null)
  const body = useRef<HTMLDivElement>(null)
  const together = (from: RefObject<HTMLElement | null>, to: RefObject<HTMLElement | null>) => () => {
    if (from.current && to.current) to.current.scrollLeft = from.current.scrollLeft
  }

  /** Brings a shift into view with the focus on it. A phone shows one day, so first its day has to be there. */
  const goToShift = (id: string, next: Led, keepCard = false): HTMLElement | null => {
    flushSync(() => {
      setDay(byId.get(id)?.date ?? day)
      setLed(next)
      setMessage(null)
      if (!keepCard) setOpen(null)
    })
    const element = section.current?.querySelector<HTMLElement>(`[data-shift="${id}"]`) ?? null
    goTo(element)
    return element
  }
  const showHole = () => {
    const hole = nextHole(inOrder, day, led?.shiftIds[led.at] ?? open?.id ?? null)
    if (!hole) return
    // A card that is open beside the grid goes along, so empty shifts can be filled one after another.
    const follows = open?.side != null
    const element = goToShift(hole.id, { shiftIds: [hole.id], at: 0 }, follows)
    if (follows && element) openShift(hole, element)
  }
  const goToDay = (date: string) => {
    const hole = inOrder.find((s) => s.date === date && !s.employee_id)
    if (hole) return void goToShift(hole.id, { shiftIds: [hole.id], at: 0 })
    flushSync(() => {
      setDay(date)
      setLed(null)
    })
    goTo(section.current?.querySelector<HTMLElement>(`[data-day="${date}"]`))
  }
  useImperativeHandle(ref, () => ({
    showHole,
    show: ({ shiftIds, text }, from) => {
      const here = shiftIds.filter((id) => byId.has(id))
      if (here.length > 0) goToShift(here[0], { shiftIds: here, at: 0, text, from })
    },
  }))

  const openShift = (shift: VersionShiftOut, element: HTMLElement) => {
    const { left, right } = element.getBoundingClientRect()
    const covered = { left: left < PANEL_WIDTH, right: right > window.innerWidth - PANEL_WIDTH }
    const before = open?.side ?? 'right'
    const roomy = !chatOpen && (window.matchMedia?.(WIDE_WINDOW).matches ?? false)
    chip.current = element
    setMessage(null)
    setLed(null)
    setDay(shift.date)
    // Where it does not cover the shift it is about; another shift keeps the side if it can.
    setOpen({ id: shift.id, side: roomy ? (covered[before] ? (before === 'left' ? 'right' : 'left') : before) : null })
  }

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
    setLed(null)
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
        {editable && 'Dodaj zmiany ręcznie albo ustaw'}
        {!editable && 'Ustaw'} obsadę w ustawieniach lokalu i ułóż grafik jeszcze raz.
      </p>
    </EmptyState>
  )
  if (empty && !editable) return empty
  const manyDays = days.length > 1

  return (
    <section
      ref={section}
      className={cn('grid grid-cols-1 gap-3', manyDays ? '[--ribbon:calc(4.25rem+env(safe-area-inset-top))]' : '[--ribbon:env(safe-area-inset-top)]')}
      aria-label="Grafik"
    >
      {empty}
      {/* On a phone under the day, so that the people come first. */}
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3 max-lg:order-1">
        <div className="flex flex-wrap items-end gap-3 max-sm:w-full">
          {editable && (
            <Button variant="secondary" size="normal" className="mb-[3px] max-sm:flex-1" onClick={() => addShift(day)}>
              <Plus aria-hidden="true" size={20} />
              Dodaj zmianę
            </Button>
          )}
          {/* The version on screen, a draft too. */}
          <Menu
            label="Pobierz"
            icon={Download}
            variant="secondary"
            className="mb-[3px] max-sm:flex-1"
            items={[
              { label: 'Pobierz do Excela', hint: 'Tabela jak na ekranie i godziny każdej osoby.', href: getScheduleXlsxUrl(data.id) },
              { label: 'Pobierz CSV', hint: 'Prosta lista, jedna zmiana w wierszu.', href: getScheduleCsvUrl(data.id) },
            ]}
          />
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
        <Legend
          className="xl:min-w-96 xl:flex-1 xl:justify-end"
          person={dragging ? 'dragged' : picked ? 'picked' : null}
          hours={data.shifts.some((s) => s.changed_from || s.hours_report)}
          broken={[...breaches.values()].some((list) => list.some((breach) => !breach.together))}
        />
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
      {manyDays && (
        <ScheduleRibbon
          days={days}
          selected={day}
          today={data.today}
          onDay={goToDay}
          onNextHole={showHole}
          className="sticky top-0 z-30 -mb-3 hidden h-(--ribbon) bg-paper pt-[env(safe-area-inset-top)] lg:flex"
        />
      )}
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
        <Card ref={box} className="p-0" style={gridStyle}>
          <div role="table" aria-label="Zmiany dzień po dniu">
            <div
              ref={headings}
              role="rowgroup"
              onScroll={together(headings, body)}
              className={cn(
                'sticky top-(--ribbon) z-20 hidden rounded-t-lg border-b-2 border-ink bg-surface lg:block',
                wide && 'overflow-x-auto',
              )}
            >
              <div role="row" className="grid min-w-(--grid-min) grid-cols-(--grid-cols)">
                <span role="columnheader" className="sticky left-0 rounded-tl-lg bg-surface px-3 py-2 text-sm font-semibold text-ink-muted">
                  Dzień
                </span>
                {columns.map((c) => (
                  <span key={c.key} role="columnheader" className="grid min-w-0 content-start px-2 py-2 leading-tight wrap-anywhere">
                    <span className="font-semibold">{c.shiftTypeName || 'Zmiana'}</span>
                    {c.positionName && <span>{c.positionName}</span>}
                    <span className="text-sm text-ink-muted">{columnHours(c) || 'dodane ręcznie'}</span>
                  </span>
                ))}
              </div>
            </div>
            <div
              ref={body}
              role="rowgroup"
              // A box that scrolls is scrolled with the keyboard too.
              tabIndex={wide ? 0 : undefined}
              onScroll={together(body, headings)}
              className={cn(wide && 'lg:overflow-x-auto')}
            >
              {rows.map((row, i) => {
                const date = parseDate(row.date)
                const weekday = weekdayIndex(date)
                return (
                  <div
                    key={row.date}
                    role="row"
                    className={cn(
                      'grid gap-3 rounded-lg p-3 sm:max-lg:grid-cols-2 lg:min-w-(--grid-min) lg:grid-cols-(--grid-cols) lg:gap-0 lg:rounded-none lg:border-b lg:border-line lg:p-0 lg:last:rounded-b-lg lg:last:border-b-0',
                      weekday >= 5 ? 'lg:bg-grid' : 'bg-surface',
                      // The month reads week by week.
                      weekday === 0 && i > 0 && 'lg:border-t-2 lg:border-t-control',
                      row.date !== day && 'max-lg:hidden',
                    )}
                  >
                    <div
                      role="rowheader"
                      data-day={row.date}
                      tabIndex={-1}
                      className="sticky left-0 z-10 grid content-start justify-items-start gap-2 bg-inherit py-2.5 pr-1 pl-3 font-semibold -outline-offset-3 max-lg:hidden lg:scroll-mt-40"
                    >
                      {shortDay(row.date)}
                      {/* Also on days that have passed: somebody came to help. */}
                      {editable && (
                        <button
                          type="button"
                          onClick={() => addShift(row.date)}
                          aria-label={`Dodaj zmianę, ${shortDay(row.date)}`}
                          className={cn(HELPER_BUTTON, 'gap-1 px-2')}
                        >
                          <Plus aria-hidden="true" size={16} />
                          Zmiana
                        </button>
                      )}
                    </div>
                    {columns.map((column) => {
                      const cell = row.cells[column.key] ?? []
                      return (
                        <div
                          key={column.key}
                          role="cell"
                          className={cn('grid min-w-0 content-start gap-1 lg:p-1', cell.length === 0 && 'hidden lg:grid')}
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
                              aria-label={`Dodaj miejsce: ${columnName(column)}, ${shortDay(row.date)}`}
                              className={PLUS}
                            >
                              <Plus aria-hidden="true" size={20} />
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
                              breaches={breaches.get(shift.id)}
                              marked={led?.shiftIds.includes(shift.id) || (open?.side != null && open.id === shift.id)}
                              onOpen={(element) => openShift(shift, element)}
                            />
                          ))}
                        </div>
                      )
                    })}
                  </div>
                )
              })}
            </div>
          </div>
          {!inOrder.some((shift) => shift.date === day) && (
            <p className="m-0 p-3 text-ink-muted lg:hidden">Tego dnia nie ma zmian.</p>
          )}
        </Card>
        <DragOverlay dropAnimation={null} modifiers={[withinWindow]}>{dragging && <DragCard dragging={dragging} target={target} check={check} />}</DragOverlay>
      </DndContext>
      {holes && (
        <Button variant="secondary" size="normal" className="lg:hidden" onClick={showHole}>
          <AlertTriangle aria-hidden="true" size={20} />
          Następny brak
        </Button>
      )}
      {message && (
        // A month is several screens long, so the answer to a tap or a drop stays at the bottom of the screen.
        <Note
          role="status"
          tone={message.bad ? 'error' : 'done'}
          className={cn('sticky z-20 order-2 shadow-sheet', ABOVE_BOTTOM_BAR)}
        >
          {message.text}
        </Note>
      )}
      {led?.text && !message && (
        <Note
          role="status"
          className={cn('sticky z-20 order-2 items-center shadow-sheet', ABOVE_BOTTOM_BAR)}
          action={
            <div className="flex flex-wrap gap-2 pb-[3px]">
              {led.shiftIds.length > 1 && (
                <button
                  type="button"
                  className={SMALL_BUTTON}
                  onClick={() => {
                    const at = (led.at + 1) % led.shiftIds.length
                    goToShift(led.shiftIds[at], { ...led, at })
                  }}
                >
                  Następna zmiana ({led.at + 1} z {led.shiftIds.length})
                </button>
              )}
              <button
                type="button"
                className={SMALL_BUTTON}
                onClick={() => {
                  setLed(null)
                  goTo(led.from)
                }}
              >
                Wróć do listy
              </button>
            </div>
          }
        >
          {led.text}
        </Note>
      )}
      <ShiftSheet
        versionId={data.id}
        locationId={data.location_id}
        shift={opened}
        breaches={opened ? breaches.get(opened.id) : undefined}
        side={chatOpen ? null : (open?.side ?? null)}
        opener={chip}
        editable={editable}
        published={data.status === 'published'}
        onNextHole={holes ? showHole : undefined}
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
            <Note tone="warn">
              {override.problems.map((problem) => (
                <p key={problem} className="m-0">{problem}</p>
              ))}
            </Note>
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
