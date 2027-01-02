import type { PeriodOut, VersionOut, VersionSummaryOut } from '../../api/generated/model'
import type { TagTone } from '../../components/ui/tag'
import { CORRECTION_WAITS, correctionWaits, STATUS_TONE } from './words'

const VERSION_STATUS: Record<VersionOut['status'], string> = {
  draft: 'Szkic',
  published: 'Opublikowany',
  superseded: 'Starsza wersja',
}

/** "Usuń grafik" on a schedule people already worked by: only the shifts that had started are left of it. */
export const isDeleted = (status: VersionOut['status'], period: PeriodOut) =>
  status === 'published' && period.status !== 'published'

/** On the "Wersje" list. */
export const versionStatus = (status: VersionOut['status'], period: PeriodOut) =>
  isDeleted(status, period) ? 'Usunięty' : VERSION_STATUS[status]

/** The one tag of the version on screen. */
export function versionTag({ status, period }: Pick<VersionOut, 'status' | 'period'>): { words: string; tone: TagTone } {
  if (status === 'draft' && correctionWaits(period)) return { words: CORRECTION_WAITS, tone: 'wait' }
  const tone = isDeleted(status, period) || status === 'superseded' ? 'fact' : STATUS_TONE[status]
  return { words: versionStatus(status, period), tone }
}

/** After the status on the "Wersje" list: a copy made by "Wróć do tej wersji", or a version changed by hand. */
export function versionOrigin(v: VersionSummaryOut) {
  if (v.restored_from) return `, jak wersja ${v.restored_from}`
  return v.generated ? '' : ', poprawiona ręcznie'
}

/** What deleting a version is called: the draft, the schedule people see now, or one they saw before. */
const DELETING = {
  draft: { label: 'Usuń szkic', title: 'Usunąć szkic grafiku?', confirm: 'Tak, usuń szkic', done: 'Usunięto szkic grafiku.' },
  published: {
    label: 'Usuń grafik',
    title: 'Usunąć opublikowany grafik?',
    confirm: 'Tak, usuń grafik',
    done: 'Usunięto opublikowany grafik.',
  },
  old: { label: 'Usuń wersję', title: 'Usunąć starszą wersję?', confirm: 'Tak, usuń wersję', done: 'Usunięto starszą wersję grafiku.' },
}

export const deletingWords = (data: Pick<VersionOut, 'status' | 'published_at'>) =>
  DELETING[data.status === 'published' ? 'published' : data.published_at ? 'old' : 'draft']
