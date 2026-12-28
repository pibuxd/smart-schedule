import type { BalanceOut, BalancesOut } from '../../api/generated/model'
import { useSupportBalances } from '../../api/generated/support/support'
import { failedToRead } from '../../lib/api-error'
import { amountText } from '../../lib/money'

const NO_AMOUNT: Record<Exclude<BalanceOut['state'], 'ok'>, string> = {
  off: 'nie podłączono',
  refused: 'klucz na serwerze nie pokazuje salda',
  failed: 'nie udało się sprawdzić',
}

/**
 * What is left on the accounts the login codes and the assistant are paid from: two small amounts in the header of the
 * team's panel. Asked again when the team comes back from topping an account up.
 */
export function ServiceBalances() {
  const query = useSupportBalances({ query: { staleTime: 60_000, refetchOnWindowFocus: true } })
  const unread = failedToRead(query)
  const balances = unread ? undefined : (query.data?.data as BalancesOut | undefined)

  return (
    <ul aria-label="Zostało na kontach" className="m-0 flex list-none flex-wrap gap-x-4 p-0 text-sm text-ink-muted sm:ml-auto">
      <li>
        SMS <Amount balance={balances?.sms} unread={unread} />
      </li>
      <li>
        OpenRouter <Amount balance={balances?.assistant} unread={unread} />
      </li>
    </ul>
  )
}

function Amount({ balance, unread }: { balance?: BalanceOut; unread: boolean }) {
  if (balance?.state === 'ok') {
    return <span className="font-semibold text-ink">{amountText(balance.amount ?? 0, balance.currency)}</span>
  }
  const why = unread ? NO_AMOUNT.failed : balance ? NO_AMOUNT[balance.state] : 'sprawdzam'
  return (
    <>
      <span aria-hidden="true" title={why}>
        {balance || unread ? '–' : '…'}
      </span>
      <span className="sr-only">{why}</span>
    </>
  )
}
