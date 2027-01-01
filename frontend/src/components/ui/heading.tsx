import type { ComponentPropsWithRef, ReactNode } from 'react'

import { cn } from '../../lib/cn'

// A screen has one title and two levels of headings under it, each with one size (docs/plan.md 107), so what is a part
// of what is seen before it is read.

/** The title of a page, always at the left edge of its column. `children` after it: at most one sentence. */
export function PageTitle({ className, ...props }: ComponentPropsWithRef<'h1'>) {
  return <h1 className={cn('m-0 text-2xl font-extrabold', className)} {...props} />
}

type HeadingProps = ComponentPropsWithRef<'h2'> & { as?: 'h2' | 'h3'; children?: ReactNode }

/** A section of a page (`Section` draws it by itself). */
export function SectionTitle({ as: Element = 'h2', className, ...props }: HeadingProps) {
  return <Element className={cn('m-0 text-xl font-extrabold', className)} {...props} />
}

/** A heading inside a card, a sheet or a section. */
export function CardTitle({ as: Element = 'h2', className, ...props }: HeadingProps) {
  return <Element className={cn('m-0 text-lg font-extrabold', className)} {...props} />
}
