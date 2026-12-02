import { ChevronLeft, ChevronRight, Download } from 'lucide-react'
import { useState } from 'react'

import type { HoursReportOut } from '../../api/generated/model'
import { getHoursReportCsvUrl, useHoursReport } from '../../api/generated/reports/reports'
import { Button } from '../../components/ui/button'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { monthInText, monthName, shiftMonth } from '../../lib/dates'
import { moneyText } from '../../lib/money'
import { shareFile } from '../../native/download'
import { isNativeApp } from '../../native/platform'
import { useManager } from './ManagerContext'
import { ChangeHours, HoursReports } from './WorkedHours'

const hours = (value: number) => value.toLocaleString('pl-PL', { maximumFractionDigits: 2 })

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
          <CsvButton url={getHoursReportCsvUrl({ company_id: companyId, month })} fileName={`godziny-${month}.csv`} />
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
      ) : report.isError ? (
        <ErrorState onRetry={() => void report.refetch()}>
          {errorMessage(report.error, 'Nie udało się policzyć godzin. Spróbuj jeszcze raz.')}
        </ErrorState>
      ) : (
        <HoursTable data={report.data.data as HoursReportOut} onShowMonth={setMonth} today={today} />
      )}
    </div>
  )
}

/** The file for payroll: a download link in a browser, the share sheet in the phone apps (`native/download.ts`). */
function CsvButton({ url, fileName }: { url: string; fileName: string }) {
  const [state, setState] = useState<'idle' | 'busy' | 'failed'>('idle')
  const look =
    'inline-flex min-h-(--touch) items-center gap-2 rounded-md border-2 border-accent bg-surface px-5 font-semibold text-accent hover:bg-accent-soft'
  if (!isNativeApp()) {
    return (
      <a href={url} download className={look}>
        <Download aria-hidden="true" size={20} />
        Pobierz plik CSV
      </a>
    )
  }
  return (
    <div className="grid gap-1">
      <button
        type="button"
        className={`${look} cursor-pointer`}
        disabled={state === 'busy'}
        onClick={() => {
          setState('busy')
          shareFile(url, fileName).then(
            () => setState('idle'),
            () => setState('failed'),
          )
        }}
      >
        <Download aria-hidden="true" size={20} />
        {state === 'busy' ? 'Przygotowuję plik…' : 'Zapisz plik CSV'}
      </button>
      {state === 'failed' && <InlineError>{NETWORK_PROBLEM}</InlineError>}
    </div>
  )
}

function HoursTable({
  data,
  onShowMonth,
  today,
}: {
  data: HoursReportOut
  onShowMonth: (month: string) => void
  today: Date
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
  const many = data.locations.length > 1
  // Only when someone worked other hours than the schedule says, so the usual table stays short.
  const other = data.rows.some((row) => (row.longer ?? 0) > 0 || (row.shorter ?? 0) > 0)
  // Only once some shift of the month has a rate (positions in the location settings).
  const pay = data.pay != null
  // The month has not ended: its pay also counts published shifts still ahead.
  const open = pay && data.month >= `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`
  return (
    <div className="grid gap-2">
      <div className="overflow-x-auto rounded-md border border-line bg-surface">
        <table className="w-full border-collapse text-left">
          {(other || open) && (
            <caption className="caption-bottom px-3 py-2 text-left text-sm text-ink-muted">
              {open && 'Miesiąc jeszcze trwa: wypłata liczy też zmiany, które dopiero będą. '}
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
                  <td className="px-3 py-2">
                    <span className="font-semibold">{row.name}</span>
                    <span className="block text-sm text-ink-muted">{row.home_location_name}</span>
                    {row.elsewhere && (
                      <span className="block text-sm font-semibold text-prefer-not">
                        Pracuje też w lokalach, których nie prowadzisz, więc suma jest niepełna.
                      </span>
                    )}
                  </td>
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
