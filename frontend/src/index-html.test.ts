import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

import about from '../grafik-pracy.html?raw'
import home from '../index.html?raw'
import robots from '../public/robots.txt?raw'
import sitemap from '../public/sitemap.xml?raw'
import { OPERATOR } from './features/legal/operator'
import { SITE_TITLE } from './lib/page-title'

function read(html: string) {
  const page = new DOMParser().parseFromString(html, 'text/html')
  return {
    title: page.title,
    content: (selector: string) => page.querySelector(selector)?.getAttribute('content') ?? '',
    data: JSON.parse(page.querySelector('script[type="application/ld+json"]')?.textContent ?? '{}'),
    canonical: page.querySelector('link[rel="canonical"]')?.getAttribute('href'),
    scripts: page.querySelectorAll('script:not([type="application/ld+json"])').length,
  }
}

describe('what search engines show about Grafikomat', () => {
  it.each([
    ['the home page', home],
    ['the page about how it works', about],
  ])('%s has a title and a description that fit in a result, the same in the preview of a link', (_name, html) => {
    const page = read(html)
    const title = page.content('meta[property="og:title"]')
    expect(title).toContain('Grafikomat')
    expect(title.length).toBeLessThanOrEqual(60)
    const description = page.content('meta[name="description"]')
    expect(description.length).toBeGreaterThan(100)
    expect(description.length).toBeLessThanOrEqual(155)
    expect(page.content('meta[property="og:description"]')).toBe(description)
  })

  it.each([
    ['the home page', home],
    ['the page about how it works', about],
  ])('%s has a large picture in the preview of a link, and says its real size', (_name, html) => {
    const page = read(html)
    const address = new URL(page.content('meta[property="og:image"]'))
    expect(address.origin).toBe('https://grafikomat.app')
    const png = readFileSync(resolve(process.cwd(), `public${address.pathname}`))
    const [width, height] = [png.readUInt32BE(16), png.readUInt32BE(20)]
    expect([width, height]).toEqual([1200, 630])
    expect(page.content('meta[property="og:image:width"]')).toBe(String(width))
    expect(page.content('meta[property="og:image:height"]')).toBe(String(height))
    expect(page.content('meta[property="og:image:alt"]')).toContain('Grafikomat')
    expect(page.content('meta[name="twitter:card"]')).toBe('summary_large_image')
  })

  it('says only the name in the browser tab of the app, and the whole title on the plain page', () => {
    expect(read(home).title).toBe(SITE_TITLE)
    expect(read(about).title).toBe(read(about).content('meta[property="og:title"]'))
  })

  it('gives the same contact in the footer of the plain page as on the home page', () => {
    const footer = new DOMParser().parseFromString(about, 'text/html').querySelector('footer')
    const links = [...(footer?.querySelectorAll('address a') ?? [])].map((link) => [link.getAttribute('href'), link.textContent])
    expect(links).toEqual([
      [`mailto:${OPERATOR.email}`, OPERATOR.email],
      [`tel:${OPERATOR.phone.replace(/ /g, '')}`, OPERATOR.phone],
    ])
    expect(footer?.textContent).toContain('©\u00a02026 Grafikomat')
  })

  it('names the site for Google', () => {
    expect(read(home).data).toMatchObject({ '@type': 'WebSite', name: 'Grafikomat', url: 'https://grafikomat.app/' })
  })

  it('lists both pages in the site map, and the plain one needs no scripts', () => {
    const page = read(about)
    expect(page.canonical).toBe('https://grafikomat.app/grafik-pracy')
    expect(page.data).toMatchObject({ '@type': 'SoftwareApplication', url: page.canonical })
    expect(page.scripts).toBe(0)
    expect(sitemap).toContain(`<loc>${page.canonical}</loc>`)
    expect(sitemap).toContain('<loc>https://grafikomat.app/</loc>')
    expect(robots).toContain('Sitemap: https://grafikomat.app/sitemap.xml')
  })
})
