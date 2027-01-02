import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { Menu, type MenuItem } from './menu'

const open = async (items: MenuItem[]) => {
  render(<Menu label="Więcej" items={items} />)
  const opener = screen.getByRole('button', { name: 'Więcej' })
  expect(opener).toHaveAttribute('aria-haspopup', 'menu')
  fireEvent.click(opener)
  await screen.findByRole('menu', { name: 'Więcej' })
  return opener
}
const item = (name: string) => screen.getByRole('menuitem', { name })
const press = (key: string) => fireEvent.keyDown(document.activeElement!, { key })

describe('Menu', () => {
  it('is worked with the keyboard: arrows go round and leave out what is off', async () => {
    const opener = await open([
      { label: 'Popraw', onSelect: vi.fn() },
      { label: 'Kopiuj', onSelect: vi.fn(), disabled: true },
      { label: 'Usuń', onSelect: vi.fn(), danger: true },
    ])
    expect(item('Popraw')).toHaveFocus()
    press('ArrowDown')
    expect(item('Usuń')).toHaveFocus()
    press('ArrowDown')
    expect(item('Popraw')).toHaveFocus()
    press('End')
    expect(item('Usuń')).toHaveFocus()
    press('Home')
    expect(item('Popraw')).toHaveFocus()
    press('Escape')
    await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument())
    expect(opener).toHaveFocus()
  })

  it('closes and gives the focus back before the choice does its work', async () => {
    const focused: (Element | null)[] = []
    const opener = await open([{ label: 'Usuń szkic', hint: 'Wróci poprzedni.', onSelect: () => focused.push(document.activeElement) }])
    expect(item('Usuń szkic')).toHaveAccessibleDescription('Wróci poprzedni.')
    fireEvent.click(item('Usuń szkic'))
    expect(focused).toEqual([opener])
    await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument())
  })

  it('does nothing for a choice that is off, and offers a file as a link', async () => {
    const onSelect = vi.fn()
    await open([
      { label: 'Kopiuj', onSelect, disabled: true },
      { label: 'Pobierz CSV', href: '/api/plik.csv' },
    ])
    fireEvent.click(item('Kopiuj'))
    expect(onSelect).not.toHaveBeenCalled()
    expect(item('Pobierz CSV')).toHaveAttribute('href', '/api/plik.csv')
  })

  it('is not there when there is nothing to choose', () => {
    const { container } = render(<Menu label="Więcej" items={[]} />)
    expect(container).toBeEmptyDOMElement()
  })
})
