import { useQueryClient } from '@tanstack/react-query'
import { MoveHorizontal } from 'lucide-react'
import { type ReactNode, useState } from 'react'

import type { FlexIn, GenerationRunOut } from '../../api/generated/model'
import { useGenerateSchedule } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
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
}: {
  target: ArrangeTarget
  disabled?: boolean
  onStarted?: (runs: GenerationRunOut[]) => void
}) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <Button variant="secondary" size="normal" onClick={() => setOpen(true)} disabled={disabled}>
        <MoveHorizontal aria-hidden="true" size={20} />
        Ułóż z widełkami
      </Button>
      {open && <FlexSheet onOpenChange={setOpen} target={target} onStarted={onStarted} />}
    </>
  )
}

function FlexSheet({
  onOpenChange,
  target,
  onStarted,
}: {
  onOpenChange: (open: boolean) => void
  target: ArrangeTarget
  onStarted?: (runs: GenerationRunOut[]) => void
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
    <Sheet open onOpenChange={onOpenChange} title="Ułożyć grafik z widełkami?" description="Trwa do minuty.">
      <div className="grid gap-4">
        <p className="m-0">
          Tam, gdzie przy zwykłych godzinach zostaje zmiana bez obsady, przesuniemy godziny zmian. Lokal będzie otwarty
          tak samo, a zasady lokalu obowiązują jak zawsze.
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
          <p className="m-0 rounded-sm border-l-4 border-cannot bg-cannot-soft px-3 py-2 text-ink">
            Stracisz ręczne poprawki bez przypięcia: {target.manualChanges}.
          </p>
        )}
        <p className="m-0 text-sm text-ink-muted">
          Dostaniesz szkic do poprawek, a przesunięte godziny opiszemy w „Uwagach” pod grafikiem. Przypięte zmiany,
          osoby wpisane mimo przeszkód i minione dni zostaną bez zmian.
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

/** Under a draft that has shifts without a person: what the manager can still try. `children` is the button. */
export function FlexNotice({ holes, children }: { holes: number; children: ReactNode }) {
  return (
    <section aria-label="Widełki godzin" className="grid justify-items-start gap-2">
      <Note tone="wait">
        Bez obsady: {shifts(holes)}. Możesz spróbować ułożyć grafik z widełkami, czyli z przesuniętymi godzinami zmian.
        To może potrwać do minuty.
      </Note>
      {children}
    </section>
  )
}
