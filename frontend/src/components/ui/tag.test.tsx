import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { Tag } from './tag'

it('is a stroke of a highlighter with words in ink, without a frame or blue, which are what a button has', () => {
  render(
    <>
      <Tag>z grupy</Tag>
      <Tag tone="wait">Szkic</Tag>
      <Tag tone="done">Opublikowany</Tag>
      <Tag tone="problem">Odrzucona</Tag>
    </>,
  )
  const marks = ['z grupy', 'Szkic', 'Opublikowany', 'Odrzucona'].map((words) => screen.getByText(words))
  expect(marks.map((mark) => mark.className.match(/bg-mark-\w+/)?.[0])).toEqual([
    'bg-mark-fact',
    'bg-mark-wait',
    'bg-mark-done',
    'bg-mark-problem',
  ])
  for (const mark of marks) {
    expect(mark).toHaveClass('highlighter', 'text-ink')
    expect(mark.className).not.toMatch(/\bborder|rounded|accent/)
  }
})
