import { useDraggable, useDroppable } from '@dnd-kit/core'
import { AlertTriangle, CircleAlert, Clock, Hand, Pin, ShieldAlert } from 'lucide-react'

import type { ShiftFitOut, VersionShiftOut } from '../../api/generated/model'
import { Tag } from '../../components/ui/tag'
import { breakable } from '../../lib/breakable'
import { cn } from '../../lib/cn'
import { shortTime } from '../../lib/dates'
import { FOCUSED } from '../../lib/focus'
import { StateIcon } from '../availability/StateIcon'
import { isOwnShift } from './schedule-grid'
import type { Breach } from './schedule-leading'

/** One place of the schedule: its person or "Bez obsady", its marks, and the handle to drag the person by. */
export function ShiftChip({
  shift,
  usual,
  position,
  editable,
  settling,
  dragging,
  fit,
  breaches,
  marked,
  onOpen,
}: {
  shift: VersionShiftOut
  /** The hours its heading says, so the chip says only others. Without them it always says its own, above the person. */
  usual?: { start: string; end: string }
  /** The position, when nothing around the chip says it. */
  position?: string
  editable: boolean
  /** The last drop is not on screen yet: no new drag for a moment. */
  settling: boolean
  dragging: VersionShiftOut | null
  /** How the picked (or dragged) person fits this shift; absent when nobody is picked or it is not their position. */
  fit?: ShiftFitOut
  breaches?: Breach[]
  /** What a button led to, or the shift whose card is open beside the grid. */
  marked: boolean
  onOpen: (chip: HTMLElement) => void
}) {
  const canDrag = editable && !settling && !!shift.employee_id
  const draggable = useDraggable({ id: shift.id, disabled: !canDrag })
  const droppable = useDroppable({ id: shift.id, disabled: !editable })
  const hole = !shift.employee_id
  // One column for all the shifts added by hand, so each says its position next to its hours.
  const own = isOwnShift(shift)
  const otherHours = usual !== undefined && (shift.start_time !== usual.start || shift.end_time !== usual.end)
  const bad = shift.problems.length > 0
  const broken = breaches?.filter((breach) => !breach.together) ?? []
  const label = hole ? 'Bez obsady' : shift.employee_name
  const describe = [
    label,
    `${shift.start_time}–${shift.end_time}`,
    own || position ? shift.position_name : '',
    shift.pinned ? 'przypięta' : '',
    shift.manual ? 'zmieniona ręcznie' : '',
    shift.forced ? 'wpisana mimo przeszkód' : '',
    shift.changed_from ? `wcześniej ${shift.changed_from.start_time}–${shift.changed_from.end_time}` : '',
    shift.hours_report ? 'czeka zgłoszenie innych godzin' : '',
    bad || broken.length > 0 ? 'łamie zasadę' : '',
    fit ? FIT_WORDS[fit.fit] : '',
  ]
    .filter(Boolean)
    .join(', ')

  const hours = `${shortTime(shift.start_time)}–${shortTime(shift.end_time)}`
  const marks = (
    <>
      {(shift.changed_from || shift.hours_report) && (
        <Clock
          aria-hidden="true"
          size={16}
          className={cn('shrink-0', shift.hours_report ? 'text-prefer-not' : 'text-ink-muted')}
        />
      )}
      {/* What the manager put there on purpose has its own mark, and its card says what it breaks. */}
      {(bad || broken.length > 0) && !shift.forced && (
        <CircleAlert aria-hidden="true" size={16} className={cn('shrink-0', bad ? 'text-cannot' : 'text-prefer-not')} />
      )}
      {shift.forced && <ShieldAlert aria-hidden="true" size={16} className="shrink-0 text-prefer-not" />}
      {shift.manual && !shift.forced && !own && <Hand aria-hidden="true" size={16} className="shrink-0 text-ink-muted" />}
      {shift.pinned && <Pin aria-hidden="true" size={16} className="shrink-0 text-accent" />}
    </>
  )

  return (
    <div ref={droppable.setNodeRef} className={cn('relative min-w-0', !usual && 'grid')}>
      <button
        ref={draggable.setNodeRef}
        type="button"
        data-shift={shift.id}
        // Without dnd-kit's `attributes`: they call it "draggable" in English and tell to use keys that do nothing here.
        {...(canDrag ? draggable.listeners : {})}
        onClick={(event) => onOpen(event.currentTarget)}
        aria-label={describe}
        title={broken.map((breach) => breach.text).join('\n') || undefined}
        className={cn(
          'flex min-h-(--touch) w-full cursor-pointer items-center gap-1.5 rounded-sm border-2 px-2 text-left text-base lg:px-1.5',
          // Reached with the keyboard, it stops clear of the days and the headings that stay at the top and at the left.
          'lg:scroll-mt-52 lg:scroll-mb-24 lg:scroll-ml-32',
          fit
            ? cn(FIT_CLASS[fit.fit], hole && 'border-dashed font-semibold')
            : hole
              ? 'border-dashed border-cannot bg-cannot-soft font-semibold text-cannot'
              : bad
                ? 'border-cannot bg-surface'
                : cn('border-control bg-surface hover:border-accent', shift.past && 'bg-paper text-ink-muted'),
          marked && FOCUSED,
          draggable.isDragging && 'opacity-40',
          droppable.isOver && dragging && 'border-accent ring-3 ring-accent-soft',
          canDrag && 'touch-manipulation select-none [-webkit-touch-callout:none]',
          settling && 'cursor-progress',
        )}
      >
        {hole && usual && <AlertTriangle aria-hidden="true" size={20} className="shrink-0" />}
        {/* On the corner, not beside the name: it must not move anything, or a dragged person lands on another shift. */}
        {fit && (
          <span
            title={fit.reason}
            className={cn('absolute -top-1.5 -right-1 grid size-5 place-items-center rounded-full text-accent-ink', FIT_BADGE[fit.fit])}
          >
            <StateIcon state={fit.fit === 'can' ? 'neutral' : fit.fit} size={16} />
          </span>
        )}
        {usual ? (
          <>
            <span className={cn('grid min-w-0 flex-1 leading-tight', otherHours && 'py-1')}>
              <span className="line-clamp-3 wrap-anywhere" title={label}>
                {label}
              </span>
              {/* Under the name: beside it, in a narrow column, no room was left for the name itself. */}
              {otherHours && (
                <span className="text-sm font-normal text-ink-muted wrap-break-word [&>svg]:ml-1.5 [&>svg]:inline">
                  {hours}
                  {own && `, ${shift.position_name}`}
                  {marks}
                </span>
              )}
            </span>
            {!otherHours && marks}
          </>
        ) : (
          // A phone has the width for one line: the hours, the person, the marks. Elsewhere the hours stand on top.
          <span className="grid min-w-0 flex-1 grid-cols-[6.25rem_minmax(0,1fr)_auto] items-center gap-x-2 self-start leading-tight max-sm:self-center max-sm:py-1 sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-x-1 sm:py-1">
            <span className={cn('font-semibold whitespace-nowrap sm:text-sm', hole ? 'text-current' : 'text-ink-muted')}>{hours}</span>
            <span className="col-start-3 row-start-1 flex flex-wrap justify-end gap-1 sm:col-start-2">{marks}</span>
            <span className="col-start-2 row-start-1 grid min-w-0 justify-items-start gap-0.5 sm:col-span-2 sm:col-start-1 sm:row-start-2">
              <span className="line-clamp-3 wrap-break-word" title={label}>
                {hole && <AlertTriangle aria-hidden="true" size={16} className="mr-1 inline align-[-2px]" />}
                {label}
              </span>
              {position && (hole ? <span className="text-sm font-normal">{breakable(position)}</span> : <Tag quiet>{breakable(position)}</Tag>)}
            </span>
          </span>
        )}
      </button>
    </div>
  )
}

const FIT_CLASS: Record<ShiftFitOut['fit'], string> = {
  prefer: 'avail-prefer',
  can: 'avail-neutral',
  cannot: 'fit-cannot',
}

const FIT_BADGE: Record<ShiftFitOut['fit'], string> = {
  prefer: 'bg-prefer',
  can: 'bg-can',
  cannot: 'bg-prefer-not',
}

const FIT_WORDS: Record<ShiftFitOut['fit'], string> = {
  prefer: 'wybrana osoba chętnie',
  can: 'wybrana osoba może',
  cannot: 'wybrana osoba nie może',
}

const LEGEND_ROW = 'm-0 flex list-none flex-wrap gap-x-5 gap-y-1 p-0'
const LEGEND_MARK = 'flex items-center gap-1.5'
const LEGEND_FIT = `${LEGEND_MARK} rounded-sm border px-1.5 font-semibold`

/**
 * What the marks on the shifts mean; those that only some schedules have are named only there. `person`: how somebody
 * fits them. While that person is dragged it covers the rest, so that no new line moves the grid under the pointer.
 */
export function Legend({
  person,
  hours,
  broken,
  unnamed,
  className,
}: {
  person: 'picked' | 'dragged' | null
  hours: boolean
  broken: boolean
  /** The position that the shifts do not name, in the view that leaves it out. */
  unnamed?: string
  className?: string
}) {
  return (
    <div className={cn('relative flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-muted', className)}>
      {person && (
        <ul className={cn(LEGEND_ROW, person === 'dragged' && 'absolute top-0 left-0 xl:right-0 xl:left-auto')}>
          <li className={cn(LEGEND_FIT, 'avail-prefer')}>
            <StateIcon state="prefer" size={16} /> chętnie
          </li>
          <li className={cn(LEGEND_FIT, 'avail-neutral')}>
            <StateIcon state="neutral" size={16} /> może
          </li>
          <li className={cn(LEGEND_FIT, 'fit-cannot')}>
            <StateIcon state="cannot" size={16} /> nie może
          </li>
        </ul>
      )}
      <ul className={cn(LEGEND_ROW, 'xl:justify-end', person === 'dragged' && 'invisible')}>
        <li className={LEGEND_MARK}>
          <AlertTriangle aria-hidden="true" size={16} className="text-cannot" /> bez obsady
        </li>
        {broken && (
          <li className={LEGEND_MARK}>
            <CircleAlert aria-hidden="true" size={16} className="text-prefer-not" /> łamie zasadę
          </li>
        )}
        <li className={LEGEND_MARK}>
          <Hand aria-hidden="true" size={16} /> zmienione ręcznie
        </li>
        <li className={LEGEND_MARK}>
          <Pin aria-hidden="true" size={16} className="text-accent" /> przypięte
        </li>
        <li className={LEGEND_MARK}>
          <ShieldAlert aria-hidden="true" size={16} className="text-prefer-not" /> wpisane mimo przeszkód
        </li>
        {hours && (
          <li className={LEGEND_MARK}>
            <Clock aria-hidden="true" size={16} /> inne godziny (w karcie zmiany)
          </li>
        )}
        {unnamed && <li className={LEGEND_MARK}>bez etykiety: {unnamed}</li>}
      </ul>
    </div>
  )
}
