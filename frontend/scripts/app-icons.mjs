// App icons and launch screens for the iOS and Android apps (docs/mobile.md), and the website's icons in `public/`
// (browser tab, bookmarks, a shortcut on a phone's home screen), drawn from the Wordmark mark
// (src/components/Wordmark.tsx): a sheet of squared paper with a blue header line on the paper colour.
// Run after changing the mark: `npm run app:icons`. The PNGs are committed, so only this needs Playwright, which is
// not a dependency of the project: it is taken from a global install (`npm install -g playwright`).
import { mkdirSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const PAPER = '#f3f5f1'
const ACCENT = '#1e44b8'
const SURFACE = '#ffffff'

/** The mark in a 28×28 box, as in Wordmark.tsx. */
const MARK = `
  <rect x="1" y="1" width="26" height="26" rx="6" fill="${SURFACE}" stroke="${ACCENT}" stroke-width="2"/>
  <rect x="1" y="1" width="26" height="8" rx="6" fill="${ACCENT}"/>
  <rect x="1" y="5" width="26" height="4" fill="${ACCENT}"/>
  <path d="M10 9v18M19 9v18M1 18h26" stroke="${ACCENT}" stroke-width="1.5"/>`

/** An SVG of width×height with the mark centred, `share` of the shorter side wide. */
function svg({ width, height, share, background = PAPER, shape = 'square' }) {
  const side = Math.min(width, height) * share
  const scale = side / 28
  const x = (width - side) / 2
  const y = (height - side) / 2
  const bg =
    background === null
      ? ''
      : shape === 'circle'
        ? `<circle cx="${width / 2}" cy="${height / 2}" r="${width / 2}" fill="${background}"/>`
        : shape === 'rounded'
          ? `<rect width="${width}" height="${height}" rx="${width * 0.2}" fill="${background}"/>`
          : `<rect width="${width}" height="${height}" fill="${background}"/>`
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
    ${bg}<g transform="translate(${x} ${y}) scale(${scale})">${MARK}</g></svg>`
}

/**
 * The mark for the browser tab: the same sheet drawn on a 16-pixel grid, so its lines stay sharp at 16 and 32 px
 * (the 28-unit mark falls between pixels there and blurs).
 */
const TAB_MARK = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">
  <rect x="0.5" y="0.5" width="15" height="15" rx="3.5" fill="${SURFACE}" stroke="${ACCENT}"/>
  <path d="M0 4a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v1H0z" fill="${ACCENT}"/>
  <path d="M5.5 5v11M10.5 5v11M0 10.5h16" stroke="${ACCENT}"/>
</svg>
`

const android = (dir) => resolve(root, 'android/app/src/main/res', dir)
const ios = (file) => resolve(root, 'ios/App/App/Assets.xcassets', file)

const DENSITIES = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 }
const jobs = []
for (const [name, k] of Object.entries(DENSITIES)) {
  const launcher = 48 * k
  // Before Android 8: the whole icon, square with rounded corners and round.
  jobs.push({ file: android(`mipmap-${name}/ic_launcher.png`), width: launcher, height: launcher, share: 0.62, shape: 'rounded', transparent: true })
  jobs.push({ file: android(`mipmap-${name}/ic_launcher_round.png`), width: launcher, height: launcher, share: 0.56, shape: 'circle', transparent: true })
  // Android 8+: the foreground layer (108 dp, only the middle 66 dp is always visible) on a paper background colour.
  const layer = 108 * k
  jobs.push({ file: android(`mipmap-${name}/ic_launcher_foreground.png`), width: layer, height: layer, share: 0.44, background: null, transparent: true })
}
const SPLASH = { mdpi: [320, 480], hdpi: [480, 800], xhdpi: [720, 1280], xxhdpi: [960, 1600], xxxhdpi: [1280, 1920] }
for (const [name, [w, h]] of Object.entries(SPLASH)) {
  jobs.push({ file: android(`drawable-port-${name}/splash.png`), width: w, height: h, share: 0.22 })
  jobs.push({ file: android(`drawable-land-${name}/splash.png`), width: h, height: w, share: 0.22 })
}
jobs.push({ file: android('drawable/splash.png'), width: 480, height: 320, share: 0.22 })
// iOS: one 1024 px icon without transparency (iOS rounds the corners itself), and the launch image.
jobs.push({ file: ios('AppIcon.appiconset/AppIcon-512@2x.png'), width: 1024, height: 1024, share: 0.6 })
// Store listing: Google Play wants a 512 px icon without transparency (App Store takes the app's own).
jobs.push({ file: resolve(root, 'store/google-play-icon-512.png'), width: 512, height: 512, share: 0.6 })
for (const suffix of ['', '-1', '-2']) {
  jobs.push({ file: ios(`Splash.imageset/splash-2732x2732${suffix}.png`), width: 2732, height: 2732, share: 0.12 })
}

// The website (index.html, public/manifest.webmanifest): an iPhone's home screen takes the apple-touch-icon (opaque,
// iOS rounds the corners), Android takes the maskable icon (the same layer as the app's adaptive icon), the rest the
// plain ones.
const web = (file) => resolve(root, 'public', file)
jobs.push({ file: web('apple-touch-icon.png'), width: 180, height: 180, share: 0.6 })
jobs.push({ file: web('icon-192.png'), width: 192, height: 192, share: 0.62, shape: 'rounded', transparent: true })
jobs.push({ file: web('icon-512.png'), width: 512, height: 512, share: 0.62, shape: 'rounded', transparent: true })
jobs.push({ file: web('icon-maskable-512.png'), width: 512, height: 512, share: 0.4 })

/** An ICO file of PNG images, which every browser (and Windows since Vista) reads. */
function ico(images) {
  const header = Buffer.alloc(6)
  header.writeUInt16LE(1, 2) // type: icon
  header.writeUInt16LE(images.length, 4)
  let offset = header.length + 16 * images.length
  const entries = images.map(({ size, png }) => {
    const entry = Buffer.alloc(16)
    entry[0] = size // width and height in pixels (0 would mean 256)
    entry[1] = size
    entry.writeUInt16LE(1, 4) // colour planes
    entry.writeUInt16LE(32, 6) // bits per pixel
    entry.writeUInt32LE(png.length, 8)
    entry.writeUInt32LE(offset, 12)
    offset += png.length
    return entry
  })
  return Buffer.concat([header, ...entries, ...images.map(({ png }) => png)])
}

const browser = await chromium.launch()
const page = await browser.newPage({ deviceScaleFactor: 1 })

// The browser tab: the SVG for browsers that take one, /favicon.ico (16 and 32 px) for the rest.
mkdirSync(web(''), { recursive: true })
writeFileSync(web('favicon.svg'), TAB_MARK)
const tab = []
for (const size of [16, 32]) {
  await page.setViewportSize({ width: size, height: size })
  const markup = TAB_MARK.replace('<svg ', `<svg width="${size}" height="${size}" `)
  await page.setContent(`<html><body style="margin:0;background:transparent">${markup}</body></html>`)
  tab.push({ size, png: await page.locator('svg').screenshot({ omitBackground: true }) })
}
writeFileSync(web('favicon.ico'), ico(tab))

for (const job of jobs) {
  await page.setViewportSize({ width: job.width, height: job.height })
  await page.setContent(`<html><body style="margin:0;background:transparent">${svg(job)}</body></html>`)
  mkdirSync(dirname(job.file), { recursive: true })
  await page.locator('svg').screenshot({ path: job.file, omitBackground: Boolean(job.transparent) })
}
await browser.close()
console.log(`${jobs.length + 2} images written`)
