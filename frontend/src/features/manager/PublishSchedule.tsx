import { useQueryClient } from '@tanstack/react-query'
import { type RefObject, useEffect, useRef } from 'react'

import type { GenerationRunOut, PeriodOut, PublishedOut, VersionOut } from '../../api/generated/model'
import { usePublishSchedule } from '../../api/generated/scheduling/scheduling'
import { Button } from '../../components/ui/button'
import { Sheet } from '../../components/ui/sheet'
import { Slip } from '../../components/ui/slip'
import { InlineError, Note } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { CrewMessage } from './CrewMessage'
import { formFor, people, shifts as shiftsWord } from './words'

/** "Opublikuj": what happens to whom, and asks once. `returnFocus`: the slip, which comes when it is done. */
export function PublishSheet({
  data,
  open,
  onOpenChange,
  onPublished,
  returnFocus,
}: {
  data: VersionOut
  open: boolean
  onOpenChange: (open: boolean) => void
  onPublished: (published: PublishedOut) => void
  returnFocus: RefObject<HTMLElement | null>
}) {
  const publish = usePublishSchedule()
  const queryClient = useQueryClient()
  const holes = data.scores.holes
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Opublikować grafik?" returnFocus={returnFocus}>
      <div className="grid gap-4">
        <p className="m-0">
          Pracownicy od razu zobaczą swoje zmiany w „Mój grafik”.
          {data.period.published_version_id ? ' Poprzednia wersja zostanie w historii.' : ''}
        </p>
        {data.changed_people.length > 0 && (
          <Note tone="warn">
            Zmieniasz zmiany tych osób: {data.changed_people.join(', ')}. Dostaną powiadomienie, ale powiedz im też
            osobiście, bo mogły już coś zaplanować.
          </Note>
        )}
        {data.not_joined.length > 0 && (
          <Note tone="warn">
            Bez przyjętego zaproszenia: {data.not_joined.join(', ')}.{' '}
            {data.not_joined.length === 1
              ? 'Ta osoba zobaczy grafik dopiero, gdy się zaloguje, więc powiedz jej o zmianach.'
              : 'Te osoby zobaczą grafik dopiero, gdy się zalogują, więc powiedz im o zmianach.'}
          </Note>
        )}
        {holes > 0 && (
          <Note tone="error">
            W grafiku są dziury: {shiftsWord(holes)} bez obsady. Możesz go opublikować i obsadzić te zmiany później.
          </Note>
        )}
        {publish.isError && <InlineError>{errorMessage(publish.error, NETWORK_PROBLEM)}</InlineError>}
        <Button
          wide
          disabled={publish.isPending}
          onClick={() =>
            publish.mutate(
              { versionId: data.id },
              {
                onSuccess: (response) => {
                  onPublished(response.data as PublishedOut)
                  void queryClient.invalidateQueries()
                  onOpenChange(false)
                },
              },
            )
          }
        >
          {publish.isPending ? 'Publikuję…' : holes > 0 ? 'Opublikuj mimo braków' : 'Opublikuj grafik'}
        </Button>
      </div>
    </Sheet>
  )
}

/** What has just been done to the schedule on screen, with the answer of the server. */
export type Done =
  | { kind: 'published'; versionId: string; result: PublishedOut }
  | { kind: 'arranged'; versionId: string | null; run: GenerationRunOut }

/** One word, one fact and what is still up to the manager. Only what the server said: nothing is "sent" here. */
function doneWords(done: Done): { word: string; fact: string; more?: string } {
  if (done.kind === 'arranged') {
    const version = done.run.versions.find((v) => v.id === done.versionId)
    if (!version) return { word: 'Anulowane.', fact: 'Nic się nie zmieniło.' }
    const { slots, holes } = version.scores
    return {
      word: 'Ułożone.',
      fact: `${slots - holes} z ${slots} zmian ma obsadę.`,
      more: 'To szkic. Pracownicy zobaczą go, gdy go opublikujesz.',
    }
  }
  const { correction, changed_people: changed = [], seen_by: seen = 0 } = done.result
  if (correction) {
    const fact =
      changed.length > 0
        ? `${people(changed.length)} ${formFor(changed.length, ['ma', 'mają', 'ma'])} inne zmiany.`
        : 'Zmiany pracowników zostały takie same.'
    return { word: 'Poprawione.', fact }
  }
  const fact =
    seen > 0
      ? `${people(seen)} ${formFor(seen, ['widzi', 'widzą', 'widzi'])} już swoje zmiany.`
      : 'Nikt nie ma w nim jeszcze zmiany, którą mógłby zobaczyć.'
  return { word: 'Opublikowane.', fact }
}

/** The slip under the card: stays until it is closed or another version comes on screen, whatever is read again. */
export function DoneSlip({
  done,
  period,
  onClose,
  ref,
}: {
  done: Done
  period: PeriodOut
  onClose: () => void
  ref?: RefObject<HTMLDivElement | null>
}) {
  const { word, fact, more } = doneWords(done)
  const notJoined = (done.kind === 'published' && done.result.not_joined) || []
  const own = useRef<HTMLDivElement>(null)
  const slip = ref ?? own
  // What had the focus (the arranging, its "Anuluj") is gone: the keyboard goes on from here.
  useEffect(() => {
    if (document.activeElement === document.body) slip.current?.focus({ preventScroll: true })
  }, [slip])
  return (
    <div ref={slip} tabIndex={-1} className="outline-none">
      <Slip attached word={word} more={more} onClose={onClose}>
        <p className="m-0">{fact}</p>
        {notJoined.length > 0 && (
          <CrewMessage kind="published" names={notJoined} period={{ start: period.start, end: period.end }} />
        )}
      </Slip>
    </div>
  )
}
