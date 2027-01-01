import { renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { usePageTitle } from './page-title'

const PLAIN = 'Grafikomat: automatyczny grafik pracy online'

describe('the title of the browser tab', () => {
  beforeEach(() => void (document.title = PLAIN))
  afterEach(() => void (document.title = ''))

  it('names the screen and says how many things wait on it', () => {
    const { rerender, unmount } = renderHook(({ title, waiting }) => usePageTitle(title, waiting), {
      initialProps: { title: 'Oddane zmiany', waiting: 2 },
    })
    expect(document.title).toBe('(2) Oddane zmiany · Grafikomat')
    rerender({ title: 'Oddane zmiany', waiting: 0 })
    expect(document.title).toBe('Oddane zmiany · Grafikomat')
    unmount()
    expect(document.title).toBe(PLAIN)
  })

  it('leaves the plain title while there is nothing to say', () => {
    const { rerender, unmount } = renderHook(({ title }: { title?: string }) => usePageTitle(title), {
      initialProps: {},
    })
    expect(document.title).toBe(PLAIN)
    rerender({ title: 'Grafik' })
    expect(document.title).toBe('Grafik · Grafikomat')
    unmount()
    expect(document.title).toBe(PLAIN)
  })
})
