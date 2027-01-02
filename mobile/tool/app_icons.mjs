// App icons and launch images of the Flutter app (docs/mobile.md), drawn from the Wordmark mark of the website
// (frontend/src/components/Wordmark.tsx): a sheet of squared paper with a blue header line on the paper colour.
// Run after changing the mark: `node tool/app_icons.mjs` in `mobile/`. The PNGs are committed, so only this needs
// Playwright, which is not a dependency of the project: it is taken from a global install (`npm install -g playwright`).
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { crc32, deflateSync } from 'node:zlib'
import { createRequire } from 'node:module'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..')
// The paper of the icons and the launch screen, a little paler than the screens' (docs/plan.md 107, point 3 of the
// assumptions); android/app/src/main/res/values/colors.xml and ios/Runner/Base.lproj/LaunchScreen.storyboard use it too.
// The accent and the surface are lib/ui/theme.dart's.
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

const android = (path) => resolve(root, 'android/app/src/main/res', path)
const ios = (path) => resolve(root, 'ios/Runner/Assets.xcassets', path)

const DENSITIES = { mdpi: 1, hdpi: 1.5, xhdpi: 2, xxhdpi: 3, xxxhdpi: 4 }
const jobs = []
for (const [name, k] of Object.entries(DENSITIES)) {
  const launcher = 48 * k
  // Before Android 8: the whole icon, square with rounded corners and round.
  jobs.push({ file: android(`mipmap-${name}/ic_launcher.png`), width: launcher, height: launcher, share: 0.62, shape: 'rounded', transparent: true })
  jobs.push({ file: android(`mipmap-${name}/ic_launcher_round.png`), width: launcher, height: launcher, share: 0.56, shape: 'circle', transparent: true })
  // Android 8+: the foreground layer (108 dp: launchers show the middle 72 dp, the middle 66 dp always) on the paper colour
  // (mipmap-anydpi-v26/ic_launcher.xml). Android 12+ shows this icon on its own launch screen too.
  const layer = 108 * k
  jobs.push({ file: android(`mipmap-${name}/ic_launcher_foreground.png`), width: layer, height: layer, share: 0.4, background: null, transparent: true })
  // The mark in the middle of the launch screen before Android 12 (drawable/launch_background.xml), 96 dp.
  jobs.push({ file: android(`drawable-${name}/launch_mark.png`), width: 96 * k, height: 96 * k, share: 1, background: null, transparent: true })
}
// iOS: one 1024 px icon without transparency (iOS rounds the corners itself; Xcode makes the smaller sizes), and the
// mark of the launch screen, 96 points.
jobs.push({ file: ios('AppIcon.appiconset/AppIcon-1024.png'), width: 1024, height: 1024, share: 0.6, opaque: true })
for (const [suffix, k] of [['', 1], ['@2x', 2], ['@3x', 3]]) {
  jobs.push({ file: ios(`LaunchImage.imageset/LaunchImage${suffix}.png`), width: 96 * k, height: 96 * k, share: 1, background: null, transparent: true })
}
// Store listing: Google Play wants a 512 px icon without transparency (App Store takes the app's own).
jobs.push({ file: resolve(root, 'store/google-play-icon-512.png'), width: 512, height: 512, share: 0.6, opaque: true })

// Xcode's single-size app icon: the sizes Flutter's template listed one by one are made from this one.
rmSync(ios('AppIcon.appiconset'), { recursive: true, force: true })
mkdirSync(ios('AppIcon.appiconset'), { recursive: true })
writeFileSync(
  ios('AppIcon.appiconset/Contents.json'),
  `${JSON.stringify(
    {
      images: [{ filename: 'AppIcon-1024.png', idiom: 'universal', platform: 'ios', size: '1024x1024' }],
      info: { author: 'xcode', version: 1 },
    },
    null,
    2,
  )}\n`,
)

/** A PNG of RGB pixels (no alpha channel: App Store Connect refuses an app icon that has one). */
function rgbPng(width, height, rgba) {
  const rows = Buffer.alloc((width * 3 + 1) * height)
  for (let y = 0; y < height; y++) {
    const row = y * (width * 3 + 1) // filter byte 0 = none
    for (let x = 0; x < width; x++) {
      for (let c = 0; c < 3; c++) rows[row + 1 + x * 3 + c] = rgba[(y * width + x) * 4 + c]
    }
  }
  const chunk = (type, data) => {
    const body = Buffer.concat([Buffer.from(type, 'ascii'), data])
    const length = Buffer.alloc(4)
    length.writeUInt32BE(data.length)
    const crc = Buffer.alloc(4)
    crc.writeUInt32BE(crc32(body))
    return Buffer.concat([length, body, crc])
  }
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8 // bits per channel
  header[9] = 2 // colour type: RGB
  return Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('IDAT', deflateSync(rows)),
    chunk('IEND', Buffer.alloc(0)),
  ])
}

const browser = await chromium.launch()
const page = await browser.newPage({ deviceScaleFactor: 1 })
for (const job of jobs) {
  await page.setViewportSize({ width: job.width, height: job.height })
  await page.setContent(`<html><body style="margin:0;background:transparent">${svg(job)}</body></html>`)
  mkdirSync(dirname(job.file), { recursive: true })
  if (job.opaque) {
    // The pixels of the drawn SVG, read back from a canvas, written without the alpha channel.
    const pixels = await page.evaluate(
      async ({ markup, width, height }) => {
        const image = new Image()
        image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(markup)}`
        await image.decode()
        const canvas = document.createElement('canvas')
        canvas.width = width
        canvas.height = height
        const context = canvas.getContext('2d')
        context.drawImage(image, 0, 0)
        return Array.from(context.getImageData(0, 0, width, height).data)
      },
      { markup: svg(job), width: job.width, height: job.height },
    )
    writeFileSync(job.file, rgbPng(job.width, job.height, Uint8Array.from(pixels)))
  } else {
    await page.locator('svg').screenshot({ path: job.file, omitBackground: Boolean(job.transparent) })
  }
}
await browser.close()
console.log(`${jobs.length} images written`)
