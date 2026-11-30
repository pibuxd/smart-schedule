import { Link } from '@tanstack/react-router'
import type { ReactNode } from 'react'

import { Wordmark } from '../../components/Wordmark'

/**
 * A public page for anyone, logged in or not (the stores link to it): the privacy policy and how to delete an account.
 * Long text, so a reading column with plain headings; no sheet, no folds.
 */
export function LegalPage({ title, date, children }: { title: string; date: string; children: ReactNode }) {
  return (
    <main className="mx-auto grid max-w-(--column) gap-6 px-4 pt-6 pb-12">
      <Link to="/" className="justify-self-start no-underline text-ink" aria-label="Grafikomat: strona główna">
        <Wordmark />
      </Link>
      <article className="grid gap-4">
        <header className="grid gap-1">
          <h1 className="m-0 text-2xl font-extrabold">{title}</h1>
          <p className="m-0 text-sm text-ink-muted">Obowiązuje od {date}.</p>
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
      <h2 className="m-0 mt-2 text-lg font-extrabold">{title}</h2>
      {children}
    </section>
  )
}

export function LegalList({ children }: { children: ReactNode }) {
  return <ul className="m-0 grid gap-2 pl-5">{children}</ul>
}
