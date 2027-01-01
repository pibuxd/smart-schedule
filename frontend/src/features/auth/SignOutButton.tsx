import { SMALL_BUTTON } from '../../components/ui/button-look'
import { Note } from '../../components/ui/status'
import { cn } from '../../lib/cn'
import { type SignOut, useSignOut } from './sign-out'

/** "Wyloguj" for screens without the employee's or the manager's header (invitations, a new company). */
export function SignOutButton({ className }: { className?: string }) {
  const signOut = useSignOut()
  return (
    <>
      <button
        type="button"
        onClick={signOut.run}
        className={cn(SMALL_BUTTON, className)}
      >
        Wyloguj
      </button>
      <SignOutFailed signOut={signOut} />
    </>
  )
}

/**
 * Logging out did not reach the server: the session goes on (in the apps the phone keeps its login and its push
 * notifications), so say so at the top of the screen and offer to try again.
 */
export function SignOutFailed({ signOut }: { signOut: SignOut }) {
  if (!signOut.failed) return null
  return (
    <div className="fixed inset-x-0 top-[env(safe-area-inset-top)] z-50 px-4 pt-2">
      <Note
        tone="error"
        role="alert"
        className="mx-auto max-w-(--column) shadow-menu"
        action={
          <span className="flex flex-wrap items-center gap-2 pb-1">
            <button type="button" onClick={signOut.run} disabled={signOut.pending} className={SMALL_BUTTON}>
              Wyloguj jeszcze raz
            </button>
            <button type="button" onClick={signOut.dismiss} className={SMALL_BUTTON}>
              Zamknij
            </button>
          </span>
        }
      >
        Nie udało się wylogować. Sesja trwa dalej. Sprawdź internet.
      </Note>
    </div>
  )
}
