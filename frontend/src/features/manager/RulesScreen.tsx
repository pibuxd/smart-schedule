import {
  closestCenter,
  DndContext,
  type DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from '@dnd-kit/core'
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { useQueryClient } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, GripVertical, Info } from 'lucide-react'
import { useId, useState } from 'react'

import { useManagerOffers } from '../../api/generated/marketplace/marketplace'
import type { LocationOut, ManagerOffersOut, PreviewOut, RuleItemIn, RuleItemOut, RulesOut } from '../../api/generated/model'
import { usePreviewScopeRules, useSaveScopeRules, useScopeRules } from '../../api/generated/rules/rules'
import { useLocationDetail, useUpdateLocation } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { CheckField, inputClass, Tag } from '../../components/ui/field'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { dragWords } from '../../lib/drag-words'
import { useManager } from './ManagerContext'
import { AssistantRulesTable } from './AssistantRulesTable'

type Scope = 'location' | 'group'
type Item = RuleItemOut

// Parameters that point at a location's positions or shift types: a group list does not show them.
const LOCATION_PARAMS = new Set(['position', 'shift_type'])

const PARAM_LABEL: Record<string, string> = {
  hours: 'Godzin przerwy co najmniej',
  days: 'Dni z rzędu najwyżej',
  shifts: 'Zmian w tygodniu najwyżej',
  max_hours: 'Godzin w ciągu dnia najwyżej',
  rest_hours: 'Godzin wolnego bez przerwy co najmniej',
  tolerance_pct: 'Zapas ponad maksimum, w procentach',
  count: 'Ile osób co najmniej',
  position: 'Stanowisko',
  shift_type: 'Zmiana',
}

const toPayload = (items: Item[]): RuleItemIn[] =>
  items.map(({ code, enabled, is_hard, params }) => ({ code, enabled, is_hard, params }))

/**
 * One list of rules: the order is the importance (drag, or the arrows), a switch for each, "bez wyjątków" for the
 * ones that must never be broken. Before saving, the manager sees what the change would mean on the last schedule.
 */
export function RulesScreen({ scope, scopeId }: { scope: Scope; scopeId: string }) {
  const rules = useScopeRules(scope, scopeId)
  if (rules.isPending) return <Loading>Wczytuję zasady…</Loading>
  if (failedToRead(rules)) {
    return (
      <ErrorState onRetry={() => void rules.refetch()}>
        {errorMessage(rules.error, 'Nie udało się wczytać zasad. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = rules.data.data as RulesOut
  return (
    <div className="grid gap-8">
      {scope === 'location' && (
        <>
          <AssistantRulesTable locationId={scopeId} compact />
          <h2 className="m-0 text-lg font-semibold">Domyślne zasady lokalu</h2>
        </>
      )}
      <RulesEditor key={JSON.stringify(data.items)} data={data} scope={scope} scopeId={scopeId} />
      {scope === 'location' && <HandoverRule locationId={scopeId} />}
    </div>
  )
}

/**
 * "Przejęcie oddanej zmiany bez zatwierdzania": not a rule for arranging the schedule, so it is saved at once
 * and has no preview. On: "Weź zmianę" moves the shift right away when the person can take it.
 */
export function HandoverRule({ locationId }: { locationId: string }) {
  const { readOnly, companyId } = useManager()
  const location = useLocationDetail(locationId)
  const offers = useManagerOffers({ company_id: companyId })
  // Volunteers who said "Weź zmianę" before the switch still wait for the manager: say so, or they stay stuck.
  const waiting =
    offers.data?.status === 200
      ? ((offers.data.data as ManagerOffersOut).offers ?? []).filter(
          (o) => o.status === 'claimed' && o.shift.location_id === locationId,
        ).length
      : 0
  const update = useUpdateLocation()
  const queryClient = useQueryClient()
  const [saved, setSaved] = useState(false)
  if (location.isPending) return <Loading>Wczytuję ustawienie oddanych zmian…</Loading>
  if (failedToRead(location)) {
    return (
      <ErrorState onRetry={() => void location.refetch()}>
        {errorMessage(location.error, 'Nie udało się wczytać ustawienia oddanych zmian. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = location.data.data as LocationOut
  const toggle = (on: boolean) => {
    setSaved(false)
    update.mutate(
      { locationId, data: { handover_without_approval: on } },
      {
        onSuccess: () => {
          setSaved(true)
          void queryClient.invalidateQueries()
        },
      },
    )
  }
  return (
    <section aria-labelledby="handover" className="grid gap-2">
      <h2 id="handover" className="m-0 text-xl font-extrabold">
        Oddane zmiany
      </h2>
      <div className="rounded-md border border-line bg-surface p-3">
        <CheckField
          label="Przejęcie oddanej zmiany bez zatwierdzania"
          hint={
            <>
              Pierwsza osoba, która weźmie zmianę, dostaje ją od razu. Najpierw sprawdzamy dyspozycje, inne zmiany,
              stanowisko i zasady „bez wyjątków”. Dostaniesz powiadomienie.
            </>
          }
          checked={data.handover_without_approval}
          disabled={readOnly || update.isPending}
          onChange={(e) => toggle(e.target.checked)}
        />
        {saved && (
          <p role="status" className="m-0 font-semibold text-ink">
            Zapisane.
          </p>
        )}
        {data.handover_without_approval && waiting > 0 && (
          <p className="m-0 mt-2 rounded-sm border border-line bg-paper px-3 py-2">
            {waiting === 1
              ? 'Jedna oddana zmiana z tego lokalu nadal czeka na Twoją decyzję, bo ktoś zgłosił się do niej przed włączeniem tego ustawienia.'
              : `${waiting} oddane zmiany z tego lokalu nadal czekają na Twoją decyzję, bo ktoś zgłosił się do nich przed włączeniem tego ustawienia.`}{' '}
            Zdecyduj w „Oddane zmiany”.
          </p>
        )}
        {update.isError && <InlineError>{errorMessage(update.error, NETWORK_PROBLEM)}</InlineError>}
      </div>
    </section>
  )
}

function RulesEditor({ data, scope, scopeId }: { data: RulesOut; scope: Scope; scopeId: string }) {
  const { readOnly } = useManager()
  const [items, setItems] = useState<Item[]>(data.items)
  const [checking, setChecking] = useState(false)
  const [explained, setExplained] = useState(false)
  const explanationId = useId()
  const preview = usePreviewScopeRules()
  const save = useSaveScopeRules()
  const queryClient = useQueryClient()
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  )
  const payload = (list: Item[]) => ({
    items: toPayload(list),
    ...(scope === 'location' && data.group && {
      local_overrides: list.filter((item) => item.source === 'location').map((item) => item.code),
    }),
  })
  const dirty = JSON.stringify(payload(items)) !== JSON.stringify(payload(data.items))

  const change = (code: string, patch: Partial<Item>) =>
    setItems((now) => now.map((item, index) => {
      if (item.code !== code) return item
      const next = { ...item, ...patch }
      if (scope === 'location' && next.group_value && patch.source === undefined) {
        next.source = matchesGroup(next, index) ? 'group' : 'location'
      }
      return next
    }))
  const move = (from: number, to: number, restore = false) => {
    if (to < 0 || to >= items.length) return
    setItems((now) => {
      const reordered = arrayMove(now, from, to)
      const item = reordered[to]
      if (scope === 'location' && item.group_value) {
        reordered[to] = { ...item, source: restore || matchesGroup(item, to) ? 'group' : 'location' }
      }
      return reordered
    })
  }
  const onDragEnd = ({ active, over }: DragEndEvent) => {
    if (!over || active.id === over.id) return
    const from = items.findIndex((i) => i.code === active.id)
    const to = items.findIndex((i) => i.code === over.id)
    move(from, to)
  }
  const check = () => {
    setChecking(true)
    preview.mutate({ scope, scopeId, data: payload(items) })
  }
  const confirm = () =>
    save.mutate(
      { scope, scopeId, data: payload(items) },
      {
        onSuccess: () => {
          setChecking(false)
          void queryClient.invalidateQueries()
        },
      },
    )

  const hardCount = items.filter((item) => item.enabled && item.is_hard).length
  const hardWarning = hardCount >= 3 && (
    <p role="status" className="m-0 rounded-md bg-prefer-not-soft p-3">
      Liczba zasad bez wyjątków: {hardCount}. Gdy nie da się spełnić ich razem, część zmian może zostać bez obsady.
    </p>
  )
  const result = preview.data?.data as PreviewOut | undefined
  let place = 0

  return (
    <div className="grid gap-5">
      <div className="grid gap-2">
        <div className="flex items-center gap-1">
          <h2 className="m-0 text-xl font-extrabold">
            {scope === 'group' ? `Zasady wspólne: ${data.name}` : 'Zasady lokalu'}
          </h2>
          <button
            type="button"
            aria-label="Wyjaśnij: zasady"
            aria-expanded={explained}
            aria-controls={explanationId}
            onClick={() => setExplained((open) => !open)}
            className="grid min-h-(--touch) min-w-(--touch) shrink-0 cursor-pointer place-items-center rounded-full text-accent"
          >
            <span className="grid size-8 place-items-center rounded-full border-2 border-control bg-surface hover:bg-accent-soft">
              <Info aria-hidden="true" size={18} />
            </span>
          </button>
        </div>
        <p className="m-0 max-w-[75ch] text-ink-muted">Im wyżej, tym ważniejsza zasada.</p>
        {explained && (
          <p id={explanationId} className="m-0 max-w-[75ch] text-sm text-ink-muted">
            „Bez wyjątków” zaznacz tam, gdzie wolisz zmianę bez obsady niż złamaną zasadę.
            {scope === 'location' && data.group
              ? ` Zasady z grupy „${data.group.name}” obowiązują też tutaj. Zasada zmieniona w tym lokalu przestaje iść za grupą.`
              : ''}
            {scope === 'group' ? ' Każdy lokal może je u siebie zmienić albo wyłączyć.' : ''}
          </p>
        )}
        <p className="m-0 max-w-[75ch] text-sm text-ink-muted">
          Grafikomat nie sprawdza Kodeksu pracy. Za zgodność grafiku z prawem odpowiadasz Ty. Zasady o odpoczynku i
          czasie pracy można złamać, gdy brakuje ludzi, chyba że zaznaczysz „Bez wyjątków”.
        </p>
      </div>

      {hardWarning}
      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragEnd={onDragEnd}
        accessibility={dragWords(
          (id) => `${items.findIndex((i) => i.code === id) + 1}, ${items.find((i) => i.code === id)?.label}`,
          'Spacja podnosi zasadę, strzałki w górę i w dół ją przenoszą, spacja upuszcza, Escape przerywa.',
        )}
      >
        <SortableContext items={items.map((i) => i.code)} strategy={verticalListSortingStrategy}>
          <ol className="m-0 grid list-none gap-2 p-0">
            {items.map((item, index) => {
              if (item.enabled) place += 1
              return (
                <RuleCard
                  key={item.code}
                  item={item}
                  place={item.enabled ? place : null}
                  index={index}
                  last={index === items.length - 1}
                  scope={scope}
                  data={data}
                  disabled={readOnly}
                  onChange={(patch) => change(item.code, patch)}
                  onMove={move}
                />
              )
            })}
          </ol>
        </SortableContext>
      </DndContext>

      <div
        className={cn(
          // On a phone the buttons keep clear of the assistant's button in the corner.
          '-mx-4 flex flex-wrap items-center gap-3 border-t border-line bg-paper py-3 pr-20 pl-4 sm:pr-4',
          dirty && 'sticky bottom-0 z-20 shadow-sheet',
        )}
      >
        <Button onClick={check} disabled={!dirty || readOnly || preview.isPending}>
          Sprawdź i zapisz
        </Button>
        <Button variant="quiet" size="normal" disabled={!dirty} onClick={() => setItems(data.items)}>
          Cofnij zmiany
        </Button>
        {!dirty && <span className="text-ink-muted">Wszystko zapisane.</span>}
      </div>

      <Sheet open={checking} onOpenChange={setChecking} title="Co się zmieni?">
        <div className="grid gap-4">
          {preview.isPending && <Loading>Sprawdzam ostatni grafik…</Loading>}
          {preview.isError && <InlineError>{errorMessage(preview.error, NETWORK_PROBLEM)}</InlineError>}
          {hardWarning}
          {result && <PreviewText result={result} />}
          {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
          <Button wide onClick={confirm} disabled={save.isPending || preview.isPending || preview.isError}>
            Zapisz zasady
          </Button>
          <Button variant="secondary" wide onClick={() => setChecking(false)}>
            Wróć do listy
          </Button>
        </div>
      </Sheet>
    </div>
  )
}

function PreviewText({ result }: { result: PreviewOut }) {
  if (!result.period) {
    return (
      <p className="m-0">
        Nie ma jeszcze grafiku. Zasady zadziałają przy następnym układaniu.
      </p>
    )
  }
  return (
    <div className="grid gap-3">
      <p className="m-0 text-ink-muted">Tak ostatni grafik ({result.period}) wypada przy nowych zasadach. Nie układaliśmy go od nowa, więc
        następny grafik może się zmienić bardziej, niż tu widać.</p>
      {result.lines.length === 0 ? (
        <p className="m-0">Dla ostatniego grafiku to niczego nie zmienia.</p>
      ) : (
        <ul className="m-0 grid gap-2 pl-5">
          {result.lines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      {result.manager_rules_before !== null && result.manager_rules_after !== null && (
        <p className="m-0 rounded-sm border border-line bg-surface px-3 py-2">
          Zgodność z zasadami kierownika: <b>{Math.round(result.manager_rules_before)} %</b> →{' '}
          <b>{Math.round(result.manager_rules_after)} %</b>
        </p>
      )}
    </div>
  )
}

const SOURCE: Record<string, { text: string; tone: 'muted' | 'accent' | 'warn' } | null> = {
  group: { text: 'z grupy', tone: 'muted' },
  location: { text: 'zmienione w tym lokalu', tone: 'accent' },
  own: { text: 'tylko w tym lokalu', tone: 'accent' },
  off: null,
}

function matchesGroup(item: Item, index: number) {
  const group = item.group_value
  return group && group.position === index + 1 && group.enabled === item.enabled &&
    group.is_hard === item.is_hard && JSON.stringify(group.params) === JSON.stringify(item.params)
}

function RuleCard({
  item,
  place,
  index,
  last,
  scope,
  data,
  disabled,
  onChange,
  onMove,
}: {
  item: Item
  place: number | null
  index: number
  last: boolean
  scope: Scope
  data: RulesOut
  disabled: boolean
  onChange: (patch: Partial<Item>) => void
  onMove: (from: number, to: number, restore?: boolean) => void
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: item.code,
    attributes: { roleDescription: 'uchwyt do przenoszenia' },
  })
  const lockedHere = scope === 'group' && item.location_only
  const differsFromGroup = scope === 'location' && item.source === 'location'
  const source = scope === 'location' ? SOURCE[item.source] : null

  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={cn(
        'grid grid-cols-[auto_1fr] gap-3 rounded-md border bg-surface p-3',
        item.enabled ? 'border-line' : 'border-dashed border-line bg-paper',
        isDragging && 'relative z-30 border-accent shadow-sheet',
      )}
    >
      <div className="grid content-start justify-items-center gap-1">
        <span
          className={cn('grid size-10 place-items-center rounded-sm text-lg font-extrabold tabular-nums', place ? 'bg-ink text-accent-ink' : 'bg-grid text-ink-muted')}
          aria-label={place ? `Miejsce ${place}` : 'Wyłączona'}
        >
          {place ?? '–'}
        </span>
        <button
          type="button"
          className="grid min-h-(--touch) min-w-(--touch) cursor-grab touch-none place-items-center rounded-sm text-ink-muted hover:bg-accent-soft active:cursor-grabbing"
          aria-label={`Przeciągnij: ${item.label}`}
          disabled={disabled}
          {...attributes}
          {...listeners}
        >
          <GripVertical aria-hidden="true" size={22} />
        </button>
      </div>
      <div className="grid gap-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="grid gap-0.5">
            <span className="flex flex-wrap items-center gap-2">
              <b className="text-lg">{item.label}</b>
              {source && <Tag tone={source.tone}>{source.text}</Tag>}
            </span>
            <span className="text-sm text-ink-muted">{item.description}</span>
          </div>
          <span className="flex gap-1">
            <Button variant="quiet" size="normal" className="min-w-(--touch) px-2" aria-label={`Wyżej: ${item.label}`} disabled={disabled || index === 0} onClick={() => onMove(index, index - 1)}>
              <ArrowUp aria-hidden="true" size={20} />
            </Button>
            <Button variant="quiet" size="normal" className="min-w-(--touch) px-2" aria-label={`Niżej: ${item.label}`} disabled={disabled || last} onClick={() => onMove(index, index + 1)}>
              <ArrowDown aria-hidden="true" size={20} />
            </Button>
          </span>
        </div>

        {lockedHere ? (
          <p className="m-0 text-sm text-ink-muted">Tę zasadę ustawia się w każdym lokalu osobno, bo dotyczy jego stanowisk i zmian.</p>
        ) : (
          <div className="flex flex-wrap items-start gap-x-6 gap-y-1">
            <CheckField
              label="Włączona"
              checked={item.enabled}
              disabled={disabled}
              onChange={(e) => onChange({ enabled: e.target.checked, is_hard: e.target.checked ? item.is_hard : false })}
            />
            <CheckField
              label="Bez wyjątków"
              hint={item.code === 'target_hours' ? 'Dopuszcza do 10 % odchylenia od celu.' : undefined}
              checked={item.is_hard}
              disabled={disabled || !item.enabled}
              onChange={(e) => onChange({ is_hard: e.target.checked })}
            />
            {item.param_names.filter((name) => scope === 'location' || !LOCATION_PARAMS.has(name)).map((name) => (
              <ParamInput key={name} name={name} item={item} data={data} disabled={disabled || !item.enabled} onChange={onChange} />
            ))}
          </div>
        )}
        {differsFromGroup && item.group_value && (
          <div>
            <Button
              variant="quiet"
              size="normal"
              disabled={disabled}
              onClick={() => {
                const group = item.group_value!
                onChange({ enabled: group.enabled, is_hard: group.is_hard, params: group.params, source: 'group' })
                if (index !== group.position - 1) onMove(index, group.position - 1, true)
              }}
            >
              Przywróć jak w grupie
            </Button>
          </div>
        )}
      </div>
    </li>
  )
}

function ParamInput({
  name,
  item,
  data,
  disabled,
  onChange,
}: {
  name: string
  item: Item
  data: RulesOut
  disabled: boolean
  onChange: (patch: Partial<Item>) => void
}) {
  const value = item.params[name]
  const set = (next: unknown) => onChange({ params: { ...item.params, [name]: next } })
  const id = `${item.code}-${name}`
  if (name === 'position' || name === 'shift_type') {
    const options = name === 'position' ? data.positions : data.shift_types
    return (
      <label htmlFor={id} className="grid gap-1 text-sm font-semibold">
        {PARAM_LABEL[name]}
        <select id={id} className={cn(inputClass, 'min-w-44')} value={(value as string) ?? ''} disabled={disabled} onChange={(e) => set(e.target.value || null)}>
          <option value="">{item.code === 'experience_mix' ? 'Wszystkie stanowiska' : 'Wybierz…'}</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </select>
      </label>
    )
  }
  return (
    <label htmlFor={id} className="grid gap-1 text-sm font-semibold">
      {PARAM_LABEL[name] ?? name}
      <input
        id={id}
        type="number"
        inputMode="numeric"
        min={name === 'tolerance_pct' ? 0 : 1}
        className={cn(inputClass, 'w-24 tabular-nums')}
        value={typeof value === 'number' ? value : ''}
        disabled={disabled}
        onChange={(e) => set(e.target.value === '' ? null : Number(e.target.value))}
      />
    </label>
  )
}
