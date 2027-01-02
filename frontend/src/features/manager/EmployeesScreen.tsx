import { useQueryClient } from '@tanstack/react-query'
import { MailQuestionMark, Pencil, UserPlus } from 'lucide-react'
import { useId, useState } from 'react'

import type {
  EmployeeIn,
  EmployeeOut,
  InvitationInRole,
  InvitationOut,
  LocationSetupOut,
  MeOut,
  PositionOut,
  RulesOut,
} from '../../api/generated/model'
import { useMe } from '../../api/generated/auth/auth'
import { useScopeRules } from '../../api/generated/rules/rules'
import {
  useAddMyselfAsEmployee,
  useLocationEmployees,
  useLocationSetup,
  useUpdateEmployee,
} from '../../api/generated/staffing/staffing'
import { useCancelInvitation, useInviteToLocation, useLocationInvitations } from '../../api/generated/tenancy/tenancy'
import { Anchor } from '../../components/ui/anchor'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { CheckField, Section, TextField } from '../../components/ui/field'
import { CardTitle } from '../../components/ui/heading'
import { Select } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { Slip } from '../../components/ui/slip'
import { EmptyState, ErrorState, GoneRefusal, InlineError, Loading, Note } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { errorMessage, errorStatus, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { type RowOptions, useRefusal } from '../../lib/refusal'
import { tidyBankAccount } from '../auth/bank-account'
import { phoneParts, phoneToSend, POLAND, prettyPhone } from '../auth/phone'
import { PhoneInput } from '../auth/PhoneInput'
import { CrewMessage } from './CrewMessage'
import { InviteManyButton } from './InviteMany'
import { ManagersSection, PromoteEmployee, RemoveEmployee } from './LocationManagers'
import { useManager } from './ManagerContext'
import { OwnRates } from './PayRates'
import { hoursWords, numberOf, targetChange, targetOf } from './target-hours'
import { TargetFields } from './TargetFields'
import { deletionId, useUndo } from './undo'
import { EXPERIENCE, shifts } from './words'

export function EmployeesScreen({ locationId }: { locationId: string }) {
  const employees = useLocationEmployees(locationId)
  const setup = useLocationSetup(locationId)
  const [editing, setEditing] = useState<EmployeeOut | null>(null)

  if (employees.isPending || setup.isPending) return <Loading>Wczytuję pracowników…</Loading>
  if (failedToRead(employees) || failedToRead(setup)) {
    return (
      <ErrorState
        onRetry={() => {
          void employees.refetch()
          void setup.refetch()
        }}
      >
        {errorMessage(employees.error ?? setup.error, 'Nie udało się wczytać pracowników. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const list = employees.data.data as EmployeeOut[]
  const positions = (setup.data.data as LocationSetupOut).positions
  const names = new Map(positions.map((p) => [p.id, p.name]))
  const active = list.filter((e) => e.is_active)
  const off = list.filter((e) => !e.is_active)

  return (
    <div className="grid gap-8">
      <Section
        title={`W grafiku (${active.length})`}
        description="Doświadczenie widzisz tylko Ty. Cel i maksimum godzin to wskazówki dla grafiku."
      >
        {active.length === 0 ? (
          <EmptyState title="Nikt jeszcze nie pracuje w tym lokalu">
            <p className="m-0">Zaproś pierwszą osobę niżej. Wystarczy numer telefonu.</p>
          </EmptyState>
        ) : (
          <EmployeeList employees={active} names={names} onEdit={setEditing} />
        )}
        <AddMyself locationId={locationId} employees={list} />
      </Section>

      <Anchor id="zapros">
        <InvitationsSection locationId={locationId} positions={positions} employees={list} onEdit={setEditing} />
      </Anchor>

      <ManagersSection locationId={locationId} employees={list} />

      {off.length > 0 && (
        <Section
          title={`Wyłączeni z grafiku (${off.length})`}
          description="Nie dostają nowych zmian. Możesz ich włączyć z powrotem."
        >
          <EmployeeList employees={off} names={names} onEdit={setEditing} />
        </Section>
      )}

      <Sheet
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing ? `${editing.first_name} ${editing.last_name}`.trim() || prettyPhone(editing.phone) : ''}
      >
        {editing && (
          <EmployeeForm
            key={editing.id}
            employee={editing}
            positions={positions}
            locationId={locationId}
            onDone={() => setEditing(null)}
          />
        )}
      </Sheet>
    </div>
  )
}

/**
 * A manager who also works shifts adds themselves with one button (no invitation to their own number).
 * Shown only while the manager is not on this location's list.
 */
function AddMyself({ locationId, employees }: { locationId: string; employees: EmployeeOut[] }) {
  const { readOnly, support } = useManager()
  const queryClient = useQueryClient()
  const me = useMe({ query: { retry: false, staleTime: 60_000 } })
  const add = useAddMyselfAsEmployee()
  const phone = me.data?.status === 200 ? (me.data.data as MeOut).phone : null
  // The Grafikomat team never works shifts in the companies it sets up.
  if (support || !phone || employees.some((e) => e.phone === phone && e.is_active)) return null
  return (
    <Card kind="aside" className="grid gap-2 px-4 py-3">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <span>
          <b>Też pracujesz na zmianach?</b>
          <span className="block text-sm text-ink-muted">
            Dodaj siebie do grafiku tego lokalu.
          </span>
        </span>
        <Button
          variant="secondary"
          size="normal"
          disabled={readOnly || add.isPending}
          onClick={() => add.mutate({ locationId }, { onSuccess: () => void queryClient.invalidateQueries() })}
        >
          <UserPlus aria-hidden="true" size={20} />
          Dodaj mnie jako pracownika
        </Button>
      </div>
      {add.isError && <InlineError>{errorMessage(add.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}

function EmployeeList({
  employees,
  names,
  onEdit,
}: {
  employees: EmployeeOut[]
  names: Map<string, string>
  onEdit: (e: EmployeeOut) => void
}) {
  const { readOnly } = useManager()
  return (
    <Card as="ul" kind="list" className="grid">
      {employees.map((e) => (
        <li
          key={e.id}
          className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 border-b border-line px-4 py-3 last:border-b-0 md:grid-cols-[minmax(180px,1.2fr)_minmax(160px,1.3fr)_minmax(120px,auto)_minmax(160px,1.2fr)_auto]"
        >
          <span className="grid">
            <b>{`${e.first_name} ${e.last_name}`.trim() || 'Bez imienia'}</b>
            <span className="text-sm text-ink-muted">{prettyPhone(e.phone)}</span>
          </span>
          <span className="flex flex-wrap gap-1 max-md:col-span-2 max-md:row-start-2">
            {e.position_ids.length ? (
              e.position_ids.map((id) => <Tag key={id}>{names.get(id) ?? 'Stanowisko'}</Tag>)
            ) : (
              <Tag tone="wait">Bez stanowiska</Tag>
            )}
            {e.invitation_id && <Tag tone="wait">Zaproszenie czeka</Tag>}
            {e.is_manager && <Tag>Kierownik</Tag>}
            {e.is_home === false && <Tag>{`Lokal główny: ${e.home_location_name}`}</Tag>}
          </span>
          {/* Only what differs from everybody else: most people are "Samodzielny" without a limit of hours. */}
          <span className="flex flex-wrap gap-1 max-md:col-span-2 max-md:empty:hidden">
            {e.experience !== USUAL && <Tag tone={EXPERIENCE[e.experience].tone}>{EXPERIENCE[e.experience].label}</Tag>}
            {e.position_experience
              .filter((level) => level.experience !== e.experience)
              .map((level) => (
                <Tag key={level.position_id} tone={EXPERIENCE[level.experience].tone}>
                  {`${names.get(level.position_id) ?? 'Stanowisko'}: ${EXPERIENCE[level.experience].label.toLowerCase()}`}
                </Tag>
              ))}
          </span>
          <span className="text-sm text-ink-muted max-md:col-span-2 max-md:empty:hidden">{hoursWords(e)}</span>
          <Button variant="quiet" size="normal" className="max-md:col-start-2 max-md:row-start-1" onClick={() => onEdit(e)} disabled={readOnly} aria-label={`Zmień: ${`${e.first_name} ${e.last_name}`.trim() || prettyPhone(e.phone)}`}>
            <Pencil aria-hidden="true" size={20} />
            Zmień
          </Button>
        </li>
      ))}
    </Card>
  )
}

type Level = 1 | 2 | 3
/** "Samodzielny", what everybody starts with. */
const USUAL: Level = 2

/** Why this manager does not change the person's name and bank account number, or null when they may. The server
 * decides (`can_change_account`, `staffing/personal_data.py`); the form says it before anything is typed. */
function whyAccountLocked(employee: EmployeeOut): string | null {
  if (employee.other_company) {
    return 'Ta osoba ma konto także w innej firmie, więc imię i numer konta zmienia tylko ona sama w „Twoje dane”.'
  }
  if (employee.can_change_account !== false) return null
  if (employee.is_manager) return 'Imię i numer konta kierownika albo właściciela zmienia tylko ta osoba albo właściciel firmy.'
  if (employee.is_home === false) {
    return `Imię i numer konta zmienia ta osoba albo kierownik jej lokalu głównego (${employee.home_location_name}).`
  }
  return 'Ta osoba nie przyjęła jeszcze zaproszenia, więc imię i numer konta zmienia tylko ona sama.'
}

function EmployeeForm({
  employee,
  positions,
  locationId,
  onDone,
}: {
  employee: EmployeeOut
  positions: PositionOut[]
  locationId: string
  onDone: () => void
}) {
  const update = useUpdateEmployee()
  const queryClient = useQueryClient()
  const [chosen, setChosen] = useState<string[]>(employee.position_ids)
  const [experience, setExperience] = useState(employee.experience)
  // Levels that differ from the default on single positions (position id -> level).
  const [levels, setLevels] = useState<Record<string, Level>>(() =>
    Object.fromEntries(
      employee.position_experience
        .filter((level) => level.experience !== employee.experience)
        .map((level) => [level.position_id, level.experience]),
    ),
  )
  const [max, setMax] = useState(employee.max_hours_month?.toString() ?? '')
  const [target, setTarget] = useState(() => targetOf(employee))
  const [active, setActive] = useState(employee.is_active)
  const [first, setFirst] = useState(employee.first_name)
  const [last, setLast] = useState(employee.last_name)
  const [account, setAccount] = useState(employee.bank_account ?? '')
  // Until the person accepts the invitation, the number is only the manager's note and may have a typo.
  const [region, setRegion] = useState(() => phoneParts(employee.phone).region)
  const [phone, setPhone] = useState(() => phoneParts(employee.phone).typed)
  const phoneId = useId()

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    // Positions and their levels change only in this location (a person can work in several).
    const data: EmployeeIn = { revision: employee.revision, location_id: locationId }
    if (first !== employee.first_name) data.first_name = first
    if (last !== employee.last_name) data.last_name = last
    if (phoneEditable && phoneToSend(region, phone) !== employee.phone) data.phone = phoneToSend(region, phone)
    if (tidyBankAccount(account) !== (employee.bank_account ?? '')) data.bank_account = account
    if (experience !== employee.experience) data.experience = experience
    if (numberOf(max) !== employee.max_hours_month) data.max_hours_month = numberOf(max)
    Object.assign(data, targetChange(employee, target))
    if (active !== employee.is_active) data.is_active = active
    if (chosen.length !== employee.position_ids.length || chosen.some((id) => !employee.position_ids.includes(id))) {
      data.position_ids = chosen
    }
    const originalLevels = employee.position_experience.filter((p) => p.experience !== employee.experience)
    if (chosen.some((id) => levels[id] !== originalLevels.find((p) => p.position_id === id)?.experience)) {
      data.position_experience = chosen.map((id) => ({ position_id: id, experience: levels[id] ?? experience }))
    }
    update.mutate(
      { employeeId: employee.id, data },
      {
        onError: (error) => {
          if (errorStatus(error) === 409) void queryClient.invalidateQueries()
        },
        onSuccess: () => {
          void queryClient.invalidateQueries()
          onDone()
        },
      },
    )
  }
  const toggle = (id: string) => setChosen((now) => (now.includes(id) ? now.filter((x) => x !== id) : [...now, id]))
  // Experience, hours and switching off are shared by all the person's locations: the main location sets them.
  const shared = employee.is_home !== false
  const accountLocked = whyAccountLocked(employee)
  // Not after the person accepts, and not when they worked here before: then the number is their login.
  const phoneEditable = Boolean(employee.can_change_phone) && shared
  // A target counts only while its rule is on, so a switched-off rule is said where the target is typed.
  const rules = useScopeRules('location', locationId, { query: { enabled: shared && target.kind !== 'none' } })
  const listed = (rules.data?.data as RulesOut | undefined)?.items ?? []
  const targetIgnored = listed.some((rule) => rule.code === 'target_hours' && !rule.enabled)

  return (
    <div className="grid gap-5">
      {employee.invitation_id && (
        <Note icon={MailQuestionMark} tone="warn">
          {employee.invited
            ? 'Ta osoba nie przyjęła jeszcze zaproszenia. Możesz już wszystko ustawić i wpisać ją do grafiku. Zobaczy go, gdy zaloguje się swoim numerem i przyjmie zaproszenie.'
            : 'Ta osoba pracuje już w Twojej firmie, ale nie odpowiedziała na zaproszenie do tego lokalu. Możesz ją tu ustawić i wpisać do grafiku.'}
        </Note>
      )}
      <form onSubmit={submit} className="grid gap-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Imię" value={first} onChange={(e) => setFirst(e.target.value)} maxLength={80} required disabled={Boolean(accountLocked)} />
          <TextField label="Nazwisko" value={last} onChange={(e) => setLast(e.target.value)} maxLength={80} disabled={Boolean(accountLocked)} />
          {phoneEditable ? (
            <div className="grid content-start gap-1 sm:col-span-2">
              <label htmlFor={phoneId} className="text-sm font-semibold">
                Numer telefonu
              </label>
              <PhoneInput
                id={phoneId}
                variant="form"
                region={region}
                onRegionChange={setRegion}
                autoComplete="off"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                aria-describedby={`${phoneId}-hint`}
                required
              />
              <span id={`${phoneId}-hint`} className="text-sm text-ink-muted">
                Tym numerem ta osoba się zaloguje. Możesz go poprawić, dopóki nie przyjmie zaproszenia.
              </span>
            </div>
          ) : (
            <p className="m-0 text-sm text-ink-muted sm:col-span-2">
              {employee.invited && !shared
                ? `Numer ${prettyPhone(employee.phone)} poprawia kierownik lokalu głównego.`
                : `Numer ${prettyPhone(employee.phone)} służy do logowania, więc zmienia go tylko administrator Grafikomatu.`}
            </p>
          )}
          <TextField
            label="Numer konta do wypłaty"
            className="sm:col-span-2"
            autoComplete="off"
            maxLength={100}
            value={account}
            onChange={(e) => setAccount(e.target.value)}
            disabled={Boolean(accountLocked)}
            hint={accountLocked ?? 'Nieobowiązkowy. Pracownik może go wpisać sam w „Twoje dane”.'}
          />
        </div>
        <fieldset className="m-0 grid gap-1 border-0 p-0">
          <legend className="mb-1 font-semibold">Stanowiska</legend>
          {positions.length === 0 && (
            <p className="m-0 text-sm text-ink-muted">Najpierw dodaj stanowiska w „Ustawieniach lokalu”.</p>
          )}
          {positions.map((p) => (
            <CheckField key={p.id} label={p.name} checked={chosen.includes(p.id)} onChange={() => toggle(p.id)} />
          ))}
        </fieldset>
        {shared && (
          <fieldset className="m-0 grid gap-1 border-0 p-0">
            <legend className="mb-1 font-semibold">Doświadczenie</legend>
            <p className="m-0 text-sm text-ink-muted">
              Widzisz to tylko Ty. Liczy się w zasadzie „Początkujący z doświadczonymi”.
            </p>
            {([1, 2, 3] as const).map((value) => (
              <label key={value} className="flex min-h-(--touch) cursor-pointer items-center gap-3">
                <input
                  type="radio"
                  name="experience"
                  className="size-6 accent-accent"
                  checked={experience === value}
                  onChange={() => setExperience(value)}
                />
                <span className="grid">
                  <span>{EXPERIENCE[value].label}</span>
                  <span className="text-sm text-ink-muted">{EXPERIENCE[value].hint}</span>
                </span>
              </label>
            ))}
          </fieldset>
        )}
        {chosen.length >= 2 && (
          <fieldset className="m-0 grid gap-2 border-0 p-0">
            <legend className="mb-1 font-semibold">Inny stopień na którymś stanowisku</legend>
            <p className="m-0 text-sm text-ink-muted">
              Np. ktoś doświadczony przy piecu dopiero uczy się kasy.
            </p>
            {positions
              .filter((p) => chosen.includes(p.id))
              .map((p) => (
                <div key={p.id} className="grid grid-cols-1 gap-1 sm:grid-cols-[1fr_minmax(200px,auto)] sm:items-center">
                  <span>{p.name}</span>
                  <Select
                    label={`Stopień na stanowisku ${p.name}`}
                    value={String(levels[p.id] ?? '')}
                    onChange={(value) =>
                      setLevels((now) => {
                        const next = { ...now }
                        if (value === '') delete next[p.id]
                        else next[p.id] = Number(value) as Level
                        return next
                      })
                    }
                    options={[
                      { value: '', label: `Tak jak wyżej (${EXPERIENCE[experience].label.toLowerCase()})` },
                      ...([1, 2, 3] as const)
                        .filter((value) => value !== experience)
                        .map((value) => ({ value: String(value), label: EXPERIENCE[value].label })),
                    ]}
                  />
                </div>
              ))}
          </fieldset>
        )}
        {shared && (
          <div className="grid gap-4 sm:grid-cols-2">
            <TargetFields target={target} onChange={setTarget} max={max} ignored={targetIgnored} />
            <TextField
              label="Najwyżej godzin w miesiącu"
              type="number"
              inputMode="numeric"
              min={1}
              max={400}
              value={max}
              onChange={(e) => setMax(e.target.value)}
              hint="Puste = bez limitu."
            />
          </div>
        )}
        {!shared ? (
          <p className="m-0 text-sm text-ink-muted">
            {`Lokal główny tej osoby to ${employee.home_location_name}. Tu ustawiasz jej stanowiska w swoim lokalu. Doświadczenie, godziny i wyłączenie z grafiku ustawia kierownik lokalu głównego.`}
          </p>
        ) : (
          // Managers and the owner are switched off only by the owner; `RemoveEmployee` below says so.
          employee.can_remove !== false && (
            <CheckField
              label="W grafiku"
              hint="Dawne zmiany tej osoby zostaną."
              checked={active}
              onChange={(e) => setActive(e.target.checked)}
            />
          )
        )}
        {!active && employee.is_active && (employee.draft_shifts ?? 0) > 0 && (
          <Note tone="warn" role="alert">
            {`Ta osoba ma ${shifts(employee.draft_shifts ?? 0)} w szkicu grafiku. Po zapisaniu ułóż grafik od nowa albo przenieś je ręcznie.`}
          </Note>
        )}
        {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
        <Button type="submit" wide disabled={update.isPending}>
          Zapisz
        </Button>
      </form>
      <OwnRates employeeId={employee.id} positionIds={employee.position_ids} locationId={locationId} />
      <PromoteEmployee employee={employee} locationId={locationId} onDone={onDone} />
      <RemoveEmployee employee={employee} locationId={locationId} onDone={onDone} />
    </div>
  )
}

function InvitationsSection({
  locationId,
  positions,
  employees,
  onEdit,
}: {
  locationId: string
  positions: PositionOut[]
  employees: EmployeeOut[]
  onEdit: (e: EmployeeOut) => void
}) {
  const { role, readOnly, support } = useManager()
  const invitations = useLocationInvitations(locationId)
  const invite = useInviteToLocation()
  const queryClient = useQueryClient()
  const [phone, setPhone] = useState('')
  const [region, setRegion] = useState(POLAND.region)
  const phoneId = useId()
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [invitedRole, setInvitedRole] = useState<InvitationInRole>('employee')
  const [sent, setSent] = useState<InvitationOut | null>(null)
  const chooseRole = (chosen: InvitationInRole) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setInvitedRole(event.target.checked ? chosen : 'employee')

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    invite.mutate(
      {
        locationId,
        data: {
          phone: phoneToSend(region, phone),
          first_name: first,
          last_name: last,
          role: invitedRole,
        },
      },
      {
        onSuccess: (response) => {
          setSent(response.data as InvitationOut)
          setPhone('')
          // Back to Poland: a Polish number typed after a foreign one could pass as that country's (+380 501…).
          setRegion(POLAND.region)
          setFirst('')
          setLast('')
          // The next person is most likely an employee: a box left ticked would give them the whole panel.
          setInvitedRole('employee')
          void queryClient.invalidateQueries()
        },
      },
    )
  }
  // Invited employees are on the list above with everything that can be set; here only the others wait (managers,
  // the owner).
  const onTheList = new Map(employees.map((e) => [e.invitation_id, e]))
  const waiting = ((invitations.data?.data as InvitationOut[] | undefined) ?? []).filter((i) => i.status === 'pending')
  const pending = waiting.filter((i) => !onTheList.has(i.id))
  const added = sent && onTheList.get(sent.id)
  // Cancelled right after inviting: nothing waits any more.
  const sentIsOver = invitations.isSuccess && !invitations.isFetching && !waiting.some((i) => i.id === sent?.id)
  const justInvited = sent && !sentIsOver
  // Somebody with an account sees the invitation in Grafikomat; these people have never logged in.
  const notJoined = employees
    .filter((e) => e.is_active && e.invited)
    .map((e) => `${e.first_name} ${e.last_name}`.trim() || prettyPhone(e.phone))
  const names = new Map(positions.map((p) => [p.id, p.name]))
  const { refusal, watch } = useRefusal(pending.map((i) => i.id))

  return (
    <Section
      title="Zaproś do lokalu"
      description="Zaproszona osoba jest od razu na liście: ustaw jej stanowiska i godziny, zanim się zaloguje. Potem zaloguje się kodem z SMS-a i przyjmie zaproszenie. Listę osób wkleisz albo wgrasz w „Zaproś kilka osób”."
      action={<InviteManyButton locationId={locationId} positions={positions} />}
    >
      <div>
        <Card
          as="form"
          onSubmit={submit}
          className={cn('grid gap-4 md:grid-cols-[1fr_1fr_1fr_auto] md:items-end', justInvited && 'rounded-b-none border-b-0 shadow-none')}
        >
          <div className="grid content-start gap-1">
            <label htmlFor={phoneId} className="text-sm font-semibold">
              Numer telefonu
            </label>
            <PhoneInput
              id={phoneId}
              variant="form"
              region={region}
              onRegionChange={setRegion}
              autoComplete="off"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              required
            />
          </div>
          <TextField label="Imię (nieobowiązkowo)" value={first} onChange={(e) => setFirst(e.target.value)} maxLength={80} />
          <TextField label="Nazwisko (nieobowiązkowo)" value={last} onChange={(e) => setLast(e.target.value)} maxLength={120} />
          <Button type="submit" size="normal" disabled={invite.isPending || readOnly}>
            <UserPlus aria-hidden="true" size={20} />
            Zaproś
          </Button>
          {role === 'owner' && (
            <CheckField
              className="md:col-span-4"
              label="Jako kierownika tego lokalu"
              hint="Kierownik widzi ten panel i układa grafik."
              checked={invitedRole === 'manager'}
              onChange={chooseRole('manager')}
            />
          )}
          {support && (
            <CheckField
              className="md:col-span-4"
              label="Jako właściciela firmy"
              hint="Przejmie firmę od zespołu Grafikomatu."
              checked={invitedRole === 'owner'}
              onChange={chooseRole('owner')}
            />
          )}
          {invite.isError && (
            <div className="md:col-span-4">
              <InlineError>{errorMessage(invite.error, NETWORK_PROBLEM)}</InlineError>
            </div>
          )}
        </Card>
        {justInvited && (
          <Slip word="Zaproszenie czeka." attached onClose={() => setSent(null)}>
            <p className="m-0">
              {`Zaproszenie na numer ${prettyPhone(sent.phone)} nie przychodzi SMS-em, więc daj tej osobie znać.`}
              {added && ' Jest już na liście pracowników.'}
            </p>
            <div className="flex flex-wrap items-start gap-3">
              <CrewMessage kind="invited" />
              {added && (
                <Button variant="quiet" size="normal" onClick={() => onEdit(added)}>
                  <Pencil aria-hidden="true" size={20} />
                  Ustaw stanowiska i godziny
                </Button>
              )}
            </div>
          </Slip>
        )}
      </div>
      {/* Later the same words are under the form, for everybody who still has not answered. */}
      {!justInvited && notJoined.length > 0 && <CrewMessage kind="invited" names={notJoined} />}
      {failedToRead(invitations) && <InlineError>Nie udało się wczytać zaproszeń.</InlineError>}
      {refusal && <GoneRefusal>{refusal}</GoneRefusal>}
      {pending.length > 0 && (
        <div className="grid gap-2">
          <CardTitle as="h3">Czekają na odpowiedź ({pending.length})</CardTitle>
          <ul className="m-0 grid list-none gap-2 p-0">
            {pending.map((i) => (
              <PendingInvitation key={i.id} invitation={i} names={names} decision={watch(i.id)} />
            ))}
          </ul>
        </div>
      )}
    </Section>
  )
}

function PendingInvitation({
  invitation: i,
  names,
  decision,
}: {
  invitation: InvitationOut
  /** Positions of the location by id. */
  names: Map<string, string>
  decision: RowOptions
}) {
  const { readOnly, role, support } = useManager()
  // Whoever may send an invitation in this role may take it back: a manager's the owner, an owner's our team.
  const mayCancel = i.role === 'owner' ? support : i.role === 'employee' || role === 'owner'
  const undo = useUndo()
  // A cancelled invitation of an employee takes the person off the list, so it waits in "Usunięte" like a removal.
  const cancel = useCancelInvitation({
    mutation: { ...decision, onSuccess: (response) => undo.offer(deletionId(response), 'Anulowano zaproszenie.') },
  })
  const queryClient = useQueryClient()
  return (
    <Card as="li" kind="aside" className="grid gap-2 px-4 py-2">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span>
            <b>{prettyPhone(i.phone)}</b>
            {(i.first_name || i.last_name) && ` ${i.first_name} ${i.last_name}`}
            {i.role === 'manager' && ' (kierownik)'}
            {i.role === 'owner' && ' (właściciel)'}
          </span>
          {(i.position_ids ?? []).map((id) => (
            <Tag key={id}>{names.get(id) ?? 'Stanowisko'}</Tag>
          ))}
        </span>
        {mayCancel && (
          <Button
            variant="quiet"
            size="normal"
            disabled={cancel.isPending || readOnly}
            onClick={() => cancel.mutate({ invitationId: i.id }, { onSuccess: () => void queryClient.invalidateQueries() })}
          >
            Anuluj zaproszenie
          </Button>
        )}
      </div>
      {cancel.isError && <InlineError>{errorMessage(cancel.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}
