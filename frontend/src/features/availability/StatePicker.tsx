import { cn } from '../../lib/cn'
import { type AvailabilityState, STATE_LABEL, STATES } from './marks'
import { StateIcon } from './StateIcon'

/** Big buttons, one per state, and the chosen one stays pressed in. */
export function StatePicker({
  value,
  onChange,
  label,
  states = STATES,
}: {
  value: AvailabilityState | null
  onChange: (state: AvailabilityState) => void
  label: string
  states?: AvailabilityState[]
}) {
  return (
    <div role="group" aria-label={label} className={cn('grid gap-2', states.length === 2 ? 'grid-cols-2' : 'grid-cols-3')}>
      {states.map((state) => (
        <button
          key={state}
          type="button"
          aria-pressed={value === state}
          onClick={() => onChange(state)}
          className="choice grid min-h-(--touch-main) min-w-0 place-items-center gap-1 px-1 py-2 text-center"
        >
          <i className={cn(`avail-${state}`, 'grid size-8 flex-none place-items-center rounded-sm border-2')}>
            <StateIcon state={state} size={20} />
          </i>
          {STATE_LABEL[state]}
        </button>
      ))}
    </div>
  )
}
