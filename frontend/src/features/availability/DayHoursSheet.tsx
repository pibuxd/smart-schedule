import { useState } from 'react'

import { Button } from '../../components/ui/button'
import { Select } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { cn } from '../../lib/cn'
import { dayTitle, hoursText, parseDate, shortTime, spanHours } from '../../lib/dates'
import { type AvailabilityState, hasHours, type Mark, overnight } from './marks'
import { StatePicker } from './StatePicker'

// Every half hour; "00:00" as an end means midnight.
const TIMES = Array.from({ length: 48 }, (_, i) => `${String(Math.floor(i / 2)).padStart(2, '0')}:${i % 2 ? '30' : '00'}`)

/** The half hours, plus a saved time between them ("09:15" from "nie mogę 9:15–11:45"), so the list shows it. */
function timesWith(value: string) {
  return TIMES.includes(value) ? TIMES : [...TIMES, value].sort()
}

function timeLabel(value: string, asEnd: boolean) {
  return asEnd && value === '00:00' ? '0:00 (północ)' : shortTime(value)
}

/** The same window for the person ("me") and for a manager changing someone else's day ("person"). */
const COPY = {
  me: {
    wholeDay: '„Nie mogę” jest na cały dzień. Możesz w części dnia? Wybierz „Mogę” i godziny, w których możesz.',
    only: 'Mogę tylko w tych godzinach',
    onlyHint: 'Poza tymi godzinami tego dnia nie dostaniesz zmiany.',
    both: 'Lub: mogę w obu',
    bothHint: 'Możesz dostać zmianę w każdym z przedziałów.',
    oneHint: 'Dostaniesz najwyżej jedną zmianę, w jednym z tych przedziałów.',
    outside: 'nie dostaniesz',
    many: 'Potem zaznacz dni, w które możesz w tych godzinach.',
  },
  person: {
    wholeDay: '„Nie mogę” jest na cały dzień. Ta osoba może w części dnia? Wybierz „Mogę” i godziny, w których może.',
    only: 'Może tylko w tych godzinach',
    onlyHint: 'Poza tymi godzinami tego dnia nie dostanie zmiany.',
    both: 'Lub: może w obu',
    bothHint: 'Może dostać zmianę w każdym z przedziałów.',
    oneHint: 'Dostanie najwyżej jedną zmianę, w jednym z tych przedziałów.',
    outside: 'ta osoba nie dostanie',
    many: 'Potem zaznacz dni, w które ta osoba może w tych godzinach.',
  },
}

/**
 * One day in detail: the state and, if needed, the hours. "Chętnie"/"Mogę" with hours = "I can only then";
 * "Nie mogę" is always the whole day (Piotr, 25.11.2026), so hours someone cannot work are marked as the hours they can.
 * Without a `date` it asks for the hours to mark many days with ("Godziny"): always hours, never "Nie mogę".
 */
export function DayHoursSheet({
  date,
  mark,
  about = 'me',
  onClose,
  onSave,
}: {
  date?: string
  mark: Mark
  about?: keyof typeof COPY
  onClose: () => void
  onSave: (mark: Mark) => void
}) {
  const copy = COPY[about]
  const many = date === undefined
  const [state, setState] = useState<AvailabilityState>(mark.state)
  const [limited, setLimited] = useState(hasHours(mark))
  // Hours saved with one end only ("do 15:00") run from or to midnight.
  const [from, setFrom] = useState(mark.from ?? (hasHours(mark) ? '00:00' : '14:00'))
  const [to, setTo] = useState(mark.to ?? (hasHours(mark) ? '00:00' : '22:00'))
  const [second, setSecond] = useState(Boolean(mark.from2 && mark.to2))
  const [from2, setFrom2] = useState(mark.from2 ?? '18:00')
  const [to2, setTo2] = useState(mark.to2 ?? '22:00')
  const [oneShift, setOneShift] = useState(Boolean(mark.oneShift))
  const wholeDay = state === 'cannot'
  const hours = limited && !wholeDay
  const two = hours && second
  const draft: Mark = hours
    ? {
        state,
        from,
        to,
        from2: two ? from2 : null,
        to2: two ? to2 : null,
        oneShift: two && oneShift,
      }
    : { state, from: null, to: null }
  const empty = hours && (from === to || (two && from2 === to2))
  // "Od 20:00 do 16:00" is more likely swapped fields than a 20-hour night, so it needs a second look.
  const longNight = hours && !empty && overnight(draft) && spanHours(from, to) > 12

  return (
    <Sheet
      open
      onOpenChange={(open) => !open && onClose()}
      title={many ? 'Wybierz godziny' : dayTitle(parseDate(date))}
      description={many ? copy.many : undefined}
    >
      <div className="grid gap-5">
        <StatePicker label="Stan dnia" value={state} onChange={setState} states={many ? ['neutral', 'prefer'] : undefined} />
        {wholeDay ? (
          <p className="m-0 text-sm text-ink-muted">
            {copy.wholeDay}
          </p>
        ) : many ? null : (
          <fieldset className="m-0 grid gap-2 border-0 p-0">
            <legend className="mb-2 font-semibold">Godziny</legend>
            {[false, true].map((option) => (
              <label
                key={String(option)}
                className={cn(
                  'choice flex min-h-(--touch) cursor-pointer items-center gap-3 rounded-md border-2 border-control bg-surface px-3 py-2',
                  limited === option && 'border-accent bg-accent-soft',
                )}
              >
                <input
                  type="radio"
                  name="hours-kind"
                  className="size-5 flex-none accent-accent"
                  checked={limited === option}
                  onChange={() => setLimited(option)}
                />
                <span>
                  {option ? copy.only : 'Cały dzień'}
                  {option && (
                    <span className="block text-sm text-ink-muted">{copy.onlyHint}</span>
                  )}
                </span>
              </label>
            ))}
          </fieldset>
        )}
        {hours && (
          <div className="grid gap-3">
            <div className="grid grid-cols-2 gap-3">
              <TimeSelect id="hours-from" label="Od" value={from} onChange={setFrom} asEnd={false} />
              <TimeSelect id="hours-to" label="Do" value={to} onChange={setTo} asEnd />
            </div>
            {longNight ? (
              <div role="alert" className="grid gap-2 rounded-md border-2 border-cannot bg-cannot-soft px-3 py-2">
                <p className="m-0 font-semibold text-cannot">
                  To {hoursText(spanHours(from, to))}: od {shortTime(from)} do {shortTime(to)} następnego dnia. Może godziny
                  są zamienione?
                </p>
                <Button
                  variant="secondary"
                  size="normal"
                  onClick={() => {
                    setFrom(to)
                    setTo(from)
                  }}
                >
                  Zamień: od {shortTime(to)} do {shortTime(from)}
                </Button>
              </div>
            ) : (
              (empty || overnight(draft)) && (
                <p className={cn('m-0 text-sm', empty ? 'text-cannot' : 'text-ink-muted')}>
                  {empty
                    ? 'Początek i koniec są takie same. Zmień jedną z godzin.'
                    : `Do ${shortTime(to)} następnego dnia, na przykład na nockę.`}
                </p>
              )
            )}
            {two ? (
              <div className="grid gap-3 rounded-md border border-line bg-surface p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">Drugi przedział</span>
                  <Button variant="quiet" size="normal" onClick={() => setSecond(false)}>
                    Usuń
                  </Button>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <TimeSelect id="hours-from-2" label="Od" value={from2} onChange={setFrom2} asEnd={false} />
                  <TimeSelect id="hours-to-2" label="Do" value={to2} onChange={setTo2} asEnd />
                </div>
                <fieldset className="m-0 grid gap-2 border-0 p-0">
                  <legend className="mb-1 font-semibold">Ile zmian tego dnia?</legend>
                  {[false, true].map((option) => (
                    <label
                      key={String(option)}
                      className={cn(
                        'choice flex min-h-(--touch) cursor-pointer items-center gap-3 rounded-md border-2 border-control bg-surface px-3 py-2',
                        oneShift === option && 'border-accent bg-accent-soft',
                      )}
                    >
                      <input
                        type="radio"
                        name="one-shift"
                        className="size-5 flex-none accent-accent"
                        checked={oneShift === option}
                        onChange={() => setOneShift(option)}
                      />
                      <span>
                        {option ? 'Albo: tylko jedna zmiana' : copy.both}
                        <span className="block text-sm text-ink-muted">
                          {option ? copy.oneHint : copy.bothHint}
                        </span>
                      </span>
                    </label>
                  ))}
                </fieldset>
              </div>
            ) : (
              <Button variant="secondary" size="normal" className="w-fit" onClick={() => setSecond(true)}>
                Dodaj drugi przedział
              </Button>
            )}
            {!empty && (
              <p className="m-0 rounded-md border border-line bg-paper px-3 py-2">
                Zmiany spoza godzin {shortTime(from)}–{to === '00:00' ? '24:00' : shortTime(to)}
                {two && ` i ${shortTime(from2)}–${to2 === '00:00' ? '24:00' : shortTime(to2)}`} {many ? 'w te dni' : 'tego dnia'} {copy.outside}.
              </p>
            )}
          </div>
        )}
        <Button wide disabled={empty} onClick={() => onSave(draft)}>
          {longNight
            ? `Tak, do ${shortTime(to)} następnego dnia. ${many ? 'Wybierz dni' : 'Zapisz'}`
            : many ? 'Wybierz dni' : 'Zapisz ten dzień'}
        </Button>
      </div>
    </Sheet>
  )
}

function TimeSelect({
  id,
  label,
  value,
  onChange,
  asEnd,
}: {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  asEnd: boolean
}) {
  return (
    <div className="grid min-w-0 grid-cols-1 gap-1.5">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      <Select
        id={id}
        value={value}
        onChange={onChange}
        className="min-h-(--touch-main) rounded-md text-lg tabular-nums"
        options={timesWith(value).map((time) => ({ value: time, label: timeLabel(time, asEnd) }))}
      />
    </div>
  )
}
