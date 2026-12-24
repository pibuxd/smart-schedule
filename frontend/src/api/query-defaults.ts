import type { DefaultOptions } from '@tanstack/react-query'

import { shouldRetry } from '../lib/api-error'

/**
 * How the screens talk to the server. A change is tried at once even when the system says there is no network:
 * TanStack Query would otherwise hold it back without a word and send it whenever the connection comes back.
 * Only the calendar of "Kiedy mogę" waits for the connection, and says so.
 */
export const QUERY_DEFAULTS: DefaultOptions = {
  queries: { retry: shouldRetry, refetchOnWindowFocus: false },
  mutations: { networkMode: 'always' },
}
