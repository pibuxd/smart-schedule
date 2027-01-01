import { useQueryClient } from '@tanstack/react-query'
import { MoveHorizontal } from 'lucide-react'
import { type ReactNode, type RefObject, useId, useState } from 'react'

import type { FlexIn, GenerationRunOut, VersionOut } from '../../api/generated/model'
import { useGenerateSchedule } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { Disclosure } from '../../components/ui/disclosure'
import { CardTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { InlineError, Note } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import type { ArrangeTarget } from './ArrangeSchedule'
import { shifts } from './words'

const hoursWord = (hours: number) => {
  const text = String(hours).replace('.', ',')
  if (hours === 1) return '1 godzina'
  return `${text} ${Number.isInteger(hours) && hours >= 5 ? 'godzin' : 'godziny'}`
}

const HALF_HOURS = [30, 60, 90, 120, 150, 180, 210, 240]
const MOVES = HALF_HOURS.map((minutes) => ({
  value: String(minutes),
  label: minutes === 30 ? '30 minut' : hoursWord(minutes / 60),
}))
const lengths = (from: number, to: number) =>
  Array.from({ length: to - from + 1 }, (_, i) => ({ value: String((from + i) * 60), label: hoursWord(from + i) }))
const SHORTEST = lengths(2, 8)
const LONGEST = lengths(6, 14)
const POSITIONS = [
  { value: 'apart', label: 'Każde stanowisko osobno' },
  { value: 'together', label: 'Wszystkie stanowiska razem' },
]

const USUAL: Required<FlexIn> = { minutes: 120, shortest: 240, longest: 600, together: false }

/** The limits the manager chose last time in this location, kept in this browser only. */
const KEY = (locationId: string) => `grafikomat.widelki.${locationId}`

function remembered(locationId: string): Required<FlexIn> {
  try {
    const saved = JSON.parse(window.localStorage.getItem(KEY(locationId)) ?? 'null') as Partial<FlexIn> | null
    if (!saved) return USUAL
    const known = (options: { value: string }[], value: unknown, usual: number) =>
      options.some((o) => o.value === String(value)) ? Number(value) : usual
    return {
      minutes: known(MOVES, saved.minutes, USUAL.minutes),
      shortest: known(SHORTEST, saved.shortest, USUAL.shortest),
      longest: known(LONGEST, saved.longest, USUAL.longest),
      together: saved.together === true,
    }
  } catch {
    return USUAL
  }
}

function remember(locationId: string, flex: FlexIn) {
  try {
    window.localStorage.setItem(KEY(locationId), JSON.stringify(flex))
  } catch {
    // A browser that keeps nothing: the usual limits next time.
  }
}

/**
 * "Ułóż z widełkami" (docs/plan.md section 97): arranging in which the hours of shifts may move, within the limits
 * the manager gives here, on the days where the usual hours leave a shift without a person. Only ever started by
 * this button; "Ułóż grafik" never moves hours.
 */
export function FlexButton({
  target,
  disabled,
  onStarted,
  returnFocus,
}: {
  target: ArrangeTarget
  disabled?: boolean
  onStarted?: (runs: GenerationRunOut[]) => void
  /** What gets the focus once it has started, when this button goes away then. */
  returnFocus?: RefObject<HTMLElement | null>
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button variant="secondary" size="normal" onClick={() => setOpen(true)} disabled={disabled}>
        <MoveHorizontal aria-hidden="true" size={20} />
        Ułóż z widełkami
      </Button>
      {open && <FlexSheet onOpenChange={setOpen} target={target} onStarted={onStarted} returnFocus={returnFocus} />}
    </>
  )
}

export function FlexSheet({
  onOpenChange,
  target,
  onStarted,
  returnFocus,
}: {
  onOpenChange: (open: boolean) => void
  target: ArrangeTarget
  onStarted?: (runs: GenerationRunOut[]) => void
  returnFocus?: RefObject<HTMLElement | null>
}) {
  const generate = useGenerateSchedule()
  const queryClient = useQueryClient()
  const [flex, setFlex] = useState(() => remembered(target.locationId))
  const wrong = flex.shortest > flex.longest

  const start = () =>
    generate.mutate(
      { data: { period_ids: [target.periodId], flex } },
      {
        onSuccess: (response) => {
          remember(target.locationId, flex)
          void queryClient.invalidateQueries()
          onStarted?.(response.data as GenerationRunOut[])
          onOpenChange(false)
        },
      },
    )

  return (
    <Sheet
      open
      onOpenChange={onOpenChange}
      title="Ułożyć grafik z widełkami?"
      description="Trwa do minuty."
      returnFocus={returnFocus}
    >
      <div className="grid gap-4">
        <p className="m-0">
          Tam, gdzie przy zwykłych godzinach zostaje zmiana bez obsady, przesuniemy godziny zmian. Lokal będzie otwarty
          tak samo. Zasad „bez wyjątków” nie złamiemy, a zwykłą zasadę tylko wtedy, gdy dzięki temu ktoś weźmie zmianę.
        </p>
        <SelectField
          label="O ile najwyżej przesunąć godziny"
          value={String(flex.minutes)}
          onChange={(value) => setFlex({ ...flex, minutes: Number(value) })}
          options={MOVES}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label="Najkrótsza zmiana"
            value={String(flex.shortest)}
            onChange={(value) => setFlex({ ...flex, shortest: Number(value) })}
            options={SHORTEST}
          />
          <SelectField
            label="Najdłuższa zmiana"
            value={String(flex.longest)}
            onChange={(value) => setFlex({ ...flex, longest: Number(value) })}
            options={LONGEST}
          />
        </div>
        <SelectField
          label="Stanowiska"
          value={flex.together ? 'together' : 'apart'}
          onChange={(value) => setFlex({ ...flex, together: value === 'together' })}
          options={POSITIONS}
          hint={
            flex.together
              ? 'Tego dnia godziny przesuną się tak samo na każdym stanowisku.'
              : 'Godziny jednego stanowiska mogą się przesunąć, a innego zostać.'
          }
        />
        {target.manualChanges > 0 && (
          <Note tone="error">Stracisz ręczne poprawki bez przypięcia: {target.manualChanges}.</Note>
        )}
        <p className="m-0 text-sm text-ink-muted">
          Dostaniesz szkic do poprawek. Pod grafikiem zobaczysz, które godziny się przesunęły i co ten grafik łamie.
          Przypięte zmiany, osoby wpisane mimo przeszkód i minione dni zostaną bez zmian.
        </p>
        {wrong && <InlineError>Najkrótsza zmiana nie może być dłuższa niż najdłuższa.</InlineError>}
        {generate.isError && <InlineError>{errorMessage(generate.error, NETWORK_PROBLEM)}</InlineError>}
        <Button wide onClick={start} disabled={generate.isPending || wrong}>
          {generate.isPending ? 'Zaczynam…' : 'Ułóż z widełkami'}
        </Button>
      </div>
    </Sheet>
  )
}

/** Over a draft that has shifts without a person: what the manager can still try. `children` is the button. */
export function FlexNotice({ holes, children }: { holes: number; children: ReactNode }) {
  return (
    <section aria-label="Widełki godzin" className="max-lg:order-1">
      <Note tone="warn" className="items-center" action={<div className="pb-[3px]">{children}</div>}>
        Bez obsady: {shifts(holes)}. Możesz spróbować ułożyć grafik z widełkami, czyli z przesuniętymi godzinami zmian.
      </Note>
    </section>
  )
}

/** So many broken rules stay in view; the rest unfolds. */
const BROKEN_SHOWN = 8

/**
 * Under a schedule whose hours moved: what it breaks of the ordinary rules about people's time, who and when. First what
 * the moved shifts break, then the others. Only for information, worked out from the schedule as it is now, so it
 * changes with the manager's own changes.
 */
export function FlexBroken({
  data,
}: {
  data: Pick<VersionOut, 'flex_broken' | 'flex_broken_elsewhere' | 'shifts'>
}) {
  const titleId = useId()
  if (!data.shifts.some((shift) => shift.moved_hours)) return null
  const moved = data.flex_broken
  const others = data.flex_broken_elsewhere
  return (
    <section aria-labelledby={titleId} className="grid gap-2">
      <CardTitle id={titleId}>
        Co łamie ten grafik z widełkami
      </CardTitle>
      {moved.length + others.length === 0 && (
        <p className="m-0 text-ink-muted">Nic. Ten grafik trzyma się zasad o czasie pracy i odpoczynku.</p>
      )}
      {moved.length > 0 && (
        <>
          <p className="m-0 font-semibold">Zmiany z przesuniętymi godzinami:</p>
          <BrokenList items={moved.slice(0, BROKEN_SHOWN)} />
          {moved.length > BROKEN_SHOWN && (
            <Disclosure summary={`Pokaż pozostałe (${moved.length - BROKEN_SHOWN})`}>
              <BrokenList items={moved.slice(BROKEN_SHOWN)} />
            </Disclosure>
          )}
        </>
      )}
      {others.length > 0 && moved.length === 0 && (
        <p className="m-0">Zmiany z przesuniętymi godzinami trzymają się zasad.</p>
      )}
      {others.length > 0 &&
        (moved.length + others.length > BROKEN_SHOWN ? (
          <Disclosure summary={`Pozostałe zmiany (${others.length})`}>
            <BrokenList items={others} />
          </Disclosure>
        ) : (
          <>
            <p className="m-0 font-semibold">Pozostałe zmiany:</p>
            <BrokenList items={others} />
          </>
        ))}
    </section>
  )
}

function BrokenList({ items }: { items: string[] }) {
  return (
    <ul className="m-0 grid list-disc gap-1 pl-5 marker:text-ink-muted">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  )
}
