import * as Dialog from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import { useRef, type ReactNode, type RefObject } from 'react'

import { cn } from '../../lib/cn'
import { buttonLook } from './button-look'

/**
 * A panel that slides up from the bottom on a phone and sits in the middle on a computer
 * (shadcn/ui "sheet" built on Radix Dialog). Always has a visible "Zamknij" button: no hidden gestures.
 */
export function Sheet({
  open,
  onOpenChange,
  title,
  description,
  returnFocus,
  children,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description?: string
  /** What gets the focus after closing in place of what opened the panel, e.g. the slip that says it is done. */
  returnFocus?: RefObject<HTMLElement | null>
  children: ReactNode
}) {
  const opener = useRef<HTMLElement | null>(null)
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        {/* As high as the panel, so a sheet opened from a sheet dims the one below it. */}
        <Dialog.Overlay className="sheet-overlay fixed inset-0 z-50 bg-ink/40" />
        <Dialog.Content
          onOpenAutoFocus={() => {
            opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
          }}
          onCloseAutoFocus={(event) => {
            const next = returnFocus?.current ?? opener.current
            if (next?.isConnected) {
              event.preventDefault()
              next.focus()
            }
          }}
          className={
            'sheet-panel fixed inset-x-0 bottom-0 z-50 max-h-[92dvh] overflow-y-auto rounded-t-lg bg-paper px-4 pt-4 ' +
            'pb-[max(24px,env(safe-area-inset-bottom))] shadow-sheet ' +
            'md:inset-auto md:top-1/2 md:left-1/2 md:w-[min(520px,calc(100vw-32px))] md:-translate-x-1/2 ' +
            'md:-translate-y-1/2 md:rounded-lg md:pb-6'
          }
        >
          <div className="mb-3 flex items-start justify-between gap-3">
            <div className="grid gap-1">
              <Dialog.Title className="text-xl font-extrabold">{title}</Dialog.Title>
              {description ? (
                <Dialog.Description className="text-sm text-ink-muted">{description}</Dialog.Description>
              ) : (
                <Dialog.Description className="sr-only">{title}</Dialog.Description>
              )}
            </div>
            <Dialog.Close className={cn(buttonLook({ variant: 'quiet', size: 'normal' }), 'shrink-0 gap-1 px-3')}>
              <X aria-hidden="true" size={20} />
              Zamknij
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
