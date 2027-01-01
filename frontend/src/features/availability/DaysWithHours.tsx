import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { Disclosure } from '../../components/ui/disclosure'
import { CardTitle } from '../../components/ui/heading'
import { dayTitle, parseDate } from '../../lib/dates'
import { describeMark, hasHours, markOf, type Marks } from './marks'

/** One stroke can put hours on a whole month: a longer list folds, so it does not push the rest of the screen away. */
const SHOWN_AT_ONCE = 4

/** Days marked with hours, written out, so the hours can be read and changed without hunting in the grid. */
export function DaysWithHours({
  marks,
  dates,
  locked,
  editable,
  onOpen,
}: {
  marks: Marks
  dates: string[]
  locked: Set<string>
  editable: boolean
  onOpen: (date: string) => void
}) {
  const withHours = dates.filter((date) => hasHours(markOf(marks, date)))
  if (withHours.length === 0) return null
  const list = (
    <Card as="ul" kind="list" className="grid">
      {withHours.map((date) => (
        <li key={date} className="flex items-center justify-between gap-3 border-t border-grid px-3.5 py-1.5 first:border-t-0">
          <span className="min-w-0">
            <span className="font-semibold">{dayTitle(parseDate(date))}</span>
            <span className="block text-sm text-ink-muted">{describeMark(markOf(marks, date))}</span>
          </span>
          {editable && !locked.has(date) && (
            <Button variant="quiet" size="normal" className="px-2" onClick={() => onOpen(date)}>
              Zmień
            </Button>
          )}
        </li>
      ))}
    </Card>
  )
  if (withHours.length > SHOWN_AT_ONCE) {
    return <Disclosure summary={`Dni z godzinami (${withHours.length})`}>{list}</Disclosure>
  }
  return (
    <section aria-labelledby="hours-days" className="grid gap-2">
      <CardTitle id="hours-days">
        Dni z godzinami
      </CardTitle>
      {list}
    </section>
  )
}
