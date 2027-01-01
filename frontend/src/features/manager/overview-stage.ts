import type { LocationSummaryOut, PeriodSummaryOut } from '../../api/generated/model'
import { toIsoDate } from '../../lib/dates'
import { countWords, daysUntil, periodTitle, shortDay } from './words'

/**
 * Where a location stands on "Lokale": what happens next and who does it. In the order the list goes: first what waits
 * for the manager (the nearest to a finished schedule at the top), then what waits for the employees, then what is done.
 */
export const STAGES = [
  'publish', // a draft, or corrections of a published schedule
  'arrange', // everyone has sent, or the deadline has passed
  'arranging', // going on right now; among the manager's own, so the row keeps its place when they press "Ułóż grafik"
  'ask', // nobody was asked for availability yet
  'invite', // dates without people
  'plan', // the last schedule is over and there is no period after it
  'setup', // a new location before its first schedule (the five steps of `first-steps.ts`)
  'collecting', // waits for the employees
  'published',
] as const
export type Stage = (typeof STAGES)[number]

/** Does the next step belong to the manager? Such rows stand first and have a dark left edge. */
export const waitsForManager = (stage: Stage) => stage !== 'collecting' && stage !== 'published' && stage !== 'arranging'
export const MANAGER_EDGE = 'border-l-4 border-l-ink pl-[13px]'

export type Standing = {
  stage: Stage
  /** The period the row is about. */
  period: PeriodSummaryOut | null
  /** The location's other period, for one line: the published one that goes on, or the one that comes next. */
  other: PeriodSummaryOut | null
}

/**
 * The period a location's row is about: the current one until its schedule is out, then the next one (`next_period`), which
 * already collects availability while the current one goes on. `settingUp`: the location is still on the way to its first
 * schedule (`useSettingUp`), also when its period was chosen before the rest.
 */
export function standingOf(location: LocationSummaryOut, today: Date, settingUp = !location.period): Standing {
  const current = location.period
  if (!current || settingUp) return { stage: 'setup', period: current, other: null }
  const next = location.next_period ?? null
  const out = current.status === 'published' && current.latest_version_status !== 'draft' && !current.active_run_id
  const period = out && next ? next : current
  return { stage: stageOf(location, period, today), period, other: period === current ? next : current }
}

function stageOf(location: LocationSummaryOut, period: PeriodSummaryOut, today: Date): Stage {
  if (period.active_run_id) return 'arranging'
  if (period.latest_version_status === 'draft') return 'publish'
  // A published schedule that is over, with no dates after it: there is nothing to work by any more.
  if (period.status !== 'collecting') return period.end < toIsoDate(today) ? 'plan' : 'published'
  if (location.employees === 0) return 'invite'
  if (period.missing.length === 0 || daysUntil(period.deadline, today) < 0) return 'arrange'
  return period.availability_requested_at ? 'collecting' : 'ask'
}

/** Which locations come first: by stage, and within one stage as the server gave them (by name). */
export function inOrder<T extends { stage: Stage }>(rows: T[]): T[] {
  const place = (row: T) => STAGES.indexOf(row.stage === 'arranging' ? 'arrange' : row.stage)
  return [...rows].sort((a, b) => place(a) - place(b))
}

/** "czeka" / "czekają" after a number. */
const verb = (n: number, one: string, few: string) => countWords(n, [one, few, one]).replace(/^\d+ /, '')

const waits = (what: string) => (n: number) => `${verb(n, 'czeka', 'czekają')} na ${what}`

const SAID: Partial<Record<Stage, (n: number) => string>> = {
  publish: waits('publikację'),
  arrange: waits('ułożenie grafiku'),
  ask: waits('Twoją prośbę o dyspozycje'),
  invite: waits('pracowników'),
  plan: waits('nowy okres grafiku'),
  setup: waits('przygotowanie'),
  collecting: (n) => `${verb(n, 'zbiera', 'zbierają')} dyspozycje`,
}

/** One sentence about the whole company: "1 lokal czeka na publikację, 2 zbierają dyspozycje (termin pon 25 stycznia)." */
export function overviewSentence(rows: Standing[]): string {
  if (rows.length === 0) return ''
  if (rows.length === 1) return oneLocation(rows[0])
  const parts = STAGES.flatMap((stage) => {
    const here = rows.filter((row) => row.stage === stage)
    if (here.length === 0 || stage === 'published') return []
    return [{ stage, n: here.length, deadlines: here.map((row) => row.period?.deadline ?? '') }]
  })
  if (parts.length === 0) return 'Wszystkie grafiki są opublikowane.'
  const words = parts.map(({ stage, n, deadlines }, i) => {
    // The word "lokal" once, at the beginning.
    if (stage === 'arranging') return `${i ? 'w' : 'W'} ${n}${i ? '' : n === 1 ? ' lokalu' : ' lokalach'} układam grafik`
    const said = `${i ? n : countWords(n, ['lokal', 'lokale', 'lokali'])} ${SAID[stage]!(n)}`
    return stage === 'collecting' ? `${said} (${deadlineOf(deadlines)})` : said
  })
  return `${words.join(', ')}.`
}

function deadlineOf(deadlines: string[]): string {
  const [first, ...rest] = [...new Set(deadlines)].sort()
  return `${rest.length > 0 ? 'najbliższy termin' : 'termin'} ${shortDay(first)}`
}

/** A company with one location: its schedule by name, not "1 lokal". */
function oneLocation({ stage, period }: Standing): string {
  if (!period || stage === 'setup') return 'Zanim ułożysz pierwszy grafik, przygotuj lokal.'
  if (stage === 'plan') return 'Wybierz okres następnego grafiku.'
  const schedule = `rafik ${periodTitle(period.start, period.end)}`
  if (stage === 'published') return `G${schedule} jest opublikowany.`
  if (stage === 'arranging') return `Układam g${schedule}…`
  if (stage === 'collecting') return `G${schedule} czeka na dyspozycje (termin ${shortDay(period.deadline)}).`
  return `G${schedule} ${stage === 'arrange' ? 'czeka na ułożenie' : SAID[stage]!(1)}.`
}
