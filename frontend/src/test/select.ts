import { fireEvent, screen } from '@testing-library/react'

/** Opens our own list (`components/ui/select.tsx`) and gives its options. */
export async function openSelect(label: string) {
  fireEvent.keyDown(await screen.findByRole('combobox', { name: label }), { key: 'Enter' })
  return screen.findAllByRole('option')
}

export async function chooseOption(label: string, option: string) {
  await openSelect(label)
  fireEvent.keyDown(screen.getByRole('option', { name: option }), { key: 'Enter' })
}
