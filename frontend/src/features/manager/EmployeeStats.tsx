import { ChartColumn } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import type { EmployeeOut, PersonStatsOut, WeekHoursOut } from '../../api/generated/model'
import { useEmployeeStats } from '../../api/generated/reports/reports'
import { Card } from '../../components/ui/card'
import { CardTitle } from '../../components/ui/heading'
import { Sheet } from '../../components/ui/sheet'
import { EmptyState, ErrorState, Loading, Note } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { fullDate, parseDate, shortTime, WEEKDAYS_LONG } from '../../lib/dates'
import { moneyText } from '../../lib/money'
import { countWords, shifts, shortDay } from './words'

const SHOWN_POSITIONS = 5

// The unit never goes to the next line without its number.
const hours = (value: number, digits = 2) =>
  `${value.toLocaleString('pl-PL', { maximumFractionDigits: digits })}\u00a0godz.`

/**
 * The name in a row of people, which opens the person's statistics. The whole row is the button: `after:` covers the
 * nearest `relative` element (the row), and that cover gets the blue frame. What else can be tapped in the row stands
 * above it (`relative z-10`).
 */
export function StatsButton({ name, onClick }: { name: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={`Statystyki: ${name}`}
      className={cn(
        'inline-flex cursor-pointer items-center gap-2 text-left font-semibold outline-none',
        "after:absolute after:inset-0 after:rounded-[inherit] after:content-['']",
        'after:-outline-offset-2 after:outline-accent hover:after:outline-2 focus-visible:after:outline-3 active:after:outline-3',
      )}
    >
      {name}
      <ChartColumn aria-hidden="true" size={20} className="shrink-0 text-accent" />
    </button>
  )
}

/** The window with one person's last 90 days: hours, cost, positions, weeks and a few facts. */
export function EmployeeStatsSheet({ employee, onClose }: { employee: EmployeeOut | null; onClose: () => void }) {
  return (
    <Sheet
      open={employee !== null}
      onOpenChange={(open) => !open && onClose()}
      title={employee ? `${employee.first_name} ${employee.last_name}`.trim() || 'Bez imienia' : ''}
      description="Zakończone zmiany z ostatnich 90 dni"
    >
      {employee && <EmployeeStats employeeId={employee.id} />}
    </Sheet>
  )
}

function EmployeeStats({ employeeId }: { employeeId: string }) {
  const query = useEmployeeStats(employeeId)
  if (query.isPending) return <Loading>Liczę statystyki…</Loading>
  if (failedToRead(query)) {
    return (
      <ErrorState onRetry={() => void query.refetch()}>
        {errorMessage(query.error, 'Nie udało się policzyć statystyk. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const stats = query.data.data as PersonStatsOut
  return (
    <div className="grid gap-5">
      {stats.elsewhere && <Note tone="warn">Pracuje też w lokalach, których nie prowadzisz, więc liczby są niepełne.</Note>}
      {stats.shifts === 0 ? (
        <EmptyState title="Nie ma zakończonych zmian z tych dni">
          <p className="m-0">Statystyki pojawią się po najbliższej zmianie z opublikowanego grafiku.</p>
        </EmptyState>
      ) : (
        <>
          <Totals stats={stats} />
          <Positions stats={stats} />
          <Weeks weeks={stats.weeks} />
        </>
      )}
      <Facts stats={stats} />
    </div>
  )
}

function Total({ label, value, children }: { label: string; value: string; children: ReactNode }) {
  return (
    <Card className="grid content-start gap-0.5 p-3">
      <span className="text-sm text-ink-muted">{label}</span>
      <span className="text-xl font-extrabold">{value}</span>
      <span className="text-sm text-ink-muted">{children}</span>
    </Card>
  )
}

function Totals({ stats }: { stats: PersonStatsOut }) {
  return (
    <div className="grid gap-2">
      <div className="grid grid-cols-2 gap-3 max-[359px]:grid-cols-1">
        <Total label="Przepracowane" value={hours(stats.hours)}>
          {shifts(stats.shifts)}, średnio {hours(stats.hours / stats.shifts, 1)}
        </Total>
        {stats.pay == null ? (
          <Total label="Koszt brutto" value="Brak stawki">
            Wpisz ją w ustawieniach lokalu, przy stanowisku.
          </Total>
        ) : (
          <Total label="Koszt brutto" value={moneyText(stats.pay)}>
            {stats.pay_per_hour != null && `średnio ${moneyText(stats.pay_per_hour)} za godzinę`}
            {stats.unpriced_hours > 0 && (
              <span className="block text-prefer-not">{`${hours(stats.unpriced_hours)} bez stawki, poza tą kwotą`}</span>
            )}
          </Total>
        )}
      </div>
      {stats.pay != null && (
        <p className="m-0 text-sm text-ink-muted">
          Godziny razy stawka
          {(stats.supplements_pay ?? 0) > 0 && `, w tym dodatki ${moneyText(stats.supplements_pay ?? 0)}`}. Bez składek
          pracodawcy.
        </p>
      )}
    </div>
  )
}

function Positions({ stats }: { stats: PersonStatsOut }) {
  const rest = stats.positions.length - SHOWN_POSITIONS
  return (
    <section className="grid gap-2">
      <CardTitle as="h3">Najczęstsze stanowiska</CardTitle>
      <ul className="m-0 grid list-none gap-2.5 p-0">
        {stats.positions.slice(0, SHOWN_POSITIONS).map((position) => {
          const share = (100 * position.hours) / stats.hours
          return (
            <li key={position.name} className="grid gap-1">
              <span className="flex items-baseline justify-between gap-3">
                <span className="min-w-0 font-semibold break-words">{position.name}</span>
                <span className="shrink-0 text-sm text-ink-muted">
                  {hours(position.hours)} <b className="text-base text-ink">{Math.round(share)}%</b>
                </span>
              </span>
              <span aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-paper-deep">
                <span className="block h-full rounded-full bg-ink-muted" style={{ width: `${share}%` }} />
              </span>
            </li>
          )
        })}
      </ul>
      {rest > 0 && (
        <p className="m-0 text-sm text-ink-muted">
          I jeszcze {countWords(rest, ['stanowisko', 'stanowiska', 'stanowisk'])}.
        </p>
      )}
    </section>
  )
}

const shortDate = (iso: string) => `${Number(iso.slice(8))}.${iso.slice(5, 7)}`
const weekDays = ({ start, end }: WeekHoursOut) => (start === end ? shortDate(start) : `${shortDate(start)}–${shortDate(end)}`)

/** A column per week. The one under the pointer or the finger is read out above; a screen reader gets a table. */
function Weeks({ weeks }: { weeks: WeekHoursOut[] }) {
  const most = weeks.reduce((best, week) => (week.hours > best.hours ? week : best))
  const [picked, setPicked] = useState<WeekHoursOut | null>(null)
  const shown = picked ?? most
  return (
    <section className="grid gap-2">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <CardTitle as="h3">Tydzień po tygodniu</CardTitle>
        <span aria-hidden="true" className="text-sm text-ink-muted">
          {picked ? '' : 'Najwięcej: '}
          {weekDays(shown)}, <b className="text-ink">{hours(shown.hours)}</b>
        </span>
      </div>
      <div aria-hidden="true" className="grid gap-1">
        <div className="flex h-20 border-b border-control" onPointerLeave={() => setPicked(null)}>
          {weeks.map((week) => (
            <span
              key={week.start}
              data-week={week.start}
              // The whole column of the chart answers the pointer, not only the bar.
              onPointerEnter={() => setPicked(week)}
              onPointerDown={() => setPicked(week)}
              className="flex h-full flex-1 items-end justify-center px-px"
            >
              <span
                className={cn(
                  'w-full max-w-6 rounded-t-sm',
                  week.start === shown.start ? 'bg-ink' : 'bg-ink-muted/60',
                )}
                style={{ height: `${(100 * week.hours) / most.hours}%` }}
              />
            </span>
          ))}
        </div>
        <div className="flex justify-between text-xs text-ink-muted">
          <span>{shortDate(weeks[0].start)}</span>
          <span>{shortDate(weeks[weeks.length - 1].end)}</span>
        </div>
      </div>
      <table className="sr-only">
        <caption>Godziny w kolejnych tygodniach</caption>
        <tbody>
          {weeks.map((week) => (
            <tr key={week.start}>
              <th scope="row">{weekDays(week)}</th>
              <td>{hours(week.hours)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

/** "piątek", "piątek i sobota", with how many shifts; null when no day stands out. */
function busiestDay(byWeekday: number[]): Fact | null {
  const most = Math.max(...byWeekday)
  const days = WEEKDAYS_LONG.filter((_, n) => byWeekday[n] === most)
  if (most < 2 || days.length > 2) return null
  return { value: days.join(' i '), detail: `${days.length > 1 ? 'po ' : ''}${shifts(most)}` }
}

type Fact = { value: string; detail?: string }

function Facts({ stats }: { stats: PersonStatsOut }) {
  const { usual_hours: usual, companion, next_shift: next, first_day: first } = stats
  const handed = [
    stats.given_away > 0 && `oddane: ${stats.given_away}`,
    stats.taken_over > 0 && `wzięte: ${stats.taken_over}`,
  ].filter(Boolean)
  const facts: [string, Fact | null | false][] = [
    ['Najczęstszy dzień', busiestDay(stats.by_weekday)],
    [
      'Najczęstsze godziny',
      usual && { value: `${shortTime(usual.start_time)}–${shortTime(usual.end_time)}`, detail: shifts(usual.shifts) },
    ],
    ['Najczęściej na zmianie z', companion && { value: companion.name, detail: shifts(companion.shifts) }],
    ['Weekendy w pracy', stats.shifts > 0 && stats.weekends > 0 && { value: `${stats.weekends_worked} z ${stats.weekends}` }],
    [
      'Najwięcej dni z rzędu',
      stats.longest_streak > 1 && { value: countWords(stats.longest_streak, ['dzień', 'dni', 'dni']) },
    ],
    ['Dłużej niż w grafiku', stats.longer > 0 && { value: `+${hours(stats.longer)}` }],
    ['Krócej niż w grafiku', stats.shorter > 0 && { value: `−${hours(stats.shorter)}` }],
    ['Oddawanie zmian', handed.length > 0 && { value: handed.join(', ') }],
    [
      'Od początku',
      first != null &&
        first < stats.date_from && {
          value: hours(stats.all_hours),
          detail: `${shifts(stats.all_shifts)} od ${fullDate(parseDate(first))}`,
        },
    ],
    [
      'Najbliższa zmiana',
      next && { value: shortDay(next.date), detail: `${shortTime(next.start_time)}–${shortTime(next.end_time)}` },
    ],
  ]
  if (!facts.some(([, fact]) => fact)) return null
  return (
    <section className="grid gap-2">
      <CardTitle as="h3">Ciekawostki</CardTitle>
      <Card as="dl" className="grid px-3 py-0">
        {facts.map(
          ([label, fact]) =>
            fact && (
              <div key={label} className="flex items-baseline justify-between gap-4 border-b border-grid py-2 last:border-b-0">
                <dt className="text-ink-muted">{label}</dt>
                {/* Each part stays in one piece, so a narrow phone breaks the line between them. */}
                <dd className="m-0 text-right">
                  <span className="inline-block font-semibold">{fact.value}</span>
                  {fact.detail && (
                    <>
                      {' '}
                      <span className="inline-block text-sm text-ink-muted">{fact.detail}</span>
                    </>
                  )}
                </dd>
              </div>
            ),
        )}
      </Card>
    </section>
  )
}
