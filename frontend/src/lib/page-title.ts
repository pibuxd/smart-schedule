import { useEffect } from 'react'

/**
 * Names the browser tab after the screen that is open: "Grafik · Wieliczka – Rynek · Grafikomat", with the number of things
 * waiting on it in front ("(2) Oddane zmiany · Grafikomat"). Called in the route files. When the screen goes away, the
 * title of `index.html`, which is the one for search engines, comes back. `undefined`: no title of its own (yet).
 */
export function usePageTitle(title: string | undefined, waiting = 0) {
  useEffect(() => {
    if (!title) return
    const plain = document.title
    document.title = `${waiting > 0 ? `(${waiting}) ` : ''}${title} · Grafikomat`
    return () => {
      document.title = plain
    }
  }, [title, waiting])
}
