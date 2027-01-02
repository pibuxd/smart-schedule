import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { CircleAlert, Clock, Pin, PinOff, Plus, ShieldAlert, Trash2 } from 'lucide-react'
import { type ReactNode, type RefObject, useEffect, useRef, useState } from 'react'

import type { CandidateOut, CheckOut, ShiftExplanationOut, SlotEventOut, VersionShiftOut } from '../../api/generated/model'
import {
  useAddScheduleSeat,
  useChangeAssignments,
  useCheckScheduleChanges,
  useExplainShift,
  usePinShift,
  useRemoveScheduleSeat,
} from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { Disclosure } from '../../components/ui/disclosure'
import { Drawer } from '../../components/ui/drawer'
import { CardTitle } from '../../components/ui/heading'
import { Sheet } from '../../components/ui/sheet'
import { ErrorState, InlineError, Loading, Note } from '../../components/ui/status'
import { StateIcon } from '../availability/StateIcon'
import { errorMessage, failedToRead, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { shortTime } from '../../lib/dates'
import { ClashQuestion } from './ClashQuestion'
import { PlannedHours } from './OwnHours'
import { isOwnShift, percent } from './schedule-grid'
import type { Breach } from './schedule-leading'
import { differenceText, hasStarted } from '../schedule/hours'
import { useManager } from './ManagerContext'
import { WorkedHoursForm } from './WorkedHours'
import { dateTimeText, people, shortDay } from './words'

const WISH_LABEL: Record<CandidateOut['wish'], string> = {
  prefer: 'chętnie',
  neutral: 'mogę',
  cannot: 'nie mogę',
}

/** So many people who can take the shift stay in view; the rest unfolds. */
const PEOPLE_SHOWN = 6

/**
 * One shift, in the order of the work: who has it, who can take it (the best first, with what it costs) and who cannot,
 * then why it is so, its hours and its place. In an editable draft the manager puts someone in, leaves the shift empty, or
 * pins the person so arranging again keeps them. With `side` it is a panel beside the schedule that stays open after a
 * change, so a manager who fills the empty shifts one after another never loses sight of them.
 */
export function ShiftSheet({
  versionId,
  locationId,
  shift,
  breaches,
  side,
  opener,
  editable,
  published = false,
  onNextHole,
  onClose,
}: {
  versionId: string
  locationId: string
  shift: VersionShiftOut | null
  /** The rules it breaks (`breachesByShift`). */
  breaches?: Breach[]
  /** The edge of the window it does not cover the shift from; null = no room beside the schedule, so over it. */
  side: 'left' | 'right' | null
  opener: RefObject<HTMLElement | null>
  editable: boolean
  /** A published version: the manager can set the hours a person really works ("Zmień godziny"). */
  published?: boolean
  /** Goes on to the next shift without a person; absent when there is none. */
  onNextHole?: () => void
  onClose: () => void
}) {
  // The shift changed last in the panel, and how many times: each time the card starts anew, under "Zapisane.".
  const [saved, setSaved] = useState({ shiftId: '', times: 0 })
  const title = shift ? `${shift.shift_type_name || 'Zmiana'}, ${shortDay(shift.date)}` : ''
  const description = shift ? `${shortTime(shift.start_time)}–${shortTime(shift.end_time)} · ${shift.position_name}` : undefined
  const isSaved = side !== null && saved.shiftId === shift?.id
  const details = shift && (
    <ShiftDetails
      versionId={versionId}
      locationId={locationId}
      shift={shift}
      breaches={breaches}
      editable={editable}
      published={published}
      saved={isSaved}
      onNextHole={onNextHole}
      onDone={() => (side ? setSaved(({ times }) => ({ shiftId: shift.id, times: times + 1 })) : onClose())}
    />
  )
  const close = (open: boolean) => {
    if (open) return
    setSaved({ shiftId: '', times: 0 })
    onClose()
  }
  if (side) {
    return (
      <Drawer open={shift !== null} onOpenChange={close} title={title} description={description} opener={opener} side={side}>
        {shift && (
          <PanelBody key={`${shift.id}-${saved.times}`} label={title}>
            {details}
          </PanelBody>
        )}
      </Drawer>
    )
  }
  return (
    <Sheet open={shift !== null} onOpenChange={close} title={title} description={description}>
      {details}
    </Sheet>
  )
}

/** What the panel shows. It takes the focus each time it is about something new, so the keyboard goes on from there. */
function PanelBody({ label, children }: { label: string; children: ReactNode }) {
  const body = useRef<HTMLDivElement>(null)
  useEffect(() => body.current?.focus({ preventScroll: true }), [])
  return (
    <div ref={body} role="group" aria-label={label} tabIndex={-1} className="min-h-0 flex-1 overflow-y-auto bg-paper p-4 outline-none">
      {children}
    </div>
  )
}

function ShiftDetails({
  versionId,
  locationId,
  shift,
  breaches = [],
  editable,
  published,
  saved: isSaved,
  onNextHole,
  onDone,
}: {
  versionId: string
  locationId: string
  shift: VersionShiftOut
  breaches?: Breach[]
  editable: boolean
  published: boolean
  /** It has just been changed in the panel. */
  saved: boolean
  onNextHole?: () => void
  onDone: () => void
}) {
  const explanation = useExplainShift(versionId, shift.id)
  const change = useChangeAssignments()
  const checker = useCheckScheduleChanges()
  const pin = usePinShift()
  const addSeat = useAddScheduleSeat()
  const removeSeat = useRemoveScheduleSeat()
  const queryClient = useQueryClient()
  // The chosen person has another shift at the same time: the question waits for the manager's answer.
  const [question, setQuestion] = useState<{ employeeId: string; check: CheckOut } | null>(null)
  // Leaving the shift empty breaks a rule without exceptions (nobody responsible is left at closing): the same.
  const [emptying, setEmptying] = useState<string[] | null>(null)
  const { readOnly } = useManager()

  if (explanation.isPending) return <Loading>Sprawdzam, kto może wziąć tę zmianę…</Loading>
  if (failedToRead(explanation)) {
    return (
      <ErrorState onRetry={() => void explanation.refetch()}>
        {errorMessage(explanation.error, 'Nie udało się sprawdzić tej zmiany. Spróbuj jeszcze raz.')}
      </ErrorState>
    )
  }
  const data = explanation.data.data as ShiftExplanationOut
  const current = data.candidates.find((c) => c.current)
  const others = data.candidates.filter((c) => !c.current)
  const able = others.filter((c) => c.possible)
  const blocked = others.filter((c) => !c.possible)
  const nobody = !current && able.length === 0
  const own = isOwnShift(shift)

  const whenSaved = {
    onSuccess: () => {
      void queryClient.invalidateQueries()
      onDone()
    },
  }
  const togglePin = () => pin.mutate({ versionId, shiftId: shift.id, data: { pinned: !shift.pinned } }, whenSaved)
  const addPlace = () =>
    shift.shift_type_id &&
    addSeat.mutate(
      { versionId, data: { date: shift.date, shift_type_id: shift.shift_type_id, position_id: shift.position_id } },
      whenSaved,
    )

  const put = (employeeId: string | null, { force = false, removeClashes = false } = {}) =>
    change.mutate(
      {
        versionId,
        data: { changes: [{ shift_id: shift.id, employee_id: employeeId }], force, remove_clashes: removeClashes },
      },
      whenSaved,
    )

  // Check first: when the person works elsewhere at the same time, ask before taking them off that shift.
  const choose = (employeeId: string) =>
    checker.mutate(
      { versionId, data: { changes: [{ shift_id: shift.id, employee_id: employeeId }] } },
      {
        onSuccess: (response) => {
          const check = response.data as CheckOut
          if (check.clashes.length > 0) setQuestion({ employeeId, check })
          else put(employeeId)
        },
      },
    )
  const leaveEmpty = () =>
    checker.mutate(
      { versionId, data: { changes: [{ shift_id: shift.id, employee_id: null }] } },
      {
        onSuccess: (response) => {
          const check = response.data as CheckOut
          if (!check.ok && check.can_force) setEmptying(check.problems)
          else put(null)
        },
      },
    )
  // Right after a change the people on the list are still those from before it.
  const busy = change.isPending || checker.isPending || (isSaved && explanation.isFetching)

  const asked = (candidate: CandidateOut) =>
    question?.employeeId === candidate.employee_id && (
      <ClashQuestion
        check={question.check}
        busy={busy}
        onMove={(force) => put(candidate.employee_id, { force, removeClashes: true })}
        onCancel={() => setQuestion(null)}
      />
    )

  const choice = (candidate: CandidateOut) => (
    <Card as="li" key={candidate.employee_id} className="grid gap-2">
      <div className="flex items-start justify-between gap-3">
        <CandidateLine candidate={candidate} />
        {editable && !asked(candidate) && (
          <Button
            variant="secondary"
            size="normal"
            className="shrink-0"
            aria-label={`Wpisz: ${candidate.name}`}
            disabled={busy}
            onClick={() => choose(candidate.employee_id)}
          >
            Wpisz
          </Button>
        )}
      </div>
      {asked(candidate)}
    </Card>
  )

  return (
    <div className="grid gap-5">
      {isSaved && (
        <Note
          role="status"
          tone="done"
          action={
            onNextHole && (
              <button type="button" className={cn(SMALL_BUTTON, 'mb-[3px]')} onClick={onNextHole}>
                Następny brak
              </button>
            )
          }
        >
          Zapisane.
        </Note>
      )}
      {shift.past && (
        <p className="m-0 text-ink-muted">
          {editable
            ? 'Ten dzień już minął. Popraw, jeśli pracował ktoś inny, żeby godziny się zgadzały.'
            : readOnly
              ? 'Ten dzień już minął.'
              : 'Ten dzień już minął. Żeby go poprawić, naciśnij „Popraw grafik”.'}
        </p>
      )}
      {data.shift.problems.map((problem) => (
        <InlineError key={problem}>{problem}</InlineError>
      ))}
      {data.shift.forced && (
        <Note tone="warn" icon={ShieldAlert}>
          <p className="m-0 font-semibold">Wpisane mimo przeszkód</p>
          {data.shift.overridden.map((problem) => (
            <p key={problem} className="m-0 text-sm">{problem}</p>
          ))}
        </Note>
      )}
      {breaches.length > 0 && (
        <Note tone="warn" icon={CircleAlert}>
          <p className="m-0 font-semibold">Łamie zasady</p>
          {breaches.map(({ text }) => (
            <p key={text} className="m-0 text-sm">{text}</p>
          ))}
        </Note>
      )}

      {current && (
        <Card className="grid gap-2">
          <span className="text-sm font-semibold text-ink-muted">Na tej zmianie</span>
          <CandidateLine
            candidate={{
              ...current,
              // Already said above, with the name of the rule.
              notes: current.notes.filter((note) => !breaches.some(({ text }) => text.endsWith(note))),
            }}
          />
          {editable && (
            <div className="flex flex-wrap gap-2 pb-[3px]">
              <Button variant="secondary" size="normal" disabled={pin.isPending} onClick={togglePin}>
                {shift.pinned ? <PinOff aria-hidden="true" size={20} /> : <Pin aria-hidden="true" size={20} />}
                {shift.pinned ? 'Odepnij' : 'Przypnij tę osobę'}
              </Button>
              {!emptying && (
                <Button variant="danger" size="normal" disabled={busy} onClick={leaveEmpty}>
                  Zostaw bez obsady
                </Button>
              )}
            </div>
          )}
          {emptying && (
            <div role="alertdialog" aria-label="Zostawić zmianę bez obsady mimo to?" className="grid gap-2">
              {emptying.map((problem) => (
                <InlineError key={problem}>{problem}</InlineError>
              ))}
              <div className="flex flex-wrap gap-2">
                <Button variant="danger" size="normal" disabled={busy} onClick={() => put(null, { force: true })}>
                  <ShieldAlert aria-hidden="true" size={20} />
                  Zostaw bez obsady mimo to
                </Button>
                <Button variant="secondary" size="normal" disabled={busy} onClick={() => setEmptying(null)}>
                  Anuluj
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      {change.isError && <InlineError>{errorMessage(change.error, NETWORK_PROBLEM)}</InlineError>}
      {checker.isError && <InlineError>{errorMessage(checker.error, NETWORK_PROBLEM)}</InlineError>}
      {pin.isError && <InlineError>{errorMessage(pin.error, NETWORK_PROBLEM)}</InlineError>}

      {nobody && (
        <div className="grid gap-1">
          <CardTitle as="h3">Nikt nie może wziąć tej zmiany</CardTitle>
          {editable && blocked.some((c) => c.can_force || c.clash) && (
            <p className="m-0">Możesz mimo to wpisać kogoś z listy albo zostawić zmianę pustą.</p>
          )}
        </div>
      )}

      {able.length > 0 && (
        <section className="grid gap-2">
          <CardTitle as="h3">
            {current ? 'Mogą pracować zamiast' : 'Mogą wziąć tę zmianę'}: {people(able.length)}
          </CardTitle>
          <ul className="m-0 grid list-none gap-2 p-0">{able.slice(0, PEOPLE_SHOWN).map(choice)}</ul>
          {able.length > PEOPLE_SHOWN && (
            <Disclosure helper summary={`Pokaż pozostałe (${able.length - PEOPLE_SHOWN})`}>
              <ul className="m-0 grid list-none gap-2 p-0">{able.slice(PEOPLE_SHOWN).map(choice)}</ul>
            </Disclosure>
          )}
        </section>
      )}

      {blocked.length > 0 && (
        <Disclosure
          open={nobody}
          summary={`Nie mogą wziąć tej zmiany (${blocked.length})`}
          summaryClassName="font-semibold"
        >
          <ul className="m-0 mt-2 grid list-none gap-2 p-0">
            {blocked.map((candidate) => (
              <Card as="li" kind="aside" key={candidate.employee_id} className="grid gap-1">
                <span className="font-semibold">{candidate.name}</span>
                {candidate.problems.map((problem) => (
                  <span key={problem} className="text-sm text-cannot">
                    {problem}
                  </span>
                ))}
                {editable && (candidate.clash || candidate.can_force) && !asked(candidate) && (
                  <Button
                    variant="secondary"
                    size="normal"
                    className="mb-[3px] w-fit"
                    disabled={busy}
                    onClick={() =>
                      candidate.clash ? choose(candidate.employee_id) : put(candidate.employee_id, { force: true })
                    }
                  >
                    {candidate.clash ? (
                      `Przenieś tutaj: ${candidate.name}`
                    ) : (
                      <>
                        <ShieldAlert aria-hidden="true" size={20} />
                        Wpisz mimo to: {candidate.name}
                      </>
                    )}
                  </Button>
                )}
                {asked(candidate)}
              </Card>
            ))}
          </ul>
        </Disclosure>
      )}

      {nobody && (
        <Disclosure helper summary="Co jeszcze możesz zrobić">
          <ul className="m-0 grid list-disc gap-1 pl-5">
            {editable && blocked.some((c) => c.clash) && <li>przenieść tutaj kogoś, kto ma w tym czasie inną zmianę,</li>}
            <li>
              <Link to="/kierownik/lokal/$locationId/zasady" params={{ locationId }} className="font-semibold text-accent underline underline-offset-4">
                zmienić zasadę
              </Link>{' '}
              z „bez wyjątków” na zwykłą,
            </li>
            <li>dodać komuś to stanowisko w „Pracownicy”{editable ? ',' : '.'}</li>
            {editable && <li>usunąć to miejsce.</li>}
          </ul>
        </Disclosure>
      )}

      <Disclosure helper summary={shift.employee_id ? 'Dlaczego ta osoba?' : 'Dlaczego bez obsady?'}>
        <div className="grid gap-2">
          {shift.manual && shift.employee_id && <p className="m-0">Ten przydział zmieniono ręcznie.</p>}
          {shift.pinned && (
            <p className="m-0">
              {shift.employee_id
                ? 'Przypięcie zachowuje tę osobę przy ponownym układaniu grafiku.'
                : 'Kierownik przypiął to miejsce jako puste.'}
            </p>
          )}
          <p className="m-0">{data.summary}</p>
          {!!data.reasons?.length && (
            <ul aria-label="Skutek zmiany przy obecnych ustawieniach" className="m-0 grid list-disc gap-1 pl-5">
              {data.reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          )}
        </div>
      </Disclosure>

      {published && shift.employee_id && shift.assignment_id && (
        <ShiftHours shift={shift} assignmentId={shift.assignment_id} onDone={onDone} />
      )}
      {editable && <PlannedHours versionId={versionId} shift={shift} onDone={onDone} />}

      {editable && (
        <Card as="section" className="grid gap-2">
          <CardTitle as="h3">{own ? 'Zmiana dodana ręcznie' : 'Ile osób na tej zmianie'}</CardTitle>
          <p className="m-0 text-sm text-ink-muted">
            {own
              ? 'Zostanie w grafiku także, gdy ułożysz go od nowa.'
              : 'Zmieniasz obsadę tylko tego dnia. Zostanie też, gdy ułożysz grafik od nowa.'}
          </p>
          <div className="flex flex-wrap gap-2 pb-[3px]">
            {shift.shift_type_id && (
              <Button variant="secondary" size="normal" disabled={addSeat.isPending || removeSeat.isPending} onClick={addPlace}>
                <Plus aria-hidden="true" size={20} />
                Dodaj miejsce
              </Button>
            )}
            {!current && (
              <Button variant="secondary" size="normal" disabled={pin.isPending} onClick={togglePin}>
                {shift.pinned ? <PinOff aria-hidden="true" size={20} /> : <Pin aria-hidden="true" size={20} />}
                {shift.pinned ? 'Odepnij' : 'Zostaw pustą na stałe'}
              </Button>
            )}
            <Button
              variant="danger"
              size="normal"
              disabled={addSeat.isPending || removeSeat.isPending}
              onClick={() => removeSeat.mutate({ versionId, shiftId: shift.id }, whenSaved)}
            >
              <Trash2 aria-hidden="true" size={20} />
              {own
                ? ['Usuń zmianę', shift.employee_name].filter(Boolean).join(': ')
                : shift.employee_id
                  ? `Usuń miejsce (${shift.employee_name} traci zmianę)`
                  : 'Usuń to miejsce'}
            </Button>
          </div>
          {!current && (
            <p className="m-0 text-sm text-ink-muted">
              {shift.pinned
                ? 'Przypięta jako pusta: gdy ułożysz grafik od nowa, nikt jej nie dostanie.'
                : 'Gdy ułożysz grafik od nowa, ta zmiana może dostać osobę. Przypnij ją, jeśli ma zostać pusta.'}
            </p>
          )}
          {addSeat.isError && <InlineError>{errorMessage(addSeat.error, NETWORK_PROBLEM)}</InlineError>}
          {removeSeat.isError && <InlineError>{errorMessage(removeSeat.error, NETWORK_PROBLEM)}</InlineError>}
        </Card>
      )}
      <SlotHistory events={data.history} />
    </div>
  )
}

/** The hours of a published shift: what they were before a change, a waiting report, and "Zmień godziny". */
function ShiftHours({ shift, assignmentId, onDone }: { shift: VersionShiftOut; assignmentId: string; onDone: () => void }) {
  const { readOnly } = useManager()
  const [open, setOpen] = useState(false)
  const range = (start: string, end: string) => `${start}–${end}`
  return (
    <Card as="section" className="grid gap-2" aria-label="Godziny pracy">
      <CardTitle as="h3" className="flex items-center gap-1.5">
        <Clock aria-hidden="true" size={20} /> Godziny pracy
      </CardTitle>
      <p className="m-0">
        {range(shift.start_time, shift.end_time)}
        {shift.changed_from &&
          ` zamiast ${range(shift.changed_from.start_time, shift.changed_from.end_time)} (${differenceText(shift.changed_from.difference_minutes)})`}
      </p>
      {shift.hours_report && !open && (
        <p className="m-0 font-semibold text-prefer-not">
          {shift.employee_name} zgłasza {range(shift.hours_report.start_time, shift.hours_report.end_time)} (
          {differenceText(shift.hours_report.difference_minutes)}). Zdecydujesz w „Godzinach” albo tutaj.
        </p>
      )}
      {open ? (
        <WorkedHoursForm
          target={{
            assignmentId,
            employeeId: shift.employee_id!,
            name: shift.employee_name,
            date: shift.date,
            start: shift.start_time,
            end: shift.end_time,
            started: hasStarted(shift.date, shift.start_time),
            changedFrom: shift.changed_from,
            report: shift.hours_report,
          }}
          onDone={onDone}
        />
      ) : (
        <div>
          <Button variant="secondary" size="normal" disabled={readOnly} onClick={() => setOpen(true)}>
            Zmień godziny
          </Button>
        </div>
      )}
    </Card>
  )
}

const REASON_LABEL: Record<SlotEventOut['reason'], string> = {
  generated: 'ułożone automatycznie',
  manual: 'zmiana ręczna',
  offer: 'oddana zmiana',
  swap: 'zamiana',
}

/** Who held this shift before: published changes and given-away shifts, newest first. */
function SlotHistory({ events }: { events: SlotEventOut[] }) {
  if (events.length === 0) return null
  return (
    <Disclosure helper summary={`Historia tej zmiany (${events.length})`}>
      <ol className="m-0 grid list-none gap-2 p-0">
        {events.map((event) => (
          <li key={`${event.at}-${event.to_name}`} className="grid gap-0.5 border-t border-grid pt-2 first:border-t-0">
            <span>
              {event.from_name || 'nikt'} → <b>{event.to_name || 'bez obsady'}</b>
            </span>
            <span className="text-sm text-ink-muted">
              {REASON_LABEL[event.reason]}, {dateTimeText(event.at)}
              {event.by_name ? `, ${event.by_name}` : ''}
            </span>
          </li>
        ))}
      </ol>
    </Disclosure>
  )
}

function CandidateLine({ candidate }: { candidate: CandidateOut }) {
  const hours = `${String(candidate.hours).replace('.', ',')} h w grafiku`
  const target = candidate.target_hours ? `, cel ${String(candidate.target_hours).replace('.', ',')} h` : ''
  const over = candidate.max_hours !== null && candidate.hours > candidate.max_hours
  return (
    <div className="grid min-w-0 gap-1">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-semibold">{candidate.name}</span>
        <span className={`avail-${candidate.wish} inline-flex items-center gap-1 rounded-sm border px-1.5 text-sm font-semibold`}>
          <StateIcon state={candidate.wish} size={16} />
          {WISH_LABEL[candidate.wish]}
        </span>
        <span className={`text-sm ${over ? 'font-semibold text-cannot' : 'text-ink-muted'}`}>
          {hours}
          {target}
          {over ? `, ponad maksimum ${String(candidate.max_hours).replace('.', ',')} h` : ''}
        </span>
      </div>
      {candidate.notes.map((note) => (
        <span key={note} className="text-sm text-prefer-not">
          {note}
        </span>
      ))}
      {!candidate.current && (
        <span className="text-sm text-ink-muted">
          Po zmianie: zasady {percent(candidate.manager_rules)}, prośby {percent(candidate.employee_requests)}
        </span>
      )}
    </div>
  )
}
