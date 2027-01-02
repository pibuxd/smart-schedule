import * as Dialog from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import type { ReactNode, RefObject } from 'react'

import { cn } from '../../lib/cn'
import { buttonLook } from './button-look'

/**
 * A panel that slides in from the right (or left) edge and stays open while the person works on the page behind it
 * (Radix Dialog, not modal). Full width on a phone. Closes with "Zamknij" or Escape, never by a tap outside.
 */
export function Drawer({
  open,
  onOpenChange,
  title,
  description,
  opener,
  side = 'right',
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  /**
   * What had the focus when the panel was asked to open; it gets the focus back. Set it in the click: a button that
   * hides while the panel is open has already lost the focus when the panel appears.
   */
  opener: RefObject<HTMLElement | null>
  /** `left` when it would otherwise cover what it is about. */
  side?: 'left' | 'right'
  children: ReactNode
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange} modal={false}>
      <Dialog.Portal>
        <Dialog.Content
          onInteractOutside={(event) => event.preventDefault()}
          onCloseAutoFocus={(event) => {
            event.preventDefault()
            // Unless the person already works on the page behind the panel.
            if (document.activeElement === document.body) opener.current?.focus({ preventScroll: true })
          }}
          data-side={side}
          className={cn(
            'drawer-panel fixed inset-y-0 z-50 flex w-full flex-col border-line bg-surface pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)] shadow-drawer sm:w-[420px]',
            side === 'left' ? 'left-0 border-r' : 'right-0 border-l',
          )}
        >
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-grid py-1 pr-1 pl-4">
            <div className="min-w-0">
              <Dialog.Title className="m-0 text-base font-semibold">{title}</Dialog.Title>
              {description ? (
                <Dialog.Description className="m-0 truncate text-xs text-ink-muted">{description}</Dialog.Description>
              ) : (
                <Dialog.Description className="sr-only">{title}</Dialog.Description>
              )}
            </div>
            <Dialog.Close className={cn(buttonLook({ variant: 'quiet', size: 'normal' }), 'my-1 shrink-0 gap-1 px-3')}>
              <X aria-hidden="true" size={20} />
              Zamknij
            </Dialog.Close>
          </div>
          <div className="flex min-h-0 flex-1 flex-col">{children}</div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
