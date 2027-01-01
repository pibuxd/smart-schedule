import { useCallback, useEffect, useRef } from 'react'

import { cn } from '../../lib/cn'
import { dayTitle, parseDate, WEEKDAY_HEADERS } from '../../lib/dates'
import { calendarWeeks } from '../../lib/calendar-weeks'
import { cellHours, describeMark, type Mark, markOf, type Marks } from './marks'
import { StateIcon } from './StateIcon'

/** How far a finger moves before it is clear whether it goes sideways (marks days) or up and down (scrolls). */
const DECIDE_PX = 8
/** Points checked along the way between two moves, so a quick finger does not jump over a day. */
const STEP_PX = 16
/** A thumb moves in an arc: a stroke stays in its week until the finger is this far (in day heights) from its middle. */
const WEEK_REACH = 0.85

/** The mouse button or the finger that is down on the calendar. */
type Press = {
  id: number
  mouse: boolean
  /** Marks days now; a finger that has not moved yet may still turn out to scroll. */
  painting: boolean
  x: number
  y: number
  week: { middle: number; height: number } | null
}

/** Seven columns have little room: with enlarged text small words grow only as far as their day. */
const FITS_DAY = 'text-[length:min(var(--text-cell),4.2vw)] leading-none'

const dayAt = (x: number, y: number) => document.elementFromPoint?.(x, y)?.closest<HTMLElement>('[data-date]') ?? null

/** The day a press points at, there and everywhere between it and the last point. */
function daysOnTheWay(press: Press, x: number, y: number): string[] {
  const steps = Math.max(1, Math.ceil(Math.hypot(x - press.x, y - press.y) / STEP_PX))
  const dates: string[] = []
  for (let i = 1; i <= steps; i++) {
    const atX = press.x + ((x - press.x) * i) / steps
    const atY = press.y + ((y - press.y) * i) / steps
    const inWeek = !press.mouse && press.week && Math.abs(atY - press.week.middle) < press.week.height * WEEK_REACH
    const day = dayAt(atX, inWeek ? press.week!.middle : atY)
    if (!day) continue
    if (!inWeek) {
      const { top, height } = day.getBoundingClientRect()
      press.week = { middle: top + height / 2, height }
    }
    dates.push(day.dataset.date!)
  }
  press.x = x
  press.y = y
  return dates
}

/**
 * The period as a squared-paper grid. A tap marks one day; a stroke marks every day it touches (`onStroke` comes once,
 * at its end). With a mouse a stroke goes any way. A finger starts it sideways and may then go down to other weeks:
 * a finger that starts up or down scrolls the page, so marking never fights scrolling.
 * Keyboard: Tab to a day and press Enter or Space.
 */
export function AvailabilityCalendar({
  start,
  end,
  from = start,
  marks,
  disabled,
  locked,
  leave,
  onPaint,
  onStroke,
  onClosed,
}: {
  start: string
  end: string
  /** The grid starts at this day's week: earlier weeks of the month are not shown. */
  from?: string
  marks: Marks
  disabled: boolean
  /** Days that cannot be changed (past days, days with an arranged schedule): flat, nothing marks them. */
  locked?: Set<string>
  /** Days of a waiting or approved leave: labelled, nothing marks them until it is withdrawn. */
  leave?: Set<string>
  /** Called for each day as the finger passes, so it changes colour at once. */
  onPaint: (date: string) => void
  onStroke: () => void
  /** A tap on a day nothing marks: the screen says why. */
  onClosed?: (date: string) => void
}) {
  const grid = useRef<HTMLDivElement>(null)
  const press = useRef<Press | null>(null)
  /** The last press has marked its days itself, so the click that may follow adds nothing. */
  const painted = useRef(false)

  const paint = useCallback(
    (dates: string[]) => {
      for (const date of dates) if (!locked?.has(date) && !leave?.has(date)) onPaint(date)
    },
    [locked, leave, onPaint],
  )

  useEffect(() => {
    const release = (event: PointerEvent) => {
      const at = press.current
      if (at?.id !== event.pointerId) return
      press.current = null
      if (at.painting) onStroke()
    }
    const move = (event: PointerEvent) => {
      const at = press.current
      if (at?.id !== event.pointerId) return
      // The button went up where the page could not see it (over a system menu).
      if (at.mouse && event.buttons === 0) return release(event)
      if (!at.painting) {
        const sideways = Math.abs(event.clientX - at.x)
        const along = Math.abs(event.clientY - at.y)
        if (Math.max(sideways, along) < DECIDE_PX) return
        if (sideways <= along) {
          press.current = null // The page scrolls.
          return
        }
        at.painting = true
        painted.current = true
        paint(daysOnTheWay(at, at.x, at.y))
      }
      paint(daysOnTheWay(at, event.clientX, event.clientY))
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', release)
    window.addEventListener('pointercancel', release)
    return () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', release)
      window.removeEventListener('pointercancel', release)
    }
  }, [paint, onStroke])

  useEffect(() => {
    // `touch-action` keeps the page still for a stroke that starts sideways; Safari also needs to hear it here, or it
    // may take the finger over once it goes down to another week. React's own touch listeners cannot stop anything.
    const element = grid.current
    const hold = (event: TouchEvent) => {
      if (press.current?.painting && event.cancelable) event.preventDefault()
    }
    element?.addEventListener('touchmove', hold, { passive: false })
    return () => element?.removeEventListener('touchmove', hold)
  }, [])

  return (
    <div
      ref={grid}
      role="grid"
      aria-label="Kalendarz dni"
      onPointerDown={(event) => {
        if (!event.isPrimary) return // A second finger (zooming) marks nothing.
        const mouse = event.pointerType === 'mouse'
        painted.current = false
        press.current = null
        if (disabled || (mouse && event.button !== 0)) return
        press.current = { id: event.pointerId, mouse, painting: mouse, x: event.clientX, y: event.clientY, week: null }
        if (!mouse) return
        event.preventDefault()
        painted.current = true
        const day = (event.target as HTMLElement).closest<HTMLElement>('[data-date]')
        if (day) paint([day.dataset.date!])
      }}
      className="-mx-3 grid touch-pan-y touch-pinch-zoom grid-cols-7 gap-x-0 gap-y-1 select-none min-[400px]:mx-0 min-[400px]:gap-1"
    >
      <div role="row" className="contents">
        {WEEKDAY_HEADERS.map((name, i) => (
          <div
            key={name}
            role="columnheader"
            className={cn('pt-0.5 pb-1 text-center font-semibold', FITS_DAY, i > 4 ? 'text-ink' : 'text-ink-muted')}
          >
            {name}
          </div>
        ))}
      </div>
      {calendarWeeks(start, end, from).map((week) => (
        <div role="row" key={week.find(Boolean) ?? ''} className="contents">
          {week.map((date, i) => {
            const off = disabled || (locked?.has(date ?? '') ?? false)
            const onLeave = leave?.has(date ?? '') ?? false
            return date ? (
              <DayCell
                key={date}
                date={date}
                mark={markOf(marks, date)}
                disabled={off}
                onLeave={onLeave}
                onClick={(event) => {
                  // A tap, the keyboard (no `detail`) or a screen reader: mark this one day.
                  if (off || onLeave) return onClosed?.(date)
                  if (painted.current && event.detail !== 0) return
                  onPaint(date)
                  onStroke()
                }}
              />
            ) : (
              <div role="gridcell" key={`empty-${i}`} aria-hidden="true" />
            )
          })}
        </div>
      ))}
    </div>
  )
}

function DayCell({
  date,
  mark,
  disabled,
  onLeave,
  onClick,
}: {
  date: string
  mark: Mark
  disabled: boolean
  onLeave: boolean
  onClick: (event: React.MouseEvent) => void
}) {
  const day = parseDate(date)
  const hours = cellHours(mark)
  return (
    <div role="gridcell" className="min-w-0">
      <button
        type="button"
        data-date={date}
        data-state={mark.state}
        aria-label={`${dayTitle(day)}: ${describeMark(mark)}${onLeave ? ', urlop' : ''}${disabled ? ', nie da się zmienić' : ''}`}
        aria-disabled={disabled || onLeave || undefined}
        className={cn(
          `avail-${mark.state}`,
          'grid h-full min-h-16 w-full min-w-0 cursor-pointer grid-rows-[auto_1fr_auto] justify-items-center rounded-sm border-2 px-0 py-1',
          'transition-colors duration-(--dur-press)',
          (disabled || onLeave) && 'cursor-default',
          // Not faded (the number and the mark of the state must stay readable), only without the look of a control.
          disabled && 'border border-line bg-paper',
        )}
        onClick={onClick}
      >
        <span className={cn('text-base leading-tight font-extrabold', disabled ? 'text-ink-muted' : 'text-ink')}>
          {day.getDate()}
        </span>
        <span className="self-center">
          <StateIcon state={mark.state} size={hours || onLeave ? 16 : 20} />
        </span>
        {onLeave && <span className={cn('font-semibold', FITS_DAY)}>urlop</span>}
        {hours && !onLeave && <span className={cn('text-center font-semibold', FITS_DAY)}>{hours}</span>}
      </button>
    </div>
  )
}
