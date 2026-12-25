import { useState } from 'react'

import { errorMessage, isOutdated, NETWORK_PROBLEM } from './api-error'

/** The `mutation` options of the hooks a row decides with (`useRefusal`). */
export type RowOptions = { onMutate: () => void; onError: (error: unknown) => void }

/**
 * A decision about a row of a list, refused because someone else was first (404, 409): the list is read again and the
 * row goes away together with its own error, as if the decision had worked. `refusal` is then the reason, for
 * `<GoneRefusal>` above the list. While the row (one of `rows`) is still there, it says so itself. The next decision
 * clears it.
 */
export function useRefusal(rows: string[]): { refusal: string | null; watch: (row: string) => RowOptions } {
  const [refused, setRefused] = useState<{ row: string; text: string } | null>(null)
  return {
    refusal: refused && !rows.includes(refused.row) ? refused.text : null,
    watch: (row) => ({
      onMutate: () => setRefused(null),
      onError: (error) => {
        if (isOutdated(error)) setRefused({ row, text: errorMessage(error, NETWORK_PROBLEM) })
      },
    }),
  }
}
