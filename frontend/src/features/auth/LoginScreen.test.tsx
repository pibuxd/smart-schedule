import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
import { LoginScreen } from './LoginScreen'

describe('LoginScreen', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    window.sessionStorage.clear()
  })

  it('keeps the form and its list of countries out of search results', async () => {
    mockApi(() => [200, {}])
    renderScreen(<LoginScreen />)
    expect((await screen.findByLabelText('Kraj numeru')).closest('[data-nosnippet]')).not.toBeNull()
  })

  it('asks for 9 digits before sending anything', async () => {
    const calls = mockApi(() => [200, {}])
    renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '12 34' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByText(/Wpisz 9 cyfr numeru/)).toBeInTheDocument()
    expect(calls).toHaveLength(0)
  })

  it('shows the server message for an unknown number', async () => {
    mockApi(() => [404, { detail: 'Nie znamy tego numeru. Poproś kierownika o zaproszenie.' }])
    renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512 345 678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Nie znamy tego numeru')
  })

  it('goes to the code step and checks the code after the sixth digit', async () => {
    const calls = mockApi((_method, path) =>
      path === '/api/auth/request-code'
        ? [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }]
        : [400, { detail: 'To nie jest dobry kod. Zostały 4 próby.' }],
    )
    renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByText('+48 512 345 678')).toBeInTheDocument()
    expect(calls[0].body).toEqual({ phone: '+48512345678', purpose: 'login' })
    fireEvent.change(screen.getByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '12345' } })
    expect(calls).toHaveLength(1)
    fireEvent.change(screen.getByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '123456' } })
    expect(await screen.findByRole('alert')).toHaveTextContent('Zostały 4 próby')
    expect(calls[1].body).toEqual({ phone: '+48512345678', code: '123456' })
    expect(screen.getByRole('timer')).toHaveTextContent('Nowy kod możesz dostać za 1:00')
    expect(screen.queryByRole('button', { name: /Wyślij kod jeszcze raz/ })).not.toBeInTheDocument()
    // The typed code stays, and the old message goes away as soon as a digit changes.
    expect(screen.getByLabelText('Kod z SMS-a, 6 cyfr')).toHaveValue('123456')
    fireEvent.change(screen.getByLabelText('Kod z SMS-a, 6 cyfr'), { target: { value: '12345' } })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('takes a pasted code with a space or the whole SMS, and stays ready to type after a wrong one', async () => {
    const calls = mockApi((_method, path) =>
      path.endsWith('request-code')
        ? [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }]
        : [400, { detail: 'Ten kod jest nieprawidłowy.' }],
    )
    renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    const field = await screen.findByLabelText('Kod z SMS-a, 6 cyfr')
    const paste = (text: string) => fireEvent.paste(field, { clipboardData: { getData: () => text } })

    paste(' 123456')
    expect(await screen.findByRole('alert')).toHaveTextContent('Ten kod jest nieprawidłowy.')
    expect(calls.at(-1)?.body).toEqual({ phone: '+48512345678', code: '123456' })
    expect(field).toHaveFocus()

    // It replaces the wrong code that is still in the field.
    paste('Grafikomat: kod logowania 654321. Ważny 5 minut. Nie podawaj go nikomu.')
    await waitFor(() => expect(calls.at(-1)?.body).toEqual({ phone: '+48512345678', code: '654321' }))
    expect(field).toHaveValue('654321')
  })

  it('sends a number from another country with its code', async () => {
    const calls = mockApi(() => [200, { phone: '+380501234567', expires_in_s: 300, resend_after_s: 60 }])
    renderScreen(<LoginScreen />)
    expect(await findSelect('Kraj numeru')).toHaveTextContent('+48')
    await chooseOption('Kraj numeru', 'Ukraina +380')
    expect(await findSelect('Kraj numeru')).toHaveTextContent('+380')
    // Straight on to the number.
    await waitFor(() => expect(screen.getByLabelText('Numer telefonu')).toHaveFocus())
    fireEvent.change(screen.getByLabelText('Numer telefonu'), { target: { value: '050 123 45 67' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByText('+380 501 234 567')).toBeInTheDocument()
    // The server drops the national 0 and answers with the stored form.
    expect(calls[0].body).toEqual({ phone: '+3800501234567', purpose: 'login' })
  })

  it('takes a number typed with + whatever country is picked', async () => {
    const calls = mockApi(() => [200, { phone: '+995555123456', expires_in_s: 300, resend_after_s: 60 }])
    renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '+995 555 12 34 56' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByText('Wpisz kod z SMS-a')).toBeInTheDocument()
    expect(calls[0].body).toEqual({ phone: '+995555123456', purpose: 'login' })
  })

  it('keeps the code step after a page refresh', async () => {
    mockApi(() => [200, { phone: '+48512345678', expires_in_s: 300, resend_after_s: 60 }])
    const first = renderScreen(<LoginScreen />)
    fireEvent.change(await screen.findByLabelText('Numer telefonu'), { target: { value: '512345678' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij kod SMS' }))
    expect(await screen.findByText('Wpisz kod z SMS-a')).toBeInTheDocument()
    first.unmount()
    renderScreen(<LoginScreen />)
    expect(await screen.findByText('Wpisz kod z SMS-a')).toBeInTheDocument()
    expect(screen.getByText('+48 512 345 678')).toBeInTheDocument()
  })
})
