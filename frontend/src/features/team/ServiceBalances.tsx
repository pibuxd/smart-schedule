import type { BalanceOut, BalancesOut } from '../../api/generated/model'
import { useSupportBalances } from '../../api/generated/support/support'
import { Button } from '../../components/ui/button'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { failedToRead } from '../../lib/api-error'
import { amountText } from '../../lib/money'

const SERVICES = [
  { key: 'sms', name: 'Szybki SMS', topUp: 'https://panel.szybkisms.pl' },
  { key: 'assistant', name: 'OpenRouter', topUp: 'https://openrouter.ai/settings/credits' },
] as const

const NO_AMOUNT: Record<Exclude<BalanceOut['state'], 'ok'>, string> = {
  off: 'Nie podłączono',
  refused: 'Klucz na serwerze nie pokazuje salda',
  failed: 'Nie udało się sprawdzić',
}

/**
 * What is left on the accounts the login codes and the assistant are paid from. Read separately from the companies,
 * so a slow service never holds their list; asked again when the team comes back from topping an account up.
 */
export function ServiceBalances() {
  const query = useSupportBalances({ query: { staleTime: 60_000, refetchOnWindowFocus: true } })
  const unread = failedToRead(query)
  const balances = unread ? undefined : (query.data?.data as BalancesOut | undefined)
  const failed = unread || SERVICES.some(({ key }) => balances?.[key].state === 'failed')

  return (
    <section
      aria-label="Środki na kontach"
      className="flex flex-wrap items-center gap-x-8 gap-y-3 rounded-md border border-line bg-surface px-4 py-3"
    >
      <ul className="m-0 flex w-full list-none flex-wrap items-start gap-x-10 gap-y-3 p-0 sm:w-auto sm:flex-1">
        {SERVICES.map(({ key, name, topUp }) => {
          const balance = balances?.[key]
          const state = unread ? 'failed' : balance?.state
          return (
            <li key={key} className="flex w-full items-center justify-between gap-4 sm:w-auto sm:justify-start">
              <div className="grid">
                <span className="text-sm text-ink-muted">{name}</span>
                {balance?.state === 'ok' ? (
                  <span className="text-lg font-extrabold">{amountText(balance.amount ?? 0, balance.currency)}</span>
                ) : (
                  <span>{state && state !== 'ok' ? NO_AMOUNT[state] : 'Sprawdzam…'}</span>
                )}
                {balance?.key_left != null && (
                  <span className="text-sm">{`Limit klucza: zostało ${amountText(balance.key_left, balance.currency)}`}</span>
                )}
              </div>
              {state !== 'off' && (
                <a
                  href={topUp}
                  target="_blank"
                  rel="noreferrer"
                  aria-label={`Doładuj ${name}`}
                  className={SMALL_BUTTON}
                >
                  Doładuj
                </a>
              )}
            </li>
          )
        })}
      </ul>
      {failed && (
        <Button variant="quiet" size="normal" disabled={query.isFetching} onClick={() => void query.refetch()}>
          Sprawdź jeszcze raz
        </Button>
      )}
    </section>
  )
}
