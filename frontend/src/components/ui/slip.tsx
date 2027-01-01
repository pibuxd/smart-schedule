import { Check, X } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'
import { SMALL_BUTTON } from './button-look'

/**
 * The tear-off line of a ticket: dashes and a notch in each side. Put it straight inside a sheet without side padding and
 * without `overflow-hidden`, which would cut the notches off.
 */
export function Perforation() {
  return <div aria-hidden="true" className="perforation" />
}

/**
 * The confirmation slip ("odcinek"): something the person asked for is done. `word` is one word with a full stop
 * ("Opublikowane."), the children one fact with a number ("23 osoby widzą już swoje zmiany."), `more` what is still up to
 * the person. It is paper, not a button and not a `Note`: a note says something about the screen, a slip answers a tap.
 * `onClose` shows "Zamknij"; `children` may end with a button of its own. `attached`: under a `Card` with
 * `rounded-b-none border-b-0 shadow-none`, from which it is torn off; otherwise it lies on the page by itself.
 */
export function Slip({
  word,
  children,
  more,
  onClose,
  attached = false,
  className,
}: {
  word: string
  children?: ReactNode
  more?: ReactNode
  onClose?: () => void
  attached?: boolean
  className?: string
}) {
  return (
    <div
      role="status"
      className={cn(
        'slip rounded-b-lg border border-line bg-surface shadow-card',
        // By itself it shows the edge it was torn along.
        attached ? 'border-t-0' : 'border-t-2 border-t-control [border-top-style:dashed]',
        className,
      )}
    >
      {attached && <Perforation />}
      <div className="flex items-start gap-3 p-4">
        <span aria-hidden="true" className="mt-px grid size-5.5 shrink-0 place-items-center rounded-sm bg-prefer text-surface">
          <Check size={16} strokeWidth={3} />
        </span>
        <div className="grid min-w-0 flex-1 gap-1">
          <b className="text-lg font-extrabold">{word}</b>
          {children && <div className="[&>*+*]:mt-2">{children}</div>}
          {more && <div className="text-sm text-ink-muted">{more}</div>}
        </div>
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Zamknij" title="Zamknij" className={cn(SMALL_BUTTON, '-mt-1 -mr-1')}>
            <X aria-hidden="true" size={20} />
          </button>
        )}
      </div>
    </div>
  )
}
