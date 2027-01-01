import { renderHook } from '@testing-library/react'
import { beforeEach, expect, it } from 'vitest'

import { usePageTitle } from './page-title'

beforeEach(() => void (document.title = 'Grafikomat: automatyczny grafik pracy online'))

it('names the tab after the screen, with the number of what waits in front', () => {
  const { rerender, unmount } = renderHook(({ title, waiting }) => usePageTitle(title, waiting), {
    initialProps: { title: 'Mój grafik' as string | undefined, waiting: 0 },
  })
  expect(document.title).toBe('Mój grafik · Grafikomat')
  rerender({ title: 'Mój grafik', waiting: 2 })
  expect(document.title).toBe('(2) Mój grafik · Grafikomat')
  rerender({ title: 'Powiadomienia', waiting: 0 })
  expect(document.title).toBe('Powiadomienia · Grafikomat')
  rerender({ title: undefined, waiting: 3 })
  expect(document.title).toBe('Grafikomat: automatyczny grafik pracy online')
  rerender({ title: 'Kiedy mogę', waiting: 0 })
  unmount()
  expect(document.title).toBe('Grafikomat: automatyczny grafik pracy online')
})
