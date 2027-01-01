import { useEffect } from 'react'

/** The browser tab's title, the same as `<title>` in `index.html`. */
export const SITE_TITLE = 'Grafikomat'

/**
 * While the screen is open, the tab says what it is about. The name goes first, because a narrow tab cuts the end.
 * Without a name (still being read) the tab keeps the plain title.
 */
export function usePageTitle(name: string | undefined) {
  useEffect(() => {
    if (!name) return
    document.title = `${name} | ${SITE_TITLE}`
    return () => {
      document.title = SITE_TITLE
    }
  }, [name])
}
