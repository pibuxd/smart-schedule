/** The screens a link (a push notification, a bookmark) can open, with their search parameters. */
const SCREENS = /^\/(grafik|kiedy-moge|powiadomienia|kierownik|zespol)(?=[/?]|$)/

/** The screen to open after logging in, when the address in `/logowanie?powrot=…` is one of ours. */
export function returnPath(value: unknown): string | undefined {
  return typeof value === 'string' && SCREENS.test(value) ? value : undefined
}

/** Search for the login page that brings the person back to `href`. The start screens need none. */
export function returnSearch(href: string): { powrot?: string } {
  const path = returnPath(href)
  return !path || path === '/grafik' || path === '/kierownik' || path === '/zespol' ? {} : { powrot: path }
}
