import type { RuleResultOut, VersionOut } from '../../api/generated/model'
import { dayAndMonth } from '../../lib/dates'
import { percent } from './schedule-grid'
import { correctionWaits, countWords } from './words'

const ordersOf = (data: VersionOut) => data.unmet_requests.filter((r) => r.kind === 'instruction').length

/** Requests the schedule does not keep. Their list is cut on the server, the count is not. */
export function unmetRequests(data: VersionOut): number {
  const listed = data.unmet_requests.filter((r) => r.kind !== 'unscored' && r.kind !== 'instruction').length
  return Math.max(data.unmet_request_count ?? 0, listed)
}

/** Only in part: a soft hours target at 95 %, without a counted break. Not broken, but not "spełniona" either. */
const isPartly = (rule: RuleResultOut) => rule.broken === 0 && !rule.hard && rule.percent != null && rule.percent < 100

/** How the rules came out, the worst first; `bad` when there is something to look at. */
export function rulesWords(rules: RuleResultOut[]): { words: string[]; bad: boolean } {
  const broken = rules.filter((rule) => rule.broken > 0).length
  const partly = rules.filter(isPartly).length
  const words = [
    broken > 0 && countWords(broken, ['złamana', 'złamane', 'złamanych']),
    partly > 0 && countWords(partly, ['spełniona częściowo', 'spełnione częściowo', 'spełnionych częściowo']),
  ].filter((text): text is string => !!text)
  if (words.length > 0) return { words, bad: true }
  if (rules.every((rule) => rule.percent == null)) return { words: ['nic do oceny'], bad: false }
  // "Nic do oceny" beside kept ones is not "spełniona".
  const all = rules.every((rule) => rule.percent === 100)
  return { words: [all ? 'spełnione' : 'żadna nie jest złamana'], bad: false }
}

/** One number of the card above the schedule. Without `lead` nothing stands behind it, so it is not a key. */
export type Score = {
  /** "5 z 296", "88,2 %", or a word where there is no number to show. */
  value: string
  label: string
  /** What the key leads to: "4 złamane". */
  lead?: string
  /** In its place when there is nothing to lead to. */
  note?: string
  tone: 'problem' | 'good' | 'plain'
}

export function holesScore({ scores: { holes, slots } }: VersionOut): Score {
  if (slots === 0) return { value: '0 zmian', label: 'w tym grafiku', tone: 'plain' }
  if (holes === 0) return { value: `${slots} z ${slots}`, label: 'zmian ma obsadę', note: 'komplet', tone: 'good' }
  const lead = holes === 1 ? 'Pokaż brak' : 'Pokaż braki'
  return { value: `${holes} z ${slots}`, label: 'zmian bez obsady', lead, tone: 'problem' }
}

/** `to`: the list behind the key. The manager's own orders count in the same percentage as the rules. */
export function rulesScore(data: VersionOut): Score & { to: 'rules' | 'orders' } {
  const { words, bad } = rulesWords(data.rules)
  const orders = ordersOf(data)
  const measured = data.scores.rules_measured !== false
  if (data.rules.length === 0 && orders === 0 && !measured) {
    return { value: 'Bez zasad', label: 'w tym lokalu', tone: 'plain', to: 'rules' }
  }
  const score = { value: measured ? percent(data.scores.manager_rules) : 'Zasady', label: 'zasady kierownika', tone: 'plain' } as const
  if (orders > 0 && !bad) {
    const lead = countWords(orders, ['polecenie niespełnione', 'polecenia niespełnione', 'poleceń niespełnionych'])
    return { ...score, lead, to: 'orders' }
  }
  return { ...score, lead: data.rules.length > 0 ? words[0] : undefined, to: 'rules' }
}

export function requestsScore(data: VersionOut): Score {
  const unmet = unmetRequests(data)
  const yours = data.scores.unscored_requests
  const measured = data.scores.requests_measured !== false
  if (!measured && unmet + yours === 0) return { value: 'Bez próśb', label: 'nikt o nic nie prosił', tone: 'plain' }
  const value = measured ? percent(data.scores.employee_requests) : 'Prośby'
  if (unmet > 0) {
    const lead = countWords(unmet, ['niespełniona', 'niespełnione', 'niespełnionych'])
    return { value, label: 'prośby pracowników', lead, tone: 'plain' }
  }
  if (yours > 0) return { value, label: 'prośby pracowników', lead: `${yours} do Twojej oceny`, tone: 'plain' }
  return { value, label: 'prośby pracowników', note: 'spełnione', tone: 'good' }
}

/** The last day is behind: nothing to arrange any more, only what happened to write down. */
export const isOver = (data: VersionOut) => data.period.end < data.today

/** Beside the tag: who sees this version and since when. */
export function standing(data: VersionOut): string {
  if (data.status === 'draft') {
    return correctionWaits(data.period) ? 'Pracownicy widzą na razie poprzedni grafik.' : 'Pracownicy jeszcze tego nie widzą.'
  }
  if (data.status === 'superseded') return data.restorable ? 'Możesz do niej wrócić.' : 'Tylko do podglądu.'
  if (data.history[0]?.id !== data.id) return 'Ten grafik widzą pracownicy. Poprawki są w nowszej wersji.'
  return data.published_at ? `Pracownicy widzą go od ${dayAndMonth(new Date(data.published_at))}.` : ''
}

/** The sentence above the numbers: what to do with this version now. Nothing when nothing has to be done. */
export function verdict(data: VersionOut): string {
  // The button is there only while no newer draft is open.
  const correctable = data.status === 'published' && data.history[0]?.id === data.id
  if (data.hard_problems.length > 0) {
    const broken = 'Ten grafik łamie zasady bez wyjątków.'
    if (data.editable) return `${broken} Popraw go, zanim go opublikujesz.`
    return correctable ? `${broken} Wybierz „Popraw grafik”, żeby to zmienić.` : broken
  }
  if (correctable && isOver(data)) {
    return 'Ten okres już minął. Jeśli pracował ktoś inny, wybierz „Popraw grafik”, żeby godziny się zgadzały.'
  }
  const { holes, slots, unscored_requests: yours, rules_measured: rules, requests_measured: requests } = data.scores
  if (!data.editable || slots === 0) return ''
  // A rule "bez wyjątków" that is broken here was overruled by the manager: nothing to fix, but not kept either.
  const toCheck =
    holes > 0 || rulesWords(data.rules).bad || ordersOf(data) + unmetRequests(data) + yours > 0
  if (toCheck) return 'Do sprawdzenia przed publikacją:'
  // No word about what nobody asked for.
  const kept = [rules !== false && 'zasady', requests !== false && 'prośby'].filter(Boolean).join(' i ')
  return `Wszystko obsadzone${kept && `, ${kept} spełnione`}.`
}
