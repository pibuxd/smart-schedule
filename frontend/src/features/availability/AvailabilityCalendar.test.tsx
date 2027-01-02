import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AvailabilityCalendar } from './AvailabilityCalendar'

const LEFT = 100
/** 1 December 2026 is a Tuesday. Days are 50 × 60 px, the second week right under the first. */
const CELL = { width: 50, height: 60 }
const place = (day: number) => {
  const cell = day // the Monday before the 1st is empty
  return { x: LEFT + (cell % 7) * CELL.width, y: Math.floor(cell / 7) * CELL.height }
}
const middle = (day: number) => ({ clientX: place(day).x + CELL.width / 2, clientY: place(day).y + CELL.height / 2 })

function setup(locked?: Set<string>) {
  const onClosed = vi.fn()
  const onPaint = vi.fn()
  const onStroke = vi.fn()
  render(
    <AvailabilityCalendar
      start="2026-12-01"
      end="2026-12-13"
      marks={{}}
      disabled={false}
      locked={locked}
      onPaint={onPaint}
      onStroke={onStroke}
      onClosed={onClosed}
    />,
  )
  const cells = [...document.querySelectorAll<HTMLElement>('[data-date]')]
  // jsdom has no layout: the days get theirs here.
  cells.forEach((cell, i) => {
    const { x, y } = place(i + 1)
    cell.getBoundingClientRect = () => new DOMRect(x, y, CELL.width, CELL.height)
  })
  document.elementFromPoint = (x, y) =>
    cells.find((cell) => {
      const box = cell.getBoundingClientRect()
      return x >= box.left && x < box.right && y >= box.top && y < box.bottom
    }) ?? null
  const day = (n: number) => cells[n - 1]
  const press = (n: number, pointerType: string, init = {}) =>
    fireEvent.pointerDown(day(n), { pointerType, isPrimary: true, button: 0, buttons: 1, ...middle(n), ...init })
  const move = (pointerType: string, to: { clientX: number; clientY: number }, init = {}) =>
    fireEvent.pointerMove(window, { pointerType, buttons: 1, ...to, ...init })
  const release = (pointerType: string) => fireEvent.pointerUp(window, { pointerType })
  const painted = () => onPaint.mock.calls.map(([date]) => Number(date.slice(8)))
  return { onPaint, onStroke, onClosed, painted, day, press, move, release }
}

afterEach(() => {
  Reflect.deleteProperty(document, 'elementFromPoint')
})

describe('AvailabilityCalendar', () => {
  it('lets a finger scroll: one that starts up or down marks nothing, a tap marks one day', () => {
    const { painted, onStroke, day, press, move } = setup()
    expect(screen.getByRole('grid')).toHaveClass('touch-pan-y')

    press(8, 'touch')
    move('touch', { clientX: middle(8).clientX + 4, clientY: middle(8).clientY - 20 })
    // Then sideways as well, before the browser takes the finger over.
    move('touch', { clientX: middle(8).clientX + 90, clientY: middle(8).clientY - 30 })
    fireEvent.pointerCancel(window, { pointerType: 'touch' })
    expect(painted()).toEqual([])
    expect(onStroke).not.toHaveBeenCalled()

    press(1, 'touch')
    fireEvent.pointerUp(day(1), { pointerType: 'touch' })
    fireEvent.click(day(1), { detail: 1 })
    expect(painted()).toEqual([1])
    expect(onStroke).toHaveBeenCalledTimes(1)
  })

  it('marks every day a finger slides across sideways, also when it is quick, and then in other weeks', () => {
    const { painted, onPaint, onStroke, press, move, release } = setup()
    const touchMove = () => {
      const event = new Event('touchmove', { bubbles: true, cancelable: true })
      screen.getByRole('grid').dispatchEvent(event)
      return event.defaultPrevented
    }
    press(1, 'touch')
    expect(touchMove()).toBe(false)
    move('touch', middle(5)) // one move over four days
    expect(touchMove()).toBe(true) // the page stays still from now on
    expect(new Set(painted())).toEqual(new Set([1, 2, 3, 4, 5]))
    move('touch', middle(12))
    expect(new Set(painted())).toEqual(new Set([1, 2, 3, 4, 5, 12]))
    expect(onStroke).not.toHaveBeenCalled()
    release('touch')
    expect(onStroke).toHaveBeenCalledTimes(1)
    expect(touchMove()).toBe(false)

    // The finger is up: nothing more is marked.
    onPaint.mockClear()
    move('touch', middle(8))
    expect(painted()).toEqual([])
  })

  it('keeps a stroke in its week when the thumb moves in an arc', () => {
    const { painted, press, move, release } = setup()
    press(1, 'touch')
    move('touch', { clientX: middle(3).clientX, clientY: middle(3).clientY + 45 }) // already over the 10th
    move('touch', middle(5))
    release('touch')
    expect(new Set(painted())).toEqual(new Set([1, 2, 3, 4, 5]))
  })

  it('marks the day under a finger that slipped a little instead of tapping, once', () => {
    const { painted, onStroke, day, press, move, release } = setup()
    press(2, 'touch')
    move('touch', { clientX: middle(2).clientX + 12, clientY: middle(2).clientY + 3 })
    release('touch')
    fireEvent.click(day(2), { detail: 1 }) // some browsers send it anyway
    expect(new Set(painted())).toEqual(new Set([2]))
    expect(onStroke).toHaveBeenCalledTimes(1)
  })

  it('leaves locked days out of a stroke', () => {
    const { painted, press, move, release } = setup(new Set(['2026-12-01', '2026-12-03']))
    press(1, 'touch')
    move('touch', middle(5))
    release('touch')
    expect(new Set(painted())).toEqual(new Set([2, 4, 5]))
  })

  it('tells about a tap on a closed day, which stays readable', () => {
    const { onClosed, onPaint, day } = setup(new Set(['2026-12-01']))
    fireEvent.click(day(1), { detail: 1 })
    fireEvent.click(day(2), { detail: 1 })
    expect(onClosed.mock.calls).toEqual([['2026-12-01']])
    expect(onPaint.mock.calls).toEqual([['2026-12-02']])
    expect(day(1).className).not.toMatch(/opacity/)
    expect(day(1)).toHaveClass('avail-neutral', 'border-line') // the mark of the state stays, the frame of a button goes
  })

  it('marks every day a mouse drags across, any way', () => {
    const { painted, onPaint, onStroke, day, press, move, release } = setup()
    press(1, 'mouse')
    move('mouse', middle(8))
    release('mouse')
    expect(new Set(painted())).toEqual(new Set([1, 8]))
    expect(onStroke).toHaveBeenCalledTimes(1)

    // A plain mouse click paints on press; the click that follows adds nothing.
    onPaint.mockClear()
    onStroke.mockClear()
    press(1, 'mouse')
    release('mouse')
    fireEvent.click(day(1), { detail: 1 })
    expect(painted()).toEqual([1])
    expect(onStroke).toHaveBeenCalledTimes(1)
  })

  it('does not mark with the right button, nor with a button that went up out of sight', () => {
    const { painted, onStroke, press, move } = setup()
    press(1, 'mouse', { button: 2, buttons: 2 })
    move('mouse', middle(3), { buttons: 2 })
    expect(painted()).toEqual([])

    press(1, 'mouse')
    move('mouse', middle(3), { buttons: 0 })
    expect(painted()).toEqual([1])
    expect(onStroke).toHaveBeenCalledTimes(1)
  })

  it('marks one day from the keyboard', () => {
    const { painted, onStroke, day } = setup()
    fireEvent.click(day(2), { detail: 0 })
    expect(painted()).toEqual([2])
    expect(onStroke).toHaveBeenCalledTimes(1)
  })
})
