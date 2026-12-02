import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiFetch } from './http'

describe('apiFetch', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('in a browser sends the CSRF cookie back and calls its own /api', async () => {
    document.cookie = 'csrftoken=abc%3D'
    const fetchMock = vi.fn<typeof fetch>(async () => Response.json({ ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await apiFetch('/api/auth/logout', { method: 'POST' })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/auth/logout')
    expect(init.credentials).toBe('same-origin')
    const headers = new Headers(init.headers)
    expect(headers.get('X-CSRFToken')).toBe('abc=')
    expect(headers.get('X-Grafikomat-Client')).toBeNull()
  })
})
