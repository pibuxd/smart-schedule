import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { EmployeeChatProvider, EmployeeChatTab } from './EmployeeChat'
import { RequestsSection } from './RequestsSection'

const period = {
  id: 'p1',
  location_name: 'Rynek',
  start: '2026-12-01',
  end: '2026-12-31',
  status: 'collecting',
  deadline: '2099-11-24',
  editable: true,
}

function api(asked: typeof period | null, requestMonth = '2026-12-01') {
  return mockApi((_method, path) =>
    path === '/api/me/availability'
      ? [200, { period: asked, days: [], submitted_at: null, assistant_reads: true, request_month: requestMonth }]
      : [200, []],
  )
}

const show = (screenUi = <p>Mój grafik</p>, readOnly = false) =>
  renderScreen(
    <EmployeeChatProvider companyId="c1" readOnly={readOnly}>
      {screenUi}
      <EmployeeChatTab />
    </EmployeeChatProvider>,
  )

const asked = (calls: { url: string }[]) => calls.filter((c) => c.url.startsWith('/api/me/requests?')).map((c) => c.url)

describe('Assistant button on every employee screen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('opens the conversation of the period the manager asked for', async () => {
    const calls = api(period)
    show()
    // The tab of the phone's bar; on a computer the corner button (both in the page, CSS shows one).
    fireEvent.click((await screen.findAllByRole('button', { name: 'Asystent' })).at(-1)!)
    expect(await screen.findByRole('dialog', { name: 'Asystent' })).toBeInTheDocument()
    expect(await screen.findByLabelText('Twoja wiadomość')).toBeInTheDocument()
    expect(asked(calls)).toContain('/api/me/requests?company_id=c1&period_id=p1')
    // Written on another screen, a request still says which month it is for.
    expect(screen.getByText('Prośby na grudzień 2026.')).toBeInTheDocument()
  })

  it('gives the keyboard its place back when the chat closes', async () => {
    api(null)
    show()
    for (const which of [0, 1]) {
      const button = (await screen.findAllByRole('button', { name: 'Asystent' }))[which]
      button.focus()
      fireEvent.click(button)
      fireEvent.click(await screen.findByRole('button', { name: 'Zamknij' }))
      await waitFor(() => expect(button).toHaveFocus())
    }
  })

  it('talks about the month the server names when no period collects availability', async () => {
    // 27.12.2026: with January published and nothing asked for, wishes for February were saved in December.
    const calls = api(null, '2027-02-01')
    show()
    fireEvent.click((await screen.findAllByRole('button', { name: 'Asystent' }))[0])
    await waitFor(() => expect(asked(calls)).toContain('/api/me/requests?company_id=c1&month=2027-02-01'))
    expect(screen.getByText('Prośby na luty 2027.')).toBeInTheDocument()
  })

  it('on "Kiedy mogę" talks about the month on screen', async () => {
    const calls = api(period)
    show(<RequestsSection companyId="c1" month="2027-01-01" editable assistantReads />)
    expect(await screen.findByText('Twoje prośby')).toBeInTheDocument()
    fireEvent.click(screen.getAllByRole('button', { name: 'Asystent' }).at(-1)!)
    expect(await screen.findByRole('dialog', { name: 'Asystent' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('W czym mogę pomóc?')).toBeInTheDocument())
    expect(asked(calls).every((url) => url.endsWith('month=2027-01-01'))).toBe(true)
    expect(screen.getByText('Prośby na styczeń 2027.')).toBeInTheDocument()
  })

  it('empties the field of a sent message also when the chat was closed before the answer came', async () => {
    let finish!: () => void
    const slow = new Promise<void>((resolve) => { finish = resolve })
    api(period)
    const respond = globalThis.fetch
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if (init.method === 'POST') await slow
      return respond(url, init)
    })
    show()
    const openChat = async () => {
      fireEvent.click((await screen.findAllByRole('button', { name: 'Asystent' })).at(-1)!)
      return screen.findByLabelText('Twoja wiadomość')
    }
    fireEvent.change(await openChat(), { target: { value: 'Wolę rano' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    finish()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(await openChat()).toHaveValue('')
  })

  it('has no button while the company has no access', async () => {
    api(period)
    show(<p>Mój grafik</p>, true)
    expect(await screen.findByText('Mój grafik')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Asystent' })).not.toBeInTheDocument()
  })
})
