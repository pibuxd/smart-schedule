import type { QueryClient } from '@tanstack/react-query'

import { ApiError } from '../api/http'

/**
 * The Polish message the API sent (`{"detail": ...}`). When the server answered without one (a crash, a proxy error),
 * the problem is on our side, so the user is not sent to check the internet. The fallback is for network problems.
 */
export function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    const body = error.body as { detail?: unknown } | undefined
    if (body && typeof body.detail === 'string') return body.detail
    // The server's own check of the fields: a list of English notes, not a sentence.
    if (error.status === 422) return INVALID_DATA
    if (error.status >= 500) return serverProblem(fallback)
  }
  return fallback
}

/** "Nie udało się wczytać grafiku. Sprawdź internet…" becomes "Nie udało się wczytać grafiku. <our fault>". */
function serverProblem(fallback: string): string {
  if (fallback.startsWith('Nie udało się połączyć')) return SERVER_PROBLEM
  const end = fallback.indexOf('. ')
  return end > 0 ? `${fallback.slice(0, end + 1)} ${SERVER_PROBLEM}` : SERVER_PROBLEM
}

export function errorStatus(error: unknown): number | undefined {
  return error instanceof ApiError ? error.status : undefined
}

/**
 * Whether a failed read is worth asking again. A new version going live restarts the API for a few seconds, and the
 * proxy answers 502/503/504 meanwhile (testers saw a passing 503): those and lost connections are asked again up to
 * four times (about 15 s with the growing pauses), other server errors once. An answer such as 404 or 409 is final.
 */
export function shouldRetry(failures: number, error: unknown): boolean {
  const status = errorStatus(error)
  if (status === undefined || status === 502 || status === 503 || status === 504) return failures < 4
  return status >= 500 && failures < 1
}

/**
 * A change refused with 404 or 409 means the screen is out of date: someone else deleted, published or decided it
 * meanwhile.
 */
export const isOutdated = (error: unknown): boolean => [404, 409].includes(errorStatus(error) ?? 0)

/**
 * Nothing else would read an outdated screen again, so it would go on offering what is no longer there. The same when
 * the company's access has ended meanwhile (402): the banner then says so and the buttons go off.
 */
export function reloadWhenOutdated(error: unknown, queryClient: QueryClient) {
  if (isOutdated(error) || errorStatus(error) === 402) void queryClient.invalidateQueries()
}

/**
 * Whether a read failed so that the screen has nothing to show. When it only could not be asked again (no internet, the
 * server restarting), the earlier answer stays, together with whatever the person has not saved yet
 * (`StaleNotice` says in the panel that it may be out of date). Every screen asks this instead of `isError`.
 */
export function failedToRead<Q extends { isError: boolean; error: unknown; data: unknown }>(
  query: Q,
): query is Extract<Q, { data: undefined }> {
  const status = errorStatus(query.error)
  return query.isError && (query.data === undefined || (status !== undefined && status < 500))
}

const INVALID_DATA = 'Coś jest źle wypełnione. Popraw dane i spróbuj jeszcze raz.'

export const NETWORK_PROBLEM = 'Nie udało się połączyć z serwerem. Sprawdź internet i spróbuj jeszcze raz.'

export const SERVER_PROBLEM = 'To błąd po stronie Grafikomatu, nie Twojego internetu. Spróbuj za chwilę jeszcze raz.'
