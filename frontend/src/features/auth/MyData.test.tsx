import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import type { MeOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { MyAccountButton, MyDataButton } from './MyData'

afterEach(() => vi.unstubAllGlobals())

const me: MeOut = {
  id: 'u1',
  phone: '+48600100001',
  first_name: 'Ola',
  last_name: 'Nowak',
  bank_account: '',
  companies: [],
  pending_invitations: 0,
}

it('saves any bank account number for pay in "Twoje dane" and shows an error in words', async () => {
  let answer: [number, unknown] = [400, { detail: 'Numer konta może mieć najwyżej 100 znaków.' }]
  const calls = mockApi((method) => (method === 'PATCH' ? answer : [404, { detail: 'Nie ma.' }]))
  renderScreen(<MyDataButton me={me} />)

  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  expect(within(sheet).getByText('Logujesz się numerem +48 600 100 001.')).toBeInTheDocument()
  expect(within(sheet).getByText('Nieobowiązkowy')).toBeInTheDocument()
  const field = within(sheet).getByLabelText('Numer konta do wypłaty')
  expect(field).not.toHaveAttribute('inputmode') // a Revolut or Ukrainian number has letters
  fireEvent.change(field, { target: { value: 'Revolut LT12 3250 0123 4567 8910' } })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz dane' }))
  expect(await within(sheet).findByText('Numer konta może mieć najwyżej 100 znaków.')).toBeInTheDocument()

  answer = [200, { ...me, bank_account: 'Revolut LT12 3250 0123 4567 8910' }]
  fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz dane' }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(calls.filter((c) => c.method === 'PATCH').map((c) => c.body)[1]).toEqual({
    first_name: 'Ola',
    last_name: 'Nowak',
    bank_account: 'Revolut LT12 3250 0123 4567 8910',
  })
})

it('leaves a saved number alone when only the name changes', async () => {
  const saved = { ...me, bank_account: 'PL61 1090 1014 0000 0712 1981 2874' }
  const calls = mockApi((method) => (method === 'PATCH' ? [200, saved] : [404, { detail: 'Nie ma.' }]))
  renderScreen(<MyDataButton me={saved} />)

  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  const field = within(sheet).getByLabelText('Numer konta do wypłaty')
  expect(field).toHaveValue('PL61 1090 1014 0000 0712 1981 2874')
  // Extra spaces are not a change.
  fireEvent.change(field, { target: { value: ' PL61 1090 1014  0000 0712 1981 2874 ' } })
  fireEvent.change(within(sheet).getByLabelText('Imię'), { target: { value: 'Aleksandra' } })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Zapisz dane' }))
  await waitFor(() => expect(calls.find((c) => c.method === 'PATCH')?.body).toEqual({ first_name: 'Aleksandra', last_name: 'Nowak' }))
})

it('deletes the account after an owner picks who takes the company over', async () => {
  const check = {
    keeps_history: true,
    handovers: [
      { company_id: 'c1', company_name: 'Piekarnia Kłos', candidates: [{ user_id: 'u2', name: 'Ewa Zastępczyni' }] },
    ],
  }
  const calls = mockApi((method, path) => {
    if (path === '/api/me/account-deletion') return [200, check]
    if (method === 'POST' && path === '/api/me/delete-account') return [204, null]
    return [404, { detail: 'Nie ma.' }]
  })
  renderScreen(<MyDataButton me={me} />)

  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń konto' }))
  expect(await within(sheet).findByText('Usunąć konto na zawsze?')).toBeInTheDocument()
  expect(within(sheet).getByText(/zostaną u kierownika jako „Osoba usunięta”/)).toBeInTheDocument()
  const confirm = within(sheet).getByRole('button', { name: 'Usuń konto na zawsze' })
  expect(confirm).toBeDisabled()

  fireEvent.click(within(sheet).getByLabelText('Ewa Zastępczyni'))
  fireEvent.click(confirm)
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(calls.find((c) => c.method === 'POST')?.body).toEqual({ new_owners: [{ company_id: 'c1', user_id: 'u2' }] })
})

it('says why the only manager of a company cannot delete the account yet, and lets them change their mind', async () => {
  const check = { keeps_history: false, handovers: [{ company_id: 'c1', company_name: 'Piekarnia Kłos', candidates: [] }] }
  mockApi((_method, path) => (path === '/api/me/account-deletion' ? [200, check] : [404, { detail: 'Nie ma.' }]))
  renderScreen(<MyDataButton me={me} />)

  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  fireEvent.click(within(sheet).getByRole('button', { name: 'Usuń konto' }))
  expect(await within(sheet).findByRole('alert')).toHaveTextContent('W firmie „Piekarnia Kłos” nie ma innego kierownika.')
  expect(within(sheet).getByRole('button', { name: 'Usuń konto na zawsze' })).toBeDisabled()
  expect(within(sheet).queryByText(/Osoba usunięta/)).not.toBeInTheDocument()

  fireEvent.click(within(sheet).getByRole('button', { name: 'Nie usuwaj' }))
  expect(await within(sheet).findByLabelText('Numer konta do wypłaty')).toBeInTheDocument()
})

it('says on the employee\'s screens who is logged in and where, and logs out from the end of the window', async () => {
  let online = false
  const calls = mockApi((method) => (method === 'POST' && online ? [204, null] : [502, {}]))
  renderScreen(<MyAccountButton me={me} company="Piekarnia Kłos" />)
  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  expect(within(sheet).getByText('Ola Nowak')).toBeInTheDocument()
  expect(within(sheet).getByText('Piekarnia Kłos')).toBeInTheDocument()
  const buttons = within(sheet).getAllByRole('button').map((button) => button.textContent)
  expect(buttons.slice(-2)).toEqual(['Wyloguj', 'Usuń konto'])

  fireEvent.click(within(sheet).getByRole('button', { name: 'Wyloguj' }))
  // The window closes, so what went wrong is not under it.
  expect(await screen.findByText(/Nie udało się wylogować\. Sesja trwa dalej\./)).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  online = true
  fireEvent.click(screen.getByRole('button', { name: 'Wyloguj jeszcze raz' }))
  await waitFor(() => expect(calls.filter((c) => c.url === '/api/auth/logout')).toHaveLength(2))
})

it('has no "Wyloguj" in the window where it stands in a menu', async () => {
  mockApi(() => [404, {}])
  renderScreen(<MyDataButton me={me} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Twoje dane' }))
  const sheet = await screen.findByRole('dialog', { name: 'Twoje dane' })
  expect(within(sheet).queryByRole('button', { name: 'Wyloguj' })).not.toBeInTheDocument()
})
