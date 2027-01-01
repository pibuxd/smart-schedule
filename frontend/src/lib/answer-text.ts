/** The assistant's answer is plain text; its lists are lines that start with "- " or "1. " (docs/plan.md 104). */
export type AnswerBlock =
  | { kind: 'text'; text: string }
  /** "Sprawdzisz to w „Grafik”." on a line of its own: where to look, not a part of the answer. */
  | { kind: 'hint'; text: string }
  | { kind: 'list'; items: { label: string; text: string }[] }
  | { kind: 'steps'; items: string[] }

const ITEM = /^[-–—•*]\s+(\S.*)$/
const STEP = /^(\d{1,2})[.)]\s+(\S.*)$/
/** "sob. 2.01: 14:00–21:00", "wt. 5.01, 6:00–14:00: Ewa": up to the first colon with a space after it. */
const LABEL = /^(.{1,80}?):\s+(\S.*)$/
const HINT =
  /^(?=\S)(?:(?:Sprawdzisz|Zobaczysz|Znajdziesz) (?:to|je|ją|go) w [^.]+\.?)?\s*(?:\(Zakres: [^()]*\)\.?)?$/

/** The lines of an answer as what they are, in their order. The app does the same (`mobile/lib/shared/answer_text.dart`). */
export function answerBlocks(answer: string): AnswerBlock[] {
  const blocks: AnswerBlock[] = []
  for (const line of answer.split('\n').map((part) => part.trim())) {
    if (!line) continue
    const last = blocks.at(-1)
    const item = ITEM.exec(line)?.[1]
    const step = STEP.exec(line)
    if (item) {
      const labelled = LABEL.exec(item)
      const shown = labelled ? { label: labelled[1], text: labelled[2] } : { label: '', text: item }
      if (last?.kind === 'list') last.items.push(shown)
      else blocks.push({ kind: 'list', items: [shown] })
    } else if (step && last?.kind === 'steps' && Number(step[1]) === last.items.length + 1) {
      last.items.push(step[2])
    } else if (step && Number(step[1]) === 1) {
      blocks.push({ kind: 'steps', items: [step[2]] })
    } else {
      blocks.push({ kind: HINT.test(line) ? 'hint' : 'text', text: line })
    }
  }
  return blocks
}
