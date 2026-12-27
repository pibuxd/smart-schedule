import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { InstructionsOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { useChatLocation, useChatPeriod } from './assistant-drawer'
import { AssistantDrawerProvider } from './AssistantDrawer'
import { AsManager } from './test-utils'

const instructions: InstructionsOut = {
  assistant_enabled: true,
  items: [],
  rule_set_id: 'set1',
  period_id: 'p1',
  period_label: 'Grudzień 2026',
  period_requested: true,
  consumed_at: null,
  closed: false,
  rules: [],
}

const place = (id: string, name: string) => ({ id, name, group_name: null })

function api(locations = [place('l1', 'Rynek')]) {
  return mockApi((_method, path) => {
    if (path === '/api/manager/overview') return [200, { locations, archived: [], groups: [] }]
    if (path.endsWith('/instructions')) return [200, instructions]
    return [200, []]
  })
}

/** A location's screen, which tells the chat it is open. */
function LocationScreen({ id }: { id: string }) {
  useChatLocation(id)
  return <p>Grafik lokalu</p>
}

/** "Grafik" or "Dyspozycje" with one period on it. */
function PeriodScreen({ period }: { period: Parameters<typeof useChatPeriod>[0] }) {
  useChatLocation('l1')
  useChatPeriod(period)
  return <p>Grafik na luty</p>
}

const show = (screenUi = <p>Pracownicy firmy</p>, readOnly = false) =>
  renderScreen(
    <AsManager readOnly={readOnly}>
      <AssistantDrawerProvider>{screenUi}</AssistantDrawerProvider>
    </AsManager>,
  )

const historyOf = (calls: { url: string }[], id: string) =>
  calls.some((c) => c.url === `/api/locations/${id}/assistant-commands`)

describe('Assistant button on every manager screen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('opens the chat of the only location from a screen outside any location', async () => {
    const calls = api()
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    const chat = await screen.findByRole('dialog', { name: 'Asystent' })
    expect(await within(chat).findByLabelText('Twoja wiadomość')).toBeInTheDocument()
    expect(historyOf(calls, 'l1')).toBe(true)
    expect(within(chat).queryByText(/Lokal:/)).not.toBeInTheDocument()
    // The open chat covers the corner, so the button steps aside.
    expect(screen.queryByRole('button', { name: 'Asystent' })).not.toBeInTheDocument()
  })

  it('gives the keyboard its place back when the chat closes', async () => {
    api()
    show(<button type="button">Opublikuj</button>)
    const corner = await screen.findByRole('button', { name: 'Asystent' })
    corner.focus()
    fireEvent.click(corner)
    const chat = await screen.findByRole('dialog', { name: 'Asystent' })
    await waitFor(() => expect(chat).toContainElement(document.activeElement as HTMLElement))
    fireEvent.keyDown(document.activeElement!, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() => expect(screen.getByRole('button', { name: 'Asystent' })).toHaveFocus())

    // Someone already working on the page behind the chat stays there.
    fireEvent.click(corner)
    await screen.findByRole('dialog', { name: 'Asystent' })
    const publish = screen.getByRole('button', { name: 'Opublikuj' })
    await waitFor(() => expect(publish).not.toHaveFocus())
    publish.focus()
    fireEvent.keyDown(publish, { key: 'Escape' })
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(publish).toHaveFocus()
  })

  it('asks which location first when there are several, and lets the manager switch', async () => {
    const calls = api([place('l1', 'Rynek'), place('l2', 'Dworzec')])
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    const chat = await screen.findByRole('dialog', { name: 'Asystent' })
    expect(await within(chat).findByText('O którym lokalu rozmawiamy?')).toBeInTheDocument()
    expect(historyOf(calls, 'l1') || historyOf(calls, 'l2')).toBe(false)

    fireEvent.click(within(chat).getByRole('button', { name: 'Dworzec' }))
    expect(await within(chat).findByText('Dworzec')).toBeInTheDocument()
    await waitFor(() => expect(historyOf(calls, 'l2')).toBe(true))
    fireEvent.click(within(chat).getByRole('button', { name: 'Zmień lokal' }))
    expect(within(chat).getByRole('button', { name: 'Rynek' })).toBeInTheDocument()
  })

  it('talks about the location on screen without asking', async () => {
    const calls = api([place('l1', 'Rynek'), place('l2', 'Dworzec')])
    show(<LocationScreen id="l2" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    const chat = await screen.findByRole('dialog', { name: 'Asystent' })
    expect(await within(chat).findByLabelText('Twoja wiadomość')).toBeInTheDocument()
    expect(historyOf(calls, 'l2')).toBe(true)
    expect(within(chat).queryByText('O którym lokalu rozmawiamy?')).not.toBeInTheDocument()
    // With several locations the chat names its own, also when it covers the page on a phone.
    expect(await within(chat).findByText('Dworzec')).toBeInTheDocument()
    expect(within(chat).queryByRole('button', { name: 'Zmień lokal' })).not.toBeInTheDocument()
  })

  it('keeps what was typed when the drawer is closed, and empties the field once it was sent', async () => {
    api()
    show()
    const openChat = async () => {
      fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
      return screen.findByLabelText('Twoja wiadomość')
    }
    fireEvent.change(await openChat(), { target: { value: 'Ola nie zamyka' } })
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    expect(await openChat()).toHaveValue('Ola nie zamyka')

    // Sent, and closed before the answer came.
    let finish!: () => void
    const slow = new Promise<void>((resolve) => { finish = resolve })
    const respond = globalThis.fetch
    const row = { id: 'c1', text: 'Ola nie zamyka', status: 'queued', created_at: '2026-12-01T10:00:00Z' }
    vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
      if (init.method !== 'POST') return respond(url, init)
      await slow
      return new Response(JSON.stringify(row), { status: 201 })
    })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij wiadomość' }))
    fireEvent.click(screen.getByRole('button', { name: 'Zamknij' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    finish()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(await openChat()).toHaveValue('')
  })

  it('has no button while the company has no access', async () => {
    api()
    show(<p>Pracownicy firmy</p>, true)
    expect(await screen.findByText('Pracownicy firmy')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Asystent' })).not.toBeInTheDocument()
  })

  it.each([
    ['a schedule being arranged', { status: 'draft' as const, availability_requested_at: null }, 'p2'],
    ['a period collecting availability', { status: 'collecting' as const, availability_requested_at: '2026-12-01T10:00:00Z' }, 'p2'],
    ['a published schedule', { status: 'published' as const, availability_requested_at: '2026-12-01T10:00:00Z' }, undefined],
    ['a period nobody was asked about', { status: 'collecting' as const, availability_requested_at: null }, undefined],
    ['a period that has ended', { status: 'draft' as const, availability_requested_at: null, end: '2020-02-28' }, undefined],
  ])('sends the period on screen with a message about %s', async (_name, over, agreements) => {
    // 27.12.2026: with January on screen "ten grafik" was answered about February.
    const calls = api()
    show(<PeriodScreen period={{ id: 'p2', end: '2099-02-28', ...over }} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    const field = await screen.findByLabelText('Twoja wiadomość')
    fireEvent.change(field, { target: { value: 'Ile godzin ma Ola w tym grafiku?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Wyślij wiadomość' }))
    await waitFor(() => expect(calls.some((c) => c.method === 'POST')).toBe(true))
    expect(calls.find((c) => c.method === 'POST')!.body).toEqual({
      text: 'Ile godzin ma Ola w tym grafiku?',
      screen_period_id: 'p2',
      ...(agreements ? { period_id: agreements } : {}),
    })
  })
})
