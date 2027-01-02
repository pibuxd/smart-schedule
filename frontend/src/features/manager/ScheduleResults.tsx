import { AlertTriangle, ArrowUp } from 'lucide-react'
import { Fragment, type ReactNode } from 'react'

import type { RuleResultOut, UnmetRequestOut, VersionOut } from '../../api/generated/model'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { Disclosure } from '../../components/ui/disclosure'
import { Section } from '../../components/ui/field'
import { CardTitle, SectionTitle } from '../../components/ui/heading'
import { Note } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { cn } from '../../lib/cn'
import { percent } from './schedule-grid'
import type { Lead } from './schedule-leading'
import { rulesWords, unmetRequests } from './verdict'
import { countWords, people } from './words'

/** The lists under the schedule, for the keys of the card above it (`openFold`). */
export const RULES_LIST = 'zasady-grafiku'
export const ORDERS_LIST = 'polecenia-grafiku'
export const REQUESTS_LIST = 'prosby-grafiku'

/** Leads to shifts in the grid; the button is where "Wróć do listy" comes back to. */
type Show = (lead: Lead, from: HTMLElement) => void

/** A row of a list: its sentence, and "Pokaż" when it is about shifts on the screen. */
function LeadRow({ shiftIds, lead, onShow, children }: { shiftIds: string[]; lead: string; onShow: Show; children: ReactNode }) {
  return (
    <li className="flex items-start justify-between gap-3 border-t border-grid py-2 first:border-t-0">
      <span className="min-w-0 flex-1 pt-1.5">{children}</span>
      {shiftIds.length > 0 && (
        <button
          type="button"
          onClick={(event) => onShow({ shiftIds, text: lead }, event.currentTarget)}
          aria-label={`Pokaż w grafiku: ${lead}`}
          className={cn(SMALL_BUTTON, 'mb-[3px] gap-1')}
        >
          Pokaż
          <ArrowUp aria-hidden="true" size={16} />
        </button>
      )}
    </li>
  )
}

const hoursOrDash = (hours: number | null) => (hours === null ? '–' : String(hours).replace('.', ','))

const JOB_TO: Record<number, string> = { 100: 'pełnego etatu', 75: '3/4 etatu', 50: '1/2 etatu' }

const sumOf = (numbers: number[]) => Math.round(numbers.reduce((sum, n) => sum + n, 0) * 100) / 100

/** Each person's hours in this schedule and altogether; who has fewer than their job or target asks for is marked. */
export function PeopleHours({ data }: { data: VersionOut }) {
  // Two columns only when they differ: somebody works in other locations too, or has had their hours changed.
  const apart = data.employees.some((e) => (e.hours_total ?? 0) !== e.hours)
  const underJob = data.employees.filter((e) => e.job_fte && (e.hours_missing ?? 0) > 0).length
  return (
    <Section
      title="Godziny osób w tym grafiku"
      description={
        'Godziny są z tego grafiku. „Suma” dolicza opublikowane grafiki innych lokali w tych samych dniach i późniejsze ' +
        'zmiany (np. nadgodziny); widać ją, gdy jest co doliczyć. Cel i maksimum są na dni tego grafiku. Etat to ' +
        '8 godzin za każdy dzień od poniedziałku do piątku, minus 8 za każde święto poza niedzielą (Kodeks pracy, ' +
        'art. 130). Urlop i zwolnienie lekarskie zmniejszają te godziny, ale aplikacja ich nie odejmuje. Jeśli okres ' +
        'rozliczeniowy jest dłuższy niż ten grafik, brakujące godziny można zaplanować później w tym okresie.'
      }
    >
      {underJob > 0 && (
        <Note tone="warn" icon={AlertTriangle}>
          Mniej godzin, niż wynosi etat: {people(underJob)}. Urlopy i zwolnienia odejmij samodzielnie.
        </Note>
      )}
      <Card kind="list" className="overflow-x-auto">
        <table
          aria-label="Godziny osób w tym grafiku"
          className="w-full border-collapse text-left max-sm:[&_:is(td,th)]:px-1.5 max-sm:[&_thead_th]:text-sm"
        >
          <thead>
            <tr className="border-b-2 border-ink">
              <th className="px-3 py-2">Osoba</th>
              <th className="px-3 py-2 text-right">Zmiany</th>
              <th className="px-3 py-2 text-right">Godziny</th>
              {apart && <th className="px-3 py-2 text-right">Suma</th>}
              <th className="px-3 py-2 text-right">Cel / maks.</th>
            </tr>
          </thead>
          <tbody>
            {data.employees.map((e) => {
              const elsewhere = e.hours_elsewhere ?? 0
              const total = e.hours_total ?? 0
              const missing = e.hours_missing ?? 0
              const over = e.max_hours !== null && total > e.max_hours
              return (
                <Fragment key={e.id}>
                  <tr className={cn(missing === 0 && 'border-b border-grid')}>
                    <td className="px-3 py-2">
                      {e.name}
                      {e.home_location_name && (
                        <span className="block text-sm text-ink-muted">lokal główny: {e.home_location_name}</span>
                      )}
                      {!e.active && <span className="block text-sm text-ink-muted">wyłączony z grafiku</span>}
                    </td>
                    <td className="px-3 py-2 text-right">{e.shifts}</td>
                    {apart && (
                      <td className="px-3 py-2 text-right">
                        {hoursOrDash(e.hours)}
                        {elsewhere > 0 && (
                          <span className="block text-sm text-ink-muted">+{hoursOrDash(elsewhere)} w innych lokalach</span>
                        )}
                      </td>
                    )}
                    <td className={cn('px-3 py-2 text-right font-semibold', over && 'text-cannot')}>
                      {hoursOrDash(total)}
                      {over && <span className="block text-sm">ponad maks.</span>}
                    </td>
                    <td className="px-3 py-2 text-right whitespace-nowrap text-ink-muted">
                      {hoursOrDash(e.target_hours)} / {hoursOrDash(e.max_hours)}
                    </td>
                  </tr>
                  {/* In a row of its own: beside the numbers, a phone broke it into five lines. */}
                  {missing > 0 && (
                    <tr className="border-b border-grid">
                      <td colSpan={apart ? 5 : 4} className="px-3 pb-2">
                        <Tag tone={e.job_fte ? 'problem' : 'wait'}>
                          <AlertTriangle aria-hidden="true" size={16} className="shrink-0" />
                          <span className="sr-only">{e.name}: </span>
                          brakuje {hoursOrDash(missing)} godz. do {e.job_fte ? JOB_TO[e.job_fte] : 'celu'}
                        </Tag>
                      </td>
                    </tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-ink font-semibold">
              <th scope="row" className="px-3 py-2">
                Razem
              </th>
              <td className="px-3 py-2 text-right">{sumOf(data.employees.map((e) => e.shifts))}</td>
              {apart && (
                <td className="px-3 py-2 text-right">{hoursOrDash(sumOf(data.employees.map((e) => e.hours)))}</td>
              )}
              <td className="px-3 py-2 text-right">
                {hoursOrDash(sumOf(data.employees.map((e) => e.hours_total ?? 0)))}
              </td>
              <td />
            </tr>
          </tfoot>
        </table>
      </Card>
    </Section>
  )
}

/** So many breaches of a rule stay in view; the rest unfolds. */
const BREACHES_SHOWN = 8

function RuleBreaches({ rule, onShow }: { rule: RuleResultOut; onShow: Show }) {
  // A server from before `breaches` sends only a few sentences.
  const breaches = rule.breaches?.length ? rule.breaches : rule.examples.map((text) => ({ text, shift_ids: [] }))
  const rows = (list: typeof breaches) => (
    <ul className="m-0 grid list-none p-0 pl-3 text-sm">
      {list.map(({ text, shift_ids: shiftIds = [] }, i) => (
        <LeadRow key={`${text}-${i}`} shiftIds={shiftIds} lead={`${rule.label}: ${text}`} onShow={onShow}>
          {text}
        </LeadRow>
      ))}
    </ul>
  )
  return (
    <>
      {rows(breaches.slice(0, BREACHES_SHOWN))}
      {breaches.length > BREACHES_SHOWN && (
        <Disclosure helper summary={`Pokaż pozostałe (${breaches.length - BREACHES_SHOWN})`} className="pb-2 pl-3">
          {rows(breaches.slice(BREACHES_SHOWN))}
        </Disclosure>
      )}
    </>
  )
}

export function RulesList({ data, onShow }: { data: VersionOut; onShow: Show }) {
  if (data.rules.length === 0) return null
  return (
    <Section id={RULES_LIST} title="Jak grafik trzyma się zasad" collapsible status={<RulesStatus rules={data.rules} />}>
      <ul className="m-0 grid list-none gap-1 p-0">
        {data.rules.map((rule) => {
          const kept = rule.hard ? rule.broken === 0 && 'spełniona' : rule.percent !== null && percent(rule.percent)
          const head = (
            <span className="flex flex-1 flex-wrap justify-between gap-x-2 py-1">
              <span className="font-semibold">
                {rule.label}
                {rule.hard && <span className="font-normal text-ink-muted"> (bez wyjątków)</span>}
              </span>
              <span className={cn(rule.broken > 0 ? 'text-prefer-not' : 'text-ink-muted')}>
                {rule.percent === null
                  ? 'nic do oceny'
                  : [kept, rule.broken > 0 && `złamana ${rule.broken}×`].filter(Boolean).join(' · ')}
              </span>
            </span>
          )
          return (
            <li key={rule.code} className="border-t border-grid py-1 first:border-t-0">
              {rule.examples.length > 0 ? (
                <Disclosure summary={head}>
                  <RuleBreaches rule={rule} onShow={onShow} />
                </Disclosure>
              ) : (
                // Nothing to unfold: the same line without a chevron, the label still in line with the others.
                <div className="flex min-h-(--touch) items-center gap-2 px-3.5">
                  <span aria-hidden="true" className="size-6 shrink-0" />
                  {head}
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </Section>
  )
}

/** The manager's own orders come first and stay in view: they matter more than any employee's request. */
export function UnmetOrders({ data, onShow }: { data: VersionOut; onShow: Show }) {
  const orders = data.unmet_requests.filter((r) => r.kind === 'instruction')
  if (orders.length === 0) return null
  return (
    <section id={ORDERS_LIST} tabIndex={-1} className="grid gap-2 outline-none">
      <SectionTitle>Twoje polecenia, których nie udało się spełnić w całości</SectionTitle>
      <Note tone="warn">
        <ul className="m-0 grid list-none p-0">
          {orders.map((r, i) => (
            <LeadRow key={`o${i}`} shiftIds={r.shift_ids ?? []} lead={r.text} onShow={onShow}>
              {r.text}
            </LeadRow>
          ))}
        </ul>
      </Note>
    </section>
  )
}

/** What the folded heading says; the key above the schedule says the same (`rulesWords`). */
function RulesStatus({ rules }: { rules: VersionOut['rules'] }) {
  const { words, bad } = rulesWords(rules)
  return <span className={bad ? 'font-semibold text-prefer-not' : 'text-ink-muted'}>{words.join(' · ')}</span>
}

/** So many requests stay in view; the rest unfolds. */
const REQUESTS_SHOWN = 12

export function UnmetRequests({ data, onShow }: { data: VersionOut; onShow: Show }) {
  const scored = data.unmet_requests.filter((r) => r.kind !== 'unscored' && r.kind !== 'instruction')
  const yours = data.unmet_requests.filter((r) => r.kind === 'unscored')
  const unmet = unmetRequests(data)
  const rows = (list: UnmetRequestOut[]) => (
    <ul className="m-0 grid list-none p-0">
      {list.map((r, i) => (
        <LeadRow key={`${r.employee_name}-${i}`} shiftIds={r.shift_ids ?? []} lead={`${r.employee_name}: ${r.text}`} onShow={onShow}>
          <span className="font-semibold">{r.employee_name}: </span>
          {r.text}
        </LeadRow>
      ))}
    </ul>
  )
  return (
    <Section
      id={REQUESTS_LIST}
      title="Niespełnione prośby"
      collapsible
      status={
        <>
          {unmet > 0 && (
            <span className="font-semibold text-prefer-not">{countWords(unmet, ['prośba', 'prośby', 'próśb'])}</span>
          )}
          {unmet > 0 && yours.length > 0 && <span className="text-ink-muted"> · </span>}
          {yours.length > 0 && <span className="text-ink-muted">{yours.length} do Twojej oceny</span>}
          {unmet === 0 && yours.length === 0 && (
            <span className="text-ink-muted">{data.scores.requests_measured === false ? 'próśb nie było' : 'wszystkie spełnione'}</span>
          )}
        </>
      }
    >
      {unmet === 0 ? (
        <p className="m-0 text-ink-muted">
          {data.scores.requests_measured === false
            ? 'Nie było próśb, które da się sprawdzić.'
            : 'Wszystkie prośby, które da się sprawdzić, są spełnione.'}
        </p>
      ) : (
        rows(scored.slice(0, REQUESTS_SHOWN))
      )}
      {scored.length > REQUESTS_SHOWN && (
        <Disclosure helper summary={`Pokaż pozostałe (${scored.length - REQUESTS_SHOWN})`}>
          {rows(scored.slice(REQUESTS_SHOWN))}
        </Disclosure>
      )}
      {/* The list is cut on the server; the count is not. */}
      {unmet > scored.length && <p className="m-0 text-sm text-ink-muted">I jeszcze {unmet - scored.length} innych.</p>}
      {yours.length > 0 && (
        <>
          <CardTitle as="h3" className="mt-2">Do Twojej oceny</CardTitle>
          <p className="m-0 text-sm text-ink-muted">Tych próśb nie da się sprawdzić z grafiku. Zobacz, czy są spełnione.</p>
          {rows(yours)}
        </>
      )}
    </Section>
  )
}
