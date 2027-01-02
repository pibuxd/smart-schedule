import { useQueryClient } from '@tanstack/react-query'
import { ArrowDown, Check, RotateCcw, Send, SquarePen, Trash2, Wand2 } from 'lucide-react'
import { Link } from '@tanstack/react-router'
import { type ReactNode, type RefObject, useEffect, useRef, useState } from 'react'

import type { GenerationRunOut, PeriodOut, VersionOut } from '../../api/generated/model'
import { useRestoreVersion, useStartCorrecting } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { buttonLook } from '../../components/ui/button-look'
import { Card } from '../../components/ui/card'
import { SectionTitle } from '../../components/ui/heading'
import { Menu, type MenuItem } from '../../components/ui/menu'
import { Select } from '../../components/ui/select'
import { InlineError } from '../../components/ui/status'
import { Tag, type TagTone } from '../../components/ui/tag'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { type ArrangeTarget, RunProgress } from './ArrangeSchedule'
import { useArrangeWays } from './ArrangeWays'
import { DeleteVersion } from './DeleteVersion'
import { useManager } from './ManagerContext'
import { type Done, DoneSlip, PublishSheet } from './PublishSchedule'
import { holesScore, isOver, requestsScore, rulesScore, type Score, standing, verdict } from './verdict'
import { deletingWords, isDeleted, versionOrigin, versionStatus, versionTag } from './version-words'
import { periodTitle } from './words'

/** A list in the card; its options say what it is about, so the label is only for screen readers. */
export const PICKER = 'max-w-full max-sm:flex-1'

/** What the card says about the period whichever version is on screen. */
export type Head = {
  period: PeriodOut
  picker: ReactNode
  target: ArrangeTarget
  onStarted: (runs: GenerationRunOut[]) => void
  /** Started on this screen, so the focus goes on to `working`, the part of the card that shows the arranging. */
  startedHere: boolean
  working: RefObject<HTMLDivElement | null>
  /** The arranging that goes on has ended. */
  onEnded: (run: GenerationRunOut) => void
  /** What has just been done to the version on screen. */
  done: Done | null
  onDone: (done: Done | null) => void
}

/**
 * The card above the schedule, kept short so that the people are in view without scrolling: which schedule this is and
 * its lists in the first row, under it what there is to check and what to do. While the schedule is being arranged, that
 * stands between them; after something is done, its slip hangs under the card.
 */
export function ScheduleCard({
  head,
  tag,
  standing,
  versions,
  slip,
  children,
}: {
  head: Head
  tag?: { words: string; tone: TagTone }
  standing?: string
  versions?: ReactNode
  slip?: ReactNode
  children?: ReactNode
}) {
  const { period, picker } = head
  return (
    <div>
      <Card as="section" className={cn('grid grid-cols-1 gap-3', slip && 'rounded-b-none border-b-0 shadow-none')}>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <SectionTitle>Grafik {periodTitle(period.start, period.end)}</SectionTitle>
            {tag && <Tag tone={tag.tone}>{tag.words}</Tag>}
            {standing && <span className="text-sm text-ink-muted">{standing}</span>}
          </div>
          <div className="flex min-w-0 flex-wrap gap-2 pb-[3px] empty:hidden max-sm:w-full">
            {picker}
            {versions}
          </div>
        </div>
        {period.active_run_id && <Arranging runId={period.active_run_id} head={head} />}
        {children}
      </Card>
      {slip}
    </div>
  )
}

function Arranging({ runId, head: { startedHere, working, onEnded } }: { runId: string; head: Head }) {
  // The button that started it goes away as soon as this is on the card. It may come before the window closes
  // (`returnFocus`) or after.
  useEffect(() => {
    if (startedHere && document.activeElement === document.body) working.current?.focus({ preventScroll: true })
  }, [startedHere, working])
  return (
    <div ref={working} tabIndex={-1} className="border-t border-grid pt-3 outline-none not-last:border-b not-last:pb-3">
      <RunProgress runId={runId} onEnded={onEnded} />
    </div>
  )
}

/** "Ułóż ponownie" by itself, for a card whose version cannot be read. */
export function ArrangeAgain({ head }: { head: Head }) {
  const { readOnly } = useManager()
  const ways = useArrangeWays(head)
  return (
    <div className="pb-[3px] sm:justify-self-end">
      <Menu label="Ułóż ponownie" icon={Wand2} variant="secondary" items={ways.items} disabled={readOnly} />
      {ways.sheets}
    </div>
  )
}

/** Icons of the buttons beside the keys: they go when all of it would not fit in one row. */
const ICON_IF_ROOM = 'sm:max-[87rem]:hidden'

/** Where a key of the card leads. */
export type LeadTo = 'holes' | 'rules' | 'orders' | 'requests'

/** The card of one version: its state, the three numbers, and what can be done with it. */
export function VersionCard({
  data,
  head,
  onShowVersion,
  onLead,
}: {
  data: VersionOut
  head: Head
  onShowVersion: (id: string | null) => void
  onLead: (to: LeadTo) => void
}) {
  const { readOnly } = useManager()
  const correct = useStartCorrecting()
  const restore = useRestoreVersion()
  const queryClient = useQueryClient()
  const slip = useRef<HTMLDivElement>(null)
  const [publishing, setPublishing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const arranging = head.period.active_run_id !== null
  const ways = useArrangeWays(head)
  const isNewest = data.history[0]?.id === data.id
  const deleted = isDeleted(data.status, data.period)
  // While a schedule is being arranged only an older version from the history can go.
  const deletable = data.deletes !== 'nothing' && !(data.period.active_run_id && (isNewest || data.status === 'published'))
  // Arranging again is the next step of a draft; what people already see is corrected first, and arranged again rarely.
  const arrangesNext = (data.status === 'draft' || deleted) && !isOver(data)
  const more: MenuItem[] = [
    ...(arranging || arrangesNext || readOnly ? [] : ways.items),
    ...(deletable && !readOnly
      ? [{ label: deletingWords(data).label, icon: Trash2, danger: true, onSelect: () => setDeleting(true) }]
      : []),
  ]
  const sentence = verdict(data)
  const showNewest = {
    onSuccess: () => {
      void queryClient.invalidateQueries()
      onShowVersion(null)
    },
  }

  return (
    <ScheduleCard
      head={head}
      tag={versionTag(data)}
      standing={deleted ? undefined : standing(data)}
      slip={head.done && <DoneSlip ref={slip} done={head.done} period={head.period} onClose={() => head.onDone(null)} />}
      versions={
        data.history.length > 1 && (
          <Select
            label="Wersje"
            look="button"
            value={data.id}
            onChange={onShowVersion}
            className={PICKER}
            options={data.history.map((v) => ({
              value: v.id,
              label: `Wersja ${v.number}: ${versionStatus(v.status, data.period).toLowerCase()}${versionOrigin(v)}`,
            }))}
          />
        )
      }
    >
      {deleted ? (
        <p className="m-0">Zostały zmiany, które już się zaczęły. Resztę usunięto, więc pracownicy jej nie widzą.</p>
      ) : (
        sentence && <p className="m-0 max-w-[75ch] font-semibold">{sentence}</p>
      )}
      <div className="flex flex-wrap items-end justify-between gap-3">
        {!deleted && <Scores data={data} onLead={onLead} />}
        <div className="flex flex-wrap gap-2 pb-[3px] max-sm:w-full sm:ml-auto sm:justify-end">
          {arrangesNext && !arranging && (
            <Menu
              label="Ułóż ponownie"
              icon={Wand2}
              variant="secondary"
              items={ways.items}
              disabled={readOnly}
              className="max-sm:flex-1 max-[87rem]:[&>svg:first-child]:hidden"
            />
          )}
          {data.restorable && !readOnly && (
            <Button
              variant="secondary"
              size="normal"
              disabled={restore.isPending}
              onClick={() => restore.mutate({ versionId: data.id }, showNewest)}
            >
              <RotateCcw aria-hidden="true" size={20} />
              Wróć do tej wersji
            </Button>
          )}
          <Menu label="Więcej" items={more} className="max-sm:flex-1 sm:text-sm" />
          {data.editable && (
            <Button
              size="normal"
              className="max-sm:order-first max-sm:w-full"
              onClick={() => setPublishing(true)}
              disabled={data.hard_problems.length > 0}
            >
              <Send aria-hidden="true" size={20} className={ICON_IF_ROOM} />
              Opublikuj
            </Button>
          )}
          {data.status === 'published' && isNewest && !readOnly && (
            <Button
              variant="secondary"
              size="normal"
              className="max-sm:order-first max-sm:w-full"
              disabled={correct.isPending}
              onClick={() => correct.mutate({ versionId: data.id }, showNewest)}
            >
              <SquarePen aria-hidden="true" size={20} />
              Popraw grafik
            </Button>
          )}
        </div>
      </div>
      {correct.isError && <InlineError>{errorMessage(correct.error, NETWORK_PROBLEM)}</InlineError>}
      {restore.isError && <InlineError>{errorMessage(restore.error, NETWORK_PROBLEM)}</InlineError>}
      {ways.sheets}
      <PublishSheet
        data={data}
        open={publishing}
        onOpenChange={setPublishing}
        onPublished={(result) => head.onDone({ kind: 'published', versionId: data.id, result })}
        returnFocus={slip}
      />
      <DeleteVersion
        data={data}
        current={isNewest}
        open={deleting}
        onOpenChange={setDeleting}
        onDeleted={() => onShowVersion(null)}
      />
    </ScheduleCard>
  )
}

/** Unfilled shifts, the manager's rules, the employees' requests: each number with what stands behind it. */
function Scores({ data, onLead }: { data: VersionOut; onLead: (to: LeadTo) => void }) {
  const rules = rulesScore(data)
  return (
    <section
      aria-label="Ocena grafiku"
      className="grid grid-cols-[repeat(auto-fit,minmax(6rem,1fr))] gap-2 pb-[3px] max-sm:w-full sm:flex sm:flex-wrap"
    >
      <ScoreKey score={holesScore(data)} short="braki" onLead={() => onLead('holes')} />
      <ScoreKey score={rules} short="zasady" onLead={() => onLead(rules.to)}>
        {data.rules.length === 0 && (
          <Link
            to="/kierownik/lokal/$locationId/zasady"
            params={{ locationId: data.location_id }}
            className="font-semibold text-accent underline underline-offset-4"
          >
            Ustaw zasady
          </Link>
        )}
      </ScoreKey>
      <ScoreKey score={requestsScore(data)} short="prośby" onLead={() => onLead('requests')} />
    </section>
  )
}

const KEY = 'flex items-center gap-x-2 text-sm leading-tight max-sm:flex-col max-sm:items-start max-sm:justify-center'

/**
 * One number of the card. With something behind it, it is a key that leads there; otherwise a plain sentence, so nobody
 * presses it for nothing. `short`: its name on a phone, where the three stand side by side.
 */
function ScoreKey({ score, short, onLead, children }: { score: Score; short: string; onLead: () => void; children?: ReactNode }) {
  const { value, label, lead, note, tone } = score
  const number = (
    <span className={cn('text-xl font-extrabold whitespace-nowrap max-sm:text-lg', tone === 'problem' ? 'text-cannot' : 'text-ink')}>
      {value}
    </span>
  )
  if (!lead) {
    return (
      <div className={cn(KEY, 'min-h-(--touch-main) rounded-md bg-paper px-2.5 py-1.5')}>
        {number}
        <span className="grid gap-0.5">
          <span className="text-ink-muted">{label}</span>
          {note && (
            <span className="flex items-center gap-1 text-ink-muted max-sm:sr-only">
              {tone === 'good' && <Check aria-hidden="true" size={16} strokeWidth={3} className="shrink-0 text-prefer" />}
              {note}
            </span>
          )}
          {children}
        </span>
      </div>
    )
  }
  return (
    <button
      type="button"
      onClick={onLead}
      aria-label={`${value} ${label}. ${lead}`}
      className={cn(
        buttonLook({ variant: tone === 'problem' ? 'danger' : 'quiet' }),
        KEY,
        'justify-start px-2.5 py-1.5 text-left font-normal max-sm:px-2',
      )}
    >
      {number}
      <span className="grid gap-0.5 max-sm:hidden">
        <span className="text-ink-muted">{label}</span>
        <span className="font-semibold text-accent">
          {lead}
          <ArrowDown aria-hidden="true" size={16} className="ml-1 inline align-[-3px]" />
        </span>
      </span>
      <span className="font-semibold text-accent sm:hidden">
        {short}
        <ArrowDown aria-hidden="true" size={16} className="ml-1 inline align-[-3px]" />
      </span>
    </button>
  )
}
