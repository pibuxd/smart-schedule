import { useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { useAccountDeletion, useDeleteAccount } from '../../api/generated/auth/auth'
import type { AccountDeletionOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { ErrorState, InlineError, Loading } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { disablePush } from '../../native/push'

/**
 * "Usuń konto" in "Twoje dane" (docs/spec.md, "Usuwanie konta"). Says what goes and what stays, lets an owner pick
 * the manager who takes the company over, and after a second tap deletes the account and opens the login screen.
 */
export function DeleteAccount({ onCancel }: { onCancel: () => void }) {
  const check = useAccountDeletion()
  const remove = useDeleteAccount()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [heirs, setHeirs] = useState<Record<string, string>>({})

  if (check.isPending) return <Loading>Sprawdzam, co się stanie z Twoimi danymi…</Loading>
  if (check.isError) {
    return (
      <ErrorState onRetry={() => void check.refetch()}>
        Nie udało się tego sprawdzić. Sprawdź internet i spróbuj jeszcze raz.
      </ErrorState>
    )
  }
  const { handovers, keeps_history: keepsHistory } = check.data.data as AccountDeletionOut
  const blocked = handovers.filter((h) => h.candidates.length === 0)
  const ready = blocked.length === 0 && handovers.every((h) => heirs[h.company_id])

  const submit = () =>
    remove.mutate(
      { data: { new_owners: handovers.map((h) => ({ company_id: h.company_id, user_id: heirs[h.company_id] })) } },
      {
        onSuccess: async () => {
          void disablePush()
          queryClient.clear()
          await navigate({ to: '/logowanie' })
        },
      },
    )

  return (
    <div className="grid gap-4">
      <h3 className="m-0 text-lg font-extrabold">Usunąć konto na zawsze?</h3>
      <p className="m-0">
        Znikną Twoje imię i nazwisko, numer telefonu, numer konta, dyspozycje i prośby. Tego nie da się cofnąć.
      </p>
      {keepsHistory && (
        <p className="m-0">
          Twoje zmiany w zapisanych grafikach zostaną u kierownika jako „Osoba usunięta”, żeby godziny się zgadzały.
        </p>
      )}
      {handovers.map((handover) =>
        handover.candidates.length === 0 ? (
          <p key={handover.company_id} role="alert" className="m-0 rounded-md bg-cannot-soft px-3 py-2 font-semibold">
            W firmie „{handover.company_name}” nie ma innego kierownika. Najpierw zaproś kierownika, a potem przekaż mu
            firmę tutaj.
          </p>
        ) : (
          <fieldset key={handover.company_id} className="m-0 grid gap-1 border-0 p-0">
            <legend className="mb-1 font-semibold">Kto przejmie firmę „{handover.company_name}”?</legend>
            {handover.candidates.map((candidate) => (
              <label key={candidate.user_id} className="flex min-h-(--touch) cursor-pointer items-center gap-3">
                <input
                  type="radio"
                  name={`heir-${handover.company_id}`}
                  className="size-6 accent-accent"
                  checked={heirs[handover.company_id] === candidate.user_id}
                  onChange={() => setHeirs((now) => ({ ...now, [handover.company_id]: candidate.user_id }))}
                />
                {candidate.name}
              </label>
            ))}
          </fieldset>
        ),
      )}
      {remove.isError && <InlineError>{errorMessage(remove.error, NETWORK_PROBLEM)}</InlineError>}
      <div className="grid gap-2">
        <Button variant="danger" wide disabled={!ready || remove.isPending} onClick={submit}>
          {remove.isPending ? 'Usuwam konto…' : 'Usuń konto na zawsze'}
        </Button>
        <Button variant="quiet" size="normal" wide onClick={onCancel}>
          Nie usuwaj
        </Button>
      </div>
    </div>
  )
}
