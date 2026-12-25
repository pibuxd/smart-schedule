import { expect, it } from 'vitest'

import { searchable } from './search'

it('finds Polish names typed without marks, and the other way round', () => {
  expect(searchable('Łukasz Zając')).toBe('lukasz zajac')
  expect(searchable(' ŚWIEŻA Piekarnia ')).toBe('swieza piekarnia')
  expect(searchable('Żółćńęąó')).toBe('zolcneao')
  expect(searchable('')).toBe('')
})
