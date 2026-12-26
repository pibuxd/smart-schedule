import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { chooseOption, openSelect } from '../../test/select'
import { Select } from './select'

const options = [
  { value: 'a', label: 'Bistro' },
  { value: 'b', label: 'Piekarnia Pod Lipą' },
]

it('shows the chosen name and ticks it in the open list', async () => {
  render(<Select label="Firma" value="b" onChange={vi.fn()} options={options} />)
  expect(screen.getByRole('combobox', { name: 'Firma' })).toHaveTextContent('Piekarnia Pod Lipą')
  const [bistro, bakery] = await openSelect('Firma')
  expect(bistro).toHaveAttribute('aria-selected', 'false')
  expect(bakery).toHaveAttribute('data-state', 'checked')
  expect(bakery!.querySelector('svg')).not.toBeNull()
  expect(bistro!.querySelector('svg')).toBeNull()
})

it('gives the chosen value and closes', async () => {
  const onChange = vi.fn()
  render(<Select label="Firma" value="b" onChange={onChange} options={options} />)
  await chooseOption('Firma', 'Bistro')
  expect(onChange).toHaveBeenCalledExactlyOnceWith('a')
  await waitFor(() => expect(screen.queryByRole('option')).toBeNull())
})

it('changes nothing when closed with Esc', async () => {
  const onChange = vi.fn()
  render(<Select label="Firma" value="b" onChange={onChange} options={options} />)
  const [first] = await openSelect('Firma')
  fireEvent.keyDown(first!, { key: 'Escape' })
  await waitFor(() => expect(screen.queryByRole('option')).toBeNull())
  expect(onChange).not.toHaveBeenCalled()
})
