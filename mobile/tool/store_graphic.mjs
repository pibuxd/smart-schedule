// Google Play's feature graphic (1024×500, no transparency): the Wordmark mark, the name and the subtitle of
// store/listing.md on squared paper, in the app's colours and typeface. Run after changing any of them:
// `node tool/store_graphic.mjs` in `mobile/`. Like tool/app_icons.mjs it takes Playwright from a global install.
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
// lib/ui/theme.dart (AppColors).
const PAPER = '#f3f5f1'
const SURFACE = '#ffffff'
const INK = '#17212f'
const MUTED = '#4a5566'
const GRID = '#e1e6ea'
const ACCENT = '#1e44b8'

const listing = readFileSync(resolve(root, 'store/listing.md'), 'utf8')
const field = (name) => listing.match(new RegExp(`<!-- ${name} -->\\n([\\s\\S]*?)\\n<!-- /${name} -->`))[1].trim()
const [name] = field('name').split(':')
const subtitle = field('subtitle')

const font = (weight, file) => `@font-face {
  font-family: App; font-weight: ${weight};
  src: url(data:font/ttf;base64,${readFileSync(resolve(root, 'assets/fonts', file)).toString('base64')});
}`

const html = `<!doctype html><html><head><style>
${font(400, 'AtkinsonHyperlegibleNext-Regular.ttf')}
${font(800, 'AtkinsonHyperlegibleNext-ExtraBold.ttf')}
html, body { margin: 0; }
body {
  width: 1024px; height: 500px; display: flex; align-items: center; justify-content: center; gap: 44px;
  font-family: App; color: ${INK};
  background-color: ${PAPER};
  background-image: linear-gradient(${GRID} 1px, transparent 1px), linear-gradient(90deg, ${GRID} 1px, transparent 1px);
  background-size: 32px 32px; background-position: -1px -1px;
}
h1 { margin: 0; font-size: 92px; font-weight: 800; letter-spacing: -1px; line-height: 1; }
p { margin: 18px 0 0; font-size: 40px; color: ${MUTED}; }
</style></head><body>
<svg width="168" height="168" viewBox="0 0 28 28" aria-hidden="true">
  <rect x="1" y="1" width="26" height="26" rx="6" fill="${SURFACE}" stroke="${ACCENT}" stroke-width="2"/>
  <rect x="1" y="1" width="26" height="8" rx="6" fill="${ACCENT}"/>
  <rect x="1" y="5" width="26" height="4" fill="${ACCENT}"/>
  <path d="M10 9v18M19 9v18M1 18h26" stroke="${ACCENT}" stroke-width="1.5"/>
</svg>
<div><h1>${name}</h1><p>${subtitle}</p></div>
</body></html>`

const browser = await chromium.launch()
const page = await browser.newPage({ viewport: { width: 1024, height: 500 }, deviceScaleFactor: 1 })
await page.setContent(html)
await page.evaluate(() => document.fonts.ready)
// JPEG: Google Play refuses a feature graphic with an alpha channel.
const file = resolve(root, 'store/google-play-feature.jpg')
await page.screenshot({ path: file, type: 'jpeg', quality: 95 })
await browser.close()
console.log(`written ${file}`)
