import { afterEach, describe, expect, it } from 'vitest'

import { openFold } from './focus'

describe('openFold', () => {
  afterEach(() => document.body.replaceChildren())

  it('unfolds the list and puts the focus on its heading', () => {
    document.body.innerHTML = '<details id="zasady"><summary tabindex="0">Zasady</summary>treść</details>'
    openFold('zasady')
    expect(document.querySelector('details')!.open).toBe(true)
    expect(document.activeElement).toBe(document.querySelector('summary'))
    expect(() => openFold('nie-ma')).not.toThrow()
  })
})
