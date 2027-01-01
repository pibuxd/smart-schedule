import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { TabBar, TabWords } from './tab-bar'

// jsdom lays nothing out, so the height and the place of the bar are said here.
let height = 65
let resized: () => void
beforeEach(() => {
  height = 65
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        resized = callback
      }
      observe() {}
      disconnect() {}
    },
  )
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(() => ({ height }) as DOMRect)
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

const bottomBar = () => document.documentElement.style.getPropertyValue('--bottom-bar')
const place = (position: string) => {
  const real = window.getComputedStyle
  vi.spyOn(window, 'getComputedStyle').mockImplementation((element, pseudo) =>
    element.tagName === 'NAV' ? ({ position } as CSSStyleDeclaration) : real(element, pseudo),
  )
}

it('tells the page how much of the bottom it covers, also after the words grow', () => {
  place('fixed')
  const { unmount } = render(<TabBar label="Główne menu">zakładki</TabBar>)
  expect(bottomBar()).toBe('65px')
  height = 101
  act(() => resized())
  expect(bottomBar()).toBe('101px')
  unmount()
  expect(bottomBar()).toBe('')
})

it('covers nothing while it stands at the top of the page', () => {
  place('static')
  render(<TabBar label="Główne menu">zakładki</TabBar>)
  expect(bottomBar()).toBe('')
})

it('may break a long word of a tab, but reads it out whole', () => {
  render(
    <TabBar label="Główne menu">
      <a href="/powiadomienia">
        <TabWords>Powiadomienia</TabWords>
      </a>
      <a href="/grafik">
        <TabWords>Mój grafik</TabWords>
      </a>
    </TabBar>,
  )
  expect(screen.getByRole('link', { name: 'Powiadomienia' })).toHaveTextContent('Powiado\u00admienia')
  expect(screen.getByRole('link', { name: 'Mój grafik' })).toBeInTheDocument()
})
