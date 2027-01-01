import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { renderScreen } from '../../test/render'
import { CrewMessage } from './CrewMessage'

const withClipboard = (writeText: (text: string) => Promise<void>) =>
  vi.stubGlobal('navigator', Object.assign(Object.create(window.navigator), { clipboard: { writeText } }))

describe('CrewMessage', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('copies the message and says so; the names stay on the screen', async () => {
    const writeText = vi.fn(async () => {})
    withClipboard(writeText)
    renderScreen(<CrewMessage kind="published" names={['Anna Wróbel']} period={{ start: '2027-02-01', end: '2027-02-28' }} />)
    expect(await screen.findByText(/Grafiku jeszcze nie widzi: Anna Wróbel/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Skopiuj wiadomość dla pracowników' }))
    expect(await screen.findByText('Skopiowane. Wklej w SMS-ie albo na grupie.')).toBeInTheDocument()
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining('Grafik na dni od 1 do 28 lutego jest gotowy.'))
    expect(writeText).not.toHaveBeenCalledWith(expect.stringContaining('Wróbel'))
  })

  it('selects the words when the browser does not let it copy', async () => {
    withClipboard(() => Promise.reject(new Error('not allowed')))
    renderScreen(<CrewMessage kind="invited" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Skopiuj wiadomość dla pracowników' }))
    expect(await screen.findByText(/^Zaznaczone\./)).toBeInTheDocument()
    const field = screen.getByLabelText<HTMLTextAreaElement>('Wiadomość dla pracowników')
    expect(field.value.slice(field.selectionStart, field.selectionEnd)).toBe(field.value)
  })

  it('works on a page without any clipboard (an address without https)', async () => {
    vi.stubGlobal('navigator', Object.assign(Object.create(window.navigator), { clipboard: undefined }))
    renderScreen(<CrewMessage kind="invited" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Skopiuj wiadomość dla pracowników' }))
    expect(await screen.findByText(/^Zaznaczone\./)).toBeInTheDocument()
  })
})
