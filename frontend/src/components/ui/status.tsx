import { Check, CircleAlert, Info, TriangleAlert, type LucideIcon } from 'lucide-react'
import type { ComponentPropsWithRef, ReactNode } from 'react'

import { cn } from '../../lib/cn'
import { useScrollIntoViewOnce } from '../../lib/focus'
import { Button } from './button'
import { Card } from './card'
import { CardTitle } from './heading'
import { MarkSquares } from './squares'

/** Loading state: plain words and the squares of the mark filling in; no spinner-only screens. */
export function Loading({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="flex items-center justify-center gap-2.5 py-6 text-ink-muted">
      <MarkSquares working />
      {children}
    </p>
  )
}

/** Error state: what went wrong in plain words, and a way to try again. The only tinted box: it stops the whole screen. */
export function ErrorState({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  return (
    <div role="alert" className="grid gap-3 rounded-lg border border-cannot bg-cannot-soft p-4">
      <p className="m-0 text-cannot">{children}</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Spróbuj jeszcze raz
        </Button>
      )}
    </div>
  )
}

/** Empty state: a sheet with nothing on it yet. Says what will appear here and what to do now. */
export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card className="grid gap-2">
      <MarkSquares large />
      <CardTitle>{title}</CardTitle>
      <div className="grid gap-3 text-ink-muted">{children}</div>
    </Card>
  )
}

export type NoteTone = 'info' | 'warn' | 'error' | 'done'

const NOTE: Record<NoteTone, { look: string; icon: LucideIcon }> = {
  info: { look: 'border-l-control text-ink-muted', icon: Info },
  warn: { look: 'border-l-prefer-not text-prefer-not', icon: TriangleAlert },
  error: { look: 'border-l-cannot text-cannot', icon: CircleAlert },
  done: { look: 'border-l-prefer text-prefer', icon: Check },
}

/**
 * The one look of "the program tells me something": a white strip with a stripe and an icon in the colour of its tone,
 * words always in ink (docs/plan.md 107). `info` explains, `warn` asks for a look before going on, `error` says what did
 * not work, `done` what is already settled; the answer to a tap is a `Slip`. Not a button: a pale blue box with bold words
 * was taken for one (spec "Przyciski odróżnione od tekstu"). Several sentences stand one under another; `action` is a
 * button at its end. The app's `NoteBox`.
 */
export function Note({
  children,
  tone = 'info',
  icon,
  action,
  className,
  ...props
}: {
  children: ReactNode
  tone?: NoteTone
  icon?: LucideIcon
  action?: ReactNode
} & Omit<ComponentPropsWithRef<'div'>, 'children'>) {
  const { look, icon: usual } = NOTE[tone]
  const Icon = icon ?? usual
  return (
    <div
      className={cn('m-0 flex flex-wrap items-start gap-x-3 gap-y-2 rounded-sm border-l-4 bg-surface px-3 py-2', look, className)}
      {...props}
    >
      <div className="flex min-w-0 flex-1 basis-60 items-start gap-2">
        <Icon aria-hidden="true" size={20} className="mt-0.5 shrink-0" />
        {/* Not a grid: a sentence with a bold word or a link in it would fall apart into cells. */}
        <div className="min-w-0 flex-1 text-ink [&>*+*]:mt-1">{children}</div>
      </div>
      {action}
    </div>
  )
}

/** What did not work, right under the field or the button it is about. */
export function InlineError({ children }: { children: ReactNode }) {
  return (
    <Note tone="error" role="alert" className="text-sm">
      {children}
    </Note>
  )
}

/** Why a decision did not work once its row is gone from the list (`useRefusal`): scrolled into view. */
export function GoneRefusal({ children }: { children: ReactNode }) {
  const scrollTo = useScrollIntoViewOnce()
  return (
    <div ref={scrollTo}>
      <InlineError>{children}</InlineError>
    </div>
  )
}
