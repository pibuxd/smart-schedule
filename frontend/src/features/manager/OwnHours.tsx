import { useQueryClient } from '@tanstack/react-query'
import { Clock, ShieldAlert } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'

import type { CheckOut, LocationSetupOut, NewShiftIn, VersionOut, VersionShiftOut } from '../../api/generated/model'
import {
  useAddShift,
  useChangeShiftHours,
  useCheckNewShift,
  useCheckShiftHours,
} from '../../api/generated/scheduling/scheduling'
import { useLocationSetup } from '../../api/generated/staffing/staffing'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { DateField } from '../../components/ui/date-picker'
import { TextField } from '../../components/ui/field'
import { CardTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { isTime, lengthText, minutesBetween } from '../schedule/hours'
import { ClashQuestion } from './ClashQuestion'

// Hours the manager writes by hand in a draft: a new shift in any hours ("Dodaj zmianę") and other hours of a shift that
// is already there ("Zmień godziny"). The location's settings stay as they are.

type SaveOptions = { force?: boolean; remove_clashes?: boolean }

/** What a check found in the way of saving: another shift of the person, or rules (which the manager may overrule). */
function Obstacles({
  check,
  busy,
  onSave,
  onCancel,
}: {
  check: CheckOut
  busy: boolean
  onSave: (options: SaveOptions) => void
  onCancel: () => void
}) {
  const titleId = useId()
  if (check.clashes.length > 0) {
    return <ClashQuestion check={check} busy={busy} onMove={(force) => onSave({ force, remove_clashes: true })} onCancel={onCancel} />
  }
  const problems = check.problems.map((problem) => <InlineError key={problem}>{problem}</InlineError>)
  if (!check.can_force) return <div className="grid gap-2">{problems}</div>
  return (
    <Card kind="ask" role="alertdialog" aria-labelledby={titleId} className="grid gap-2">
      <span id={titleId} className="font-semibold">
        Zapisać mimo to?
      </span>
      {problems}
      <div className="flex flex-wrap gap-2">
        <Button size="normal" disabled={busy} onClick={() => onSave({ force: true })}>
          <ShieldAlert aria-hidden="true" size={20} />
          Zapisz mimo to
        </Button>
        <Button variant="secondary" size="normal" disabled={busy} onClick={onCancel}>
          Anuluj
        </Button>
      </div>
    </Card>
  )
}

/** From – to, with how long that is. An end before the start is the next morning. */
function HoursFields({
  start,
  end,
  onStart,
  onEnd,
}: {
  start: string
  end: string
  onStart: (value: string) => void
  onEnd: (value: string) => void
}) {
  const valid = isTime(start) && isTime(end)
  return (
    <div className="grid gap-1">
      <div className="grid grid-cols-2 gap-3">
        <TextField label="Od" type="time" required value={start} onChange={(event) => onStart(event.target.value)} />
        <TextField label="Do" type="time" required value={end} onChange={(event) => onEnd(event.target.value)} />
      </div>
      <p role="status" className="m-0 text-sm text-ink-muted empty:hidden">
        {valid && start === end && 'Początek i koniec są takie same.'}
        {valid &&
          start !== end &&
          `Razem ${lengthText(minutesBetween(start, end))}${end < start ? ', do następnego dnia' : ''}.`}
      </p>
    </div>
  )
}

// ----------------------------------------------------------------------------------------------- a new shift

/** Nobody yet: the shift is added empty and the generator may fill it. */
const NOBODY = 'nobody'

export function AddShiftSheet({
  data,
  date,
  onClose,
  onAdded,
}: {
  data: VersionOut
  /** The day it opens at; null = closed. */
  date: string | null
  onClose: () => void
  onAdded: (shift: VersionShiftOut) => void
}) {
  return (
    <Sheet
      open={date !== null}
      onOpenChange={(open) => !open && onClose()}
      title="Dodaj zmianę"
      description="W dowolnych godzinach, bez zmiany ustawień lokalu."
    >
      {date !== null && <AddShiftForm data={data} date={date} onAdded={onAdded} />}
    </Sheet>
  )
}

function AddShiftForm({
  data,
  date: opened,
  onAdded,
}: {
  data: VersionOut
  date: string
  onAdded: (shift: VersionShiftOut) => void
}) {
  // The version names only the positions it already uses; a shift by hand may be on any position of the location.
  const setup = useLocationSetup(data.location_id)
  const positions = setup.data?.status === 200 ? (setup.data.data as LocationSetupOut).positions : data.positions
  const [person, setPerson] = useState('')
  const [date, setDate] = useState(opened)
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [chosenPosition, setPosition] = useState('')
  const [obstacles, setObstacles] = useState<CheckOut | null>(null)
  const check = useCheckNewShift()
  const add = useAddShift()
  const queryClient = useQueryClient()

  const people = data.employees.filter((e) => e.active)
  const employee = people.find((e) => e.id === person)
  const possible = employee ? positions.filter((p) => employee.position_ids.includes(p.id)) : positions
  // With one position there is nothing to choose.
  const position = possible.length === 1 ? possible[0].id : possible.some((p) => p.id === chosenPosition) ? chosenPosition : ''
  const busy = check.isPending || add.isPending
  const ready = !!person && !!position && isTime(start) && isTime(end) && start !== end

  // What was found is about the fields as they were.
  const edit =
    <T,>(set: (value: T) => void) =>
    (value: T) => {
      set(value)
      setObstacles(null)
      check.reset()
      add.reset()
    }

  const body: NewShiftIn = {
    date,
    start_time: start,
    end_time: end,
    position_id: position,
    employee_id: person === NOBODY ? null : person,
  }
  const save = (options: SaveOptions = {}) =>
    add.mutate(
      { versionId: data.id, data: { ...body, ...options } },
      {
        onSuccess: (response) => {
          void queryClient.invalidateQueries()
          onAdded(response.data as VersionShiftOut)
        },
        onError: () => setObstacles(null),
      },
    )
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!ready || busy) return
    add.reset()
    check.mutate(
      { versionId: data.id, data: body },
      {
        onSuccess: (response) => {
          const found = response.data as CheckOut
          if (found.ok) save()
          else setObstacles(found)
        },
      },
    )
  }
  const error = check.error ?? add.error

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <SelectField
        label="Osoba"
        value={person}
        onChange={edit(setPerson)}
        options={[
          { value: '', label: 'Wybierz osobę' },
          ...people.map((e) => ({ value: e.id, label: e.name })),
          { value: NOBODY, label: 'Na razie nikt (zmiana bez obsady)' },
        ]}
      />
      <DateField label="Dzień" value={date} onChange={edit(setDate)} min={data.period.start} max={data.period.end} />
      <HoursFields start={start} end={end} onStart={edit(setStart)} onEnd={edit(setEnd)} />
      {employee && possible.length === 0 ? (
        <InlineError>
          {employee.name} nie ma żadnego stanowiska w tym lokalu. Dodaj je najpierw w „Pracownicy”.
        </InlineError>
      ) : (
        (possible.length !== 1 || positions.length > 1) && (
          <SelectField
            label="Stanowisko"
            value={position}
            onChange={edit(setPosition)}
            disabled={possible.length === 1}
            options={[
              ...(position ? [] : [{ value: '', label: 'Wybierz stanowisko' }]),
              ...possible.map((p) => ({ value: p.id, label: p.name })),
            ]}
          />
        )
      )}
      {error && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
      {obstacles && <Obstacles check={obstacles} busy={busy} onSave={save} onCancel={() => setObstacles(null)} />}
      {!(obstacles?.can_force || obstacles?.clashes.length) && (
        <Button type="submit" wide disabled={!ready || busy}>
          {busy ? 'Zapisuję…' : 'Dodaj zmianę'}
        </Button>
      )}
    </form>
  )
}

// ----------------------------------------------------------------------------------------------- other hours of a shift

/** The planned hours of one shift of a draft and "Zmień godziny": only for this place, not for the whole shift type. */
export function PlannedHours({ versionId, shift, onDone }: { versionId: string; shift: VersionShiftOut; onDone: () => void }) {
  const [open, setOpen] = useState(false)
  return (
    <Card as="section" className="grid gap-2" aria-label="Godziny zmiany">
      <CardTitle as="h3" className="flex items-center gap-1.5">
        <Clock aria-hidden="true" size={20} /> Godziny zmiany
      </CardTitle>
      <p className="m-0">
        {shift.start_time}–{shift.end_time}
        {shift.moved_hours ? ', przesunięte widełkami' : shift.own_hours && ', wpisane ręcznie'}
      </p>
      {open ? (
        <PlannedHoursForm versionId={versionId} shift={shift} onDone={onDone} />
      ) : (
        <Button variant="secondary" size="normal" className="w-fit" onClick={() => setOpen(true)}>
          Zmień godziny
        </Button>
      )}
    </Card>
  )
}

function PlannedHoursForm({ versionId, shift, onDone }: { versionId: string; shift: VersionShiftOut; onDone: () => void }) {
  const [start, setStart] = useState(shift.start_time)
  const [end, setEnd] = useState(shift.end_time)
  const [obstacles, setObstacles] = useState<CheckOut | null>(null)
  const check = useCheckShiftHours()
  const change = useChangeShiftHours()
  const queryClient = useQueryClient()
  const busy = check.isPending || change.isPending
  const same = start === shift.start_time && end === shift.end_time
  const ready = isTime(start) && isTime(end) && start !== end && !same

  const edit = (set: (value: string) => void) => (value: string) => {
    set(value)
    setObstacles(null)
    check.reset()
    change.reset()
  }
  const address = { versionId, shiftId: shift.id }
  const save = (options: SaveOptions = {}) =>
    change.mutate(
      { ...address, data: { start_time: start, end_time: end, ...options } },
      {
        onSuccess: () => {
          void queryClient.invalidateQueries()
          onDone()
        },
        onError: () => setObstacles(null),
      },
    )
  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!ready || busy) return
    change.reset()
    check.mutate(
      { ...address, data: { start_time: start, end_time: end } },
      {
        onSuccess: (response) => {
          const found = response.data as CheckOut
          if (found.ok) save()
          else setObstacles(found)
        },
      },
    )
  }
  const error = check.error ?? change.error

  return (
    <form className="grid gap-3" onSubmit={submit}>
      <HoursFields start={start} end={end} onStart={edit(setStart)} onEnd={edit(setEnd)} />
      {shift.shift_type_id && (
        <p className="m-0 text-sm text-ink-muted">
          Zmieniasz tylko to miejsce tego dnia. Zostanie tak też, gdy ułożysz grafik od nowa.
        </p>
      )}
      {error && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
      {obstacles && <Obstacles check={obstacles} busy={busy} onSave={save} onCancel={() => setObstacles(null)} />}
      {!(obstacles?.can_force || obstacles?.clashes.length) && (
        <Button type="submit" size="normal" className="w-fit" disabled={!ready || busy}>
          {busy ? 'Zapisuję…' : 'Zapisz godziny'}
        </Button>
      )}
    </form>
  )
}
