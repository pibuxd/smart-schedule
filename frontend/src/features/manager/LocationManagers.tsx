import { useQueryClient } from '@tanstack/react-query'
import { Trash2, UserMinus, UserRoundCheck } from 'lucide-react'
import { useState } from 'react'

import type { EmployeeOut, ManagerOut } from '../../api/generated/model'
import { useRemoveEmployee } from '../../api/generated/staffing/staffing'
import { useLocationManagers, useMakeManager, useRemoveManager } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { ConfirmSheet } from '../../components/ui/confirm'
import { Section, Tag } from '../../components/ui/field'
import { InlineError, Loading } from '../../components/ui/status'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { prettyPhone } from '../auth/phone'
import { useManager } from './ManagerContext'
import { CAN_RESTORE, deletionId, useUndo } from './undo'
import { shifts } from './words'

const nameOf = (p: { first_name: string; last_name: string; phone: string }) =>
  `${p.first_name} ${p.last_name}`.trim() || prettyPhone(p.phone)

/** The managers of the location: only the owner sees them and changes who they are. */
function useManagersOf(locationId: string) {
  const { role } = useManager()
  const query = useLocationManagers(locationId, { query: { enabled: role === 'owner' } })
  return { query, managers: query.data?.data as ManagerOut[] | undefined }
}

/** What is left of the person's access once they stop running this location. */
function afterwards(manager: ManagerOut, leave: boolean): string {
  const here = !leave && Boolean(manager.employee_id)
  const elsewhere = manager.also_works_in.join(', ')
  if (manager.also_manages.length > 0) return `Dalej będzie kierownikiem w: ${manager.also_manages.join(', ')}.`
  if (here) return elsewhere ? `Zostanie pracownikiem tutaj i w: ${elsewhere}.` : 'Zostanie w nim pracownikiem.'
  if (elsewhere) return `Zostanie pracownikiem w: ${elsewhere}.`
  return 'Straci dostęp do firmy w Grafikomacie.'
}

const FREED = 'Zmiany, które się jeszcze nie zaczęły, staną się wolne. Dawne zmiany i godziny zostają.'
/** What "Cofnij" is offered for after "Usuń z lokalu". */
const REMOVED = 'Usunięto osobę z lokalu.'

/** How many shifts somebody who leaves the location still has. The counts are of all their locations, so nothing is said
 * about a person who works in others too. */
function ShiftsLeft({ employee }: { employee: EmployeeOut }) {
  if ((employee.other_location_names ?? []).length > 0) return null
  const published = employee.published_shifts ?? 0
  const drafted = employee.draft_shifts ?? 0
  return (
    <>
      {published > 0 && (
        <p className="m-0 rounded-sm bg-prefer-not-soft px-3 py-2 text-ink">
          {`Ta osoba ma jeszcze ${shifts(published)} w opublikowanym grafiku. Po usunięciu wpisz na nie kogoś innego.`}
        </p>
      )}
      {drafted > 0 && (
        <p className="m-0 rounded-sm bg-prefer-not-soft px-3 py-2 text-ink">
          {`Ta osoba ma ${shifts(drafted)} w szkicu grafiku. Po usunięciu ułóż grafik od nowa albo wpisz kogoś ręcznie.`}
        </p>
      )}
    </>
  )
}

/** Who runs the location besides the owner, also those who work no shifts and are on no other list. `employees`: the
 * people of the location, for what a manager who works shifts leaves behind. */
export function ManagersSection({ locationId, employees }: { locationId: string; employees: EmployeeOut[] }) {
  const { role, readOnly } = useManager()
  const { query, managers } = useManagersOf(locationId)
  const queryClient = useQueryClient()
  const undo = useUndo()
  const remove = useRemoveManager({
    mutation: {
      onSuccess: (response, sent) => {
        undo.offer(deletionId(response), sent.params?.leave ? REMOVED : 'Odebrano rolę kierownika.')
        void queryClient.invalidateQueries()
      },
    },
  })
  const [asking, setAsking] = useState<{ manager: ManagerOut; leave: boolean } | null>(null)
  if (role !== 'owner') return null

  const ask = (manager: ManagerOut, leave: boolean) => {
    remove.reset()
    setAsking({ manager, leave })
  }
  const name = asking ? nameOf(asking.manager) : ''
  const leaving = asking?.leave ? employees.find((e) => e.id === asking.manager.employee_id) : undefined
  return (
    <Section
      title={managers ? `Kierownicy (${managers.length})` : 'Kierownicy'}
      description="Kierownik układa grafik tego lokalu i widzi dane jego pracowników. Ty jako właściciel zarządzasz każdym lokalem. Pracownika zrobisz kierownikiem przez „Zmień” przy jego nazwisku."
    >
      {query.isPending && <Loading>Wczytuję kierowników…</Loading>}
      {failedToRead(query) && (
        <InlineError>{errorMessage(query.error, 'Nie udało się wczytać kierowników. Spróbuj jeszcze raz.')}</InlineError>
      )}
      {managers?.length === 0 && <p className="m-0 text-ink-muted">Tym lokalem zarządza tylko właściciel.</p>}
      {managers && managers.length > 0 && (
        <ul className="m-0 grid list-none overflow-hidden rounded-md border border-line bg-surface p-0">
          {managers.map((manager) => (
            <li
              key={manager.id}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line px-4 py-3 last:border-b-0"
            >
              <span className="grid">
                <b>{nameOf(manager)}</b>
                <span className="text-sm text-ink-muted tabular-nums">{prettyPhone(manager.phone)}</span>
              </span>
              <span className="flex flex-wrap items-center gap-2">
                {manager.employee_id && <Tag>Pracuje na zmianach</Tag>}
                {manager.employee_id && (
                  <Button
                    variant="quiet"
                    size="normal"
                    disabled={readOnly}
                    onClick={() => ask(manager, false)}
                    aria-label={`Odbierz rolę kierownika: ${nameOf(manager)}`}
                  >
                    <UserMinus aria-hidden="true" size={18} />
                    Odbierz rolę kierownika
                  </Button>
                )}
                <Button
                  variant="danger"
                  size="normal"
                  disabled={readOnly}
                  onClick={() => ask(manager, true)}
                  aria-label={`Usuń z lokalu: ${nameOf(manager)}`}
                >
                  <Trash2 aria-hidden="true" size={18} />
                  Usuń z lokalu
                </Button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <ConfirmSheet
        open={asking !== null}
        onOpenChange={(open) => !open && setAsking(null)}
        title={asking?.leave ? `Usunąć z lokalu: ${name}?` : `Odebrać rolę kierownika: ${name}?`}
        confirmLabel={asking?.leave ? 'Tak, usuń z lokalu' : 'Tak, odbierz rolę'}
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          asking &&
          remove.mutate(
            { locationId, managerId: asking.manager.id, params: { leave: asking.leave } },
            { onSuccess: () => setAsking(null) },
          )
        }
      >
        {asking && (
          <p className="m-0">
            Przestanie zarządzać tym lokalem. {afterwards(asking.manager, asking.leave)}
            {asking.leave && asking.manager.employee_id && ` ${FREED}`} {CAN_RESTORE}
          </p>
        )}
        {leaving && <ShiftsLeft employee={leaving} />}
      </ConfirmSheet>
    </Section>
  )
}

/** "Zrób kierownikiem tego lokalu": at once, without an invitation. Asks once more, because a manager sees everyone's
 * data. */
export function PromoteEmployee({
  employee,
  locationId,
  onDone,
}: {
  employee: EmployeeOut
  locationId: string
  onDone: () => void
}) {
  const { managers } = useManagersOf(locationId)
  const queryClient = useQueryClient()
  const promote = useMakeManager({ mutation: { onSuccess: () => void queryClient.invalidateQueries() } })
  const [asking, setAsking] = useState(false)
  // Nobody who has not logged in yet, the owner, or somebody who is a manager here already.
  if (!managers || employee.invited || employee.is_owner || managers.some((m) => m.employee_id === employee.id)) return null
  if (!asking) {
    return (
      <Button variant="secondary" size="normal" wide onClick={() => setAsking(true)}>
        <UserRoundCheck aria-hidden="true" size={18} />
        Zrób kierownikiem tego lokalu
      </Button>
    )
  }
  return (
    <div role="alert" className="grid gap-3 rounded-md border border-control bg-surface p-4">
      <p className="m-0">
        <b>{`Zrobić kierownikiem: ${nameOf(employee)}?`}</b> Od razu będzie układać grafik tego lokalu i zobaczy dane jego
        pracowników, także stawki i numery kont. Dalej może pracować na zmianach.
      </p>
      {promote.isError && <InlineError>{errorMessage(promote.error, NETWORK_PROBLEM)}</InlineError>}
      <Button
        wide
        disabled={promote.isPending}
        onClick={() => promote.mutate({ locationId, data: { employee_id: employee.id } }, { onSuccess: onDone })}
      >
        Tak, zrób kierownikiem
      </Button>
      <Button variant="secondary" wide onClick={() => setAsking(false)}>
        Zostaw
      </Button>
    </div>
  )
}

/** "Usuń z lokalu": unlike switching off, the person leaves; it can be undone for a day in "Usunięte" (docs/plan.md 96).
 * A person who also works in other locations leaves only this one. The owner removes a manager of this location
 * together with the role. */
export function RemoveEmployee({
  employee,
  locationId,
  onDone,
}: {
  employee: EmployeeOut
  locationId: string
  onDone: () => void
}) {
  const { role } = useManager()
  const { query, managers } = useManagersOf(locationId)
  const queryClient = useQueryClient()
  const undo = useUndo()
  const mutation = {
    onSuccess: (response: { data: unknown }) => {
      undo.offer(deletionId(response), employee.invited ? 'Anulowano zaproszenie.' : REMOVED)
      void queryClient.invalidateQueries()
    },
  }
  const removeEmployee = useRemoveEmployee({ mutation })
  const removeManager = useRemoveManager({ mutation })
  const [asking, setAsking] = useState(false)
  const name = `${employee.first_name} ${employee.last_name}`.trim() || 'Ta osoba'
  const others = employee.other_location_names ?? []
  // Nobody who has joined yet: what ends is the invitation, and the person goes from the list with it.
  const invited = Boolean(employee.invited)
  const manager = managers?.find((m) => m.employee_id === employee.id)
  // Until the owner's list of managers is here, it is not known whether the role goes too.
  const unknown = role === 'owner' && employee.is_manager && !employee.is_owner && !managers
  const pending = removeEmployee.isPending || removeManager.isPending
  const error = removeEmployee.error ?? removeManager.error
  // Managers and the owner are taken off the list, and switched off the schedule, only by the owner.
  if (employee.can_remove === false) {
    return (
      <p className="m-0 text-sm text-ink-muted">
        {`Tylko właściciel firmy może tę osobę ${employee.is_active ? 'wyłączyć z grafiku' : 'przywrócić do grafiku'} albo usunąć z lokalu.`}
      </p>
    )
  }
  if (!asking) {
    return (
      <div className="grid gap-2">
        <Button variant="danger" size="normal" wide disabled={unknown} onClick={() => setAsking(true)}>
          <Trash2 aria-hidden="true" size={18} />
          {invited ? 'Anuluj zaproszenie' : 'Usuń z lokalu'}
        </Button>
        {unknown && failedToRead(query) && <InlineError>{errorMessage(query.error, NETWORK_PROBLEM)}</InlineError>}
      </div>
    )
  }
  const question = invited ? `Anulować zaproszenie: ${name}?` : `Usunąć z lokalu: ${name}?`
  const what = () => {
    if (manager) return `Przestanie zarządzać tym lokalem i w nim pracować. ${afterwards(manager, true)}`
    if (others.length > 0) return `Przestanie pracować w tym lokalu i zostanie w: ${others.join(', ')}.`
    if (invited) return 'Zniknie z listy razem z tym, co dla niej ustawiono. Możesz ją potem zaprosić od nowa.'
    if (employee.is_owner) return 'Zniknie z listy pracowników i nie dostanie nowych zmian. Dalej będzie właścicielem.'
    if (employee.is_manager) return 'Zniknie z listy pracowników i nie dostanie nowych zmian. Dalej będzie kierownikiem.'
    return 'Zniknie z listy i straci dostęp do firmy w Grafikomacie.'
  }
  const onSuccess = onDone
  return (
    <div role="alert" className="grid gap-3 rounded-md border border-cannot bg-surface p-4">
      <p className="m-0">
        <b>{question}</b> {`${what()} ${FREED} ${CAN_RESTORE}`}
      </p>
      <ShiftsLeft employee={employee} />
      {error ? <InlineError>{errorMessage(error, NETWORK_PROBLEM)}</InlineError> : null}
      <Button
        variant="danger"
        wide
        disabled={pending}
        onClick={() =>
          manager
            ? removeManager.mutate({ locationId, managerId: manager.id, params: { leave: true } }, { onSuccess })
            : removeEmployee.mutate({ employeeId: employee.id, params: { location_id: locationId } }, { onSuccess })
        }
      >
        {invited ? 'Tak, anuluj zaproszenie' : 'Tak, usuń z lokalu'}
      </Button>
      <Button variant="secondary" wide onClick={() => setAsking(false)}>
        Zostaw
      </Button>
    </div>
  )
}
