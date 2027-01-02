import * as Popover from '@radix-ui/react-popover'
import { ChevronDown, type LucideIcon } from 'lucide-react'
import { useId, useRef, useState, type KeyboardEvent } from 'react'

import { cn } from '../../lib/cn'
import { buttonLook } from './button-look'
import { POPUP } from './opener-look'

export type MenuItem = {
  label: string
  /** One sentence on what it does, when the word alone does not say it. */
  hint?: string
  icon?: LucideIcon
  /** Deletes something: red, like the button it is. */
  danger?: boolean
  disabled?: boolean
  /** Either an action, or the address of a file to download. */
} & ({ onSelect: () => void; href?: never } | { href: string; onSelect?: never })

const STEP: Record<string, (at: number, count: number) => number> = {
  ArrowDown: (at, count) => (at + 1) % count,
  ArrowUp: (at, count) => (at - 1 + count) % count,
  Home: () => 0,
  End: (_, count) => count - 1,
}

/**
 * Several things to do under one button, which says what they have in common ("Ułóż ponownie"). For actions; choosing one
 * value of a list is `Select`. The keyboard works as in any menu: arrows, Home, End, Enter, Esc.
 */
export function Menu({
  label,
  icon: Icon,
  items,
  variant = 'quiet',
  disabled,
  className,
}: {
  label: string
  icon?: LucideIcon
  items: MenuItem[]
  variant?: 'secondary' | 'quiet'
  disabled?: boolean
  className?: string
}) {
  const [open, setOpen] = useState(false)
  const opener = useRef<HTMLButtonElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const id = useId()
  if (items.length === 0) return null

  const entries = () => [...(list.current?.querySelectorAll<HTMLElement>('[role=menuitem]:not([aria-disabled])') ?? [])]
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Tab') return setOpen(false)
    const step = STEP[event.key]
    if (!step) return
    event.preventDefault()
    const all = entries()
    all[step(all.indexOf(document.activeElement as HTMLElement), all.length)]?.focus()
  }
  // The focus goes back first, so that a window opened by the choice returns it here when it closes.
  const close = () => {
    setOpen(false)
    opener.current?.focus()
  }

  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger
        ref={opener}
        aria-haspopup="menu"
        disabled={disabled}
        className={cn(
          buttonLook({ variant, size: 'normal' }),
          'group/menu gap-1.5 px-3 whitespace-nowrap data-[state=open]:translate-y-[3px] data-[state=open]:bg-accent-soft data-[state=open]:shadow-none',
          className,
        )}
      >
        {Icon && <Icon aria-hidden="true" size={20} className="shrink-0" />}
        {label}
        <ChevronDown
          aria-hidden="true"
          size={20}
          className="-mr-1 shrink-0 transition-transform group-data-[state=open]/menu:rotate-180"
        />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          ref={list}
          role="menu"
          aria-label={label}
          align="end"
          sideOffset={6}
          collisionPadding={12}
          onOpenAutoFocus={(event) => {
            event.preventDefault()
            entries()[0]?.focus()
          }}
          onCloseAutoFocus={(event) => {
            // Already back on the button, or gone on to the window that opened.
            if (document.activeElement !== document.body) event.preventDefault()
          }}
          onKeyDown={onKeyDown}
          className={cn(
            POPUP,
            'grid max-h-(--radix-popover-content-available-height) min-w-(--radix-popover-trigger-width) gap-0.5 overflow-y-auto p-1',
            'w-max max-w-[min(24rem,var(--radix-popover-content-available-width))]',
          )}
        >
          {items.map((item, i) => {
            const shared = {
              role: 'menuitem',
              tabIndex: -1,
              'aria-describedby': item.hint ? `${id}-${i}` : undefined,
              className: cn(
                'flex min-h-(--touch) w-full cursor-pointer items-start gap-2.5 rounded-sm px-2.5 py-2 text-left text-base text-ink no-underline select-none',
                'hover:bg-accent-soft focus:bg-accent-soft -outline-offset-3',
                item.danger && 'text-cannot hover:bg-cannot-soft focus:bg-cannot-soft',
                item.disabled && 'cursor-not-allowed opacity-60',
              ),
            } as const
            const words = (
              <>
                {item.icon && (
                  <item.icon aria-hidden="true" size={20} className={cn('mt-0.5 shrink-0', !item.danger && 'text-accent')} />
                )}
                <span className="grid gap-0.5">
                  <span className="font-semibold">{item.label}</span>
                  {item.hint && (
                    <span id={`${id}-${i}`} className="text-sm text-ink-muted">
                      {item.hint}
                    </span>
                  )}
                </span>
              </>
            )
            return item.href !== undefined ? (
              <a key={item.label} {...shared} aria-label={item.label} href={item.href} download onClick={close}>
                {words}
              </a>
            ) : (
              <button
                key={item.label}
                {...shared}
                type="button"
                aria-label={item.label}
                aria-disabled={item.disabled || undefined}
                onClick={() => {
                  if (item.disabled) return
                  close()
                  item.onSelect()
                }}
              >
                {words}
              </button>
            )
          })}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
