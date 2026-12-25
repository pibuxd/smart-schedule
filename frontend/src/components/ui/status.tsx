import { Info, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'
import { useScrollIntoViewOnce } from '../../lib/focus'
import { Button } from './button'

/** Loading state: plain words, no spinner-only screens. */
export function Loading({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="py-6 text-center text-ink-muted">
      {children}
    </p>
  )
}

/** Error state: what went wrong in plain words, and a way to try again. */
export function ErrorState({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  return (
    <div role="alert" className="grid gap-3 rounded-md border border-cannot bg-cannot-soft p-4">
      <p className="m-0 text-cannot">{children}</p>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          Spróbuj jeszcze raz
        </Button>
      )}
    </div>
  )
}

/** Empty state: says what will appear here and what to do now. */
export function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="grid gap-2 rounded-md border-2 border-dashed border-line bg-surface p-4">
      <h2 className="m-0 text-lg font-extrabold">{title}</h2>
      <div className="grid gap-3 text-ink-muted">{children}</div>
    </div>
  )
}

/**
 * A note, not a button: a light box with a stripe and an icon at the left, plain words. A pale blue box with bold words
 * looked like a button (spec "Przyciski odróżnione od tekstu"). The app's `NoteBox`.
 */
export function Note({
  children,
  icon: Icon = Info,
  tone = 'accent',
  role,
  className,
}: {
  children: ReactNode
  icon?: LucideIcon
  tone?: 'accent' | 'wait'
  role?: 'status'
  className?: string
}) {
  const color = tone === 'wait' ? 'border-l-prefer-not text-prefer-not' : 'border-l-accent text-accent'
  return (
    <p role={role} className={cn('m-0 flex items-start gap-2 rounded-sm border-l-4 bg-surface px-3 py-2', color, className)}>
      <Icon aria-hidden="true" size={20} className="mt-0.5 shrink-0" />
      <span className="text-ink">{children}</span>
    </p>
  )
}

/** Short inline message under a form field or action. */
export function InlineError({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="m-0 rounded-sm bg-cannot-soft px-3 py-2 text-sm text-cannot">
      {children}
    </p>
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
