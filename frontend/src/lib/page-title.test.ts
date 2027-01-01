import { renderHook } from '@testing-library/react'
import { beforeEach, expect, it } from 'vitest'

import { SITE_TITLE, usePageTitle } from './page-title'

beforeEach(() => void (document.title = SITE_TITLE))

it('names the tab after the screen, with the number of what waits in front', () => {
  const { rerender, unmount } = renderHook(({ name, waiting }) => usePageTitle(name, waiting), {
    initialProps: { name: 'Mój grafik' as string | undefined, waiting: 0 },
  })
  expect(document.title).toBe('Mój grafik | Grafikomat')
  rerender({ name: 'Mój grafik', waiting: 2 })
  expect(document.title).toBe('(2) Mój grafik | Grafikomat')
  rerender({ name: 'Powiadomienia', waiting: 0 })
  expect(document.title).toBe('Powiadomienia | Grafikomat')
  rerender({ name: undefined, waiting: 3 })
  expect(document.title).toBe('Grafikomat')
  rerender({ name: 'Kiedy mogę', waiting: 0 })
  unmount()
  expect(document.title).toBe('Grafikomat')
})
