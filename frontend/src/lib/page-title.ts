import { useEffect } from 'react'

/** The browser tab's title, the same as `<title>` in `index.html`. */
export const SITE_TITLE = 'Grafikomat'

/**
 * While the screen is open, the tab says what it is about: "Mój grafik | Grafikomat", and with something new waiting
 * "(2) Mój grafik | Grafikomat", so a person with many tabs finds the one that calls for them. The name goes first,
 * because a narrow tab cuts the end. Without a name (still being read) the tab keeps the plain title. One call for a
 * screen, in its layout or in the screen itself, never both: a layout's effect runs last and would win.
 */
export function usePageTitle(name: string | undefined, waiting = 0) {
  useEffect(() => {
    if (!name) return
    document.title = `${waiting > 0 ? `(${waiting}) ` : ''}${name} | ${SITE_TITLE}`
    return () => {
      document.title = SITE_TITLE
    }
  }, [name, waiting])
}
