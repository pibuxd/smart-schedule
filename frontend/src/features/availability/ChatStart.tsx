import { Banknote, CalendarOff, CalendarSearch, CalendarX, Palmtree, Sunrise } from 'lucide-react'

import { HELPER_BUTTON } from '../../components/ui/button-look'
import { SectionTitle } from '../../components/ui/heading'

/** Example messages: the words on the button, and what it writes in the field (the person ends the sentence). */
const STARTERS = [
  { icon: CalendarSearch, title: 'Kiedy mam następną zmianę?', text: 'Kiedy mam następną zmianę?' },
  { icon: CalendarX, title: 'Oddaj moją zmianę', text: 'Oddaj moją zmianę w ' },
  { icon: CalendarOff, title: 'Nie mogę w dniu…', text: 'Nie mogę w dniu ' },
  { icon: Palmtree, title: 'Poproś o urlop', text: 'Chcę urlop od ' },
  { icon: Sunrise, title: 'Wolę pracować rano', text: 'Wolę pracować rano.' },
  { icon: Banknote, title: 'Ile zarobię w tym miesiącu?', text: 'Ile zarobię w tym miesiącu?' },
]

/** The employee's chat before the first message. Without the assistant a message is only a request to the manager. */
export function ChatStart({
  assistantReads,
  onStart,
}: {
  assistantReads: boolean
  /** Writes an example in the field; nothing is sent by itself. */
  onStart: (text: string) => void
}) {
  return (
    <div className="grid gap-4 py-4">
      <div>
        <SectionTitle as="h3">
          {assistantReads ? 'W czym mogę pomóc?' : 'Co warto uwzględnić w Twoim grafiku?'}
        </SectionTitle>
        <p className="mt-2 mb-0 text-sm text-ink-muted">
          {assistantReads
            ? 'Zapytaj albo napisz prośbę. Prośby zapiszę w „Twoich prośbach”.'
            : 'Na przykład: „W piątki wolę pracować rano”. Prośba trafi do „Twoich próśb” i do kierownika.'}
        </p>
      </div>
      {assistantReads && (
        <div className="flex flex-wrap gap-x-2 gap-y-2.5">
          {STARTERS.map(({ icon: Icon, title, text }) => (
            <button key={title} type="button" className={HELPER_BUTTON} onClick={() => onStart(text)}>
              <Icon size={16} className="shrink-0 text-accent" aria-hidden="true" />
              {title}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
