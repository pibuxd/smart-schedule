// The picture shown when somebody sends a link to grafikomat.app (`og:image`, docs/plan.md 113): 1200×630.
// Run after changing the mark, the colours or the ticket: `npm run link:image`. The PNG is committed, so only this needs
// Playwright, taken from a global install like in app-icons.mjs.
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const color = (name) =>
  readFileSync(resolve(root, 'src/styles/tokens.css'), 'utf8').match(new RegExp(`--color-${name}: (#[0-9a-f]{6});`))[1]
const [paper, squares, surface, ink, muted, accent, line, control] = [
  'paper', 'squares', 'surface', 'ink', 'ink-muted', 'accent', 'line', 'control',
].map(color)

const fonts = resolve(root, 'node_modules/@fontsource-variable/atkinson-hyperlegible-next/files')
const font = (subset, range) => `@font-face {
  font-family: App; font-weight: 200 800; unicode-range: ${range};
  src: url(data:font/woff2;base64,${readFileSync(resolve(fonts, `atkinson-hyperlegible-next-${subset}-wght-normal.woff2`)).toString('base64')});
}`

const html = `<!doctype html><html lang="pl"><head><meta charset="utf-8"><style>
${font('latin', 'U+0000-00FF, U+2000-206F')}
${font('latin-ext', 'U+0100-02BA')}
html, body { margin: 0; }
body {
  width: 1200px; height: 630px; box-sizing: border-box; padding: 0 72px; display: flex; align-items: center; gap: 56px;
  font-family: App; color: ${ink}; background-color: ${paper};
  background-image: linear-gradient(${squares} 1.5px, transparent 1.5px), linear-gradient(90deg, ${squares} 1.5px, transparent 1.5px);
  background-size: 42px 42px; background-position: -1px -1px;
}
.name { display: flex; align-items: center; gap: 22px; margin: 0; font-size: 76px; font-weight: 800; letter-spacing: -1.5px; line-height: 1; }
.what { margin: 34px 0 0; font-size: 42px; line-height: 1.25; font-weight: 600; }
.for { margin: 22px 0 0; font-size: 30px; line-height: 1.35; color: ${muted}; }
.ticket { flex: none; width: 430px; rotate: 2deg; background: ${surface}; border: 2px solid ${line}; border-radius: 26px; overflow: hidden; box-shadow: 0 18px 36px -18px rgb(23 33 47 / 0.45); }
.top { display: flex; justify-content: space-between; padding: 18px 28px; background: ${ink}; color: ${surface}; font-size: 26px; font-weight: 600; }
.shift { display: flex; gap: 28px; align-items: center; padding: 30px 28px 26px; }
.day { text-align: center; font-size: 24px; line-height: 1.2; color: ${muted}; }
.day b { display: block; font-size: 92px; line-height: 0.95; font-weight: 800; color: ${ink}; }
.hours { font-size: 44px; font-weight: 600; white-space: nowrap; }
.work { margin-top: 6px; font-size: 26px; color: ${muted}; }
.tear { border-top: 4px dashed ${control}; margin: 0 28px; }
.button { margin: 26px 28px 32px; padding: 16px; border: 3px solid ${accent}; border-radius: 18px; box-shadow: 0 5px 0 ${accent}; text-align: center; font-size: 28px; font-weight: 600; color: ${accent}; }
</style></head><body>
<div>
  <p class="name">
    <svg width="92" height="92" viewBox="0 0 28 28">
      <rect x="1" y="1" width="26" height="26" rx="6" fill="${surface}" stroke="${accent}" stroke-width="2"/>
      <rect x="1" y="1" width="26" height="8" rx="6" fill="${accent}"/><rect x="1" y="5" width="26" height="4" fill="${accent}"/>
      <path d="M10 9v18M19 9v18M1 18h26" stroke="${accent}" stroke-width="1.5"/>
    </svg>Grafikomat
  </p>
  <p class="what">Zespół zaznacza, kiedy może. Kierownik układa grafik jednym przyciskiem.</p>
  <p class="for">Dla piekarni, kawiarni, restauracji i hoteli</p>
</div>
<div class="ticket">
  <div class="top"><span>Najbliższa zmiana</span><span>jutro</span></div>
  <div class="shift"><div class="day"><b>12</b>piątek</div><div><div class="hours">6:00–14:00</div><div class="work">Sprzedawca, ranna</div></div></div>
  <div class="tear"></div>
  <div class="button">Oddaj tę zmianę</div>
</div>
</body></html>`

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } })
await page.setContent(html)
await page.evaluate(() => document.fonts.ready)
await page.screenshot({ path: resolve(root, 'public/podglad-linku.png') })
await browser.close()
