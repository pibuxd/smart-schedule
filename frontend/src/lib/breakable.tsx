import { Fragment, type ReactNode } from 'react'

/** "sprzedawca/barista" may break after the slash, and not in the middle of a word. */
export function breakable(text: string): ReactNode {
  return text.split('/').map((part, n) => (
    <Fragment key={n}>
      {n > 0 && '/'}
      {n > 0 && <wbr />}
      {part}
    </Fragment>
  ))
}
