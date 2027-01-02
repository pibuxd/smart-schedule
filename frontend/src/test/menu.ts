import { fireEvent, screen } from '@testing-library/react'

/** Opens a `Menu` by the word on its button and gives the names of what is in it. */
export async function openMenu(label: string) {
  fireEvent.click(await screen.findByRole('button', { name: label }))
  return (await screen.findAllByRole('menuitem')).map((item) => item.querySelector('.font-semibold')?.textContent)
}

export async function chooseFromMenu(label: string, item: string) {
  await openMenu(label)
  fireEvent.click(screen.getByRole('menuitem', { name: item }))
}
