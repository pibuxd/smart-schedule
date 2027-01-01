import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { CalendarPlus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import {
  useAvailabilityGrid,
  useEndRequest,
  usePeriodRequests,
  useRereadRequest,
  useUpdateRequest,
} from '../../api/generated/availability/availability'
import type {
  AvailabilityGridOut,
  GenerationRunOut,
  GridEmployeeOut,
  LocationOut,
  ManagerRequestOut,
  ManagerRequestOutManagerPriority,
  PeriodOut,
} from '../../api/generated/model'
import {
  getLocationPeriodsQueryKey,
  useCreatePeriod,
  useDeletePeriod,
  useLocationPeriods,
  useUpdatePeriod,
} from '../../api/generated/scheduling/scheduling'
import { useLocationDetail } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { ConfirmSheet } from '../../components/ui/confirm'
import { DateField } from '../../components/ui/date-picker'
import { Section } from '../../components/ui/field'
import { SectionTitle } from '../../components/ui/heading'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { Slip } from '../../components/ui/slip'
import { EmptyState, ErrorState, InlineError, Loading } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { periodName, sinceWords } from '../../lib/dates'
import { ArrangeButton, RunProgress } from './ArrangeSchedule'
import { useChatPeriod } from './assistant-drawer'
import { AssistantRulesTable } from './AssistantRulesTable'
import { AskAvailabilityButton, AskedForAvailability } from './AskAvailabilityButton'
import { AvailabilityDayList } from './AvailabilityDayList'
import { AvailabilityGrid, GridLegend } from './AvailabilityGrid'
import { useManager } from './ManagerContext'
import { PersonAvailabilitySheet } from './PersonAvailabilitySheet'
import { nextPeriodDates, noteRuns, periodTarget, pickPeriod, useChosenPeriod } from './periods'
import { CAN_RESTORE, deletionId, useUndo } from './undo'
import { Progress } from './OverviewScreen'
import { countWords, daysUntil, deadlineWords, namesList, PERIOD_STATUS, periodTitle, shortDay, STATUS_TONE } from './words'

export function AvailabilityOverviewScreen({ locationId, today = new Date() }: { locationId: string; today?: Date }) {
  const periods = useLocationPeriods(locationId)
  const [chosen, setChosen] = useChosenPeriod(locationId)
  const [adding, setAdding] = useState(false)
  const { readOnly } = useManager()

  if (periods.isPending) return <Loading>Wczytuję okresy grafiku…</Loading>
  if (failedToRead(periods)) {
    return (
      <ErrorState onRetry={() => void periods.refetch()}>
        {errorMessage(periods.error, 'Nie udało się wczytać okresów grafiku. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const list = periods.data.data as PeriodOut[]
  const period = list.find((p) => p.id === chosen) ?? pickPeriod(list, today)

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3 empty:hidden">
        {list.length > 1 && period ? (
          <SelectField
            label="Okres grafiku"
            value={period.id}
            onChange={setChosen}
            className="min-w-64"
            options={[...list]
              .sort((a, b) => b.start.localeCompare(a.start))
              .map((p) => ({
                value: p.id,
                label: `${periodName(p.start, p.end)} (${PERIOD_STATUS[p.status].toLowerCase()})`,
              }))}
          />
        ) : (
          period && <span />
        )}
        {period && (
          <Button variant="secondary" size="normal" disabled={readOnly} onClick={() => setAdding(true)}>
            <CalendarPlus aria-hidden="true" size={20} />
            Nowy okres grafiku
          </Button>
        )}
      </div>

      {period ? (
        <PeriodView key={period.id} period={period} today={today} />
      ) : (
        <EmptyState title="Nie ma jeszcze okresu grafiku">
          <p className="m-0">Wybierz dni, na które układasz grafik, i termin dyspozycji.</p>
          <div>
            <Button disabled={readOnly} onClick={() => setAdding(true)}>
              <CalendarPlus aria-hidden="true" size={20} />
              Wybierz okres grafiku
            </Button>
          </div>
        </EmptyState>
      )}
      <NewPeriodSheet open={adding} onOpenChange={setAdding} locationId={locationId} periods={list} onCreated={setChosen} />
    </div>
  )
}

function PeriodView({ period, today }: { period: PeriodOut; today: Date }) {
  const grid = useAvailabilityGrid(period.id)
  const { readOnly } = useManager()
  useChatPeriod(period)
  const [changing, setChanging] = useState<{ person: GridEmployeeOut; day?: string } | null>(null)
  // Whose days were saved last: the window closes, so the table says that it worked.
  const [saved, setSaved] = useState<GridEmployeeOut | null>(null)
  if (grid.isPending) return <Loading>Wczytuję dyspozycje…</Loading>
  if (failedToRead(grid)) {
    return (
      <ErrorState onRetry={() => void grid.refetch()}>
        {errorMessage(grid.error, 'Nie udało się wczytać dyspozycji. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = grid.data.data as AvailabilityGridOut
  const missing = data.employees.filter((e) => !e.submitted_at)
  const late = data.employees.filter((e) => e.late_days > 0)
  const collecting = period.status === 'collecting'
  const total = data.employees.length
  const passed = daysUntil(period.deadline, today) < 0
  const open = collecting && !period.active_run_id
  const complete = open && total > 0 && missing.length === 0
  const change = readOnly
    ? undefined
    : (person: GridEmployeeOut, day?: string) => {
        setSaved(null)
        setChanging({ person, day })
      }

  return (
    <div className="grid gap-8">
      <div>
        <Card
          as="section"
          className={cn('grid gap-5 md:grid-cols-[1.2fr_1fr_auto]', complete && 'rounded-b-none border-b-0 shadow-none')}
        >
          <div className="grid content-start gap-2">
            <SectionTitle>Grafik {periodTitle(period.start, period.end)}</SectionTitle>
            <span>
              <Tag tone={STATUS_TONE[period.status]}>{PERIOD_STATUS[period.status]}</Tag>
            </span>
            <DeadlineEditor period={period} today={today} disabled={readOnly || !collecting} />
            {period.status !== 'published' && !period.published_version_id && <DeletePeriod period={period} disabled={readOnly} />}
          </div>
          <div className="grid content-start gap-2">
            <Progress done={total - missing.length} total={total} />
            {missing.length > 0 && (
              <p className="m-0 text-sm">
                <span className="text-ink-muted">Jeszcze nie: </span>
                {namesList(missing.map((e) => e.name), 12)}
              </p>
            )}
            {open && passed && missing.length > 0 && (
              <p className="m-0 font-semibold text-ink">
                Termin minął. Możesz układać grafik. Kto nie wysłał, może dostać zmianę w każdy dzień.
              </p>
            )}
            {period.active_run_id && <RunProgress runId={period.active_run_id} locationId={period.location_id} compact />}
            <AskedForAvailability period={period} employees={data.employees} />
          </div>
          {open && (
            <div className="grid content-start gap-2">
              {passed && missing.length > 0 && <ArrangePeriod period={period} today={today} />}
              <AskAvailabilityButton
                period={period}
                missing={missing.length}
                nobodyJoined={data.employees.every((e) => e.invited)}
                secondary={passed || complete}
                disabled={readOnly}
              />
            </div>
          )}
        </Card>
        {complete && (
          // The second moment of the month that matters to a manager: from now on there is nobody to wait for.
          <Slip word="Komplet." attached>
            <p className="m-0">Wszyscy wysłali dyspozycje.</p>
            <ArrangePeriod period={period} today={today} />
          </Slip>
        )}
      </div>

      {late.length > 0 && (
        <Section
          title={`Zmienione po terminie (${late.length})`}
          collapsible
          description="Te dni mają w tabeli znak zegara."
        >
          <ul className="m-0 grid list-none gap-1 p-0">
            {late.map((e) => (
              <li key={e.id}>
                <b>{e.name}</b>: {countWords(e.late_days, ['dzień', 'dni', 'dni'])}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section
        title="Kto kiedy może"
        description="Naciśnij nazwisko albo dzień, żeby wpisać lub poprawić dyspozycje tej osoby. Pracownik dostanie powiadomienie. Dzień jest na czerwono, gdy nie może co najmniej co trzecia osoba."
      >
        {total === 0 ? (
          <EmptyState title="Nikt jeszcze nie pracuje w tym lokalu">
            <p className="m-0">Zaproś pracowników w zakładce „Pracownicy”. Od razu pojawią się tutaj.</p>
          </EmptyState>
        ) : (
          <>
            <div className="grid gap-3 max-md:hidden">
              <GridLegend />
              <AvailabilityGrid data={data} savedId={saved?.id} onChange={change} />
            </div>
            <div className="md:hidden">
              <AvailabilityDayList data={data} savedId={saved?.id} onChange={change} today={today} />
            </div>
          </>
        )}
        <p role="status" className="sr-only">
          {saved && `Zapisano dyspozycje: ${saved.name}`}
        </p>
      </Section>
      {changing && (
        <PersonAvailabilitySheet
          key={changing.person.id}
          period={period}
          employeeId={changing.person.id}
          name={changing.person.name}
          day={changing.day}
          today={today}
          onClose={() => setChanging(null)}
          onSaved={() => {
            setSaved(changing.person)
            setChanging(null)
          }}
        />
      )}

      <AssistantRulesTable locationId={period.location_id} periodId={period.id} />
      <RequestsSection periodId={period.id} />
    </div>
  )
}

/** "Ułóż grafik" on this screen: once it starts, the schedule's own screen shows how it goes. */
function ArrangePeriod({ period, today }: { period: PeriodOut; today: Date }) {
  const { readOnly } = useManager()
  const navigate = useNavigate()
  // Read by the location's layout already, so no extra request.
  const location = useLocationDetail(period.location_id)
  const name = location.data?.status === 200 ? (location.data.data as LocationOut).name : ''
  const onStarted = (runs: GenerationRunOut[]) => {
    noteRuns(runs, [period])
    void navigate({ to: '/kierownik/lokal/$locationId/grafik', params: { locationId: period.location_id } })
  }
  return <ArrangeButton targets={[periodTarget(period, name, today)]} disabled={readOnly} onStarted={onStarted} />
}

/** For a period added by mistake (e.g. wrong dates). A period with a published schedule stays, also when "Usuń grafik"
 * left only its started shifts. */
function DeletePeriod({ period, disabled }: { period: PeriodOut; disabled: boolean }) {
  const undo = useUndo()
  const remove = useDeletePeriod({
    // "Cofnij" also when this period's screen is gone by then.
    mutation: {
      onSuccess: (response) => undo.offer(deletionId(response), 'Usunięto okres grafiku.'),
    },
  })
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  return (
    <div>
      <Button variant="quiet" size="normal" disabled={disabled} onClick={() => setOpen(true)}>
        <Trash2 aria-hidden="true" size={20} />
        Usuń ten okres
      </Button>
      <ConfirmSheet
        open={open}
        onOpenChange={setOpen}
        title="Usunąć ten okres grafiku?"
        confirmLabel="Tak, usuń okres"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          remove.mutate(
            { periodId: period.id },
            {
              onSuccess: async () => {
                // The list first, so this period's view is gone before its own data is asked for again.
                await queryClient.invalidateQueries({ queryKey: getLocationPeriodsQueryKey(period.location_id) })
                void queryClient.invalidateQueries()
              },
            },
          )
        }
      >
        <p className="m-0">
          {`Okres ${periodTitle(period.start, period.end)} zniknie razem ze szkicem grafiku, Twoimi ręcznymi poprawkami i prośbami pracowników na ten okres. `}
          Zaznaczone w kalendarzu dyspozycje zostają.
        </p>
        <p className="m-0">{CAN_RESTORE}</p>
      </ConfirmSheet>
    </div>
  )
}

function DeadlineEditor({ period, today, disabled }: { period: PeriodOut; today: Date; disabled: boolean }) {
  const update = useUpdatePeriod()
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [value, setValue] = useState(period.deadline)

  if (!editing) {
    return (
      <div className="flex flex-wrap items-center gap-x-2">
        <span>
          Termin dyspozycji: <b>{shortDay(period.deadline)}</b>
          {period.status === 'collecting' && <span className="text-ink-muted"> ({deadlineWords(period.deadline, today)})</span>}
        </span>
        {!disabled && (
          <Button
            variant="quiet"
            size="normal"
            onClick={() => {
              setValue(period.deadline)
              update.reset()
              setEditing(true)
            }}
          >
            Zmień
          </Button>
        )}
      </div>
    )
  }
  const save = (event: React.FormEvent) => {
    event.preventDefault()
    update.mutate(
      { periodId: period.id, data: { availability_deadline: value } },
      {
        onSuccess: () => {
          void queryClient.invalidateQueries()
          setEditing(false)
        },
      },
    )
  }
  return (
    <form onSubmit={save} className="grid gap-2">
      <DateField
        label="Do kiedy pracownicy wpisują dyspozycje"
        value={value}
        max={period.start}
        onChange={setValue}
        required
      />
      {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
      <div className="flex gap-2">
        <Button type="submit" size="normal" disabled={update.isPending}>
          Zapisz termin
        </Button>
        <Button variant="quiet" size="normal" onClick={() => setEditing(false)}>
          Anuluj
        </Button>
      </div>
    </form>
  )
}

function NewPeriodSheet({
  open,
  onOpenChange,
  locationId,
  periods,
  onCreated,
  today = new Date(),
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  locationId: string
  periods: PeriodOut[]
  onCreated: (id: string) => void
  today?: Date
}) {
  const location = useLocationDetail(locationId)
  const data = location.data?.data as LocationOut | undefined
  return (
    <Sheet
      open={open}
      onOpenChange={onOpenChange}
      title="Nowy okres grafiku"
    >
      {data && (
        <NewPeriodForm
          key={periods.length}
          defaults={nextPeriodDates(data, periods, today)}
          locationId={locationId}
          onDone={(id) => {
            onCreated(id)
            onOpenChange(false)
          }}
        />
      )}
    </Sheet>
  )
}

function NewPeriodForm({
  defaults,
  locationId,
  onDone,
}: {
  defaults: { start: string; end: string; deadline: string }
  locationId: string
  onDone: (id: string) => void
}) {
  const create = useCreatePeriod()
  const queryClient = useQueryClient()
  const [start, setStart] = useState(defaults.start)
  const [end, setEnd] = useState(defaults.end)
  const [deadline, setDeadline] = useState(defaults.deadline)
  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    create.mutate(
      { locationId, data: { start, end, availability_deadline: deadline } },
      {
        onSuccess: (response) => {
          void queryClient.invalidateQueries()
          onDone((response.data as PeriodOut).id)
        },
      },
    )
  }
  return (
    <form onSubmit={submit} className="grid gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <DateField label="Od" value={start} onChange={setStart} required />
        <DateField label="Do" value={end} min={start} onChange={setEnd} required />
      </div>
      <DateField
        label="Termin dyspozycji"
        value={deadline}
        max={start}
        onChange={setDeadline}
        required
        hint="Ostatni dzień na wpisanie dyspozycji."
      />
      {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
      <Button type="submit" wide disabled={create.isPending}>
        Zapisz okres grafiku
      </Button>
    </form>
  )
}

// --------------------------------------------------------------------------------------------- requests

const PRIORITY: { value: ManagerRequestOutManagerPriority; label: string }[] = [
  { value: 'lower', label: 'Mniej ważna' },
  { value: 'normal', label: 'Zwykła' },
  { value: 'higher', label: 'Ważniejsza' },
]

function RequestsSection({ periodId }: { periodId: string }) {
  const requests = usePeriodRequests(periodId, {
    query: {
      // While the assistant reads a request (a few seconds), look again.
      refetchInterval: (query) =>
        ((query.state.data?.data as ManagerRequestOut[] | undefined) ?? []).some((r) => r.status === 'new') ? 2000 : false,
    },
  })
  if (requests.isPending) return <Loading>Wczytuję prośby…</Loading>
  if (failedToRead(requests)) {
    return (
      <ErrorState onRetry={() => void requests.refetch()}>
        {errorMessage(requests.error, 'Nie udało się wczytać próśb. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const list = requests.data.data as ManagerRequestOut[]
  return (
    <Section
      title={`Prośby pracowników (${list.length})`}
      description="Czego nie dało się zaznaczyć w kalendarzu. Widzisz je tylko Ty."
    >
      {list.length === 0 ? (
        <EmptyState title="Nikt nie napisał prośby">
          <p className="m-0">Gdy pracownik napisze prośbę, zobaczysz ją tutaj.</p>
        </EmptyState>
      ) : (
        <ul className="m-0 grid list-none gap-3 p-0 lg:grid-cols-2">
          {list.map((r) => (
            <RequestCard key={r.id} request={r} periodId={periodId} />
          ))}
        </ul>
      )}
    </Section>
  )
}

function requestNote(request: ManagerRequestOut): string {
  if (request.summary) return `Jak to zrozumiał asystent: ${request.summary} Generator weźmie to pod uwagę.`
  if (request.status === 'new') return 'Asystent właśnie czyta tę prośbę.'
  const yourself =
    'przeczytaj ją sam i, jeśli chcesz ją spełnić, popraw grafik ręcznie albo napisz polecenie asystentowi.'
  const canYourself =
    'Możesz przeczytać ją sam i, jeśli chcesz ją spełnić, poprawić grafik ręcznie albo napisać polecenie asystentowi.'
  if (request.unread_reason === 'off') {
    return request.can_reread
      ? `Ta prośba przyszła, kiedy asystent był wyłączony, więc jeszcze jej nie czytał. Daj mu ją albo ${yourself}`
      : `Asystent jest wyłączony, więc generator nie bierze tej prośby pod uwagę. ${canYourself}`
  }
  if (request.unread_reason === 'failed') {
    return `Asystent nie zdołał przeczytać tej prośby (błąd połączenia). Spróbuj jeszcze raz albo ${yourself}`
  }
  if (request.unread_reason === 'rejected') {
    return `Asystent odrzucił tę wiadomość jako niezwiązaną z grafikiem. Pracownik przekazał ją Tobie do oceny. Generator jej nie bierze pod uwagę. ${canYourself}`
  }
  if (request.employee_corrected) return `Pracownik napisał, że asystent źle to zrozumiał. ${canYourself}`
  return `Asystent przeczytał tę prośbę, ale nie umiał zamienić jej na coś, co generator sprawdzi sam. ${canYourself}`
}

/**
 * A request "na stałe" written for an earlier period: it counts here too, and the manager can end it from this
 * period on. Once ended from here it stays on the list, with "Przywróć" when a manager ended it.
 */
function LastingControls({ request, periodId }: { request: ManagerRequestOut; periodId: string }) {
  const end = useEndRequest()
  const queryClient = useQueryClient()
  const { readOnly } = useManager()
  const send = (ended: boolean) =>
    end.mutate(
      { periodId, requestId: request.id, data: { ended } },
      { onSuccess: () => void queryClient.invalidateQueries() },
    )
  if (request.ended) {
    return (
      <div className="grid gap-2">
        <p className="m-0 text-sm text-ink-muted">
          {request.ended_by === 'manager'
            ? 'Zakończona od tego okresu: generator już jej nie bierze pod uwagę. Pracownik dostał powiadomienie.'
            : 'Pracownik zakończył tę prośbę od tego okresu: generator już jej nie bierze pod uwagę.'}
        </p>
        {request.ended_by === 'manager' && (
          <div>
            <Button variant="quiet" size="normal" disabled={readOnly || end.isPending} onClick={() => send(false)}>
              Przywróć prośbę
            </Button>
          </div>
        )}
        {end.isError && <InlineError>{errorMessage(end.error, NETWORK_PROBLEM)}</InlineError>}
      </div>
    )
  }
  return (
    <>
      <Button variant="quiet" size="normal" disabled={readOnly || end.isPending} onClick={() => send(true)}>
        Zakończ od tego okresu
      </Button>
      {end.isError && <InlineError>{errorMessage(end.error, NETWORK_PROBLEM)}</InlineError>}
    </>
  )
}

export function RequestCard({ request, periodId }: { request: ManagerRequestOut; periodId?: string }) {
  const update = useUpdateRequest()
  const reread = useRereadRequest()
  const queryClient = useQueryClient()
  const { readOnly } = useManager()
  const change = (data: { manager_priority?: ManagerRequestOutManagerPriority; manager_rejected?: boolean }) =>
    update.mutate({ requestId: request.id, data }, { onSuccess: () => void queryClient.invalidateQueries() })
  const rejected = request.manager_rejected
  const carried = Boolean(request.carried_from) && periodId !== undefined
  const ended = carried && Boolean(request.ended)
  if (ended)
    return (
      <Card as="li" kind="aside" className="grid gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <b>{request.employee_name}</b>
          <Tag>Zakończona</Tag>
        </div>
        <p className="m-0 text-ink-muted">„{request.text}”</p>
        <LastingControls request={request} periodId={periodId!} />
      </Card>
    )
  return (
    <Card as="li" kind={rejected ? 'aside' : 'normal'} className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <b>{request.employee_name}</b>
        <span className="flex flex-wrap gap-1">
          {request.lasting && (
            <Tag>
              {request.carried_from ? `Na stałe ${sinceWords(request.carried_from)}` : 'Na stałe'}
            </Tag>
          )}
          {rejected && <Tag tone="problem">Odrzucona</Tag>}
        </span>
      </div>
      {/* The earlier messages of this request: the text below answers the assistant's last question. */}
      {(request.exchange ?? []).map((earlier, i) => (
        <p key={i} className="m-0 text-sm text-ink-muted">
          {i === 0 ? 'Wcześniej' : 'Potem'}: „{earlier.text}” Asystent zapytał: „{earlier.question}”
        </p>
      ))}
      <p className={rejected ? 'm-0 text-ink-muted line-through' : 'm-0'}>„{request.text}”</p>
      <p className="m-0 text-sm text-ink-muted">{requestNote(request)}</p>
      {request.employee_corrected && request.summary && (
        <p className="m-0 text-sm text-ink-muted">Pracownik poprawił tę prośbę po tym, jak przeczytał ją asystent.</p>
      )}
      {request.can_reread && !readOnly && (
        <div>
          <Button
            variant="secondary"
            size="normal"
            disabled={reread.isPending}
            onClick={() =>
              reread.mutate({ requestId: request.id }, { onSuccess: () => void queryClient.invalidateQueries() })
            }
          >
            {reread.isPending ? 'Wysyłam…' : 'Daj asystentowi do przeczytania'}
          </Button>
          <p className="m-0 mt-1 text-sm text-ink-muted">
            Treść prośby trafi wtedy do zewnętrznej usługi AI.
            {request.unread_reason === 'off' &&
              ' Pracownik pisał ją, kiedy asystent był wyłączony, więc dostanie o tym powiadomienie.'}
          </p>
        </div>
      )}
      {reread.isError && <InlineError>{errorMessage(reread.error, NETWORK_PROBLEM)}</InlineError>}
      {!rejected && (
        <fieldset className="m-0 flex flex-wrap gap-2 border-0 p-0" disabled={readOnly || update.isPending}>
          <legend className="sr-only">Ważność prośby</legend>
          {PRIORITY.map((p) => (
            <button
              key={p.value}
              type="button"
              aria-pressed={request.manager_priority === p.value}
              onClick={() => change({ manager_priority: p.value })}
              className="choice px-3 text-sm"
            >
              {p.label}
            </button>
          ))}
        </fieldset>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          variant={rejected ? 'quiet' : 'danger'}
          size="normal"
          disabled={readOnly || update.isPending}
          onClick={() => change({ manager_rejected: !rejected })}
        >
          {rejected ? 'Przywróć prośbę' : 'Odrzuć prośbę'}
        </Button>
        {carried && request.lasting && <LastingControls request={request} periodId={periodId!} />}
      </div>
      {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
    </Card>
  )
}

