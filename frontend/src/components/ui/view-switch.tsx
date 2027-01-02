import { cn } from '../../lib/cn'

/** Two ways to look at the same things, side by side: the chosen one is pressed in. */
export function ViewSwitch<View extends string>({
  label,
  views,
  view,
  onView,
  className,
}: {
  /** What is looked at, for a screen reader: "Widok godzin". */
  label: string
  views: { value: View; label: string }[]
  view: View
  onView: (view: View) => void
  className?: string
}) {
  return (
    <div role="group" aria-label={label} className={cn('flex flex-wrap gap-2', className)}>
      {views.map(({ value, label: name }) => (
        <button
          key={value}
          type="button"
          aria-pressed={view === value}
          onClick={() => onView(value)}
          className="choice px-3"
        >
          {name}
        </button>
      ))}
    </div>
  )
}
