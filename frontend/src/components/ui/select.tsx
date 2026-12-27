import * as RadixSelect from '@radix-ui/react-select'
import { Check, ChevronDown, ChevronUp } from 'lucide-react'
import { useId, useRef, useState, type ReactNode } from 'react'

import { cn } from '../../lib/cn'
import { openerLook, POPUP } from './opener-look'

const SCROLL = 'flex h-7 cursor-default items-center justify-center text-accent'

/** Radix keeps "" for "nothing chosen", so an option that means nothing ("Bez grupy") gets this value inside. */
const EMPTY = '-'

type SelectProps<T extends string> = {
  value: T
  onChange: (value: T) => void
  options: readonly { value: T; label: string }[]
  /** Read out by screen readers, when there is no `<label>` for `id`. */
  label?: string
  id?: string
  look?: keyof typeof openerLook
  /** What the closed list says, when the chosen option's own words are too long. */
  shown?: ReactNode
  /** Id of the field to go on to after a choice. */
  focusNext?: string
  disabled?: boolean
  describedBy?: string
  className?: string
}

/**
 * Choosing one thing from a list (shadcn/ui "select" on Radix Select), drawn with our tokens instead of the system's own.
 * The keyboard works as in a plain `<select>`: arrows, the first letters of a name, Enter, Esc.
 */
export function Select<T extends string>({
  value,
  onChange,
  options,
  label,
  id,
  look = 'field',
  shown,
  focusNext,
  disabled,
  describedBy,
  className,
}: SelectProps<T>) {
  // The browser marks an option as focused also while a mouse only moves over it; the frame is for the keyboard.
  const [byKeyboard, setByKeyboard] = useState(false)
  const chose = useRef(false)
  return (
    <RadixSelect.Root
      value={value || EMPTY}
      disabled={disabled}
      onValueChange={(next) => {
        // Never one of our options: inside a form Radix sends "" by itself when the options change.
        if (next === '') return
        chose.current = true
        onChange((next === EMPTY ? '' : next) as T)
      }}
    >
      <RadixSelect.Trigger
        id={id}
        aria-label={label}
        aria-describedby={describedBy}
        onKeyDown={() => setByKeyboard(true)}
        onPointerDown={() => setByKeyboard(false)}
        className={cn(openerLook[look], className)}
      >
        <span className="min-w-0 truncate">
          <RadixSelect.Value>{shown}</RadixSelect.Value>
        </span>
        <ChevronDown
          aria-hidden="true"
          size={18}
          className="shrink-0 text-accent transition-transform group-disabled/opener:text-ink-muted group-data-[state=open]/opener:rotate-180"
        />
      </RadixSelect.Trigger>
      <RadixSelect.Portal>
        <RadixSelect.Content
          position="popper"
          sideOffset={6}
          collisionPadding={12}
          onKeyDown={() => setByKeyboard(true)}
          onPointerMove={() => setByKeyboard(false)}
          onCloseAutoFocus={(event) => {
            const next = chose.current && focusNext ? document.getElementById(focusNext) : null
            chose.current = false
            if (!next) return
            event.preventDefault()
            next.focus()
          }}
          className={cn(
            POPUP,
            'max-h-[min(24rem,var(--radix-select-content-available-height))] overflow-hidden',
            'max-w-[max(var(--radix-select-trigger-width),min(28rem,var(--radix-select-content-available-width)))] min-w-(--radix-select-trigger-width)',
          )}
        >
          <RadixSelect.ScrollUpButton className={SCROLL}>
            <ChevronUp aria-hidden="true" size={18} />
          </RadixSelect.ScrollUpButton>
          <RadixSelect.Viewport className="space-y-0.5 p-1">
            {options.map((option) => (
              <RadixSelect.Item
                key={option.value}
                value={option.value || EMPTY}
                className={cn(
                  'flex min-h-(--touch) cursor-pointer items-center gap-2 rounded-sm py-1.5 pr-4 pl-2 text-base text-ink',
                  'select-none data-highlighted:bg-accent-soft',
                  'data-[state=checked]:font-semibold data-[state=checked]:text-accent',
                  byKeyboard ? '-outline-offset-3' : 'outline-none',
                )}
              >
                {/* The tick's own column, so the names stay in one line. */}
                <span className="grid size-5 shrink-0 place-items-center">
                  <RadixSelect.ItemIndicator>
                    <Check aria-hidden="true" size={20} strokeWidth={2.5} />
                  </RadixSelect.ItemIndicator>
                </span>
                <RadixSelect.ItemText>{option.label}</RadixSelect.ItemText>
              </RadixSelect.Item>
            ))}
          </RadixSelect.Viewport>
          <RadixSelect.ScrollDownButton className={SCROLL}>
            <ChevronDown aria-hidden="true" size={18} />
          </RadixSelect.ScrollDownButton>
        </RadixSelect.Content>
      </RadixSelect.Portal>
    </RadixSelect.Root>
  )
}

/** `Select` among the fields of a form: the label above it, a hint under it. */
export function SelectField<T extends string>({
  label,
  hint,
  className,
  ...props
}: Pick<SelectProps<T>, 'value' | 'onChange' | 'options' | 'disabled' | 'className'> & { label: string; hint?: ReactNode }) {
  const id = useId()
  const hintId = useId()
  return (
    <div className={cn('grid grid-cols-1 content-start gap-1', className)}>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <Select id={id} describedBy={hint ? hintId : undefined} {...props} />
      {hint && (
        <p id={hintId} className="m-0 text-sm text-ink-muted">
          {hint}
        </p>
      )}
    </div>
  )
}
