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

/**
 * "Twoje dane" at the top of every screen after login: name, the bank account number for pay (optional) and
 * "Usuń konto".
 */
export function MyDataButton({ me, className }: { me: MeOut; className?: string }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={className}>
        <UserRound aria-hidden="true" size={18} />
        Twoje dane
      </button>
      <MyDataSheet me={me} open={open} onOpenChange={setOpen} />
    </>
  )
}

/** The window itself, for a menu that opens it from a button of its own (`ManagerMenuButton`). */
export function MyDataSheet({ me, open, onOpenChange }: { me: MeOut; open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange} title="Twoje dane">
      {open && <MyDataForm me={me} onDone={() => onOpenChange(false)} />}
    </Sheet>
  )
}

export function MyDataForm({ me, onDone }: { me: MeOut; onDone: () => void }) {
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

  return (
    <form onSubmit={submit} className="grid gap-4">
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
      <Link to="/prywatnosc" className="justify-self-start text-sm text-ink-muted underline underline-offset-4">
        Polityka prywatności
      </Link>
      <Button variant="quiet" size="normal" className="justify-self-start text-cannot" onClick={() => setDeleting(true)}>
        Usuń konto
      </Button>
    </form>
  )
}
