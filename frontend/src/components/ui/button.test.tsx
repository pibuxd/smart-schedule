import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Button } from './button'
import { buttonLook, HELPER_BUTTON, SMALL_BUTTON } from './button-look'

// Buttons are boxes on an edge, not words (spec "Przyciski odróżnione od tekstu", 25.12.2026).
describe('Button', () => {
  it('draws every kind as a framed box on an edge that sinks while pressed', () => {
    for (const variant of ['primary', 'secondary', 'quiet', 'danger'] as const) {
      const look = buttonLook({ variant })
      expect(look, variant).toMatch(/\bborder-2\b/)
      expect(look, variant).toMatch(/\bshadow-edge/)
      expect(look, variant).toContain('active:translate-y-[3px]')
    }
  })

  it('gives the quiet button a frame that is seen, and no underline', () => {
    render(<Button variant="quiet">Usuń wszystkie</Button>)
    const button = screen.getByRole('button', { name: 'Usuń wszystkie' })
    expect(button.className).toContain('border-control')
    expect(button.className).not.toMatch(/\bunderline\b/)
  })

  it('keeps the frame and the edge in a small button', () => {
    expect(SMALL_BUTTON).toContain('border-control')
    expect(SMALL_BUTTON).toContain('shadow-edge')
    expect(SMALL_BUTTON).toContain('text-sm')
    expect(SMALL_BUTTON).not.toContain('text-base')
  })

  it('makes a helper button lower, but still a box on an edge with 44 px for a finger', () => {
    expect(HELPER_BUTTON).toContain('min-h-(--touch-helper)')
    expect(HELPER_BUTTON).toMatch(/\bborder\b/)
    expect(HELPER_BUTTON).toContain('border-control')
    expect(HELPER_BUTTON).toContain('shadow-edge-helper')
    expect(HELPER_BUTTON).toContain('active:translate-y-[2px]')
    // 34 px drawn (--touch-helper) and 5 px more on both sides.
    expect(HELPER_BUTTON).toContain('after:-inset-y-[5px]')
  })
})
