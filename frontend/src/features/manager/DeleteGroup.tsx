import { useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { useState } from 'react'

import type { ManagerOverviewOut } from '../../api/generated/model'
import { useDeleteGroup, useManagerOverview } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { ConfirmSheet } from '../../components/ui/confirm'
import { useManager } from './ManagerContext'
import { CAN_RESTORE, deletionId, useUndo } from './undo'

/** "Usuń grupę" at the end of the group's own screen (owners only); its locations stay, each with its own rules. */
export function DeleteGroup({ groupId, onDeleted }: { groupId: string; onDeleted: () => void }) {
  const { companyId, role, readOnly } = useManager()
  const overview = useManagerOverview({ company_id: companyId }).data?.data as ManagerOverviewOut | undefined
  const undo = useUndo()
  const remove = useDeleteGroup({
    mutation: { onSuccess: (response) => undo.offer(deletionId(response), 'Usunięto grupę lokali.') },
  })
  const queryClient = useQueryClient()
  const [asking, setAsking] = useState(false)
  const group = overview?.groups.find((g) => g.id === groupId)
  if (role !== 'owner' || !overview || !group) return null
  const empty = !overview.locations.some((l) => l.group_id === groupId)
  return (
    <div>
      <Button variant="quiet" size="normal" disabled={readOnly} onClick={() => setAsking(true)}>
        <Trash2 aria-hidden="true" size={18} />
        Usuń grupę
      </Button>
      <ConfirmSheet
        open={asking}
        onOpenChange={setAsking}
        title={`Usunąć grupę „${group.name}”?`}
        confirmLabel="Tak, usuń grupę"
        pending={remove.isPending}
        error={remove.error}
        onConfirm={() =>
          remove.mutate(
            { groupId },
            {
              onSuccess: () => {
                // Leave first: this screen would ask for the rules of a group that is gone.
                onDeleted()
                void queryClient.invalidateQueries()
              },
            },
          )
        }
      >
        <p className="m-0">
          {empty
            ? 'W tej grupie nie ma lokali. Zniknie razem ze swoimi zasadami.'
            : 'Lokale zostają, już bez grupy. Każdy zachowa zasady, które miał z grupy, jako własne. Od teraz zasady zmieniasz w każdym lokalu osobno.'}{' '}
          {CAN_RESTORE}
        </p>
      </ConfirmSheet>
    </div>
  )
}
