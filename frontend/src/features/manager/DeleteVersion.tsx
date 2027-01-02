import { useQueryClient } from '@tanstack/react-query'

import type { VersionOut } from '../../api/generated/model'
import { getLocationPeriodsQueryKey, useDeleteScheduleVersion } from '../../api/generated/scheduling/scheduling'
import { ConfirmSheet } from '../../components/ui/confirm'
import { CAN_RESTORE, deletionId, useUndo } from './undo'
import { deletingWords, isDeleted } from './version-words'
import { dateTimeText } from './words'

/** What is current once this version is gone: the version just before it, if any. */
function versionBefore(data: VersionOut) {
  return data.history.filter((v) => v.number < data.number).sort((x, y) => y.number - x.number)[0]
}

/** "Usuń szkic": only the version on screen goes. After the current draft or the published schedule the one before it is the
 * draft again (else the period collects availability); an older one just leaves the history. */
export function DeleteVersion({
  data,
  current,
  open,
  onOpenChange,
  onDeleted,
}: {
  data: VersionOut
  current: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
  onDeleted: () => void
}) {
  const undo = useUndo()
  const published = data.status === 'published'
  const words = deletingWords(data)
  const remove = useDeleteScheduleVersion({
    // "Cofnij" also when this version's screen is gone by then.
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), words.done) },
  })
  const queryClient = useQueryClient()
  return (
    <ConfirmSheet
      open={open}
      onOpenChange={onOpenChange}
      title={words.title}
      confirmLabel={words.confirm}
      pending={remove.isPending}
      error={remove.error}
      onConfirm={() =>
        remove.mutate(
          // `published`: what this screen says, so that a schedule published meanwhile does not go as a draft.
          { versionId: data.id, params: published ? { published: true } : undefined },
          {
            onSuccess: async () => {
              onDeleted()
              // The periods first, so this version's view is gone before its own data is asked for again.
              await queryClient.invalidateQueries({ queryKey: getLocationPeriodsQueryKey(data.location_id) })
              void queryClient.invalidateQueries()
            },
          },
        )
      }
    >
      {published ? (
        <DeletingPublished data={data} />
      ) : current ? (
        <DeletingDraft data={data} />
      ) : (
        <p className="m-0">{`Wersja ${data.number} zniknie z historii. Bieżący grafik zostaje bez zmian.`}</p>
      )}
      <p className="m-0">{CAN_RESTORE}</p>
    </ConfirmSheet>
  )
}

function DeletingDraft({ data }: { data: VersionOut }) {
  const before = versionBefore(data)
  return (
    <>
      <p className="m-0">
        {!before || isDeleted(before.status, data.period)
          ? 'Szkic zniknie razem z poprawkami, a okres wróci do zbierania dyspozycji.'
          : before.status === 'published'
            ? 'Szkic zniknie razem z poprawkami. Zostaje opublikowany grafik, który widzą pracownicy.'
            : `Szkic zniknie razem z poprawkami. Wróci poprzedni szkic, wersja ${before.number} z ${dateTimeText(before.created_at)}, z jego poprawkami i przypięciami.`}
      </p>
      <p className="m-0">Obsada dni i zmiany w grafikach innych lokali zostają.</p>
    </>
  )
}

function DeletingPublished({ data }: { data: VersionOut }) {
  const started = data.deletes === 'not_started'
  const newer = data.history[0]?.status === 'draft' ? data.history[0] : undefined
  const before = versionBefore(data)
  return (
    <>
      <p className="m-0">
        {started
          ? 'Znikną zmiany, które się jeszcze nie zaczęły. Pozostałe zostają, bo liczą się z nich godziny.'
          : 'Grafik zniknie razem z poprawkami.'}
      </p>
      <p className="m-0">
        Pracownicy nie zobaczą już usuniętych zmian w „Mój grafik” i dostaną powiadomienie. Oddania i zgłoszone godziny
        tych zmian też znikną.
      </p>
      <p className="m-0">
        {newer
          ? `Zostaje szkic, wersja ${newer.number}.`
          : before && !started
            ? `Wróci wersja ${before.number} z ${dateTimeText(before.created_at)} jako szkic, którego pracownicy nie widzą.`
            : 'Okres wróci do zbierania dyspozycji.'}{' '}
        Potem możesz ułożyć nowy grafik.
      </p>
    </>
  )
}
