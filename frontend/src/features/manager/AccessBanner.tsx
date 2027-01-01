import { Link } from '@tanstack/react-router'

import { useSubscription } from '../../api/generated/billing/billing'
import type { SubscriptionOut } from '../../api/generated/model'
import { Note } from '../../components/ui/status'
import { untilNextChange } from './access-refresh'
import { statusWords } from './words'

/**
 * A note at the top of every screen of the manager's panel, only for read-only mode or access ending soon (`expiring_soon`:
 * 7 days before a code ends, 2 before the trial does). Until then the state is only on "Dostęp" (Piotr, 26.11.2026).
 */
export function AccessBanner({ companyId }: { companyId: string }) {
  const subscription = useSubscription(companyId, {
    query: {
      staleTime: 60_000,
      // An open panel asks again when the count of days drops, so the strip appears without a reload.
      refetchInterval: (query) => (query.state.data?.status === 200 ? untilNextChange(query.state.data.data) : false),
      refetchIntervalInBackground: true,
    },
  })
  if (!subscription.data) return null
  const data = subscription.data.data as SubscriptionOut
  if (!data.read_only && !data.expiring_soon) return null
  const words = data.read_only
    ? data.trial
      ? 'Okres próbny minął. Grafiki możesz oglądać, ale nie zmieniać.'
      : 'Grafiki możesz teraz tylko oglądać.'
    : `${statusWords(data)}.`
  return (
    <Note
      role="status"
      tone={data.read_only ? 'error' : 'warn'}
      className="items-center"
      action={
        <Link
          to="/kierownik/dostep"
          className="inline-flex min-h-(--touch) items-center font-semibold text-accent underline underline-offset-4"
        >
          {data.read_only ? 'Wpisz kod dostępu' : 'Dostęp i kod'}
        </Link>
      }
    >
      <p className="m-0 font-semibold">{words}</p>
    </Note>
  )
}
