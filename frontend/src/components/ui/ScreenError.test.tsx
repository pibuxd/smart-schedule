import { onlineManager } from '@tanstack/react-query'
import { createMemoryHistory, createRootRoute, createRouter, RouterProvider } from '@tanstack/react-router'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ScreenError } from './ScreenError'

describe('ScreenError', () => {
  let broken: string

  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
    onlineManager.setOnline(true)
  })

  function openScreen() {
    const Screen = () => {
      throw new TypeError(broken)
    }
    const router = createRouter({
      routeTree: createRootRoute({ component: Screen }),
      history: createMemoryHistory({ initialEntries: ['/'] }),
      defaultErrorComponent: ScreenError,
    })
    render(<RouterProvider router={router} />)
  }

  it('says in Polish that a screen did not open, and loads the page again on request', async () => {
    broken = "Cannot read properties of undefined (reading 'filter')"
    openScreen()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Nie udało się otworzyć tego ekranu. To błąd po stronie Grafikomatu',
    )
    expect(screen.queryByText(/Something went wrong|Cannot read/)).not.toBeInTheDocument()

    const reload = vi.fn()
    vi.stubGlobal('location', { reload })
    fireEvent.click(screen.getByRole('button', { name: 'Spróbuj jeszcze raz' }))
    expect(reload).toHaveBeenCalledOnce()
  })

  it('without internet keeps the page, and loads it again once the internet is back', async () => {
    onlineManager.setOnline(false)
    broken = 'Failed to fetch dynamically imported module'
    openScreen()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Nie udało się otworzyć tego ekranu. Sprawdź internet i spróbuj jeszcze raz.',
    )

    const reload = vi.fn()
    vi.stubGlobal('location', { reload })
    fireEvent.click(screen.getByRole('button', { name: 'Spróbuj jeszcze raz' }))
    expect(reload).not.toHaveBeenCalled()

    onlineManager.setOnline(true)
    // The first try is drawing the screen anew, so the button may be replaced under the click.
    await waitFor(() => {
      fireEvent.click(screen.getByRole('button', { name: 'Spróbuj jeszcze raz' }))
      expect(reload).toHaveBeenCalledOnce()
    })
  })
})
