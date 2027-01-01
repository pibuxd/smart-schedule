import type { ReactNode } from 'react'

import { cn } from '../../lib/cn'

/** What a tag says: a plain fact, something that waits or needs a look, something done, a problem. */
export type TagTone = 'fact' | 'wait' | 'done' | 'problem'

const MARK: Record<TagTone, string> = {
  fact: 'bg-mark-fact',
  wait: 'bg-mark-wait',
  done: 'bg-mark-done',
  problem: 'bg-mark-problem',
}

/**
 * A few words about the thing beside it ("z grupy", "po terminie"), as if somebody ran a highlighter over them. Words in
 * ink, never colour alone. One state has one tone on every screen. No blue and no frame, which are what a button has
 * (spec "Przyciski odróżnione od tekstu").
 */
export function Tag({ children, tone = 'fact' }: { children: ReactNode; tone?: TagTone }) {
  return (
    <span className={cn('highlighter inline-flex items-center gap-1 px-2.5 py-px text-sm font-semibold text-ink', MARK[tone])}>
      {children}
    </span>
  )
}
