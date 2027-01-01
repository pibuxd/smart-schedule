import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { mockApi, renderScreen } from '../../test/render'
import { DeletedScreen } from './DeletedScreen'
import { AsManager } from './test-utils'
import { timeLeft } from './undo'

const NOW = new Date(2026, 11, 31, 15, 0)

const draft = {
  id: 'd1',
  kind: 'schedule',
  title: 'Szkic grafiku na 1.01.2027 – 31.01.2027 (wersja 2)',
  location_id: 'l1',
  location_name: 'Rynek',
  via: 'screen',
  deleted_by_name: 'Teresa Gawlik',
  deleted_at: new Date(2026, 11, 31, 14, 5).toISOString(),
  expires_at: new Date(2027, 0, 1, 14, 5).toISOString(),
  can_restore: true,
  restored_at: null,
  restored_by_name: '',
}
const rate = {
  ...draft,
  id: 'd2',
  kind: 'position_rate',
  title: 'Stawka stanowiska: Sprzedawca, 32,50 zł od 1.01.2027',
  location_id: 'l2',
  location_name: 'Dworzec',
  via: 'assistant',
  deleted_at: new Date(2026, 11, 30, 16, 30).toISOString(),
  expires_at: new Date(2026, 11, 31, 16, 30).toISOString(),
}
const restored = {
  ...draft,
  id: 'd3',
  title: 'Okres grafiku 1.02.2027 – 28.02.2027',
  can_restore: false,
  deleted_at: new Date(2026, 11, 28, 9, 30).toISOString(),
  restored_at: new Date(2026, 11, 28, 9, 45).toISOString(),
  restored_by_name: 'Jan Kot',
}
const lost = { ...restored, id: 'd4', title: 'Dodatek „Noc”', restored_at: null, restored_by_name: '' }

function api(lists: { waiting?: object[]; earlier?: object[] }, restore?: () => [number, unknown]) {
  let current = { waiting: lists.waiting ?? [], earlier: lists.earlier ?? [] }
  return mockApi((method, path) => {
    if (method === 'GET' && path === '/api/companies/c1/deletions') return [200, current]
    if (method === 'POST' && path === '/api/deletions/d1/restore' && restore) {
      const answer = restore()
      if (answer[0] === 200) current = { waiting: current.waiting.filter((row) => row !== draft), earlier: [restored] }
      return answer
    }
    return [404, { detail: 'Nie ma.' }]
  })
}

const show = (readOnly = false) =>
  renderScreen(
    <AsManager readOnly={readOnly}>
      <DeletedScreen now={NOW} />
    </AsManager>,
  )

describe('DeletedScreen', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists what can be restored: what, who deleted it, when, where and how long it waits', async () => {
    api({ waiting: [draft, rate] })
    show()
    const first = (await screen.findByText(draft.title)).closest('li') as HTMLElement
    expect(within(first).getByText('Usunięte dzisiaj o 14:05 (Teresa Gawlik) · Rynek')).toBeInTheDocument()
    expect(within(first).getByText('Możesz przywrócić jeszcze przez 23 godz.')).toBeInTheDocument()
    const second = screen.getByText(rate.title).closest('li') as HTMLElement
    expect(within(second).getByText('Usunięte wczoraj o 16:30 (Teresa Gawlik), przez asystenta · Dworzec')).toBeInTheDocument()
    expect(within(second).getByText('Możesz przywrócić jeszcze przez 1 godz.')).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Przywróć/ })).toHaveLength(2)
  })

  it('says what to expect while nothing is deleted', async () => {
    api({})
    show()
    expect(await screen.findByRole('heading', { name: 'Nic nie czeka na przywrócenie' })).toBeInTheDocument()
    expect(screen.getByText(/przez 24 godziny znajdziesz to tutaj/)).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Wcześniej' })).not.toBeInTheDocument()
  })

  it('restores a thing and says what did not come back', async () => {
    const note = '1 miejsce wróciło bez osoby: kto je miał, ma już w tym czasie inną zmianę.'
    const calls = api({ waiting: [draft] }, () => [200, { deletion: restored, notes: [note] }])
    show()
    fireEvent.click(await screen.findByRole('button', { name: `Przywróć: ${draft.title}` }))
    expect(await screen.findByText(`Przywrócono: ${draft.title}.`)).toBeInTheDocument()
    expect(screen.getByText(note)).toBeInTheDocument()
    expect(calls.filter((c) => c.method === 'POST').map((c) => c.url)).toEqual(['/api/deletions/d1/restore'])
    // The list is read again: nothing waits, the restored thing is in the history.
    expect(await screen.findByRole('heading', { name: 'Nic nie czeka na przywrócenie' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('heading', { name: 'Wcześniej' }))
    expect(screen.getByText('Przywrócone 28 grudnia o 9:45 (Jan Kot)')).toBeVisible()
  })

  it('keeps the thing and says why when something newer is in the way', async () => {
    const why = 'Od usunięcia grafik tego okresu się zmienił. Nowszy zostaje.'
    api({ waiting: [draft] }, () => [409, { detail: why }])
    show()
    fireEvent.click(await screen.findByRole('button', { name: /^Przywróć/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent(why)
    expect(screen.getByRole('button', { name: /^Przywróć/ })).toBeEnabled()
  })

  it('shows what was restored and what can no longer be, folded', async () => {
    api({ earlier: [restored, lost] })
    show()
    const earlier = (await screen.findByRole('heading', { name: 'Wcześniej' })).closest('details') as HTMLElement
    expect(earlier).not.toHaveAttribute('open')
    expect(earlier.querySelector('summary')).toHaveTextContent('2')
    expect(within(earlier).getByText('Przywrócone 28 grudnia o 9:45 (Jan Kot)')).toBeInTheDocument()
    expect(within(earlier).getByText('Minęły 24 godziny, więc nie da się już tego przywrócić')).toBeInTheDocument()
  })

  it('does not restore while the company only reads', async () => {
    api({ waiting: [draft] })
    show(true)
    expect(await screen.findByRole('button', { name: /^Przywróć/ })).toBeDisabled()
  })

  it('says when the list cannot be read and tries again', async () => {
    const calls = mockApi(() => [500, {}])
    show()
    fireEvent.click(await screen.findByRole('button', { name: 'Spróbuj jeszcze raz' }))
    await waitFor(() => expect(calls.length).toBeGreaterThan(1))
    expect(screen.getByRole('alert')).toHaveTextContent('Nie udało się wczytać usuniętych rzeczy.')
  })

  it('counts the time left in hours, then minutes', () => {
    const until = new Date(2027, 0, 1, 14, 5).toISOString()
    expect(timeLeft(until, new Date(2026, 11, 31, 14, 5))).toBe('24 godz.')
    expect(timeLeft(until, new Date(2027, 0, 1, 13, 25))).toBe('40 min')
    expect(timeLeft(until, new Date(2027, 0, 1, 14, 4, 30))).toBe('chwilę')
  })
})
