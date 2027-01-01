import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'

import { getMeQueryKey } from '../../api/generated/auth/auth'
import type { CompanyOut, MeOut } from '../../api/generated/model'
import { useCreateCompany } from '../../api/generated/tenancy/tenancy'
import { Button } from '../../components/ui/button'
import { Disclosure } from '../../components/ui/disclosure'
import { CheckField, TextField } from '../../components/ui/field'
import { PageTitle } from '../../components/ui/heading'
import { InlineError } from '../../components/ui/status'
import { Wordmark } from '../../components/Wordmark'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { SignOutButton } from '../auth/SignOutButton'
import { DATA_AGREEMENT_VERSION } from '../legal/operator'

/**
 * Registering a company, after the phone number is confirmed: its name, the manager's name and (if they have one)
 * an access code, and the data processing agreement, which its owner accepts for it. Without a code the company gets
 * 30 days to try everything (decision of 13.11.2026).
 */
export function RegisterCompanyScreen({ me, onCreated }: { me: MeOut; onCreated: (companyId: string) => void }) {
  const create = useCreateCompany()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [firstName, setFirstName] = useState(me.first_name)
  const [lastName, setLastName] = useState(me.last_name)
  const [code, setCode] = useState('')
  const [agreed, setAgreed] = useState(false)
  // The Grafikomat team sets companies up for others, so each one it registers gets the trial, and
  // it is the invited owner who accepts the data processing agreement (docs/plan.md, section 66).
  const firstCompany = me.support || !me.companies.some((c) => c.role === 'owner')

  const submit = (event: React.FormEvent) => {
    event.preventDefault()
    const agreement = me.support ? {} : { agreement_version: agreed ? DATA_AGREEMENT_VERSION : '' }
    create.mutate(
      { data: { name, first_name: firstName, last_name: lastName, code, ...agreement } },
      {
        onSuccess: async (response) => {
          const company = response.data as CompanyOut
          onCreated(company.id)
          await queryClient.invalidateQueries({ queryKey: getMeQueryKey() })
          // The team goes on with the new company's setup in its own panel.
          if (me.support) await navigate({ to: '/zespol/firma/$companyId', params: { companyId: company.id } })
          else await navigate({ to: '/kierownik' })
        },
      },
    )
  }

  const codeField = (
    <TextField
      label="Kod dostępu (jeśli masz)"
      value={code}
      onChange={(e) => setCode(e.target.value.toUpperCase())}
      placeholder="ABCD-EFGH-JKMN"
      maxLength={40}
      autoComplete="off"
      spellCheck={false}
      hint={
        firstCompany
          ? 'Kod możesz wpisać też później, w zakładce „Dostęp”.'
          : 'Okres próbny ma tylko pierwsza firma. W tej bez kodu niczego nie zmienisz, dopóki go nie wpiszesz.'
      }
    />
  )

  return (
    <main className="mx-auto flex min-h-dvh max-w-(--column) flex-col gap-6 px-4 pt-6 pb-8">
      <div className="flex items-center justify-between gap-3">
        <Wordmark />
        <SignOutButton />
      </div>
      <form className="mt-6 flex flex-1 flex-col gap-5" onSubmit={submit}>
        <div className="grid gap-2">
          <PageTitle>Załóż firmę</PageTitle>
          <p className="m-0 text-ink-muted">
            Firma to wszystkie Twoje lokale razem.{firstCompany && ' Masz 30 dni na wypróbowanie wszystkiego.'}
          </p>
        </div>
        <TextField
          label="Nazwa firmy"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="np. Piekarnia Pod Lipą"
          required
          maxLength={200}
          autoFocus
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="Twoje imię"
            value={firstName}
            onChange={(e) => setFirstName(e.target.value)}
            required={!me.support}
            maxLength={80}
          />
          <TextField
            label="Nazwisko"
            value={lastName}
            onChange={(e) => setLastName(e.target.value)}
            required={!me.support}
            maxLength={120}
          />
        </div>
        {firstCompany ? (
          // Most people start without one.
          <Disclosure helper summary="Mam kod dostępu">{codeField}</Disclosure>
        ) : (
          codeField
        )}
        {!me.support && (
          <CheckField
            checked={agreed}
            onChange={(e) => setAgreed(e.target.checked)}
            required
            label={
              <>
                Akceptuję{' '}
                <Link
                  to="/umowa-powierzenia"
                  target="_blank"
                  className="text-accent underline underline-offset-4"
                >
                  umowę powierzenia danych
                </Link>{' '}
                w imieniu firmy
              </>
            }
            hint="Wymaga jej RODO, bo wpiszesz tu dane swoich pracowników."
          />
        )}
        {create.isError && <InlineError>{errorMessage(create.error, NETWORK_PROBLEM)}</InlineError>}
        {/* At the thumb on a phone; on a big screen right under the form, not at the far edge of the window. */}
        <div className="mt-auto grid gap-2 md:mt-3">
          <Button type="submit" wide disabled={create.isPending || !name.trim()}>
            {create.isPending ? 'Zakładam firmę…' : 'Załóż firmę'}
          </Button>
          <Link
            to="/"
            className="inline-flex min-h-(--touch) items-center justify-center font-semibold text-accent underline underline-offset-4"
          >
            Nie teraz
          </Link>
        </div>
      </form>
    </main>
  )
}
