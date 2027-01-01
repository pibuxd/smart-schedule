import { useEffect } from 'react'

/**
 * Names the browser's tab after the screen: "Mój grafik · Grafikomat", and with something new waiting
 * "(2) Mój grafik · Grafikomat", so a person with many tabs finds the one that calls for them. One call for a screen, in
 * its layout or in the screen itself, never both. Nothing happens without a title. When the screen closes, the title
 * from before comes back (the public pages have their own, which search engines read).
 */
export function usePageTitle(title: string | undefined, waiting = 0): void {
  useEffect(() => {
    if (!title) return
    const before = document.title
    document.title = `${waiting > 0 ? `(${waiting}) ` : ''}${title} · Grafikomat`
    return () => {
      document.title = before
    }
  }, [title, waiting])
}
