import * as RadixSelect from '@radix-ui/react-select'
import { Check, ChevronDown, ChevronUp } from 'lucide-react'
import { useState } from 'react'

import { cn } from '../../lib/cn'
import { SMALL_BUTTON } from './button-look'

const SCROLL = 'flex h-7 cursor-default items-center justify-center text-accent'

/**
 * Choosing one thing from a list that opens under a raised button (shadcn/ui "select" on Radix Select), drawn with our
 * tokens. A plain `<select>` opens the system's own list: other colours, other letters, dark on some computers.
 * The keyboard works as in a plain one: arrows, the first letters of a name, Enter, Esc.
 */
export function Select({
  label,
  value,
  onChange,
  options,
  className,
}: {
  /** Read out by screen readers; not on the screen. */
  label: string
  value: string
  onChange: (value: string) => void
  options: { value: string; label: string }[]
  className?: string
}) {
  // The browser marks an option as focused also while a mouse only moves over it; the frame is for the keyboard.
  const [byKeyboard, setByKeyboard] = useState(false)
  return (
    <RadixSelect.Root value={value} onValueChange={onChange}>
      <RadixSelect.Trigger
        aria-label={label}
        onKeyDown={() => setByKeyboard(true)}
        onPointerDown={() => setByKeyboard(false)}
        className={cn(
          SMALL_BUTTON,
          'group/select min-w-0 shrink justify-between gap-1.5 text-base text-ink',
          // Pressed in for as long as its list is open.
          'data-[state=open]:translate-y-[3px] data-[state=open]:bg-accent-soft data-[state=open]:shadow-none',
          className,
        )}
      >
        <span className="min-w-0 truncate">
          <RadixSelect.Value />
        </span>
        <ChevronDown
          aria-hidden="true"
          size={18}
          className="shrink-0 text-accent transition-transform group-data-[state=open]/select:rotate-180"
        />
      </RadixSelect.Trigger>
      <RadixSelect.Portal>
        <RadixSelect.Content
          position="popper"
          sideOffset={6}
          collisionPadding={12}
          onKeyDown={() => setByKeyboard(true)}
          onPointerMove={() => setByKeyboard(false)}
          className={
            'select-list z-50 max-h-[min(24rem,var(--radix-select-content-available-height))] overflow-hidden ' +
            'min-w-(--radix-select-trigger-width) rounded-md border-2 border-control bg-surface shadow-menu ' +
            'max-w-[min(22rem,var(--radix-select-content-available-width))]'
          }
        >
          <RadixSelect.ScrollUpButton className={SCROLL}>
            <ChevronUp aria-hidden="true" size={18} />
          </RadixSelect.ScrollUpButton>
          <RadixSelect.Viewport className="space-y-0.5 p-1">
            {options.map((option) => (
              <RadixSelect.Item
                key={option.value}
                value={option.value}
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
