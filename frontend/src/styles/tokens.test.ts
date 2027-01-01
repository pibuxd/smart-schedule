import { describe, expect, it } from 'vitest'

import publicPage from '../../grafik-pracy.html?raw'
import page from '../../index.html?raw'
import manifest from '../../public/manifest.webmanifest?raw'
import css from './tokens.css?raw'

const COLORS = Object.fromEntries([...css.matchAll(/--color-([a-z-]+): (#[0-9a-f]{6});/g)].map(([, name, hex]) => [name, hex]))

function luminance(hex: string) {
  const [r, g, b] = [1, 3, 5].map((at) => {
    const c = parseInt(hex.slice(at, at + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(one: string, two: string) {
  for (const name of [one, two]) if (!COLORS[name]) throw new Error(`No colour "${name}" in tokens.css`)
  const [light, dark] = [luminance(COLORS[one]), luminance(COLORS[two])].sort((a, b) => b - a)
  return (light + 0.05) / (dark + 0.05)
}

// Every pair of words and ground that the screens use (the table with the numbers: docs/plan.md 107).
const WORDS: Record<string, string[]> = {
  ink: ['surface', 'paper', 'paper-deep', 'grid', 'day-off', 'accent-soft', 'accent-wash', 'mark-fact', 'mark-wait', 'mark-done', 'mark-problem', 'prefer-fill'],
  'ink-muted': ['surface', 'paper', 'paper-deep', 'grid', 'day-off'],
  accent: ['surface', 'paper', 'accent-soft', 'accent-wash'],
  cannot: ['surface', 'paper', 'cannot-soft'],
  'prefer-not': ['surface', 'paper', 'prefer-not-soft'],
  prefer: ['surface', 'paper', 'prefer-soft', 'prefer-fill'],
  can: ['surface', 'can-soft'],
  'accent-ink': ['accent', 'accent-strong', 'ink', 'cannot'],
  surface: ['prefer', 'ink'],
}
const FRAMES: Record<string, string[]> = {
  control: ['surface', 'paper', 'paper-deep', 'day-off'],
  accent: ['surface', 'paper', 'accent-soft'],
  cannot: ['surface', 'paper'],
  'prefer-not': ['surface', 'paper'],
  prefer: ['surface', 'paper'],
}
const pairs = (sets: Record<string, string[]>) => Object.entries(sets).flatMap(([front, grounds]) => grounds.map((ground) => [front, ground]))

describe('the colours', () => {
  it.each(pairs(WORDS))('words in %s on %s are at least 4.5:1', (word, ground) => {
    expect(contrast(word, ground)).toBeGreaterThanOrEqual(4.5)
  })

  it.each(pairs(FRAMES))('a control framed in %s on %s is at least 3:1', (frame, ground) => {
    expect(contrast(frame, ground)).toBeGreaterThanOrEqual(3)
  })

  // The one agreed exception (spec "UX i wygląd"): at 3:1 the month was a heavy lattice, at 1.6:1 the days ran together.
  it('keep the frame of a "Mogę" day between the two', () => {
    expect(contrast('can-line', 'can-soft')).toBeGreaterThan(2.2)
    expect(contrast('can-line', 'paper')).toBeGreaterThan(2.2)
  })

  it('give the browser around the page the colour of the page', () => {
    for (const html of [page, publicPage]) expect(html).toContain(`<meta name="theme-color" content="${COLORS.paper}" />`)
    expect(JSON.parse(manifest)).toMatchObject({ background_color: COLORS.paper, theme_color: COLORS.paper })
  })
})

// A class made from a name that is not in tokens.css draws nothing and nobody is told: a removed shadow stayed in the
// code that way. So every class is checked against the file.
describe('the classes', () => {
  const sources = {
    ...import.meta.glob<string>(['../**/*.{ts,tsx}', '!../**/*.test.{ts,tsx}', '!../api/generated/**', '!../routeTree.gen.ts'], {
      query: '?raw',
      import: 'default',
      eager: true,
    }),
    'grafik-pracy.html': publicPage,
  }
  const names = (kind: string) => new Set([...css.matchAll(new RegExp(`--${kind}-([a-z0-9-]+):`, 'g'))].map(([, name]) => name))
  /** Each `<prefix>-<name>` in the code that is not in `known`, with its file. */
  const unknown = (prefix: string, known: Set<string>) =>
    Object.entries(sources).flatMap(([file, text]) =>
      [...text.matchAll(new RegExp(`(?<=["'\`\\s:])(?:${prefix})-([a-z][a-z0-9-]*)(?=["'\`\\s/])`, 'g'))]
        .filter(([, name]) => !known.has(name))
        .map(([name]) => `${file}: ${name}`),
    )

  it('of colours exist in tokens.css', () => {
    // What these prefixes also mean in Tailwind: where words stand, kinds of lines, thickness and side of a frame.
    const other = 'left center right balance nowrap dashed none box collapse separate spacing-0 inherit'.split(' ')
    const size = /-(?:[tblrxy]|[tblrxy]-\d|offset-\d)$/
    const found = unknown('bg|text|fill|stroke|divide|outline|ring|border(?:-[tblrxy])?', new Set([...names('color'), ...names('text'), ...other]))
    expect(found.filter((one) => !size.test(one))).toEqual([])
  })

  it('of shadows, corners and weights exist in tokens.css', () => {
    expect(unknown('shadow', new Set([...names('shadow'), 'none']))).toEqual([])
    expect(unknown('font', names('font-weight'))).toEqual([])
    const corners = [...names('radius'), 'none'].flatMap((size) => [size, ...['t', 'b', 'l', 'r', 'tl', 'tr', 'bl', 'br'].map((side) => `${side}-${size}`)])
    expect(unknown('rounded', new Set(corners))).toEqual([])
  })

  it('carry no colour written by hand', () => {
    const byHand = Object.entries(sources).filter(([, text]) => /(?:bg|text|border|fill|stroke)-\[(?:#|rgb|hsl|oklch)/.test(text))
    expect(byHand.map(([file]) => file)).toEqual([])
  })

  it('draw icons only in 16, 20 and 24 px', () => {
    const odd = Object.entries(sources).flatMap(([file, text]) =>
      [...text.matchAll(/\bsize=\{([^}]*\d[^}]*)\}/g)]
        .filter(([, size]) => size.match(/\d+/g)!.some((n) => !['16', '20', '24'].includes(n)))
        .map(([size]) => `${file}: ${size}`),
    )
    expect(odd).toEqual([])
  })
})
