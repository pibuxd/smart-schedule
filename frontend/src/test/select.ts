import { fireEvent, screen } from '@testing-library/react'

/** Our own list (`components/ui/select.tsx`) by its label; `at` picks one of several with the same label. */
export async function findSelect(label: string, at = 0) {
  return (await screen.findAllByRole('combobox', { name: label }))[at]!
}

/** Opens the list and gives its options. */
export async function openSelect(label: string, at = 0) {
  fireEvent.keyDown(await findSelect(label, at), { key: 'Enter' })
  return screen.findAllByRole('option')
}

export async function chooseOption(label: string, option: string, at = 0) {
  await openSelect(label, at)
  fireEvent.keyDown(screen.getByRole('option', { name: option }), { key: 'Enter' })
}
