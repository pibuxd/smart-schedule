import '@testing-library/jest-dom/vitest'

import { cleanup } from '@testing-library/react'
import { afterEach } from 'vitest'

// jsdom has no layout, so nothing ever changes its size there.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

// Radix Select brings the chosen option into view when its list opens; jsdom has no scrolling.
Element.prototype.scrollIntoView ??= () => {}

// Vitest runs without globals, so Testing Library cannot unmount screens by itself. What a screen remembers in the
// browser (the chosen view of the schedule) stays out of the next test.
afterEach(() => {
  cleanup()
  window.localStorage.clear()
})
