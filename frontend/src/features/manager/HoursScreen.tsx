import { ChevronLeft, ChevronRight, Download } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import type { EmployeeHoursOut, HoursReportOut, WeekHoursOut } from '../../api/generated/model'
import { getHoursReportCsvUrl, useHoursReport } from '../../api/generated/reports/reports'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { CardTitle, PageTitle, SectionTitle } from '../../components/ui/heading'
import { EmptyState, ErrorState, Loading, Note } from '../../components/ui/status'
import { TableSheet } from '../../components/ui/table-sheet'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { monthInText, monthName, parseDate, shiftMonth, weekdayIndex } from '../../lib/dates'
import { moneyText } from '../../lib/money'
import { useManager } from './ManagerContext'
import { ChangeHours, HoursReports } from './WorkedHours'

const hours = (value: number) => value.toLocaleString('pl-PL', { maximumFractionDigits: 2 })

type View = 'month' | 'weeks'
const VIEWS: { value: View; label: string }[] = [
  { value: 'month', label: 'Cały miesiąc' },
  { value: 'weeks', label: 'Tygodnie' },
]

/** "4–10.01", or "31.01" when only one day of the week is in the month. */
function weekWords({ start, end }: WeekHoursOut): string {
  const last = parseDate(end)
  const days = start === end ? '' : `${parseDate(start).getDate()}–`
  return `${days}${last.getDate()}.${String(last.getMonth() + 1).padStart(2, '0')}`
}

/** What waits for a decision, and the hours of published shifts in a month: per person, with the pay and the CSV for payroll. */
export function HoursScreen({ today = new Date(), linkedMonth, onMonthChange }: {
  today?: Date
  linkedMonth?: string
  onMonthChange?: (month: string) => void
}) {
  const { companyId, companyName } = useManager()
  const [selectedMonth, setSelectedMonth] = useState(`${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`)
  const month = linkedMonth ?? selectedMonth
  const setMonth = onMonthChange ?? setSelectedMonth
  const report = useHoursReport({ company_id: companyId, month })
  const [view, setView] = useState<View>('month')

  return (
    <div className="grid gap-6">
      <PageTitle>Godziny</PageTitle>
      <HoursReports />
      <ChangeHours />
      <section aria-labelledby="hours-in-month" className="grid gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid gap-1">
            <SectionTitle id="hours-in-month">Godziny w miesiącu</SectionTitle>
            <p className="m-0 max-w-[62ch] text-ink-muted">
              Zmiany z opublikowanych grafików, z zatwierdzonymi nadgodzinami i krótszymi zmianami.
            </p>
          </div>
          <div className="grid gap-1">
            {companyName && <span className="text-sm text-ink-muted">{companyName} · {monthName(month)}</span>}
            <CsvButton url={getHoursReportCsvUrl({ company_id: companyId, month })} />
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="quiet" size="normal" onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Poprzedni miesiąc">
            <ChevronLeft aria-hidden="true" size={24} />
          </Button>
          <CardTitle as="h3" className="min-w-0 flex-1 text-center sm:min-w-48 sm:flex-none">
            {monthName(month)}
          </CardTitle>
          <Button variant="quiet" size="normal" onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Następny miesiąc">
            <ChevronRight aria-hidden="true" size={24} />
          </Button>
        </div>
        {report.isPending ? (
          <Loading>Liczę godziny…</Loading>
        ) : failedToRead(report) ? (
          <ErrorState onRetry={() => void report.refetch()}>
            {errorMessage(report.error, 'Nie udało się policzyć godzin. Spróbuj jeszcze raz.')}
          </ErrorState>
        ) : (
          <HoursOfMonth
            data={report.data.data as HoursReportOut}
            onShowMonth={setMonth}
            today={today}
            view={view}
            onView={setView}
          />
        )}
      </section>
    </div>
  )
}

function CsvButton({ url }: { url: string }) {
  const look = cn(buttonLook({ variant: 'secondary', size: 'normal' }), 'px-5 no-underline')
  return (
    <a href={url} download className={look}>
      <Download aria-hidden="true" size={20} />
      Pobierz plik CSV
    </a>
  )
}

/** One of two tables with the same hours. */
function ViewSwitch({ view, onView }: { view: View; onView: (view: View) => void }) {
  return (
    <div role="group" aria-label="Widok godzin" className="flex flex-wrap gap-2">
      {VIEWS.map(({ value, label }) => (
        <button
          key={value}
          type="button"
          aria-pressed={view === value}
          onClick={() => onView(value)}
          className="choice px-3"
        >
          {label}
        </button>
      ))}
    </div>
  )
}

function HoursOfMonth({
  data,
  onShowMonth,
  today,
  view,
  onView,
}: {
  data: HoursReportOut
  onShowMonth: (month: string) => void
  today: Date
  view: View
  onView: (view: View) => void
}) {
  if (data.rows.length === 0) {
    const latest = data.latest_month && data.latest_month !== data.month ? data.latest_month : null
    return (
      <EmptyState title="W tym miesiącu nie ma opublikowanych zmian">
        <p className="m-0">Godziny pojawią się tutaj, gdy opublikujesz grafik na ten miesiąc.</p>
        {latest && (
          <div>
            <Button variant="secondary" size="normal" onClick={() => onShowMonth(latest)}>
              Pokaż godziny za {monthInText(latest)}
            </Button>
          </div>
        )}
      </EmptyState>
    )
  }
  return (
    <div className="grid gap-3">
      <ViewSwitch view={view} onView={onView} />
      {view === 'weeks' ? <WeeksTable data={data} /> : <MonthTable data={data} today={today} />}
    </div>
  )
}

const NUMBER = 'px-3 py-1 text-right max-sm:px-1.5'

/** The rows of each home location together, in the order of the report (locations, then surnames). */
function byHomeLocation(rows: EmployeeHoursOut[]) {
  const groups: { name: string; rows: EmployeeHoursOut[] }[] = []
  for (const row of rows) {
    if (groups.at(-1)?.name !== row.home_location_name) groups.push({ name: row.home_location_name, rows: [] })
    groups.at(-1)!.rows.push(row)
  }
  return groups
}

/**
 * The table of hours, the same for a month and for its weeks: a row for each person under the heading of their main
 * location, one line high, the headings of the columns and (on a phone) the names always in view.
 * `columns`: what follows "Osoba", `cells` and `total`: the numbers under it.
 */
function HoursTable({
  label,
  data,
  columns,
  cells,
  total,
}: {
  label: string
  data: HoursReportOut
  columns: string[]
  cells: (row: EmployeeHoursOut) => ReactNode
  total: ReactNode
}) {
  const groups = byHomeLocation(data.rows)
  const headed = groups.length > 1 || data.locations.length > 1
  const name = 'sticky left-0 z-10 bg-surface px-3 text-left max-sm:px-2'
  return (
    <TableSheet aria-label={label}>
      <table
        aria-label={label}
        className="w-full border-separate border-spacing-0 [&_td]:border-b [&_td]:border-grid [&_tbody_th]:border-b [&_tbody_th]:border-grid"
      >
        <thead>
          <tr>
            {['Osoba', ...columns].map((column, i) => (
              <th
                key={column}
                scope="col"
                className={cn(
                  'sticky top-0 border-b-2 border-ink bg-surface px-3 py-2 align-bottom',
                  i === 0 ? 'left-0 z-30 text-left max-sm:px-2' : 'z-20 text-right max-sm:px-1.5',
                )}
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        {groups.map((group) => (
          <tbody key={group.name}>
            {headed && (
              <tr>
                <th scope="rowgroup" colSpan={columns.length + 1} className="border-b-2! border-ink! bg-paper p-0 text-left">
                  {/* Stays at the left edge while the numbers scroll sideways. */}
                  <span className="sticky left-0 inline-block px-3 pt-3 pb-1 font-extrabold max-sm:px-2">{group.name}</span>
                </th>
              </tr>
            )}
            {group.rows.map((row) => (
              <tr key={row.employee_id} className="h-(--touch)">
                <th scope="row" className={cn(name, 'py-1 font-semibold')}>
                  <span className="sm:whitespace-nowrap">{row.name}</span>
                  {row.elsewhere && (
                    <span className="block text-sm text-prefer-not">
                      Pracuje też w lokalach, których nie prowadzisz, więc suma jest niepełna.
                    </span>
                  )}
                </th>
                {cells(row)}
              </tr>
            ))}
          </tbody>
        ))}
        <tfoot className="font-semibold [&_:is(td,th)]:border-t-2 [&_:is(td,th)]:border-b-0 [&_:is(td,th)]:border-ink">
          <tr>
            <th scope="row" className={cn(name, 'py-2')}>
              Razem
            </th>
            {total}
          </tr>
        </tfoot>
      </table>
    </TableSheet>
  )
}

/** Each person's hours week by week; the weeks add up to the same month as in the other view. */
function WeeksTable({ data }: { data: HoursReportOut }) {
  const weeks = data.weeks ?? []
  const first = weeks[0]
  const last = weeks.at(-1)
  // Only a month from a Monday to a Sunday has nothing but whole weeks.
  const cut = first && last && (weekdayIndex(parseDate(first.start)) > 0 || weekdayIndex(parseDate(last.end)) < 6)
  return (
    <div className="grid gap-3">
      {cut && <p className="m-0 text-sm text-ink-muted">Tydzień na przełomie miesięcy ma tu tylko dni z tego miesiąca.</p>}
      <HoursTable
        label="Godziny w tygodniach"
        data={data}
        columns={[...weeks.map(weekWords), 'Razem godzin']}
        cells={(row) => (
          <>
            {weeks.map((week, n) => (
              <td key={week.start} className={NUMBER}>
                {row.by_week?.[n] ? hours(row.by_week[n]) : '–'}
              </td>
            ))}
            <td className={cn(NUMBER, 'font-semibold')}>{hours(row.total)}</td>
          </>
        )}
        total={
          <>
            {weeks.map((week) => (
              <td key={week.start} className={NUMBER}>
                {week.hours ? hours(week.hours) : '–'}
              </td>
            ))}
            <td className={NUMBER}>{hours(data.total)}</td>
          </>
        }
      />
    </div>
  )
}

function MonthTable({ data, today }: { data: HoursReportOut; today: Date }) {
  const many = data.locations.length > 1
  // Only when someone worked other hours than the schedule says, so the usual table stays short.
  const other = data.rows.some((row) => (row.longer ?? 0) > 0 || (row.shorter ?? 0) > 0)
  // Only once some shift of the month has a rate (positions in the location settings).
  const pay = data.pay != null
  // The month has not ended: its pay also counts published shifts still ahead.
  const thisMonth = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
  const open = pay && data.month >= thisMonth
  return (
    <div className="grid gap-3">
      {/* What the numbers mean stands before them: under eighty people nobody read it. */}
      {(open || other) && (
        <Note>
          {open && (
            <p className="m-0">
              {data.month === thisMonth
                ? 'Miesiąc jeszcze trwa: wypłata liczy też zmiany, które dopiero będą.'
                : 'Ten miesiąc jeszcze się nie zaczął: wypłata liczy zmiany, które dopiero będą.'}
            </p>
          )}
          {other && (
            <p className="m-0">
              Nadgodziny to tu godziny ponad grafik, nie nadgodziny z Kodeksu pracy. Do wypłaty sprawdź normy czasu pracy.
            </p>
          )}
        </Note>
      )}
      {!pay && (
        <p className="m-0 text-sm text-ink-muted">
          Wpisz stawki w ustawieniach lokalu, przy stanowiskach, a zobaczysz tu wypłaty.
        </p>
      )}
      <HoursTable
        label="Godziny w całym miesiącu"
        data={data}
        columns={[
          'Zmiany',
          ...(many ? data.locations.map((l) => l.name) : []),
          ...(other ? ['Nadgodziny', 'Krócej'] : []),
          'Razem godzin',
          ...(pay ? ['Wypłata brutto'] : []),
        ]}
        cells={(row) => {
          const by = new Map(row.by_location.map((h) => [h.location_id, h.hours]))
          return (
            <>
              <td className={NUMBER}>{row.shifts}</td>
              {many &&
                data.locations.map((l) => (
                  <td key={l.id} className={NUMBER}>
                    {by.has(l.id) ? hours(by.get(l.id)!) : '–'}
                  </td>
                ))}
              {other && (
                <>
                  <td className={NUMBER}>{row.longer ? `+${hours(row.longer)}` : '–'}</td>
                  <td className={NUMBER}>{row.shorter ? `−${hours(row.shorter)}` : '–'}</td>
                </>
              )}
              <td className={cn(NUMBER, 'font-semibold')}>{hours(row.total)}</td>
              {pay && (
                <td className={NUMBER}>
                  <span className="font-semibold whitespace-nowrap">{row.pay != null ? moneyText(row.pay) : '–'}</span>
                  {(row.unpriced_hours ?? 0) > 0 && (
                    <span className="block text-sm whitespace-nowrap text-prefer-not">{`${hours(row.unpriced_hours ?? 0)} h bez stawki`}</span>
                  )}
                  {row.elsewhere && row.pay != null && (
                    <span className="block text-sm whitespace-nowrap text-prefer-not">bez innych lokali</span>
                  )}
                </td>
              )}
            </>
          )
        }}
        total={
          <>
            {/* Only the last columns are added up. */}
            <td colSpan={1 + (many ? data.locations.length : 0) + (other ? 2 : 0)} />
            <td className={NUMBER}>{hours(data.total)}</td>
            {pay && (
              <td className={cn(NUMBER, 'whitespace-nowrap')}>
                {moneyText(data.pay ?? 0)}
                {(data.supplements_pay ?? 0) > 0 && (
                  <span className="block text-sm font-normal">{`w tym dodatki ${moneyText(data.supplements_pay ?? 0)}`}</span>
                )}
              </td>
            )}
          </>
        }
      />
    </div>
  )
}
