import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { InstructionsOut } from '../../api/generated/model'
import { mockApi, renderScreen } from '../../test/render'
import { chooseOption, findSelect } from '../../test/select'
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
    // One location: nothing to choose from.
    expect(within(chat).queryByRole('combobox', { name: 'Lokal' })).not.toBeInTheDocument()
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
    expect(await within(chat).findByText('O którym lokalu chcesz rozmawiać?')).toBeInTheDocument()
    expect(historyOf(calls, 'l1') || historyOf(calls, 'l2')).toBe(false)

    fireEvent.click(within(chat).getByRole('button', { name: 'Dworzec' }))
    expect(await findSelect('Lokal')).toHaveTextContent('Dworzec')
    await waitFor(() => expect(historyOf(calls, 'l2')).toBe(true))
    expect(historyOf(calls, 'l1')).toBe(false)
    // One choice from the list above the chat moves to the other location's chat.
    await chooseOption('Lokal', 'Rynek')
    expect(await findSelect('Lokal')).toHaveTextContent('Rynek')
    await waitFor(() => expect(historyOf(calls, 'l1')).toBe(true))
  })

  it('moves a message about another location to that location\'s chat, unsent', async () => {
    const text = 'W Dworcu wpisz Ewę jutro na rano'
    const moved = {
      id: 'c1',
      text,
      status: 'ready',
      reply: 'To sprawa lokalu Dworzec, a ta rozmowa jest o lokalu Rynek.',
      question: null,
      changes: [],
      effects: [],
      already: [],
      warnings: [],
      info: [],
      can_apply: false,
      to_confirm: [],
      informational: false,
      created_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 86_400_000).toISOString(),
      other_location: { id: 'l2', name: 'Dworzec' },
    }
    const calls = mockApi((_method, path) => {
      if (path === '/api/manager/overview') {
        return [200, { locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')], archived: [], groups: [] }]
      }
      if (path.endsWith('/instructions')) return [200, instructions]
      return [200, path === '/api/locations/l1/assistant-commands' ? [moved] : []]
    })
    show(<LocationScreen id="l1" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Przejdź do rozmowy: Dworzec' }))
    expect(await findSelect('Lokal')).toHaveTextContent('Dworzec')
    await waitFor(() => expect(screen.getByLabelText('Twoja wiadomość')).toHaveValue(text))
    // Only put into the field: the manager sends it.
    expect(calls.some((c) => c.method === 'POST')).toBe(false)
  })

  it('offers no chat of a location that is no longer the manager\'s', async () => {
    const gone = { id: 'c1', text: 'W Hucie wpisz Ewę', status: 'ready', reply: 'To sprawa lokalu Huta.' }
    const plan = { changes: [], effects: [], already: [], warnings: [], info: [], to_confirm: [] }
    const row = { ...gone, ...plan, other_location: { id: 'l9', name: 'Huta' } }
    mockApi((_method, path) => {
      if (path === '/api/manager/overview') {
        return [200, { locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')], archived: [], groups: [] }]
      }
      if (path.endsWith('/instructions')) return [200, instructions]
      return [200, path === '/api/locations/l1/assistant-commands' ? [row] : []]
    })
    show(<LocationScreen id="l1" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    expect(await screen.findByText('To sprawa lokalu Huta.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Przejdź do rozmowy/ })).not.toBeInTheDocument()
  })

  it('keeps what was typed about each location when the manager switches', async () => {
    api([place('l1', 'Rynek'), place('l2', 'Dworzec')])
    show(<LocationScreen id="l1" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    fireEvent.change(await screen.findByLabelText('Twoja wiadomość'), { target: { value: 'Ola nie zamyka' } })
    await chooseOption('Lokal', 'Dworzec')
    await waitFor(() => expect(screen.getByLabelText('Twoja wiadomość')).toHaveValue(''))
    await chooseOption('Lokal', 'Rynek')
    await waitFor(() => expect(screen.getByLabelText('Twoja wiadomość')).toHaveValue('Ola nie zamyka'))
  })

  it('talks about the location on screen without asking', async () => {
    const calls = api([place('l1', 'Rynek'), place('l2', 'Dworzec')])
    show(<LocationScreen id="l2" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Asystent' }))
    const chat = await screen.findByRole('dialog', { name: 'Asystent' })
    expect(await within(chat).findByLabelText('Twoja wiadomość')).toBeInTheDocument()
    expect(historyOf(calls, 'l2')).toBe(true)
    expect(within(chat).queryByText('O którym lokalu chcesz rozmawiać?')).not.toBeInTheDocument()
    // With several locations the chat names its own, also when it covers the page on a phone.
    expect(await findSelect('Lokal')).toHaveTextContent('Dworzec')
    // Another location's chat is one choice away, also from this location's screen.
    await chooseOption('Lokal', 'Rynek')
    await waitFor(() => expect(historyOf(calls, 'l1')).toBe(true))
    expect(await findSelect('Lokal')).toHaveTextContent('Rynek')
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
