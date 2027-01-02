import { useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { UserRound } from 'lucide-react'
import { useState } from 'react'

import { getMeQueryKey, useUpdateMe } from '../../api/generated/auth/auth'
import type { MeIn, MeOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { TextField } from '../../components/ui/field'
import { Sheet } from '../../components/ui/sheet'
import { InlineError } from '../../components/ui/status'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { tidyBankAccount } from './bank-account'
import { DeleteAccount } from './DeleteAccount'
import { prettyPhone } from './phone'
import { SignOutFailed } from './SignOutButton'
import { type SignOut, useSignOut } from './sign-out'

/**
 * "Twoje dane" at the top of every screen after login: name, the bank account number for pay (optional) and
 * "Usuń konto".
 */
export function MyDataButton({ me, className }: { me: MeOut; className?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <MyDataOpener className={className} onClick={() => setOpen(true)} />
      <MyDataSheet me={me} open={open} onOpenChange={setOpen} />
    </>
  )
}

/**
 * The same for the employee's screens and the invitations, where it is the only button beside the title: the window also
 * says who is logged in and where (`company`), and "Wyloguj" is at its end, far from the thumb. Put it in a header: what
 * went wrong while logging out is said over the screen.
 */
export function MyAccountButton({ me, company, className }: { me: MeOut; company?: string; className?: string }) {
  const [open, setOpen] = useState(false)
  const signOut = useSignOut()
  return (
    <>
      <MyDataOpener className={className} onClick={() => setOpen(true)} />
      <MyDataSheet me={me} open={open} onOpenChange={setOpen} company={company} signOut={signOut} />
      <SignOutFailed signOut={signOut} />
    </>
  )
}

function MyDataOpener({ className, onClick }: { className?: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className={className}>
      {/* On the narrowest phones the words alone, so a long title fits beside them. */}
      <UserRound aria-hidden="true" size={20} className="max-[359px]:hidden" />
      Twoje dane
    </button>
  )
}

/** The window itself, for a menu that opens it from a button of its own (`ManagerMenuButton`). */
export function MyDataSheet({
  open,
  onOpenChange,
  ...form
}: Omit<MyDataFormProps, 'onDone'> & { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Twoje dane">
      {open && <MyDataForm {...form} onDone={() => onOpenChange(false)} />}
    </Sheet>
  )
}

type MyDataFormProps = {
  me: MeOut
  onDone: () => void
  /** Who is logged in, on top of the window, for screens that do not say it anywhere else. */
  company?: string
  signOut?: SignOut
}

export function MyDataForm({ me, onDone, company, signOut }: MyDataFormProps) {
  const [first, setFirst] = useState(me.first_name)
  const [last, setLast] = useState(me.last_name)
  const [account, setAccount] = useState(me.bank_account ?? '')
  const save = useUpdateMe()
  const queryClient = useQueryClient()
  const [deleting, setDeleting] = useState(false)

  if (deleting) return <DeleteAccount onCancel={() => setDeleting(false)} />

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    const data: MeIn = { first_name: first.trim(), last_name: last.trim() }
    if (tidyBankAccount(account) !== (me.bank_account ?? '')) data.bank_account = account
    save.mutate(
      { data },
      {
        onSuccess: (response) => {
          queryClient.setQueryData(getMeQueryKey(), response)
          onDone()
        },
      },
    )
  }

  const name = `${me.first_name} ${me.last_name}`.trim()
  return (
    <form onSubmit={submit} className="grid gap-4">
      {signOut && (name || company) && (
        <p className="m-0 grid wrap-anywhere">
          {name && <b className="text-lg">{name}</b>}
          {company && <span className="text-ink-muted">{company}</span>}
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField label="Imię" autoComplete="given-name" required maxLength={80} value={first} onChange={(e) => setFirst(e.target.value)} />
        <TextField label="Nazwisko" autoComplete="family-name" required maxLength={120} value={last} onChange={(e) => setLast(e.target.value)} />
      </div>
      <TextField
        label="Numer konta do wypłaty"
        autoComplete="off"
        maxLength={100}
        value={account}
        onChange={(e) => {
          setAccount(e.target.value)
          save.reset()
        }}
        hint="Nieobowiązkowy"
      />
      <p className="m-0 text-sm text-ink-muted">{`Logujesz się numerem ${prettyPhone(me.phone)}.`}</p>
      {save.isError && <InlineError>{errorMessage(save.error, NETWORK_PROBLEM)}</InlineError>}
      <Button type="submit" wide disabled={save.isPending || !first.trim() || !last.trim()}>
        Zapisz dane
      </Button>
      <Link
        to="/prywatnosc"
        className="inline-flex min-h-(--touch) items-center justify-self-start text-sm text-ink-muted underline underline-offset-4"
      >
        Polityka prywatności
      </Link>
      {signOut && (
        <Button
          variant="quiet"
          size="normal"
          wide
          onClick={() => {
            onDone()
            signOut.run()
          }}
        >
          Wyloguj
        </Button>
      )}
      <Button variant="quiet" size="normal" className="justify-self-start text-cannot" onClick={() => setDeleting(true)}>
        Usuń konto
      </Button>
    </form>
  )
}
