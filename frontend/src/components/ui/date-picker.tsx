import * as Popover from '@radix-ui/react-popover'
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

import { calendarWeeks } from '../../lib/calendar-weeks'
import { cn } from '../../lib/cn'
import {
  addDays,
  dayAndMonth,
  dayTitle,
  fullDate,
  monthName,
  parseDate,
  shiftMonth,
  toIsoDate,
  WEEKDAY_HEADERS,
  weekdayShort,
} from '../../lib/dates'
import { Button } from './button'
import { openerLook, POPUP } from './opener-look'

type Choice = {
  /** "2026-12-26", or "" while no day is chosen. */
  value: string
  onChange: (date: string) => void
  min?: string
  max?: string
  /** Only these days can be chosen (sorted), e.g. the days that have a shift. */
  days?: string[]
  /** A red number on a day, with the words a screen reader says about it. */
  marks?: Map<string, { count: number; words: string }>
}

type PickerProps = Choice & {
  /** Names the calendar, and the button together with the chosen day ("Od dnia: pon 1 marca 2027"). */
  label: string
  id?: string
  look?: keyof typeof openerLook
  /** What the button says instead of the chosen date. */
  shown?: string
  required?: boolean
  disabled?: boolean
  describedBy?: string
  className?: string
}

/** In pixels: from the calendar to its button and to the edge of the screen, and its own frame (top and bottom). */
const GAP = 6
const EDGE = 12
const FRAME = 4

/** Choosing a day from a month that opens under a button, in place of the system's calendar or a long list of dates. */
export function DatePicker({
  label,
  id,
  look = 'field',
  shown,
  required = false,
  disabled,
  describedBy,
  className,
  ...choice
}: PickerProps) {
  const { value, onChange, min, max, days } = choice
  const [open, setOpen] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  const box = useRef<HTMLDivElement>(null)
  // What the calendar opens at: the button, or, on a screen too low for a whole month above or under it, a line from
  // which the month reaches the bottom of the screen. Better to cover the button than to cut the last week off.
  const anchor = useRef({
    getBoundingClientRect: () => {
      const button = opener.current?.getBoundingClientRect() ?? new DOMRect()
      const needs = GAP + (box.current?.scrollHeight ?? 0) + FRAME + EDGE
      if (needs <= Math.max(button.top, window.innerHeight - button.bottom)) return button
      return new DOMRect(button.x, Math.max(window.innerHeight - needs, 0), button.width, 0)
    },
  })
  const date = value ? parseDate(value) : null
  const words =
    shown ?? (date ? `${weekdayShort(date)} ${days ? dayAndMonth(date) : fullDate(date)}` : 'Wybierz dzień')
  const choose = (next: string) => {
    onChange(next)
    setOpen(false)
  }
  return (
    <div className={cn('relative grid min-w-0 grid-cols-1', className)}>
      {/* Not seen: the browser still checks the form with it and says what is wrong ("Wypełnij to pole"). */}
      <input
        type="date"
        aria-hidden="true"
        tabIndex={-1}
        value={value}
        min={min}
        max={max}
        required={required}
        disabled={disabled}
        onChange={() => {}}
        className="peer pointer-events-none absolute inset-0 opacity-0"
      />
      <Popover.Root open={open} onOpenChange={setOpen} modal>
        <Popover.Anchor virtualRef={anchor} />
        <Popover.Trigger
          ref={opener}
          id={id}
          aria-label={`${label}: ${words}`}
          aria-describedby={describedBy}
          disabled={disabled}
          className={cn(openerLook[look], 'relative peer-focus:border-accent')}
        >
          <span className={cn('min-w-0 truncate', !date && 'text-ink-muted')}>{words}</span>
          <CalendarDays aria-hidden="true" size={20} className="shrink-0 text-accent group-disabled/opener:text-ink-muted" />
        </Popover.Trigger>
        <Popover.Portal>
          <Popover.Content
            ref={box}
            aria-label={`${label}: kalendarz`}
            align="start"
            sideOffset={GAP}
            collisionPadding={EDGE}
            onOpenAutoFocus={(event) => {
              event.preventDefault()
              box.current?.querySelector<HTMLElement>('[data-date][tabindex="0"]')?.focus()
            }}
            className={cn(
              POPUP,
              'max-h-(--radix-popover-content-available-height) w-[min(20.5rem,var(--radix-popover-content-available-width))]',
              'overflow-y-auto p-2 outline-none',
            )}
          >
            <Calendar {...choice} onChange={choose} />
            {!required && !days && value && (
              <Button variant="quiet" size="normal" wide className="mt-2" onClick={() => choose('')}>
                Wyczyść
              </Button>
            )}
          </Popover.Content>
        </Popover.Portal>
      </Popover.Root>
    </div>
  )
}

function Calendar({ value, onChange, min, max, days, marks }: Choice) {
  const today = toIsoDate(new Date())
  const from = days?.[0] ?? min
  const to = days?.at(-1) ?? max
  const [month, setMonth] = useState(() => within(value || today, from, to).slice(0, 7))
  // The one day that Tab reaches; the arrow keys move it.
  const [cursor, setCursor] = useState(value)
  const grid = useRef<HTMLDivElement>(null)
  const moved = useRef(false)
  useEffect(() => {
    if (moved.current) grid.current?.querySelector<HTMLElement>(`[data-date="${cursor}"]`)?.focus()
    moved.current = false
  }, [cursor])

  const can = (date: string) => within(date, from, to) === date && (!days || days.includes(date))
  const oneMonth = from !== undefined && from.slice(0, 7) === to?.slice(0, 7)
  const last = toIsoDate(addDays(parseDate(`${shiftMonth(month, 1)}-01`), -1))
  const weeks = calendarWeeks(`${month}-01`, last)
  const choosable = weeks.flat().filter((date): date is string => date !== null && can(date))
  const reachable = choosable.includes(cursor) ? cursor : (choosable.find((date) => date >= today) ?? choosable[0])

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const at = (event.target as HTMLElement).dataset.date
    const step = STEPS[event.key]
    if (!at || !step) return
    event.preventDefault()
    // The next day in that direction that can be chosen.
    let next = parseDate(at)
    do next = addDays(next, step)
    while (!can(toIsoDate(next)) && within(toIsoDate(next), from, to) === toIsoDate(next))
    const iso = toIsoDate(next)
    if (!can(iso)) return
    moved.current = true
    setMonth(iso.slice(0, 7))
    setCursor(iso)
  }

  return (
    <div className="grid gap-1.5">
      <div className="flex items-center justify-between gap-2 pb-1">
        <Button
          variant="quiet"
          size="normal"
          className="min-w-(--touch) px-0"
          aria-label="Poprzedni miesiąc"
          disabled={from !== undefined && month <= from.slice(0, 7)}
          onClick={() => setMonth(shiftMonth(month, -1))}
        >
          <ChevronLeft aria-hidden="true" size={22} />
        </Button>
        <span aria-live="polite" className="font-extrabold">
          {monthName(month)}
        </span>
        <Button
          variant="quiet"
          size="normal"
          className="min-w-(--touch) px-0"
          aria-label="Następny miesiąc"
          disabled={to !== undefined && month >= to.slice(0, 7)}
          onClick={() => setMonth(shiftMonth(month, 1))}
        >
          <ChevronRight aria-hidden="true" size={22} />
        </Button>
      </div>
      <div className="grid grid-cols-7 text-center text-xs font-semibold text-ink-muted" aria-hidden="true">
        {WEEKDAY_HEADERS.map((day) => (
          <span key={day}>{day}</span>
        ))}
      </div>
      {/* Six weeks high in every month, so that the arrows stay under the finger that turns the pages. */}
      <div
        ref={grid}
        onKeyDown={onKeyDown}
        className={cn('grid grid-cols-7 gap-0.5', !oneMonth && 'grid-rows-[repeat(6,minmax(var(--touch),auto))]')}
      >
        {weeks.flat().map((date, i) => {
          if (!date) return <span key={`empty-${i}`} />
          const mark = marks?.get(date)
          return (
            <button
              key={date}
              type="button"
              data-date={date}
              tabIndex={date === reachable ? 0 : -1}
              disabled={!can(date)}
              aria-pressed={date === value}
              aria-current={date === today ? 'date' : undefined}
              aria-label={`${dayTitle(parseDate(date))}${mark ? `, ${mark.words}` : ''}`}
              onClick={() => onChange(date)}
              className={cn(
                'relative grid min-h-(--touch) cursor-pointer place-items-center rounded-sm border-2 border-transparent font-semibold tabular-nums',
                'hover:bg-accent-soft disabled:cursor-not-allowed disabled:bg-transparent disabled:font-normal disabled:text-ink-muted disabled:opacity-50',
                date === today && 'border-control',
                date === value && 'border-accent bg-accent text-accent-ink hover:bg-accent',
              )}
            >
              {parseDate(date).getDate()}
              {mark && (
                <span
                  aria-hidden="true"
                  className="absolute -top-1 -right-0.5 min-w-4.5 rounded-full border border-surface bg-cannot px-1 text-xs leading-4 font-semibold text-accent-ink"
                >
                  {mark.count}
                </span>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

const STEPS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }

/** The date itself, or the end of the range it is past. */
function within(date: string, from: string | undefined, to: string | undefined): string {
  if (from && date < from) return from
  if (to && date > to) return to
  return date
}

/** `DatePicker` among the fields of a form: the label above it, a hint under it. */
export function DateField({
  label,
  hint,
  className,
  ...props
}: Omit<PickerProps, 'id' | 'look' | 'shown' | 'describedBy'> & { hint?: ReactNode }) {
  const id = useId()
  const hintId = useId()
  return (
    <div className={cn('grid grid-cols-1 content-start gap-1', className)}>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <DatePicker id={id} label={label} describedBy={hint ? hintId : undefined} {...props} />
      {hint && (
        <p id={hintId} className="m-0 text-sm text-ink-muted">
          {hint}
        </p>
      )}
    </div>
  )
}
