import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { Archive, Moon, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'

import type {
  LocationOut,
  LocationSetupOut,
  ManagerOverviewOut,
  PaySettingsOut,
  PositionOut,
  ShiftTypeIn,
  ShiftTypeOut,
} from '../../api/generated/model'
import { usePaySettings } from '../../api/generated/pay/pay'
import {
  useCreateClosure,
  useCreatePosition,
  useCreateShiftType,
  useDeleteClosure,
  useDeleteShiftType,
  useLocationSetup,
  useUpdateShiftType,
} from '../../api/generated/staffing/staffing'
import {
  useDeleteLocation,
  useLocationDetail,
  useManagerOverview,
  useUpdateLocation,
} from '../../api/generated/tenancy/tenancy'
import { Anchor } from '../../components/ui/anchor'
import { Button } from '../../components/ui/button'
import { Card } from '../../components/ui/card'
import { ConfirmSheet } from '../../components/ui/confirm'
import { DateField } from '../../components/ui/date-picker'
import { CheckField, Section, TextField } from '../../components/ui/field'
import { SelectField } from '../../components/ui/select'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading } from '../../components/ui/status'
import { Tag } from '../../components/ui/tag'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { dayTitle, parseDate, spanHours, toIsoDate } from '../../lib/dates'
import { useManager } from './ManagerContext'
import { PositionForm, RateNow, SupplementsSection } from './PayRates'
import { hhmm, shiftHours } from './shift-hours'
import { StaffingCalendar } from './StaffingCalendar'
import { StaffingTable } from './StaffingTable'
import { CAN_RESTORE, deletionId, useUndo } from './undo'
import { countWords } from './words'

/** The shift ends on the next morning; 0:00 is midnight, still the same evening. */
const overnight = (st: { start_time: string | null; end_time: string | null }) =>
  Boolean(st.start_time && st.end_time && st.end_time < st.start_time && hhmm(st.end_time) !== '00:00')

export function LocationSettingsScreen({ locationId }: { locationId: string }) {
  const setup = useLocationSetup(locationId)
  const location = useLocationDetail(locationId)
  if (setup.isPending || location.isPending) return <Loading>Wczytuję ustawienia lokalu…</Loading>
  if (failedToRead(setup) || failedToRead(location)) {
    return (
      <ErrorState
        onRetry={() => {
          void setup.refetch()
          void location.refetch()
        }}
      >
        {errorMessage(setup.error ?? location.error, 'Nie udało się wczytać ustawień. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = setup.data.data as LocationSetupOut
  const info = location.data.data as LocationOut
  return (
    <div className="grid min-w-0 grid-cols-1 gap-10">
      <div className="grid min-w-0 grid-cols-1 gap-10 lg:grid-cols-2 lg:items-start">
        {/* Rates sit with the positions and supplements right under them, high on the page (Piotr, 25.11.2026). */}
        <div className="grid min-w-0 content-start gap-6">
          <PositionsSection locationId={locationId} setup={data} />
          <SupplementsSection locationId={locationId} />
        </div>
        <Anchor id="zmiany">
          <ShiftTypesSection locationId={locationId} setup={data} />
        </Anchor>
      </div>
      <Anchor id="obsada">
        <StaffingTable key={`staffing-${locationId}`} locationId={locationId} setup={data} />
      </Anchor>
      {/* Needed a few times a year, so folded, each with a few words about what is inside. */}
      <div className="grid min-w-0 grid-cols-1 gap-3">
        <StaffingCalendar locationId={locationId} setup={data} />
        <ClosuresSection locationId={locationId} setup={data} />
        <LocationForm key={info.id} location={info} />
        <ArchiveSection location={info} />
      </div>
    </div>
  )
}

// --------------------------------------------------------------------------------------------- location

function LocationForm({ location }: { location: LocationOut }) {
  const { readOnly, role, companyId } = useManager()
  const overview = useManagerOverview({ company_id: companyId }, { query: { enabled: role === 'owner' } })
  const groups = (overview.data?.data as ManagerOverviewOut | undefined)?.groups ?? []
  const [groupId, setGroupId] = useState(location.group_id ?? '')
  const update = useUpdateLocation()
  const queryClient = useQueryClient()
  const [name, setName] = useState(location.name)
  const [address, setAddress] = useState(location.address)
  const [period, setPeriod] = useState(location.schedule_period)
  const [days, setDays] = useState(String(location.availability_deadline_days))
  const [saved, setSaved] = useState(false)

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    setSaved(false)
    update.mutate(
      {
        locationId: location.id,
        data: {
          name, address, schedule_period: period, availability_deadline_days: Number(days),
          ...(role === 'owner' && groupId !== (location.group_id ?? '') ? { group_id: groupId || null } : {}),
        },
      },
      {
        onSuccess: () => {
          setSaved(true)
          void queryClient.invalidateQueries()
        },
      },
    )
  }
  return (
    <Section
      title="Dane lokalu"
      collapsible
      status={location.schedule_period === 'week' ? 'grafik na tydzień' : 'grafik na miesiąc'}
    >
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2 lg:grid-cols-4 lg:items-start">
        <TextField label="Nazwa" value={name} onChange={(e) => setName(e.target.value)} required maxLength={200} />
        {role === 'owner' && groups.length > 0 && (
          <SelectField label="Grupa lokali" value={groupId} disabled={readOnly} onChange={setGroupId}
            hint={groupId === (location.group_id ?? '') ? undefined : groupId
              ? 'Po zapisaniu lokal będzie korzystać z zasad wybranej grupy. Własne ustawienia lokalu nadal mają pierwszeństwo.'
              : 'Po zapisaniu lokal zachowa zasady z grupy jako własne.'}
            options={[{ value: '', label: 'Bez grupy' }, ...groups.map((group) => ({ value: group.id, label: group.name }))]}
          />
        )}
        <TextField label="Adres" value={address} onChange={(e) => setAddress(e.target.value)} maxLength={300} />
        <SelectField<'week' | 'month'>
          label="Grafik układasz na"
          value={period}
          onChange={setPeriod}
          options={[
            { value: 'month', label: 'miesiąc' },
            { value: 'week', label: 'tydzień' },
          ]}
        />
        <TextField
          label="Termin dyspozycji (dni przed okresem)"
          type="number"
          inputMode="numeric"
          min={0}
          max={60}
          value={days}
          onChange={(e) => setDays(e.target.value)}
          required
          hint="Podpowiedź przy nowym okresie grafiku."
        />
        <div className="flex flex-wrap items-center gap-3 md:col-span-2 lg:col-span-4">
          <Button type="submit" variant="secondary" size="normal" disabled={update.isPending || readOnly}>
            Zapisz dane lokalu
          </Button>
          {saved && <span role="status" className="font-semibold text-ink">Zapisane.</span>}
          {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
        </div>
      </form>
    </Section>
  )
}

function ArchiveSection({ location }: { location: LocationOut }) {
  const { role, readOnly } = useManager()
  const update = useUpdateLocation()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const undo = useUndo()
  const remove = useDeleteLocation({
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), `Usunięto lokal „${location.name}”.`) },
  })
  const [open, setOpen] = useState(false)
  const [removing, setRemoving] = useState(false)
  if (role !== 'owner') return null
  return (
    <Section title="Archiwum i usuwanie" collapsible>
      {!location.archived && (
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
          <p className="m-0 max-w-[62ch]">
            <b>Archiwum</b> to przerwa. Lokal znika z listy, a pracownicy, dawne grafiki i godziny zostają. Przywrócisz go
            w każdej chwili.
          </p>
          <Button variant="quiet" size="normal" onClick={() => setOpen(true)} disabled={readOnly}>
            <Archive aria-hidden="true" size={20} />
            Przenieś lokal do archiwum
          </Button>
        </div>
      )}
      <div className={cn('flex flex-wrap items-center justify-between gap-x-6 gap-y-2', !location.archived && 'border-t border-grid pt-2')}>
        <p className="m-0 max-w-[62ch]">
          <b>Usunięcie</b> zabiera lokal na dobre, możesz je cofnąć przez 24 godziny. Usuniesz tylko lokal bez
          pracowników i bez grafików.
        </p>
        <Button variant="danger" size="normal" onClick={() => setRemoving(true)} disabled={readOnly}>
          <Trash2 aria-hidden="true" size={20} />
          Usuń lokal
        </Button>
      </div>
      <ConfirmSheet
        open={removing}
        onOpenChange={setRemoving}
        title="Usunąć lokal?"
        confirmLabel="Tak, usuń lokal"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          remove.mutate(
            { locationId: location.id },
            {
              onSuccess: async () => {
                await navigate({ to: '/kierownik' })
                void queryClient.invalidateQueries()
              },
            },
          )
        }
      >
        <p className="m-0">
          {location.name} zniknie razem ze stanowiskami, zmianami, obsadą i zaproszeniami. {CAN_RESTORE}
        </p>
      </ConfirmSheet>
      <Sheet open={open} onOpenChange={setOpen} title="Przenieść do archiwum?">
        <div className="grid gap-4">
          <p className="m-0">
            {location.name} zniknie z listy lokali i nie ułożysz dla niego grafiku. Pracownicy i dawne grafiki
            zostaną. Lokal przywrócisz jednym przyciskiem na liście lokali.
          </p>
          {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
          <Button
            wide
            disabled={update.isPending}
            onClick={() =>
              update.mutate(
                { locationId: location.id, data: { archived: true } },
                {
                  onSuccess: async () => {
                    await queryClient.invalidateQueries()
                    await navigate({ to: '/kierownik' })
                  },
                },
              )
            }
          >
            Tak, przenieś do archiwum
          </Button>
          <Button variant="secondary" wide onClick={() => setOpen(false)}>
            Zostaw
          </Button>
        </div>
      </Sheet>
    </Section>
  )
}

// --------------------------------------------------------------------------------------------- positions

function PositionsSection({ locationId, setup, today = new Date() }: { locationId: string; setup: LocationSetupOut; today?: Date }) {
  const { readOnly } = useManager()
  const create = useCreatePosition()
  const pay = usePaySettings(locationId)
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [editing, setEditing] = useState<PositionOut | null>(null)
  const rates = new Map(((pay.data?.data as PaySettingsOut | undefined)?.positions ?? []).map((p) => [p.position_id, p.rates]))
  const day = toIsoDate(today)
  // The open sheet follows the list, so a rate step removed inside it disappears at once.
  const open = editing && (setup.positions.find((p) => p.id === editing.id) ?? editing)

  return (
    <Section
      title="Stanowiska i stawki"
      description="Np. Sprzedawca, Kelner, Kucharz, Kierownik zmiany. Stawka za godzinę liczy wypłatę brutto. Zmiana stawki działa od wybranego dnia, więc minione miesiące się nie zmieniają."
    >
      <Card as="ul" kind="list" className="grid">
        {setup.positions.length === 0 && <li className="px-4 py-3 text-ink-muted">Nie ma jeszcze stanowisk.</li>}
        {setup.positions.map((p) => (
          <li key={p.id} className="flex flex-wrap items-start justify-between gap-x-3 border-b border-line px-4 py-1.5 last:border-b-0">
            <span className="grid min-h-(--touch) min-w-24 flex-1 content-center">
              <b>{p.name}</b>
              <span className="text-sm text-ink-muted">{`${p.employees} os.`}</span>
            </span>
            {pay.data && <RateNow steps={rates.get(p.id) ?? []} today={day} fallback="bez stawki" />}
            <Button
              variant="quiet"
              size="normal"
              aria-label={`Zmień stanowisko ${p.name}`}
              disabled={readOnly || !pay.data}
              onClick={() => setEditing(p)}
            >
              Zmień
            </Button>
          </li>
        ))}
      </Card>
      {failedToRead(pay) && (
        <ErrorState onRetry={() => void pay.refetch()}>
          {errorMessage(pay.error, 'Nie udało się wczytać stawek. Spróbuj jeszcze raz.')}
        </ErrorState>
      )}
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          create.mutate({ locationId, data: { name } }, { onSuccess: () => { setName(''); void queryClient.invalidateQueries() } })
        }}
      >
        <TextField label="Nowe stanowisko" className="min-w-48 flex-1" value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} />
        <Button type="submit" variant="secondary" size="normal" disabled={create.isPending || readOnly}>
          <Plus aria-hidden="true" size={20} />
          Dodaj
        </Button>
      </form>
      {create.error && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
      <Sheet open={open !== null} onOpenChange={(o) => !o && setEditing(null)} title={open?.name ?? ''}>
        {open && (
          <PositionForm key={open.id} position={open} steps={rates.get(open.id) ?? []} today={day} onDone={() => setEditing(null)} />
        )}
      </Sheet>
    </Section>
  )
}

// --------------------------------------------------------------------------------------------- shift types

function ShiftTypesSection({ locationId, setup }: { locationId: string; setup: LocationSetupOut }) {
  const { readOnly } = useManager()
  const [editing, setEditing] = useState<ShiftTypeOut | 'new' | null>(null)
  return (
    <Section
      title="Zmiany i godziny"
      description="Gdy koniec jest wcześniej niż początek, zmiana trwa do rana (np. 22–6)."
    >
      <Card as="ul" kind="list" className="grid">
        {setup.shift_types.length === 0 && <li className="px-4 py-3 text-ink-muted">Nie ma jeszcze zmian.</li>}
        {setup.shift_types.map((st) => (
          <li key={st.id} className="flex items-center justify-between gap-2 border-b border-line px-4 py-1.5 last:border-b-0">
            <span className="flex flex-wrap items-center gap-2">
              <b>{st.name}</b>
              <span>{shiftHours(st)}</span>
              {overnight(st) && (
                <Tag>
                  <Moon aria-hidden="true" size={16} />
                  do rana
                </Tag>
              )}
              {st.is_closing && <Tag>zamykająca</Tag>}
            </span>
            <Button
              variant="quiet"
              size="normal"
              onClick={() => setEditing(st)}
              disabled={readOnly}
              aria-label={`Zmień zmianę ${st.name}`}
            >
              Zmień
            </Button>
          </li>
        ))}
      </Card>
      <div>
        <Button variant="secondary" size="normal" onClick={() => setEditing('new')} disabled={readOnly}>
          <Plus aria-hidden="true" size={20} />
          Nowa zmiana
        </Button>
      </div>
      <Sheet
        open={editing !== null}
        onOpenChange={(open) => !open && setEditing(null)}
        title={editing === 'new' ? 'Nowa zmiana' : (editing?.name ?? '')}
      >
        {editing !== null && (
          <ShiftTypeForm
            key={editing === 'new' ? 'new' : editing.id}
            locationId={locationId}
            shiftType={editing === 'new' ? null : editing}
            onDone={() => setEditing(null)}
          />
        )}
      </Sheet>
    </Section>
  )
}

function ShiftTypeForm({
  locationId,
  shiftType,
  onDone,
}: {
  locationId: string
  shiftType: ShiftTypeOut | null
  onDone: () => void
}) {
  const create = useCreateShiftType()
  const update = useUpdateShiftType()
  const undo = useUndo()
  const remove = useDeleteShiftType({
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), `Usunięto zmianę „${shiftType?.name ?? ''}”.`) },
  })
  const queryClient = useQueryClient()
  const [name, setName] = useState(shiftType?.name ?? '')
  const [kind, setKind] = useState<'fixed' | 'flexible'>(shiftType?.kind ?? 'fixed')
  const [start, setStart] = useState(hhmm(shiftType?.start_time))
  const [end, setEnd] = useState(hhmm(shiftType?.end_time))
  const [closing, setClosing] = useState(shiftType?.is_closing ?? false)
  const [removing, setRemoving] = useState(false)
  const done = () => {
    void queryClient.invalidateQueries()
    onDone()
  }
  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    if (tooLong) return
    const data: ShiftTypeIn = {
      name,
      kind,
      start_time: start || null,
      end_time: end || null,
      is_closing: closing,
    }
    if (shiftType) update.mutate({ shiftTypeId: shiftType.id, data }, { onSuccess: done })
    else create.mutate({ locationId, data }, { onSuccess: done })
  }
  const error = create.error ?? update.error ?? remove.error
  const night = overnight({ start_time: start, end_time: end })
  const length = start && end ? spanHours(start, end) : 0
  // A 23-hour shift is more likely a typo than a plan: ask once before saving.
  const [longConfirmed, setLongConfirmed] = useState(false)
  const tooLong = kind === 'fixed' && length > 12 && !longConfirmed
  return (
    <form onSubmit={submit} className="grid gap-4">
      <TextField label="Nazwa" value={name} onChange={(e) => setName(e.target.value)} required maxLength={100} placeholder="np. Ranna" />
      <fieldset className="m-0 grid gap-1 border-0 p-0">
        <legend className="mb-1 font-semibold">Godziny</legend>
        <label className="flex min-h-(--touch) cursor-pointer items-center gap-3">
          <input type="radio" name="kind" className="size-6 accent-accent" checked={kind === 'fixed'} onChange={() => setKind('fixed')} />
          Stałe godziny
        </label>
        <label className="flex min-h-(--touch) cursor-pointer items-center gap-3">
          <input type="radio" name="kind" className="size-6 accent-accent" checked={kind === 'flexible'} onChange={() => setKind('flexible')} />
          Dowolne godziny (ustawisz je w obsadzie, np. dostawa)
        </label>
      </fieldset>
      <div className="grid grid-cols-2 gap-4">
        <TextField label="Od" type="time" value={start} onChange={(e) => setStart(e.target.value)} required={kind === 'fixed'} />
        <TextField label="Do" type="time" value={end} onChange={(e) => setEnd(e.target.value)} required={kind === 'fixed'} />
      </div>
      {night && !(kind === 'fixed' && length > 12) && (
        <p className="m-0 text-sm text-ink-muted">Ta zmiana kończy się następnego dnia rano.</p>
      )}
      {kind === 'fixed' && length > 12 && (
        <CheckField
          label={`Tak, ta zmiana trwa ${String(length).replace('.', ',')} godz.`}
          hint={night ? 'Kończy się następnego dnia. Sprawdź, czy godziny nie są zamienione.' : 'Sprawdź, czy godziny są dobre.'}
          checked={longConfirmed}
          onChange={(e) => setLongConfirmed(e.target.checked)}
        />
      )}
      <CheckField
        label="Zmiana zamykająca"
        hint="Ostatnia zmiana dnia. Grafikomat dzieli takie zmiany po równo."
        checked={closing}
        onChange={(e) => setClosing(e.target.checked)}
      />
      {shiftType && (
        <p className="m-0 text-sm text-ink-muted">Nowe godziny działają w grafikach, które ułożysz od teraz. Gotowe grafiki się nie zmienią.</p>
      )}
      {error && <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError>}
      <Button type="submit" wide disabled={create.isPending || update.isPending || tooLong}>
        Zapisz zmianę
      </Button>
      {shiftType && !removing && (
        <Button variant="danger" wide onClick={() => setRemoving(true)}>
          <Trash2 aria-hidden="true" size={20} />
          Usuń tę zmianę
        </Button>
      )}
      {shiftType && removing && (
        <Card kind="ask" role="alert" className="grid gap-3 border-cannot">
          <p className="m-0">
            <b>{`Usunąć zmianę „${shiftType.name}”?`}</b> Zniknie razem z obsadą na każdy dzień tygodnia i z wyjątkami.
            W ułożonych już grafikach zostaje. {CAN_RESTORE}
          </p>
          <Button
            variant="danger"
            wide
            disabled={remove.isPending}
            onClick={() => remove.mutate({ shiftTypeId: shiftType.id }, { onSuccess: done })}
          >
            Tak, usuń zmianę
          </Button>
          <Button variant="secondary" wide onClick={() => setRemoving(false)}>
            Zostaw
          </Button>
        </Card>
      )}
    </form>
  )
}

// --------------------------------------------------------------------------------------------- closed days

function ClosuresSection({ locationId, setup }: { locationId: string; setup: LocationSetupOut }) {
  const { readOnly } = useManager()
  const create = useCreateClosure()
  const undo = useUndo()
  const remove = useDeleteClosure({
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), 'Usunięto dzień zamknięcia.') },
  })
  const queryClient = useQueryClient()
  const [date, setDate] = useState('')
  const [note, setNote] = useState('')
  const refresh = () => void queryClient.invalidateQueries()

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    create.mutate(
      { locationId, data: { date, note } },
      {
        onSuccess: () => {
          setDate('')
          setNote('')
          refresh()
        },
      },
    )
  }

  return (
    <Section
      title="Dni zamknięcia"
      collapsible
      status={setup.closures.length > 0 ? countWords(setup.closures.length, ['dzień', 'dni', 'dni']) : 'nie ma żadnych'}
      description="Np. święta albo remont. Tego dnia nikt nie dostanie tu zmiany."
    >
      {setup.closures.length > 0 && (
        <ul className="m-0 grid list-none p-0">
          {setup.closures.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-grid py-1.5">
              <span>
                <b>{dayTitle(parseDate(c.date))}</b>
                {c.note && <span className="text-ink-muted"> ({c.note})</span>}
                {(c.in_draft || c.in_published) && (
                  <span className="block text-sm text-ink-muted">
                    {c.in_published ? 'Opublikowany grafik' : 'Szkic grafiku'} ma jeszcze zmiany w ten dzień. Ułóż grafik
                    od nowa{c.in_published ? ' i opublikuj go' : ''}, żeby zniknęły. Ułożenie od nowa zostawia tylko
                    przypięte zmiany, inne ręczne poprawki znikną.
                  </span>
                )}
              </span>
              <Button
                variant="quiet"
                size="normal"
                disabled={readOnly || remove.isPending}
                onClick={() => remove.mutate({ closureId: c.id }, { onSuccess: refresh })}
                aria-label={`Usuń dzień zamknięcia: ${dayTitle(parseDate(c.date))}`}
              >
                Usuń
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-start">
        <DateField label="Dzień" value={date} onChange={setDate} required />
        <TextField label="Powód (nieobowiązkowo)" className="sm:col-span-2" value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} placeholder="np. Boże Narodzenie" />
        <div className="grid gap-2 sm:col-span-2 lg:col-span-4">
          {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
          {remove.isError && <InlineError>{errorMessage(remove.error, NETWORK_PROBLEM)}</InlineError>}
          <div>
            <Button type="submit" variant="secondary" size="normal" disabled={create.isPending || readOnly}>
              <Plus aria-hidden="true" size={20} />
              Dodaj dzień zamknięcia
            </Button>
          </div>
        </div>
      </form>
    </Section>
  )
}
