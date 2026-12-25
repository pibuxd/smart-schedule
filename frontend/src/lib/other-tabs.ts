/** The id of the person logged in in this browser, kept only to tell the other open tabs. */
const PERSON_KEY = 'grafikomat.person'

export function announcePerson(id: string | null) {
  try {
    if (id) window.localStorage.setItem(PERSON_KEY, id)
    else window.localStorage.removeItem(PERSON_KEY)
  } catch {
    // Blocked storage: the other tabs find out at their next request, as before.
  }
}

/**
 * All tabs share one session. When somebody else logs in in another tab (the computer in the back room), a tab still
 * showing the previous person would save into the new person's account, so it starts again. The same after "Wyloguj".
 */
export function watchPerson(current: () => string | undefined, reload: () => void): () => void {
  const changed = (event: StorageEvent) => {
    if (event.key === PERSON_KEY && event.newValue !== (current() ?? null)) reload()
  }
  window.addEventListener('storage', changed)
  return () => window.removeEventListener('storage', changed)
}
