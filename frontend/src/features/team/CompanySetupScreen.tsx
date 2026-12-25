import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Check, ChevronLeft } from 'lucide-react'
import { useState } from 'react'

import type { AccessGrantOut, AccessOut, SupportCompanyDetailOut, SupportLocationOut } from '../../api/generated/model'
import { useSetCompanyAccess, useSupportCompany } from '../../api/generated/support/support'
import { Button } from '../../components/ui/button'
import { Disclosure } from '../../components/ui/disclosure'
import { Section, Tag, TextField } from '../../components/ui/field'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { addDays, toIsoDate } from '../../lib/dates'
import { prettyPhone } from '../auth/phone'
import { PERIOD_STATUS, people, periodTitle } from '../manager/words'
import { type CompanyPlace, useTeam } from './TeamContext'
import { accessWords, dayWords, nextStepWords } from './words'

const LINK_BUTTON =
  'inline-flex min-h-(--touch) w-fit cursor-pointer items-center rounded-sm px-1 text-left font-semibold text-accent ' +
  'underline underline-offset-4 hover:bg-accent-soft'

/** One company in the team's panel: its locations step by step, its owner and its access. */
export function CompanySetupScreen({ companyId, today = new Date() }: { companyId: string; today?: Date }) {
  const detail = useSupportCompany(companyId)
  const { openCompany } = useTeam()

  if (detail.isPending) return <Loading>Wczytuję firmę…</Loading>
  if (failedToRead(detail)) {
    return (
      <div className="grid gap-4">
        <BackLink />
        <ErrorState onRetry={() => void detail.refetch()}>
          {errorMessage(detail.error, 'Nie udało się wczytać firmy. Sprawdź internet i spróbuj jeszcze raz.')}
        </ErrorState>
      </div>
    )
  }
  const { company, locations, archived_locations, access_history } = detail.data.data as SupportCompanyDetailOut
  const open = (place?: CompanyPlace) => openCompany(company.id, place)
  const [first] = locations

  return (
    <div className="grid max-w-[960px] gap-7">
      <div className="grid gap-3">
        <BackLink />
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="grid gap-1">
            <h1 className="m-0 text-2xl font-extrabold">{company.name}</h1>
            <span className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              <Tag tone={company.next_step ? 'warn' : 'accent'}>{nextStepWords(company.next_step)}</Tag>
              {`Założona ${dayWords(company.created_at, today)}${company.created_by_team ? ' przez zespół' : ''}`}
            </span>
          </div>
          <Button onClick={() => open()}>Otwórz firmę</Button>
        </div>
      </div>

      <Section
        title="Lokale"
        description="Każdy krok otwiera ekran tej firmy w panelu kierownika. Wracasz tu przez „Panel zespołu” w nagłówku."
        action={
          <Button variant="secondary" size="normal" onClick={() => open()}>
            Dodaj lokal
          </Button>
        }
      >
        {locations.length === 0 ? (
          <EmptyState title="Firma nie ma jeszcze lokali">„Dodaj lokal” otworzy listę lokali tej firmy.</EmptyState>
        ) : (
          <ul className="m-0 grid list-none gap-3 p-0">
            {locations.map((location) => (
              <LocationSteps
                key={location.id}
                location={location}
                hasOwner={company.owners.length > 0}
                open={open}
                today={today}
              />
            ))}
          </ul>
        )}
        {archived_locations > 0 && (
          <p className="m-0 text-sm text-ink-muted">{`Zarchiwizowane lokale: ${archived_locations}`}</p>
        )}
      </Section>

      <Section title="Właściciel">
        <div className="grid gap-2 rounded-md border border-line bg-surface p-4">
          {company.owners.map((owner) => (
            <span key={owner.phone}>
              <span className="font-semibold">{owner.name}</span>
              <span className="text-ink-muted">{`, ${prettyPhone(owner.phone)}`}</span>
            </span>
          ))}
          {company.owner_invitations.map((invitation) => (
            <span key={`${invitation.location_id}-${invitation.phone}`}>
              <Tag tone="warn">Zaproszony</Tag>{' '}
              <span className="font-semibold">{invitation.name || 'Bez imienia'}</span>
              <span className="text-ink-muted">
                {`, ${prettyPhone(invitation.phone)}, ${dayWords(invitation.created_at, today)}`}
              </span>
            </span>
          ))}
          {company.owners.length === 0 && company.owner_invitations.length === 0 && (
            <span>Firma nie ma jeszcze właściciela.</span>
          )}
          {company.owners.length === 0 &&
            (first ? (
              <button
                type="button"
                className={LINK_BUTTON}
                onClick={() => open({ to: '/kierownik/lokal/$locationId/pracownicy', locationId: first.id })}
              >
                {company.owner_invitations.length > 0 ? 'Zobacz zaproszenia' : 'Zaproś właściciela'}
              </button>
            ) : (
              <span className="text-sm text-ink-muted">Właściciela zaprosisz z lokalu, więc najpierw dodaj lokal.</span>
            ))}
        </div>
      </Section>

      <AccessSection companyId={company.id} access={company.access} history={access_history} today={today} />
    </div>
  )
}

function BackLink() {
  return (
    <Link to="/zespol" className="inline-flex w-fit items-center gap-1 font-semibold text-accent underline underline-offset-4">
      <ChevronLeft aria-hidden="true" size={18} />
      Wszystkie firmy
    </Link>
  )
}

type Step = { done: boolean; text: string; action?: { text: string; place: CompanyPlace } }

function steps(location: SupportLocationOut): Step[] {
  const missing = new Set(location.missing)
  const settings: CompanyPlace = { to: '/kierownik/lokal/$locationId/ustawienia', locationId: location.id }
  const staff: CompanyPlace = { to: '/kierownik/lokal/$locationId/pracownicy', locationId: location.id }
  const invited = location.pending_invitations > 0 ? `, zaproszeni: ${location.pending_invitations}` : ''
  return [
    {
      done: !missing.has('positions'),
      text: `Stanowiska: ${location.positions}`,
      action: { text: 'Dodaj stanowiska', place: settings },
    },
    {
      done: !missing.has('shift_types'),
      text: `Zmiany: ${location.shift_types}`,
      action: { text: 'Dodaj zmiany i ich godziny', place: settings },
    },
    {
      done: !missing.has('staffing'),
      text: location.staffing_rules > 0 ? 'Obsada ustawiona' : 'Obsada',
      action: { text: 'Ustaw, ile osób potrzeba w każdy dzień', place: settings },
    },
    {
      done: !missing.has('employees'),
      text: `W grafiku: ${people(location.employees)}${invited}`,
      action: { text: 'Zaproś pracowników', place: staff },
    },
  ]
}

function LocationSteps({
  location,
  hasOwner,
  open,
  today,
}: {
  location: SupportLocationOut
  /** The owner runs every location, so a location without its own manager is fine then. */
  hasOwner: boolean
  open: (place?: CompanyPlace) => void
  today: Date
}) {
  const { period } = location
  const ready = location.missing.length === 0
  return (
    <li className="grid gap-3 rounded-md border border-line bg-surface p-4 md:grid-cols-[minmax(12rem,1fr)_2fr]">
      <div className="grid content-start gap-1">
        <span className="text-lg font-extrabold">{location.name}</span>
        {location.address && <span className="text-sm text-ink-muted">{location.address}</span>}
        <span className="text-sm text-ink-muted">
          {location.managers.length > 0
            ? `Kierownik: ${location.managers.map((m) => m.name).join(', ')}`
            : hasOwner
              ? 'Prowadzi właściciel'
              : 'Bez kierownika'}
        </span>
      </div>
      <ol className="m-0 grid list-none gap-1 p-0">
        {steps(location).map((step) => (
          <li key={step.text} className="flex flex-wrap items-center gap-x-2">
            <StepMark done={step.done} />
            {step.done || !step.action ? (
              <span>{step.text}</span>
            ) : (
              <button type="button" className={LINK_BUTTON} onClick={() => open(step.action!.place)}>
                {step.action.text}
              </button>
            )}
          </li>
        ))}
        <li className="flex flex-wrap items-center gap-x-2">
          <StepMark done={location.published_until !== null} />
          {location.published_until ? (
            <span>{`Grafik opublikowany do ${dayWords(location.published_until, today)}`}</span>
          ) : period ? (
            <span>{`${PERIOD_STATUS[period.status]}: ${periodTitle(period.start, period.end)}`}</span>
          ) : ready ? (
            <button
              type="button"
              className={LINK_BUTTON}
              onClick={() => open({ to: '/kierownik/lokal/$locationId/dyspozycje', locationId: location.id })}
            >
              Ustal, na jakie dni układasz grafik
            </button>
          ) : (
            <span className="text-ink-muted">Pierwszy grafik</span>
          )}
        </li>
      </ol>
    </li>
  )
}

/** Done: a tick; not yet: an empty circle. Always with words for screen readers. */
function StepMark({ done }: { done: boolean }) {
  return done ? (
    <span className="inline-grid size-6 place-items-center rounded-full bg-accent text-accent-ink">
      <Check aria-hidden="true" size={16} />
      <span className="sr-only">Zrobione:</span>
    </span>
  ) : (
    <span className="inline-block size-6 rounded-full border-2 border-line">
      <span className="sr-only">Do zrobienia:</span>
    </span>
  )
}

function AccessSection({
  companyId,
  access,
  history,
  today,
}: {
  companyId: string
  access: AccessOut
  history: AccessGrantOut[]
  today: Date
}) {
  const save = useSetCompanyAccess()
  const queryClient = useQueryClient()
  const first = toIsoDate(today)
  const last = toIsoDate(addDays(today, 3 * 366))
  const current = access.ends_at && !access.read_only ? toIsoDate(new Date(access.ends_at)) : null
  const [until, setUntil] = useState(current ?? toIsoDate(addDays(today, 30)))
  const [note, setNote] = useState('')
  const [saved, setSaved] = useState(false)

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setSaved(false)
    save.mutate(
      { companyId, data: { until, note } },
      {
        onSuccess: async () => {
          setNote('')
          setSaved(true)
          // The company's own screens (its banner, "Dostęp", what may be changed) read the same access.
          await queryClient.invalidateQueries()
        },
      },
    )
  }

  return (
    <Section
      title="Dostęp"
      description="Ustawiasz ostatni dzień dostępu bez kodu, na przykład po wpłacie. Firma widzi tylko nową datę."
    >
      <div className="grid gap-4 rounded-md border border-line bg-surface p-4">
        <span>
          <Tag tone={access.read_only ? 'bad' : 'accent'}>{accessWords(access, today)}</Tag>
        </span>
        <form className="grid gap-3 sm:grid-cols-[12rem_1fr_auto] sm:items-end" onSubmit={submit}>
          <TextField
            label="Dostęp do"
            type="date"
            value={until}
            min={first}
            max={last}
            required
            onChange={(e) => {
              setUntil(e.target.value)
              setSaved(false)
            }}
          />
          <TextField
            label="Notatka (nieobowiązkowo)"
            value={note}
            maxLength={200}
            placeholder="np. opłacone do końca marca"
            onChange={(e) => setNote(e.target.value)}
          />
          <Button type="submit" disabled={save.isPending || !until}>
            {save.isPending ? 'Zapisuję…' : 'Zapisz dostęp'}
          </Button>
        </form>
        {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
        <p role="status" className="m-0 font-semibold text-accent empty:hidden">
          {saved ? `Zapisane. Dostęp do ${dayWords(until, today)}.` : ''}
        </p>
        {history.length > 0 && (
          <Disclosure summary={<span className="font-semibold">Historia dostępu</span>}>
            <ul className="m-0 grid list-none gap-1 p-0 pt-1 text-sm">
              {history.map((grant, index) => (
                <li key={`${grant.created_at}-${index}`}>
                  {`${dayWords(grant.created_at, today)}: do ${dayWords(grant.ends_at, today)}`}
                  {grant.previous_ends_at && ` (wcześniej do ${dayWords(grant.previous_ends_at, today)})`}
                  {grant.by && `, ${grant.by}`}
                  {grant.note && <span className="text-ink-muted">{` · ${grant.note}`}</span>}
                </li>
              ))}
            </ul>
          </Disclosure>
        )}
      </div>
    </Section>
  )
}
