
import type { PlanChangeOut } from '../../api/generated/model'
import { Note } from '../../components/ui/status'

/** The changes of a proposal: the person or the thing first, in bold, and under it what there is now (docs/plan.md 105). */
export function PlanChanges({ changes }: { changes: PlanChangeOut[] }) {
  return (
    <ul className="m-0 grid list-none gap-3 p-4">
      {changes.map((change, i) => (
        <li key={i} className="flex gap-3">
          <span
            aria-hidden="true"
            className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-sm bg-mark-fact text-xs font-semibold"
          >
            {i + 1}
          </span>
          <span>
            {change.title && <strong className="font-semibold">{change.title}:</strong>} {change.text}
            {change.before && <span className="block text-sm text-ink-muted">{change.before}</span>}
          </span>
        </li>
      ))}
    </ul>
  )
}

/** What was left out, will not work or has a cost. */
export function PlanWarnings({ warnings }: { warnings: string[] }) {
  return (
    <Note tone="warn" className="text-sm">
      <ul aria-label="Uwaga" className="m-0 grid list-none gap-2 p-0">
        {warnings.map((warning, i) => (
          <li key={i}>{warning}</li>
        ))}
      </ul>
    </Note>
  )
}

/** How the proposal will be saved and who will hear about it. */
export function PlanInfo({ info }: { info: string[] }) {
  return (
    <section className="grid gap-1 text-sm text-ink-muted">
      <h3 className="m-0 text-sm font-semibold">Po zatwierdzeniu</h3>
      <ul className="m-0 grid list-disc gap-1 pl-5">
        {info.map((sentence, i) => (
          <li key={i}>{sentence}</li>
        ))}
      </ul>
    </section>
  )
}
