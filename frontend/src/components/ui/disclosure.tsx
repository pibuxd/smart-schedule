import { ChevronRight } from 'lucide-react'
import type { DetailsHTMLAttributes, ReactNode } from 'react'

import { cn } from '../../lib/cn'
import { HELPER_BUTTON } from './button-look'

/**
 * Something that folds open under a clickable line. Every fold in the app uses this, so they all look alike: the line
 * is framed like a quiet button (grey frame, standing on its edge while closed) with a blue chevron that turns down when
 * open (spec "Przyciski odróżnione od tekstu": a heading with a small arrow was taken for a plain heading).
 * `boxed` frames the whole fold (a section of a screen); a plain fold frames only its line and shows its content under
 * it. `helper` is for what is rarely read (how something works, a history): a low line as wide as its words, like
 * `HELPER_BUTTON`. `chevronAtEnd` puts the chevron at the right edge: a row whose first column is a date, all rows of a
 * list one under another. The chevron and the rounded corners follow only their own `<details>`, so folds can sit inside each other.
 */
export function Disclosure({
  summary,
  children,
  boxed = false,
  helper = false,
  chevronAtEnd = false,
  className,
  summaryClassName,
  contentClassName,
  ...props
}: DetailsHTMLAttributes<HTMLDetailsElement> & {
  summary: ReactNode
  boxed?: boolean
  helper?: boolean
  chevronAtEnd?: boolean
  summaryClassName?: string
  /** Only for `boxed`: classes of the padded box under the summary. */
  contentClassName?: string
  children: ReactNode
}) {
  return (
    <details
      className={cn(
        'group/fold',
        boxed && 'rounded-md border-2 border-control bg-surface [&:not([open])]:shadow-edge',
        className,
      )}
      {...props}
    >
      <summary
        className={cn(
          'list-none [&::-webkit-details-marker]:hidden',
          helper
            ? [HELPER_BUTTON, 'flex w-fit [details[open]>&]:mb-2']
            : 'flex min-h-(--touch) cursor-pointer items-center gap-2 font-semibold text-ink transition-colors ' +
                'hover:bg-accent-wash active:bg-accent-soft',
          boxed && 'rounded-md px-3 [details[open]>&]:rounded-b-none',
          !boxed &&
            !helper &&
            'rounded-md border-2 border-control bg-surface px-3 text-base shadow-edge active:translate-y-[3px] ' +
              'active:shadow-none [details[open]>&]:mb-2 active:before:absolute active:before:-inset-x-0.5 ' +
              "active:before:-top-2 active:before:h-2 active:before:content-['']",
          summaryClassName,
        )}
      >
        <ChevronRight
          aria-hidden="true"
          className={cn(
            'shrink-0 text-accent transition-transform [details[open]>summary>&]:rotate-90',
            helper ? '-ml-1 size-4' : 'size-6',
            chevronAtEnd && 'order-last -mr-1 ml-auto',
          )}
        />
        {summary}
      </summary>
      {boxed ? <div className={cn('px-3 pb-3', contentClassName)}>{children}</div> : children}
    </details>
  )
}
