import { answerBlocks } from '../../lib/answer-text'

/** The assistant's answer: its lists as lists, with the person or the day first in bold. */
export function AnswerText({ text }: { text: string }) {
  return (
    <div className="grid gap-2">
      {answerBlocks(text).map((block, i) => {
        if (block.kind === 'list')
          return (
            <ul key={i} className="m-0 grid list-disc gap-1 pl-5 marker:text-ink-muted">
              {block.items.map((item, j) => (
                <li key={j}>
                  {item.label && <strong className="font-semibold">{item.label}:</strong>} {item.text}
                </li>
              ))}
            </ul>
          )
        if (block.kind === 'steps')
          return (
            <ol key={i} className="m-0 grid list-decimal gap-1 pl-6 marker:text-ink-muted">
              {block.items.map((item, j) => (
                <li key={j}>{item}</li>
              ))}
            </ol>
          )
        return (
          <p key={i} className={block.kind === 'hint' ? 'm-0 text-sm text-ink-muted' : 'm-0'}>
            {block.text}
          </p>
        )
      })}
    </div>
  )
}
