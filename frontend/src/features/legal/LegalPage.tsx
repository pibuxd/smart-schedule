import { Link } from '@tanstack/react-router'
import { useEffect, type ReactNode } from 'react'

import { Wordmark } from '../../components/Wordmark'
import { PageTitle, SectionTitle } from '../../components/ui/heading'

/**
 * A public page for anyone, logged in or not (the stores link to it): the privacy policy, how to delete an account and
 * the data processing agreement. `dateLabel` says what the date means.
 * Long text, so a reading column with plain headings; no sheet, no folds.
 */
export function LegalPage({
  title,
  date,
  dateLabel = 'Obowiązuje od',
  children,
}: {
  title: string
  date: string
  dateLabel?: string
  children: ReactNode
}) {
  // Search engines list these pages on their own, so each has its own title.
  useEffect(() => {
    const before = document.title
    document.title = `${title} | Grafikomat`
    return () => {
      document.title = before
    }
  }, [title])

  return (
    <main className="mx-auto grid max-w-(--column) gap-6 px-4 pt-6 pb-12">
      <Link to="/" className="justify-self-start no-underline text-ink" aria-label="Grafikomat: strona główna">
        <Wordmark />
      </Link>
      <article className="grid gap-4">
        <header className="grid gap-1">
          <PageTitle>{title}</PageTitle>
          <p className="m-0 text-sm text-ink-muted">
            {dateLabel} {date}.
          </p>
        </header>
        {children}
      </article>
    </main>
  )
}

/** One part of a legal page, with a heading the browser can link to (`#id`). */
export function LegalSection({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  return (
    <section id={id} className="grid gap-3">
      <SectionTitle className="mt-2 break-after-avoid">{title}</SectionTitle>
      {children}
    </section>
  )
}

export function LegalList({ children }: { children: ReactNode }) {
  // Printed (a company keeps its copy of the agreement), no point is cut in half between two pages.
  return <ul className="m-0 grid list-disc gap-2 pl-5 [&>li]:break-inside-avoid">{children}</ul>
}
