import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import type { LocationSetupOut, PositionOut, ShiftTypeOut, StaffingCellIn } from '../../api/generated/model'
import { useSaveStaffing } from '../../api/generated/staffing/staffing'
import { Button } from '../../components/ui/button'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { inputClass, Section } from '../../components/ui/field'
import { EmptyState, InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { WEEKDAY_HEADERS } from '../../lib/dates'
import { useManager } from './ManagerContext'
import { hhmm, shiftHours } from './shift-hours'

type Cell = { count: string; experienced: string; start: string; end: string }
type Cells = Record<string, Cell>
const emptyCell: Cell = { count: '', experienced: '', start: '', end: '' }
const cellKey = (shift: string, position: string, day: number) => `${shift}|${position}|${day}`
const staffingCells = (staffing: LocationSetupOut['staffing']): Cells =>
  Object.fromEntries(
    staffing.map((c) => [
      cellKey(c.shift_type_id, c.position_id, c.weekday),
      { count: String(c.count), experienced: String(c.experienced), start: c.start_time ?? '', end: c.end_time ?? '' },
    ]),
  )
/** What a cell means however it is written: "" = 0, "06:00" = "06:00:00". */
const meaning = (cell = emptyCell) =>
  [Number(cell.count), Number(cell.experienced), hhmm(cell.start), hhmm(cell.end)].join()

// One grid for every row, so that the days stand under each other. Narrower than `lg` the name of a row takes a line of
// its own over the seven fields, which then fit side by side on a phone.
const ROW =
  'grid grid-cols-7 items-center gap-x-1 gap-y-1.5 px-3 sm:gap-x-2 ' +
  'lg:grid-cols-[200px_repeat(7,minmax(56px,1fr))_168px] lg:gap-x-3 lg:px-4'
const NAME = 'col-span-full min-w-0 lg:col-span-1'
const NUMBER =
  'px-0 text-center tabular-nums [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none'

/**
 * "Obsada": how many people each shift needs, as one table with the days in columns. The rarer things come only where
 * they are used: how many of them must be experienced, and the hours of a shift without fixed ones.
 */
export function StaffingTable({ locationId, setup }: { locationId: string; setup: LocationSetupOut }) {
  const { readOnly } = useManager()
  const save = useSaveStaffing()
  const queryClient = useQueryClient()
  const [cells, setCells] = useState(() => staffingCells(setup.staffing))
  const [saved, setSaved] = useState(false)
  const [experience, setExperience] = useState(false)
  // Every change on this page reads the settings again: the new staffing comes in, but what was typed here and not
  // saved yet stays.
  const [read, setRead] = useState(setup.staffing)
  if (read !== setup.staffing) {
    const before = staffingCells(read)
    const typed = Object.entries(cells).filter(([key, cell]) => meaning(cell) !== meaning(before[key]))
    setRead(setup.staffing)
    setCells({ ...staffingCells(setup.staffing), ...Object.fromEntries(typed) })
  }

  if (!setup.shift_types.length || !setup.positions.length) {
    return (
      <Section title="Obsada">
        <EmptyState title="Najpierw stanowiska i zmiany">
          <p className="m-0">Najpierw dodaj wyżej stanowisko i zmianę. Wtedy ustawisz tu, ile osób potrzeba.</p>
        </EmptyState>
      </Section>
    )
  }

  const change = (key: string, field: keyof Cell, value: string) => {
    setSaved(false)
    setCells((now) => ({ ...now, [key]: { ...(now[key] ?? emptyCell), [field]: value } }))
  }

  const copyMonday = (shift: string, position: string) => {
    setSaved(false)
    setCells((now) => {
      const next = { ...now }
      const monday = now[cellKey(shift, position, 0)] ?? emptyCell
      for (let day = 1; day < 7; day++) next[cellKey(shift, position, day)] = monday
      return next
    })
  }

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    const values: StaffingCellIn[] = []
    for (const st of setup.shift_types) {
      for (const pos of setup.positions) {
        WEEKDAY_HEADERS.forEach((_, day) => {
          const cell = cells[cellKey(st.id, pos.id, day)]
          if (!Number(cell?.count)) return
          values.push({
            weekday: day,
            shift_type_id: st.id,
            position_id: pos.id,
            count: Number(cell.count),
            experienced: Number(cell.experienced),
            start_time: cell.start || null,
            end_time: cell.end || null,
          })
        })
      }
    }
    save.mutate(
      { locationId, data: { cells: values } },
      {
        onSuccess: () => {
          setSaved(true)
          void queryClient.invalidateQueries()
        },
      },
    )
  }

  const disabled = readOnly || save.isPending
  return (
    <Section title="Obsada" alwaysExplain description="Ile osób potrzeba na każdej zmianie. Puste pole = zero.">
      <form onSubmit={submit} className="grid min-w-0 gap-4">
        <fieldset disabled={disabled} className="m-0 min-w-0 rounded-md border border-line bg-surface p-0">
          <DayNames className="sticky top-0 z-10 hidden rounded-t-md border-b-2 border-ink bg-surface py-2 lg:grid" />
          {setup.shift_types.map((st) => (
            <section
              key={st.id}
              aria-label={`Obsada: ${st.name}`}
              className="grid grid-cols-1 gap-3 border-b border-line py-3 last:border-b-0"
            >
              <h3 className="m-0 px-3 text-base font-extrabold lg:px-4">
                {st.name} <span className="font-normal text-ink-muted">{shiftHours(st)}</span>
              </h3>
              <DayNames className="lg:hidden" />
              {setup.positions.map((pos) => (
                <PositionRows
                  key={pos.id}
                  shift={st}
                  position={pos}
                  cells={cells}
                  experience={experience}
                  onChange={change}
                  onCopyMonday={() => copyMonday(st.id, pos.id)}
                />
              ))}
            </section>
          ))}
        </fieldset>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={disabled}>
            Zapisz obsadę
          </Button>
          {!experience && (
            <Button type="button" variant="quiet" size="normal" disabled={disabled} onClick={() => setExperience(true)}>
              Ustaw, ilu ma być doświadczonych
            </Button>
          )}
          {saved && (
            <span role="status" className="font-semibold text-ink">
              Obsada zapisana.
            </span>
          )}
          {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
        </div>
      </form>
    </Section>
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
  shift,
  position,
  cells,
  experience,
  onChange,
  onCopyMonday,
}: {
  shift: ShiftTypeOut
  position: PositionOut
  cells: Cells
  /** The manager asked for the fields about experienced people everywhere. */
  experience: boolean
  onChange: (key: string, field: keyof Cell, value: string) => void
  onCopyMonday: () => void
}) {
  const name = `${shift.name}, ${position.name}`
  const week = WEEKDAY_HEADERS.map((day, i) => {
    const key = cellKey(shift.id, position.id, i)
    return { day, key, cell: cells[key] ?? emptyCell }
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
        {week.map(({ day, key, cell }) => (
          <input
            key={key}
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
        {week.some(({ cell }) => meaning(cell) !== meaning(week[0].cell)) && (
          // Under the fields on a phone, so that it does not push the one being filled in.
          <button
            type="button"
            onClick={onCopyMonday}
            className={cn(SMALL_BUTTON, 'col-span-full mb-[3px] justify-self-end lg:col-span-1 lg:mb-0 lg:justify-self-start')}
          >
            Cały tydzień jak pon.
            <span className="sr-only">: {name}</span>
          </button>
        )}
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
