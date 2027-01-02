import { Copy } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'

import { Button } from '../../components/ui/button'
import { inputClass } from '../../components/ui/field'
import { cn } from '../../lib/cn'
import { crewMessage, type CrewMessageKind, type MessagePeriod, unseenWords } from './crew-message'

/**
 * "Skopiuj wiadomość dla pracowników": Grafikomat sends SMS only with login codes, so whoever has not accepted the
 * invitation has to be told by the manager. This gives them the words. `names`: who has not accepted it yet, said above
 * the button (the message itself never has names); `period` for `asked` and `published`. Put it where somebody has just
 * been invited, asked or given a shift.
 */
export function CrewMessage({
  kind,
  names = [],
  period,
  today = new Date(),
}: {
  kind: CrewMessageKind
  names?: string[]
  period?: MessagePeriod
  today?: Date
}) {
  const [copied, setCopied] = useState<'yes' | 'by-hand' | null>(null)
  const field = useRef<HTMLTextAreaElement>(null)
  const fieldId = useId()
  const message = crewMessage(kind, period, today)
  // The browser did not let us copy: the words wait already selected, so one "Kopiuj" is enough.
  useEffect(() => {
    if (copied === 'by-hand') field.current?.select()
  }, [copied])

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message)
      setCopied('yes')
    } catch {
      setCopied('by-hand')
    }
  }

  return (
    <div className="grid grid-cols-1 justify-items-start gap-2">
      {names.length > 0 && <p className="m-0">{unseenWords(kind, names)}</p>}
      <Button type="button" variant="secondary" size="normal" onClick={() => void copy()}>
        <Copy aria-hidden="true" size={20} className="shrink-0" />
        Skopiuj wiadomość dla pracowników
      </Button>
      <p role="status" className="m-0 font-semibold empty:hidden">
        {copied === 'yes' && 'Skopiowane. Wklej w SMS-ie albo na grupie.'}
        {copied === 'by-hand' && 'Zaznaczone. Skopiuj tekst i wklej w SMS-ie albo na grupie.'}
      </p>
      {copied && (
        <>
          <label htmlFor={fieldId} className="sr-only">
            Wiadomość dla pracowników
          </label>
          <textarea
            id={fieldId}
            ref={field}
            readOnly
            rows={5}
            value={message}
            onFocus={(event) => event.target.select()}
            className={cn(inputClass, 'max-w-[62ch] resize-none py-2 [field-sizing:content]')}
          />
        </>
      )}
    </div>
  )
}
