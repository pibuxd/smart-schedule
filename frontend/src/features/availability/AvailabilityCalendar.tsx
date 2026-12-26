import { useEffect, useRef } from 'react'

import { cn } from '../../lib/cn'
import { dayTitle, parseDate, WEEKDAY_HEADERS } from '../../lib/dates'
import { calendarWeeks } from '../../lib/calendar-weeks'
import { cellHours, describeMark, type Mark, markOf, type Marks } from './marks'
import { StateIcon } from './StateIcon'

/**
 * The period as a squared-paper grid. A tap marks one day. With a mouse, press on a day and drag across
 * others to mark them all (`onStroke` gets every day touched in one movement, once, when the button is
 * released). A finger or a pen only taps: moving it scrolls the page, so marking never fights scrolling.
 * Keyboard: Tab to a day and press Enter or Space.
 */
export function AvailabilityCalendar({
  start,
  end,
  from = start,
  marks,
  disabled,
  locked,
  onPaint,
  onStroke,
  onOpenDay,
}: {
  start: string
  end: string
  /** The grid starts at this day's week: earlier weeks of the month are not shown. */
  from?: string
  marks: Marks
  disabled: boolean
  /** Days that cannot be changed (past days, days with an arranged schedule): dimmed, taps do nothing. */
  locked?: Set<string>
  /** Called for each day as the finger passes, so it changes colour at once. */
  onPaint: (date: string) => void
  onStroke: () => void
  /** When set, a tap opens the day instead of painting (the "Godziny dnia" tool). */
  onOpenDay?: (date: string) => void
}) {
  const painting = useRef(false)
  /** What pressed a day last: only a mouse paints on press and drag, anything else paints on the tap's click. */
  const lastPointer = useRef<string | null>(null)

  useEffect(() => {
    const move = (event: PointerEvent) => {
      if (!painting.current) return
      const element = document.elementFromPoint?.(event.clientX, event.clientY)
      const date = element?.closest<HTMLElement>('[data-date]')?.dataset.date
      if (date) onPaint(date)
    }
    const up = () => {
      if (!painting.current) return
      painting.current = false
      onStroke()
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
    window.addEventListener('pointercancel', up)
    return () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      window.removeEventListener('pointercancel', up)
    }
  }, [onPaint, onStroke])

  return (
    <div
      role="grid"
      aria-label="Kalendarz dni"
      className="-mx-3 grid touch-manipulation grid-cols-7 gap-x-0 gap-y-1 select-none min-[400px]:mx-0 min-[400px]:gap-1"
    >
      <div role="row" className="contents">
        {WEEKDAY_HEADERS.map((name, i) => (
          <div
            key={name}
            role="columnheader"
            className={cn('pb-0.5 text-center text-xs font-semibold', i > 4 ? 'text-ink' : 'text-ink-muted')}
          >
            {name}
          </div>
        ))}
      </div>
      {calendarWeeks(start, end, from).map((week) => (
        <div role="row" key={week.find(Boolean) ?? ''} className="contents">
          {week.map((date, i) => {
            const off = disabled || (locked?.has(date ?? '') ?? false)
            return date ? (
              <DayCell
                key={date}
                date={date}
                mark={markOf(marks, date)}
                disabled={off}
                onPointerDown={(event) => {
                  lastPointer.current = event.pointerType
                  // A finger waits for the click: the browser sends one only for a tap, not when the page scrolls.
                  if (off || onOpenDay || event.pointerType !== 'mouse') return
                  event.preventDefault()
                  painting.current = true
                  onPaint(date)
                }}
                onClick={(event) => {
                  if (off) return
                  if (onOpenDay) onOpenDay(date)
                  else if (event.detail === 0 || lastPointer.current !== 'mouse') {
                    // A tap, the keyboard (Enter/Space) or a screen reader: paint this one day.
                    onPaint(date)
                    onStroke()
                  }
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
  onPointerDown,
  onClick,
}: {
  date: string
  mark: Mark
  disabled: boolean
  onPointerDown: (event: React.PointerEvent) => void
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
        aria-label={`${dayTitle(day)}: ${describeMark(mark)}${disabled ? ', nie da się zmienić' : ''}`}
        aria-disabled={disabled || undefined}
        className={cn(
          `avail-${mark.state}`,
          'grid h-full min-h-16 w-full min-w-0 cursor-pointer grid-rows-[auto_1fr_auto] justify-items-center rounded-sm border-2 px-0 py-1',
          'transition-colors duration-75',
          disabled && 'cursor-default opacity-45',
        )}
        onPointerDown={onPointerDown}
        onClick={onClick}
      >
        <span className="text-base leading-tight font-extrabold text-ink tabular-nums">{day.getDate()}</span>
        <span className="self-center">
          <StateIcon state={mark.state} size={hours ? 16 : 20} />
        </span>
        {hours && <span className="text-center text-cell font-semibold tabular-nums">{hours}</span>}
      </button>
    </div>
  )
}
