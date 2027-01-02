import { Link, useLocation } from '@tanstack/react-router'
import { Check, ChevronRight } from 'lucide-react'

import type { LocationSetupOut, LocationSummaryOut, ManagerOverviewOut } from '../../api/generated/model'
import { useLocationSetup } from '../../api/generated/staffing/staffing'
import { useManagerOverview } from '../../api/generated/tenancy/tenancy'
import { buttonLook } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { cn } from '../../lib/cn'
import { afterSteps, type Step, STEPS, stepsOf, type StepState, useBeforeFirstSchedule } from './first-steps'
import { useManager } from './ManagerContext'
import { MANAGER_EDGE } from './overview-stage'
import { countWords, namesList, people } from './words'

const SQUARE: Record<StepState, string> = {
  done: 'bg-prefer text-surface',
  current: 'bg-ink text-surface',
  later: 'border-2 border-control bg-surface text-ink-muted',
}
const STATE_WORDS: Record<StepState, string> = { done: 'Zrobione:', current: 'Teraz:', later: 'Potem:' }

/** The square in front of a step: its number, or a tick once it is done. The state is also said to a screen reader. */
export function StepMark({ state, number }: { state: StepState; number: number }) {
  return (
    <span className={cn('grid size-7 shrink-0 place-items-center rounded-[20%] text-sm font-extrabold', SQUARE[state])}>
      {state === 'done' ? <Check aria-hidden="true" size={20} strokeWidth={3} /> : <span aria-hidden="true">{number}</span>}
      <span className="sr-only">{STATE_WORDS[state]}</span>
    </span>
  )
}

/** The five steps as five small squares; the words stand beside them. */
function StepSquares({ states, className }: { states: StepState[]; className?: string }) {
  return (
    <span aria-hidden="true" className={cn('flex shrink-0 gap-1', className)}>
      {states.map((state, i) => (
        <span key={i} className={cn('size-3.5 rounded-[20%]', SQUARE[state])} />
      ))}
    </span>
  )
}

const stepWords = (step: Step) => `Krok ${step.number} z ${STEPS.length}`

/**
 * A location on "Lokale" before it has a schedule: its five steps, with one button for the one to do now. `main`: the
 * first such location, drawn whole; the others are one line each, so the screen still has one main button.
 */
export function FirstStepsCard({ location, main, readOnly }: { location: LocationSummaryOut; main: boolean; readOnly: boolean }) {
  const { current, states } = stepsOf(location)
  const setup = useLocationSetup(location.id, { query: { enabled: main && states[0] === 'done' } })
  const done = doneWords(location, setup.data?.status === 200 ? (setup.data.data as LocationSetupOut) : undefined)
  const button = current && !readOnly && (
    <StepLink locationId={location.id} step={current} className={buttonLook({ variant: main ? 'primary' : 'secondary', size: 'normal' })} />
  )
  return (
    <Card as="li" className={cn('grid gap-4', MANAGER_EDGE)}>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <Link
            to="/kierownik/lokal/$locationId/ustawienia"
            params={{ locationId: location.id }}
            className="inline-flex w-fit items-center gap-1 text-lg font-extrabold text-accent underline underline-offset-4"
          >
            {location.name}
            <ChevronRight aria-hidden="true" size={20} className="shrink-0" />
          </Link>
          {location.address && <span className="text-sm text-ink-muted">{location.address}</span>}
        </div>
        {current && (
          <span className="flex flex-wrap items-center gap-x-3 gap-y-2">
            {!main && <StepSquares states={states} />}
            <b>{main ? stepWords(current) : `${stepWords(current)}: ${current.title}`}</b>
            {!main && button}
          </span>
        )}
      </div>
      {main && (
        <ol aria-label="Kroki do pierwszego grafiku" className="m-0 grid list-none gap-2.5 p-0 lg:flex lg:gap-0">
          {STEPS.map((step, i) => {
            const state = states[i]
            return (
              <li
                key={step.key}
                className={cn(
                  'flex min-w-0 gap-2.5 lg:flex-1 lg:border-t-4 lg:pt-3 lg:pr-4',
                  state === 'done' ? 'lg:border-prefer' : state === 'current' ? 'lg:flex-[1.7] lg:border-ink' : 'lg:border-line',
                )}
              >
                <StepMark state={state} number={step.number} />
                {state === 'current' ? (
                  <div className="grid min-w-0 content-start gap-2.5 max-lg:pb-2">
                    <div>
                      <b className="text-lg leading-7 font-extrabold">{step.title}</b>
                      <span className="block text-ink-muted">{step.why}</span>
                    </div>
                    {button && <div>{button}</div>}
                  </div>
                ) : (
                  // On a phone one line for each, so that the step to do now stays on the first screen.
                  <div className="flex min-w-0 flex-1 items-baseline gap-x-2 leading-7 lg:grid lg:content-start lg:leading-normal">
                    <span className={cn('shrink-0 font-semibold lg:leading-7', state === 'later' && 'text-ink-muted')}>{step.title}</span>
                    <span className={cn('min-w-0 text-sm text-ink-muted max-lg:truncate', state === 'later' && 'max-lg:hidden')}>
                      {state === 'done' ? done[step.key] : step.why}
                    </span>
                  </div>
                )}
              </li>
            )
          })}
        </ol>
      )}
    </Card>
  )
}

/** What is already there, in place of the word "Gotowe". */
function doneWords({ employees, not_joined = 0 }: LocationSummaryOut, setup?: LocationSetupOut): Record<Step['key'], string> {
  const places = setup?.staffing.reduce((sum, cell) => sum + cell.count, 0) ?? 0
  return {
    positions: setup ? namesList(setup.positions.map((p) => p.name), 3, ['inne stanowisko', 'inne stanowiska', 'innych stanowisk']) : '',
    shift_types: setup ? namesList(setup.shift_types.map((st) => st.name), 3, ['inna zmiana', 'inne zmiany', 'innych zmian']) : '',
    staffing: places ? `${countWords(places, ['miejsce', 'miejsca', 'miejsc'])} w tygodniu` : '',
    employees: `${people(employees)}${not_joined ? `, zaproszenie czeka: ${not_joined}` : ''}`,
    period: '',
  }
}

function StepLink({ locationId, step, className, children = step.action }: {
  locationId: string
  step: Step
  className: string
  children?: string
}) {
  return (
    <Link to={step.to} params={{ locationId }} hash={step.hash} hashScrollIntoView={{ block: 'nearest' }} className={className}>
      {children}
    </Link>
  )
}

/** This location as "Lokale" knows it, until its first schedule is published; then null. */
function useNewLocation(locationId: string): LocationSummaryOut | null {
  const { companyId, readOnly } = useManager()
  const before = useBeforeFirstSchedule(locationId, !readOnly)
  const overview = useManagerOverview({ company_id: companyId }, { query: { enabled: before } })
  const locations = overview.data?.status === 200 ? (overview.data.data as ManagerOverviewOut).locations : []
  return (before && locations.find((location) => location.id === locationId)) || null
}

/**
 * The first steps on every screen of a location: one line under its tabs, from the first step until the first schedule
 * is published. What it says comes from the same answer as "Lokale", so the two never differ.
 */
export function FirstStepsStrip({ locationId, today = new Date() }: { locationId: string; today?: Date }) {
  const location = useNewLocation(locationId)
  const path = useLocation({ select: (place) => place.pathname })
  if (!location) return null
  const { current, states } = stepsOf(location)
  const after = !current && location.period ? afterSteps(location.period, today) : null
  const look = buttonLook({ variant: 'secondary', size: 'normal' })
  // Already on the screen where this is done: its own button is enough there.
  const isHere = (to: string) => to.replace('$locationId', locationId) === path
  return (
    <section
      aria-label="Kroki do pierwszego grafiku"
      className="flex flex-wrap items-center gap-x-3 gap-y-2 border-y border-line py-2"
    >
      <span role="status" className="flex min-h-(--touch) min-w-0 flex-1 basis-36 items-center gap-x-3">
        <StepSquares states={states} className="max-sm:hidden" />
        {current ? (
          <span>
            {stepWords(current)}: <b>{current.title}</b>
          </span>
        ) : (
          <span>{after?.words}</span>
        )}
      </span>
      {current && (current.hash || !isHere(current.to)) && <StepLink locationId={locationId} step={current} className={look} />}
      {after && !isHere(after.to) && (
        <Link to={after.to} params={{ locationId }} className={look}>
          {after.action}
        </Link>
      )}
    </section>
  )
}

/** Once a step is done: the button to the next one, which is on another screen. */
export function NextStepLink({ locationId, after }: { locationId: string; after: Step['key'] }) {
  const location = useNewLocation(locationId)
  const next = location && stepsOf(location).current
  if (!next || next.number <= STEPS.findIndex((step) => step.key === after) + 1) return null
  return (
    <StepLink locationId={locationId} step={next} className={buttonLook({ size: 'normal' })}>
      {`Dalej: ${next.action.charAt(0).toLowerCase()}${next.action.slice(1)}`}
    </StepLink>
  )
}
