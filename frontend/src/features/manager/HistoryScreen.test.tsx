import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { chooseOption } from '../../test/select'
import { HistoryScreen } from './HistoryScreen'
import { AsManager } from './test-utils'

const NOW = new Date(2027, 0, 5, 15, 0)

const rules = {
  id: 'h1',
  at: new Date(2027, 0, 5, 14, 5).toISOString(),
  kind: 'rules',
  title: 'Zasady lokalu',
  location_id: 'l1',
  location_name: 'Rynek',
  changes: [
    { what: 'Dni pracy z rzędu', before: 'wyłączona', after: 'włączona (liczba dni: 5)' },
    { what: 'Kolejność zasad', before: '1. A, 2. B', after: '1. B, 2. A' },
  ],
  by_name: 'Teresa Gawlik',
  by_role: 'owner',
  via: 'assistant',
}
const rate = {
  ...rules,
  id: 'h2',
  at: new Date(2026, 11, 28, 9, 30).toISOString(),
  title: 'Stawka stanowiska: Sprzedawca, od 1.02.2027',
  location_name: 'Dworzec',
  changes: [{ what: 'Stawka za godzinę', before: '', after: '32,50 zł' }],
  by_name: '',
  by_role: '',
  via: 'screen',
}

const place = (id: string, name: string) => ({ id, name })

function api(pages: Record<string, { items: object[]; older_before: string | null }>, locations = [place('l1', 'Rynek'), place('l2', 'Dworzec')]) {
  return mockApi((method, path, _body, url) => {
    if (method !== 'GET') return [404, {}]
    if (path === '/api/manager/overview') return [200, { locations }]
    if (path === '/api/companies/c1/changes') {
      const query = new URL(url ?? path, 'http://x').searchParams
      return [200, pages[query.get('before') ?? query.get('location_id') ?? 'newest']]
    }
    return [404, { detail: 'Nie ma.' }]
  })
}

function show(locationId: string | null = null) {
  const onLocationChange = vi.fn()
  renderScreen(
    <AsManager>
      <HistoryScreen locationId={locationId} onLocationChange={onLocationChange} now={NOW} />
    </AsManager>,
  )
  return onLocationChange
}

afterEach(() => vi.unstubAllGlobals())

describe('HistoryScreen', () => {
  it('says who changed what, when, and what was before', async () => {
    api({ newest: { items: [rules], older_before: null } })
    show()
    expect(await screen.findByText('Zasady lokalu')).toBeInTheDocument()
    expect(await screen.findByText('dzisiaj, 14:05 · Teresa Gawlik (właściciel), przez asystenta · Rynek')).toBeInTheDocument()
    expect(screen.getByText('Dni pracy z rzędu')).toBeInTheDocument()
    expect(screen.getByText('Przed: wyłączona')).toBeInTheDocument()
    expect(screen.getByText('Po: włączona (liczba dni: 5)')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Pokaż starsze' })).not.toBeInTheDocument()
  })

  it('opens older changes under the newest', async () => {
    api({
      newest: { items: [rules], older_before: 'cursor' },
      cursor: { items: [rate], older_before: null },
    })
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Pokaż starsze' }))
    expect(await screen.findByText('28.12, 9:30 (2026) · Osoba usunięta · Dworzec')).toBeInTheDocument()
    expect(screen.getByText('Zasady lokalu')).toBeInTheDocument()
    expect(screen.getByText('Po: 32,50 zł')).toBeInTheDocument()
    expect(screen.queryByText(/^Przed: $/)).not.toBeInTheDocument()
  })

  it('shows one location, chosen from the list or in the address', async () => {
    api({ newest: { items: [rules, rate], older_before: null }, l1: { items: [rules], older_before: null } })
    const changed = show('l1')
    expect(await screen.findByText('dzisiaj, 14:05 · Teresa Gawlik (właściciel), przez asystenta')).toBeInTheDocument()
    expect(screen.queryByText(rate.title)).not.toBeInTheDocument()
    await chooseOption('Lokal', 'Wszystkie lokale')
    expect(changed).toHaveBeenCalledWith(null)
  })

  it('has no choice of a location in a company with one, and says when there is nothing yet', async () => {
    api({ newest: { items: [], older_before: null } }, [place('l1', 'Rynek')])
    show()
    expect(await screen.findByText('Nie ma jeszcze żadnych zmian')).toBeInTheDocument()
    expect(screen.queryByLabelText('Lokal')).not.toBeInTheDocument()
  })

  it('offers to try again when the list cannot be read', async () => {
    mockApi(() => [500, { detail: 'Błąd.' }])
    show()
    expect(await screen.findByRole('button', { name: /Spróbuj/ })).toBeInTheDocument()
  })
})
