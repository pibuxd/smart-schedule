import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { chooseOption, findSelect, openSelect } from '../../test/select'
import { Select, SelectField } from './select'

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

it('has an option that means nothing, given back as an empty value', async () => {
  const onChange = vi.fn()
  const groups = [{ value: '', label: 'Bez grupy' }, ...options]
  const { rerender } = render(<SelectField label="Grupa lokali" value="a" onChange={onChange} options={groups} />)
  await chooseOption('Grupa lokali', 'Bez grupy')
  expect(onChange).toHaveBeenCalledExactlyOnceWith('')
  rerender(<SelectField label="Grupa lokali" value="" onChange={onChange} options={groups} />)
  expect(await findSelect('Grupa lokali')).toHaveTextContent('Bez grupy')
})

it('goes on to the next field after a choice, not after Esc', async () => {
  render(
    <>
      <Select label="Kraj numeru" value="a" onChange={vi.fn()} options={options} focusNext="number" />
      <input id="number" aria-label="Numer" />
    </>,
  )
  const [first] = await openSelect('Kraj numeru')
  fireEvent.keyDown(first!, { key: 'Escape' })
  await waitFor(async () => expect(await findSelect('Kraj numeru')).toHaveFocus())
  await chooseOption('Kraj numeru', 'Piekarnia Pod Lipą')
  await waitFor(() => expect(screen.getByLabelText('Numer')).toHaveFocus())
})
