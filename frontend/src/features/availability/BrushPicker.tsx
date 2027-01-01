import { Clock } from 'lucide-react'
import { useId, useState } from 'react'

import { cn } from '../../lib/cn'
import { DayHoursSheet } from './DayHoursSheet'
import { cellHours, hasHours, STATE_LABEL, STATES } from './marks'
import type { Brush } from './painting'
import { StateIcon } from './StateIcon'

/**
 * What a tap or a stroke on the calendar marks: one of the three states, or "Godziny": hours chosen once and then put on
 * many days (tapped again, it changes them). The line above says what to do now ("w bok", because a finger that goes up
 * or down scrolls); a low screen shows it only with hours, which are not written anywhere else.
 */
export function BrushPicker({
  brush,
  onChange,
  about = 'me',
}: {
  brush: Brush
  onChange: (brush: Brush) => void
  about?: 'me' | 'person'
}) {
  const label = useId()
  const { mark } = brush
  const hours = hasHours(mark)
  const [choosing, setChoosing] = useState(false)
  const tile = cn(
    // Four in a row: with enlarged text the words grow only as far as their tile.
    'choice grid min-h-16 min-w-0 content-center justify-items-center gap-0.5 px-0.5 py-1.5 text-center',
    'text-[length:min(var(--text-sm),4.2vw)] leading-tight',
    '[@media(max-height:800px)]:min-h-13 [@media(max-height:800px)]:py-1',
  )
  const icon = 'grid size-7 place-items-center rounded-sm [@media(max-height:800px)]:size-6'
  return (
    <div>
      <p
        id={label}
        className={cn('m-0 mb-1.5 text-sm font-semibold', !hours && '[@media(max-height:800px)]:sr-only')}
        aria-live="polite"
      >
        {hours
          ? `${STATE_LABEL[mark.state]} ${cellHours(mark)}: przejedź w bok po dniach`
          : 'Wybierz i stuknij dni albo przejedź po nich w bok:'}
      </p>
      <div role="group" aria-labelledby={label} className="grid grid-cols-4 gap-1.5">
        {STATES.map((state) => {
          const chosen = !hours && mark.state === state
          return (
            <button
              key={state}
              type="button"
              aria-pressed={chosen}
              onClick={() => onChange({ ...brush, mark: { state, from: null, to: null } })}
              className={tile}
            >
              <i className={cn(`avail-${state}`, icon, 'border-2')}>
                <StateIcon state={state} size={16} />
              </i>
              {STATE_LABEL[state]}
            </button>
          )
        })}
        <button type="button" aria-pressed={hours} onClick={() => setChoosing(true)} className={tile}>
          <i className={icon}>
            <Clock aria-hidden="true" size={20} className="text-accent" />
          </i>
          Godziny
        </button>
      </div>
      {choosing && (
        <DayHoursSheet
          about={about}
          mark={brush.hours}
          onClose={() => setChoosing(false)}
          onSave={(chosen) => {
            onChange({ mark: chosen, hours: chosen })
            setChoosing(false)
          }}
        />
      )}
    </div>
  )
}
