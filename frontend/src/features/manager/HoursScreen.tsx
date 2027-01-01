import { ChevronLeft, ChevronRight, Download } from 'lucide-react'
import { useState } from 'react'

import type { EmployeeHoursOut, HoursReportOut, WeekHoursOut } from '../../api/generated/model'
import { getHoursReportCsvUrl, useHoursReport } from '../../api/generated/reports/reports'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { EmptyState, ErrorState, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead } from '../../lib/api-error'
import { monthInText, monthName, parseDate, shiftMonth, weekdayIndex } from '../../lib/dates'
import { moneyText } from '../../lib/money'
import { useManager } from './ManagerContext'
import { ChangeHours, HoursReports } from './WorkedHours'
import { cn } from '../../lib/cn'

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

/** Hours of published shifts in a month, per person and location, with the pay, and the CSV for payroll. */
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
      <HoursReports />
      <ChangeHours />
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid gap-1">
          <h1 className="m-0 text-2xl font-extrabold">Godziny w miesiącu</h1>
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
          <ChevronLeft aria-hidden="true" size={22} />
        </Button>
        <h2 className="m-0 min-w-48 text-center text-xl font-extrabold">{monthName(month)}</h2>
        <Button variant="quiet" size="normal" onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Następny miesiąc">
          <ChevronRight aria-hidden="true" size={22} />
        </Button>
      </div>
      {report.isPending ? (
        <Loading>Liczę godziny…</Loading>
      ) : failedToRead(report) ? (
        <ErrorState onRetry={() => void report.refetch()}>
          {errorMessage(report.error, 'Nie udało się policzyć godzin. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : (
        <HoursTable
          data={report.data.data as HoursReportOut}
          onShowMonth={setMonth}
          today={today}
          view={view}
          onView={setView}
        />
      )}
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
          className={cn(
            'choice relative min-h-(--touch) cursor-pointer rounded-md border-2 px-3 font-semibold',
            view === value ? 'border-accent bg-accent-soft text-accent' : 'border-control bg-surface hover:bg-accent-soft',
          )}
        >
          {label}
        </button>
      ))}
    </div>
  )
}

function HoursTable({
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

/** Whose hours the row has, and whether some of them are missing. */
function PersonCell({ row }: { row: EmployeeHoursOut }) {
  return (
    <td className="px-3 py-2">
      <span className="font-semibold">{row.name}</span>
      <span className="block text-sm text-ink-muted">{row.home_location_name}</span>
      {row.elsewhere && (
        <span className="block text-sm font-semibold text-prefer-not">
          Pracuje też w lokalach, których nie prowadzisz, więc suma jest niepełna.
        </span>
      )}
    </td>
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
    <div className="grid gap-2">
      <div className="overflow-x-auto rounded-md border border-line bg-surface">
        <table
          aria-label="Godziny w tygodniach"
          // On a phone the weeks scroll sideways under the names, which stay in view.
          className="w-full border-collapse text-left max-sm:[&_:is(td,th)]:px-1.5 max-sm:[&_tr>:first-child]:sticky max-sm:[&_tr>:first-child]:left-0 max-sm:[&_tr>:first-child]:bg-surface"
        >
          <thead>
            <tr className="border-b-2 border-ink">
              <th className="px-3 py-2">Osoba</th>
              {weeks.map((week) => (
                <th key={week.start} className="px-3 py-2 text-right whitespace-nowrap">
                  {weekWords(week)}
                </th>
              ))}
              <th className="px-3 py-2 text-right">Razem godzin</th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => (
              <tr key={row.employee_id} className="border-b border-grid">
                <PersonCell row={row} />
                {weeks.map((week, n) => (
                  <td key={week.start} className="px-3 py-2 text-right tabular-nums">
                    {row.by_week?.[n] ? hours(row.by_week[n]) : '–'}
                  </td>
                ))}
                <td className="px-3 py-2 text-right font-semibold tabular-nums">{hours(row.total)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-ink font-extrabold">
              <td className="px-3 py-2">Razem</td>
              {weeks.map((week) => (
                <td key={week.start} className="px-3 py-2 text-right tabular-nums">
                  {week.hours ? hours(week.hours) : '–'}
                </td>
              ))}
              <td className="px-3 py-2 text-right tabular-nums">{hours(data.total)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      {cut && <p className="m-0 text-sm text-ink-muted">Tydzień na przełomie miesięcy ma tu tylko dni z tego miesiąca.</p>}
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
    <div className="grid gap-2">
      <div className="overflow-x-auto rounded-md border border-line bg-surface">
        <table className="w-full border-collapse text-left">
          {(other || open) && (
            <caption className="caption-bottom px-3 py-2 text-left text-sm text-ink-muted">
              {open &&
                (data.month === thisMonth
                  ? 'Miesiąc jeszcze trwa: wypłata liczy też zmiany, które dopiero będą. '
                  : 'Ten miesiąc jeszcze się nie zaczął: wypłata liczy zmiany, które dopiero będą. ')}
              {other &&
                'Nadgodziny to tu godziny ponad grafik, nie nadgodziny z Kodeksu pracy. Do wypłaty sprawdź normy czasu pracy.'}
            </caption>
          )}
          <thead>
            <tr className="border-b-2 border-ink">
              <th className="px-3 py-2">Osoba</th>
              <th className="px-3 py-2 text-right">Zmiany</th>
              {many && data.locations.map((l) => <th key={l.id} className="px-3 py-2 text-right">{l.name}</th>)}
              {other && (
                <>
                  <th className="px-3 py-2 text-right">Nadgodziny</th>
                  <th className="px-3 py-2 text-right">Krócej</th>
                </>
              )}
              <th className="px-3 py-2 text-right">Razem godzin</th>
              {pay && <th className="px-3 py-2 text-right">Wypłata brutto</th>}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((row) => {
              const by = new Map(row.by_location.map((h) => [h.location_id, h.hours]))
              return (
                <tr key={row.employee_id} className="border-b border-grid">
                  <PersonCell row={row} />
                  <td className="px-3 py-2 text-right tabular-nums">{row.shifts}</td>
                  {many &&
                    data.locations.map((l) => (
                      <td key={l.id} className="px-3 py-2 text-right tabular-nums">
                        {by.has(l.id) ? hours(by.get(l.id)!) : '–'}
                      </td>
                    ))}
                  {other && (
                    <>
                      <td className="px-3 py-2 text-right tabular-nums">{row.longer ? `+${hours(row.longer)}` : '–'}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{row.shorter ? `−${hours(row.shorter)}` : '–'}</td>
                    </>
                  )}
                  <td className="px-3 py-2 text-right font-semibold tabular-nums">{hours(row.total)}</td>
                  {pay && (
                    <td className="px-3 py-2 text-right tabular-nums">
                      <span className="whitespace-nowrap font-semibold">{row.pay != null ? moneyText(row.pay) : '–'}</span>
                      {(row.unpriced_hours ?? 0) > 0 && (
                        <span className="block text-sm whitespace-nowrap text-prefer-not">{`${hours(row.unpriced_hours ?? 0)} h bez stawki`}</span>
                      )}
                      {row.elsewhere && row.pay != null && (
                        <span className="block text-sm whitespace-nowrap text-prefer-not">bez innych lokali</span>
                      )}
                    </td>
                  )}
                </tr>
              )
            })}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-ink">
              <td
                className="px-3 py-2 font-extrabold"
                colSpan={2 + (many ? data.locations.length : 0) + (other ? 2 : 0)}
              >
                Razem
              </td>
              <td className="px-3 py-2 text-right font-extrabold tabular-nums">{hours(data.total)}</td>
              {pay && (
                <td className="px-3 py-2 text-right whitespace-nowrap tabular-nums">
                  <span className="font-extrabold">{moneyText(data.pay ?? 0)}</span>
                  {(data.supplements_pay ?? 0) > 0 && (
                    <span className="block text-sm">{`w tym dodatki ${moneyText(data.supplements_pay ?? 0)}`}</span>
                  )}
                </td>
              )}
            </tr>
          </tfoot>
        </table>
      </div>
      {!pay && (
        <p className="m-0 text-sm text-ink-muted">
          Wpisz stawki w ustawieniach lokalu, przy stanowiskach, a zobaczysz tu wypłaty.
        </p>
      )}
    </div>
  )
}
