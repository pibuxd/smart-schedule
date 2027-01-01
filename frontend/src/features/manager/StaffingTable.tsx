import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import type {
  LocationSetupOut, PositionOut, ShiftTypeOut, SpareStaffingCellIn, StaffingCellIn,
} from '../../api/generated/model'
import { useSaveStaffing } from '../../api/generated/staffing/staffing'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { inputClass, Section } from '../../components/ui/field'
import { CardTitle } from '../../components/ui/heading'
import { EmptyState, InlineError, Note } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { WEEKDAY_HEADERS } from '../../lib/dates'
import { NextStepLink } from './FirstSteps'
import { useManager } from './ManagerContext'
import { SaveBar } from './SaveBar'
import { hhmm, shiftHours } from './shift-hours'
import { countWords } from './words'

type Cell = { count: string; experienced: string; start: string; end: string }
type Cells = Record<string, Cell>
const emptyCell: Cell = { count: '', experienced: '', start: '', end: '' }
/** The number of the main set of shifts; the spare ones have the next numbers, up to `MAX_SETS`. */
const MAIN = 1
const MAX_SETS = 5
const dayKey = (set: number, day: number) => `${set}|${day}`
const setName = (number: number) => (number === MAIN ? 'Zestaw główny' : `Zestaw zapasowy ${number - 1}`)
const cellKey = (set: number, shift: string, position: string, day: number) => `${set}|${shift}|${position}|${day}`
const staffingCells = ({ staffing, spare_staffing }: LocationSetupOut): Cells =>
  Object.fromEntries(
    [...staffing.map((c) => ({ ...c, staffing_set: MAIN })), ...spare_staffing].map((c) => [
      cellKey(c.staffing_set, c.shift_type_id, c.position_id, c.weekday),
      { count: String(c.count), experienced: String(c.experienced), start: c.start_time ?? '', end: c.end_time ?? '' },
    ]),
  )
/** What a cell means however it is written: "" = 0, "06:00" = "06:00:00". */
const meaning = (cell = emptyCell) =>
  [Number(cell.count), Number(cell.experienced), hhmm(cell.start), hhmm(cell.end)].join()
/** The same for a whole day: hours and experience of a cell with nobody say nothing. */
const needs = (cell = emptyCell) => (Number(cell.count) ? meaning(cell) : '')

// One grid for every row, so that the days stand under each other. Narrower than `lg` the name of a row takes a line of
// its own over the seven fields, which then fit side by side on a phone.
const ROW =
  'grid grid-cols-7 items-center gap-x-1 gap-y-1.5 px-3 sm:gap-x-2 ' +
  'lg:grid-cols-[200px_repeat(7,minmax(56px,1fr))] lg:gap-x-3 lg:px-4'
const NAME = 'col-span-full min-w-0 lg:col-span-1'
const NUMBER =
  'px-0 text-center [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none'

/**
 * "Obsada": how many people each shift needs, as one table with the days in columns. The rarer things come only where
 * they are used: how many of them must be experienced, and the hours of a shift without fixed ones.
 *
 * A weekday may have spare sets of shifts (docs/plan.md section 83). One set is on screen at a time; a spare one works
 * only on the days switched on in it, each of which starts as a copy of the main set.
 */
export function StaffingTable({ locationId, setup }: { locationId: string; setup: LocationSetupOut }) {
  const { readOnly } = useManager()
  const save = useSaveStaffing()
  const queryClient = useQueryClient()
  const [cells, setCells] = useState(() => staffingCells(setup))
  const [saved, setSaved] = useState(false)
  const [chosen, setChosen] = useState(MAIN)
  const [added, setAdded] = useState<number[]>([])
  // Days switched on or off here (`dayKey`); the others are on when somebody works then. A day does not go off while its
  // only number is being typed again.
  const [switched, setSwitched] = useState<Record<string, boolean>>({})
  const [reminder, setReminder] = useState('')
  const [experience, setExperience] = useState(false)
  // Every change on this page reads the settings again: the new staffing comes in, but what was typed here and not
  // saved yet stays.
  const [read, setRead] = useState(setup)
  if (read !== setup) {
    const before = staffingCells(read)
    const typed = Object.entries(cells).filter(([key, cell]) => meaning(cell) !== meaning(before[key]))
    setRead(setup)
    setCells({ ...staffingCells(setup), ...Object.fromEntries(typed) })
  }

  if (!setup.shift_types.length || !setup.positions.length) {
    return (
      <Section title="Obsada">
        <EmptyState title="Najpierw stanowiska i zmiany">
          <p className="m-0">Dodaj je wyżej. Potem ustawisz tu, ile osób potrzeba.</p>
        </EmptyState>
      </Section>
    )
  }

  const rows = setup.shift_types.flatMap((st) => setup.positions.map((pos) => ({ st, pos })))
  const isOpen = (number: number, day: number) =>
    rows.some(({ st, pos }) => Number(cells[cellKey(number, st.id, pos.id, day)]?.count) > 0)
  const isOn = (number: number, day: number) => switched[dayKey(number, day)] ?? isOpen(number, day)
  const days = WEEKDAY_HEADERS.map((name, day) => ({ name, day }))
  const spare = Array.from({ length: MAX_SETS - 1 }, (_, i) => MAIN + 1 + i).filter(
    (number) => added.includes(number) || days.some(({ day }) => isOpen(number, day)),
  )
  const shown = spare.includes(chosen) ? chosen : MAIN
  const free = Array.from({ length: MAX_SETS - 1 }, (_, i) => MAIN + 1 + i).find((number) => !spare.includes(number))
  const sameAsMain = days.filter(
    ({ day }) =>
      shown !== MAIN && isOpen(shown, day) &&
      rows.every(({ st, pos }) =>
        needs(cells[cellKey(shown, st.id, pos.id, day)]) === needs(cells[cellKey(MAIN, st.id, pos.id, day)])),
  )

  /** Days when a set has fewer places than the main one: the schedule would show no holes with fewer people at work. */
  const places = (number: number, day: number) =>
    rows.reduce((sum, { st, pos }) => sum + (Number(cells[cellKey(number, st.id, pos.id, day)]?.count) || 0), 0)
  const smaller = (shown === MAIN ? spare : [shown])
    .map((number) => ({
      number,
      names: days.filter(({ day }) => isOpen(number, day) && places(number, day) < places(MAIN, day)).map(({ name }) => name),
    }))
    .filter(({ names }) => names.length > 0)

  /** Fill one day of a set from another set of that day; without `from` the day is emptied. */
  const copied = (to: number, day: number, from?: number): Cells =>
    Object.fromEntries(
      rows.map(({ st, pos }) => [
        cellKey(to, st.id, pos.id, day),
        (from && cells[cellKey(from, st.id, pos.id, day)]) || emptyCell,
      ]),
    )
  const update = (changes: Cells[], remind = '') => {
    setSaved(false)
    setReminder(remind)
    setCells((now) => Object.assign({}, now, ...changes) as Cells)
  }
  const addSet = () => {
    if (!free) return
    setAdded((now) => [...now, free])
    setChosen(free)
  }
  const switchDay = (day: number, on: boolean) => {
    setSwitched((now) => ({ ...now, [dayKey(shown, day)]: on }))
    update([copied(shown, day, on ? MAIN : undefined)])
  }
  const removeSet = () => {
    setSwitched((now) => ({ ...now, ...Object.fromEntries(days.map(({ day }) => [dayKey(shown, day), false])) }))
    setAdded((now) => now.filter((number) => number !== shown))
    update(days.map(({ day }) => copied(shown, day)), `${setName(shown)} usunięty. Zapisz obsadę, żeby tak zostało.`)
    setChosen(MAIN)
  }
  const makeMain = () => {
    const swapped = days.filter(({ day }) => isOpen(shown, day))
    update(
      swapped.flatMap(({ day }) => [copied(MAIN, day, shown), copied(shown, day, MAIN)]),
      'Zestawy zamienione miejscami. Zapisz obsadę, żeby tak zostało.',
    )
    setChosen(MAIN)
  }

  const change = (key: string, field: keyof Cell, value: string) => {
    setSaved(false)
    const [set, , , day] = key.split('|')
    if (Number(set) !== MAIN) setSwitched((now) => ({ ...now, [dayKey(Number(set), Number(day))]: true }))
    setCells((now) => ({ ...now, [key]: { ...(now[key] ?? emptyCell), [field]: value } }))
  }

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    const values = (number: number): StaffingCellIn[] =>
      rows.flatMap(({ st, pos }) =>
        days.flatMap(({ day }) => {
          const cell = cells[cellKey(number, st.id, pos.id, day)]
          if (!Number(cell?.count)) return []
          return {
            weekday: day,
            shift_type_id: st.id,
            position_id: pos.id,
            count: Number(cell.count),
            experienced: Number(cell.experienced),
            start_time: cell.start || null,
            end_time: cell.end || null,
          }
        }),
      )
    const others: SpareStaffingCellIn[] = spare.flatMap((number) =>
      values(number).map((cell) => ({ ...cell, staffing_set: number })),
    )
    save.mutate(
      { locationId, data: { cells: values(MAIN), spare: others } },
      {
        onSuccess: () => {
          setSaved(true)
          setReminder('')
          void queryClient.invalidateQueries()
        },
      },
    )
  }


  const disabled = readOnly || save.isPending
  const stored = staffingCells(setup)
  const dirty = !saved && Object.keys({ ...stored, ...cells }).some((key) => needs(cells[key]) !== needs(stored[key]))
  const weekly = days.reduce((sum, { day }) => sum + places(MAIN, day), 0)
  return (
    <Section title="Obsada" alwaysExplain description="Ile osób potrzeba na każdej zmianie. Puste pole = zero.">
      <form onSubmit={submit} className="grid min-w-0 gap-4">
        <div className="grid gap-3 empty:hidden">
          {spare.length > 0 && (
            <div role="group" aria-label="Zestaw zmian" className="flex flex-wrap gap-2">
              {[MAIN, ...spare].map((number) => (
                <Tile key={number} pressed={number === shown} onClick={() => setChosen(number)}>
                  {setName(number)}
                </Tile>
              ))}
            </div>
          )}
          {spare.length > 0 && (
            // Under both sets: ticking the whole week in a spare one does not switch the whole week at once.
            <p className="m-0 text-ink-muted">
              Grafikomat wybiera zestaw dla każdego dnia osobno. Zapasowy wchodzi tylko w te dni, w które przy głównym
              zostałaby zmiana bez obsady albo ktoś miałby dwie zmiany lub za krótki odpoczynek.
            </p>
          )}
          {smaller.map(({ number, names }) => (
            <Note key={number} tone="warn" role="status">
              {setName(number)} ma mniej miejsc niż główny: {names.join(', ')}. Gdy wejdzie, część osób może nie dostać
              zmiany, a grafik nie pokaże braków.
            </Note>
          ))}
          {shown !== MAIN && (
            <div className="grid gap-2">
              <span id="spare-days" className="font-semibold">Dni, w które można go użyć</span>
              <div role="group" aria-labelledby="spare-days" className="flex flex-wrap gap-2">
                {days.map(({ name, day }) => {
                  const on = isOn(shown, day)
                  return (
                    <Tile
                      key={day}
                      pressed={on}
                      disabled={disabled || (!on && !isOpen(MAIN, day))}
                      onClick={() => switchDay(day, !on)}
                    >
                      {name}
                    </Tile>
                  )
                })}
              </div>
              <p className="m-0 text-sm text-ink-muted">
                Włączony dzień zaczyna od kopii głównego zestawu. Zmień w nim liczby osób.
              </p>
              {sameAsMain.length > 0 && (
                <p role="status" className="m-0 text-sm font-semibold text-prefer-not">
                  Taki sam jak główny: {sameAsMain.map(({ name }) => name).join(', ')}. Bez zmian nic nie daje.
                </p>
              )}
              <div className="flex flex-wrap gap-3">
                <Button type="button" variant="quiet" size="normal" disabled={disabled || !days.some(({ day }) => isOpen(shown, day))} onClick={makeMain}>
                  Ustaw jako główny
                </Button>
                <Button type="button" variant="quiet" size="normal" disabled={disabled} onClick={removeSet}>
                  Usuń ten zestaw
                </Button>
              </div>
            </div>
          )}
        </div>
        <Card as="fieldset" kind="list" disabled={disabled}>
          <DayNames className="sticky top-0 z-10 hidden rounded-t-md border-b-2 border-ink bg-surface py-2 lg:grid" />
          {setup.shift_types.map((st) => (
            <section
              key={st.id}
              aria-label={`Obsada: ${st.name}`}
              className="grid grid-cols-1 gap-3 border-b border-line py-3 last:border-b-0"
            >
              <CardTitle as="h3" className="px-3 lg:px-4">
                {st.name} <span className="font-normal text-ink-muted">{shiftHours(st)}</span>
              </CardTitle>
              <DayNames className="lg:hidden" />
              {setup.positions.map((pos) => (
                <PositionRows
                  key={`${shown}|${pos.id}`}
                  set={shown}
                  isDayOff={(day) => shown !== MAIN && !isOn(shown, day)}
                  shift={st}
                  position={pos}
                  cells={cells}
                  experience={experience}
                  onChange={change}
                />
              ))}
            </section>
          ))}
        </Card>
        <div className="flex flex-wrap items-center gap-3 empty:hidden">
          {!experience && (
            <Button type="button" variant="quiet" size="normal" disabled={disabled} onClick={() => setExperience(true)}>
              Ustaw, ilu ma być doświadczonych
            </Button>
          )}
          {free && (
            <Button type="button" variant="quiet" size="normal" disabled={disabled} onClick={addSet}>
              Dodaj zapasowy zestaw zmian
            </Button>
          )}
        </div>
        <SaveBar stays={dirty || saved}>
          <Button type="submit" variant={dirty ? 'primary' : 'secondary'} disabled={disabled}>
            {save.isPending ? 'Zapisuję…' : 'Zapisz obsadę'}
          </Button>
          <span role="status" className="font-semibold empty:hidden">
            {saved
              ? `Zapisane. ${countWords(weekly, ['miejsce', 'miejsca', 'miejsc'])} w tygodniu.`
              : reminder || (dirty && 'Masz niezapisane zmiany.')}
          </span>
          {saved && <NextStepLink locationId={locationId} after="staffing" />}
          {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
        </SaveBar>
      </form>
    </Section>
  )
}

/** A tile that stays pressed while chosen. */
function Tile({ pressed, disabled, onClick, children }: {
  pressed: boolean
  disabled?: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <button type="button" aria-pressed={pressed} disabled={disabled} onClick={onClick} className="choice px-3">
      {children}
    </button>
  )
}

/** The names of the days over their columns; each field says its own day to a screen reader. */
function DayNames({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={cn(ROW, className)}>
      <span className="hidden lg:block" />
      {WEEKDAY_HEADERS.map((day) => (
        <span key={day} className="text-center text-sm font-semibold text-ink-muted">
          {day}
        </span>
      ))}
    </div>
  )
}

/** One position on one shift: how many people each day, and under it what only some shifts need. */
function PositionRows({
  set,
  isDayOff,
  shift,
  position,
  cells,
  experience,
  onChange,
}: {
  set: number
  /** A spare set does not work that day, so there is nothing to fill in. */
  isDayOff: (day: number) => boolean
  shift: ShiftTypeOut
  position: PositionOut
  cells: Cells
  /** The manager asked for the fields about experienced people everywhere. */
  experience: boolean
  onChange: (key: string, field: keyof Cell, value: string) => void
}) {
  const name = `${shift.name}, ${position.name}`
  const week = WEEKDAY_HEADERS.map((day, i) => {
    const key = cellKey(set, shift.id, position.id, i)
    return { day, key, cell: cells[key] ?? emptyCell, off: isDayOff(i) }
  })
  // Kept while a number is being typed again: an emptied field must not take its row away.
  const [used, setUsed] = useState(false)
  const quota = experience || used || week.some(({ cell }) => Number(cell.experienced) > 0)
  if (quota && !used) setUsed(true)
  const open = week.filter(({ cell }) => Number(cell.count) > 0)
  return (
    <div className="grid grid-cols-1 gap-1.5">
      <div className={ROW}>
        <span className={cn(NAME, 'font-semibold')}>{position.name}</span>
        {week.map(({ day, key, cell, off }) => (
          <input
            key={key}
            disabled={off}
            type="number"
            inputMode="numeric"
            min={0}
            max={50}
            placeholder="0"
            aria-label={`${name}, ${day}`}
            value={cell.count}
            onChange={(e) => onChange(key, 'count', e.target.value)}
            className={cn(inputClass, NUMBER, 'font-semibold')}
          />
        ))}
      </div>
      {quota && (
        <div className={ROW}>
          <span className={cn(NAME, 'text-sm text-ink-muted lg:text-right')}>w tym doświadczonych</span>
          {week.map(({ day, key, cell }) => (
            <input
              key={key}
              type="number"
              inputMode="numeric"
              min={0}
              max={Number(cell.count) || 0}
              placeholder="0"
              disabled={!Number(cell.count)}
              aria-label={`${name}, ${day}: w tym doświadczonych`}
              value={cell.experienced}
              onChange={(e) => onChange(key, 'experienced', e.target.value)}
              className={cn(inputClass, NUMBER, 'border')}
            />
          ))}
        </div>
      )}
      {shift.kind === 'flexible' && open.length > 0 && (
        <div className="grid gap-1.5 px-3 lg:px-4">
          <span className="text-sm text-ink-muted">Godziny tej zmiany</span>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            {open.map(({ day, key, cell }) => (
              <span key={key} className="flex min-w-0 items-center gap-1.5">
                <span className="w-10 shrink-0 font-semibold">{day}</span>
                <Time label={`${name}, ${day}: od`} value={cell.start} onChange={(v) => onChange(key, 'start', v)} />
                –
                <Time label={`${name}, ${day}: do`} value={cell.end} onChange={(v) => onChange(key, 'end', v)} />
              </span>
            ))}
          </div>
          {open.some(({ cell }) => !(cell.start || shift.start_time) || !(cell.end || shift.end_time)) && (
            <p className="m-0 text-sm font-semibold text-prefer-not">
              Uzupełnij początek i koniec zmiany, zanim ułożysz grafik.
            </p>
          )}
        </div>
      )}
    </div>
  )
}

function Time({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) {
  return (
    <input
      type="time"
      step="any"
      aria-label={label}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className={cn(inputClass, 'w-auto min-w-0 px-2')}
    />
  )
}
