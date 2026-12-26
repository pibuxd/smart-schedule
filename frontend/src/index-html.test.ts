import { describe, expect, it } from 'vitest'

import html from '../index.html?raw'

const page = new DOMParser().parseFromString(html, 'text/html')
const content = (selector: string) => page.querySelector(selector)?.getAttribute('content') ?? ''

describe('what search engines show about Grafikomat', () => {
  it('has a title and a description that fit in a search result', () => {
    expect(page.title).toMatch(/^Grafikomat: /)
    expect(page.title.length).toBeLessThanOrEqual(60)
    const description = content('meta[name="description"]')
    expect(description.length).toBeGreaterThan(100)
    expect(description.length).toBeLessThanOrEqual(155)
  })

  it('says the same in the preview of a shared link', () => {
    expect(content('meta[property="og:title"]')).toBe(page.title)
    expect(content('meta[property="og:description"]')).toBe(content('meta[name="description"]'))
  })

  it('names the site for Google', () => {
    const data = JSON.parse(page.querySelector('script[type="application/ld+json"]')?.textContent ?? '{}')
    expect(data).toMatchObject({ '@type': 'WebSite', name: 'Grafikomat', url: 'https://grafikomat.app/' })
  })
})
