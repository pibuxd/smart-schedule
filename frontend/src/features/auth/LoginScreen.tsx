import { zodResolver } from '@hookform/resolvers/zod'
import { useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { getMeQueryKey, useRequestCode, useVerifyCode } from '../../api/generated/auth/auth'
import type { RequestCodeOut } from '../../api/generated/model'
import { Button } from '../../components/ui/button'
import { SMALL_BUTTON } from '../../components/ui/button-look'
import { PageTitle, SectionTitle } from '../../components/ui/heading'
import { InlineError, Note } from '../../components/ui/status'
import { Wordmark } from '../../components/Wordmark'
import { CodeInput } from './CodeInput'
import { POLAND, phoneProblem, phoneToSend, prettyPhone } from './phone'
import { PhoneInput } from './PhoneInput'
import { errorMessage, NETWORK_PROBLEM } from '../../lib/api-error'
import { cn } from '../../lib/cn'
import { takeSessionEnded } from '../../lib/session-ended'
import { HomePage } from '../home/HomePage'

const phoneSchema = z
  .object({ region: z.string(), phone: z.string() })
  .superRefine(({ region, phone }, ctx) => {
    const problem = phoneProblem(region, phone)
    if (problem) ctx.addIssue({ code: 'custom', path: ['phone'], message: problem })
  })
  .transform(({ region, phone }) => ({ phone: phoneToSend(region, phone) }))
type PhoneForm = z.input<typeof phoneSchema>

type Purpose = 'login' | 'register'

const SENT_KEY = 'grafikomat.code-sent'
/**
 * The code step survives a page refresh (someone switches to their SMS app and back, the browser reloads):
 * the number and the times are kept in this tab until the code expires.
 */
function readSent(purpose: Purpose): RequestCodeOut | null {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(SENT_KEY) ?? 'null') as
      | { sent: RequestCodeOut; at: number; purpose: Purpose }
      | null
    if (!saved || saved.purpose !== purpose) return null
    const passed = Math.floor((Date.now() - saved.at) / 1000)
    if (passed < 0 || passed >= saved.sent.expires_in_s) return null
    return {
      ...saved.sent,
      expires_in_s: saved.sent.expires_in_s - passed,
      resend_after_s: Math.max(0, saved.sent.resend_after_s - passed),
    }
  } catch {
    return null
  }
}

function storeSent(sent: RequestCodeOut | null, purpose: Purpose) {
  try {
    if (sent) window.sessionStorage.setItem(SENT_KEY, JSON.stringify({ sent, at: Date.now(), purpose }))
    else window.sessionStorage.removeItem(SENT_KEY)
  } catch {
    // Blocked storage: a refresh goes back to the phone number, as before.
  }
}

/** Logging in, or (purpose "register") the first step of registering a new company: the phone number and the code. */
export function LoginScreen({ purpose = 'login', stayAfterLogin = false }: { purpose?: Purpose; stayAfterLogin?: boolean }) {
  const [sent, setSentState] = useState<RequestCodeOut | null>(() => readSent(purpose))
  const setSent = (value: RequestCodeOut | null) => {
    storeSent(value, purpose)
    setSentState(value)
  }

  // The number is typed on the home page, the code on a screen of its own with nothing else to look at.
  if (purpose === 'login' && !sent) return <HomePage login={<PhoneStep purpose={purpose} onSent={setSent} />} />

  return (
    <main className="mx-auto flex min-h-dvh max-w-(--column) flex-col gap-6 px-4 pt-6 pb-8">
      <Wordmark />
      {/* The form and its list of countries say nothing about Grafikomat in a search result. */}
      <div data-nosnippet className="contents">
        {sent ? (
          <CodeStep stayAfterLogin={stayAfterLogin} sent={sent} purpose={purpose} onResent={setSent} onChangePhone={() => setSent(null)} />
        ) : (
          <PhoneStep purpose={purpose} onSent={setSent} />
        )}
      </div>
    </main>
  )
}

function PhoneStep({ purpose, onSent }: { purpose: Purpose; onSent: (sent: RequestCodeOut) => void }) {
  const requestCode = useRequestCode()
  const [sessionEnded] = useState(takeSessionEnded)
  const form = useForm<PhoneForm, unknown, z.output<typeof phoneSchema>>({
    resolver: zodResolver(phoneSchema),
    defaultValues: { region: POLAND.region, phone: '' },
  })
  const fieldError = form.formState.errors.phone?.message
  const region = form.watch('region')

  const submit = form.handleSubmit(({ phone }) => {
    requestCode.mutate(
      { data: { phone, purpose } },
      { onSuccess: (response) => onSent(response.data as RequestCodeOut) },
    )
  })

  return (
    <form className={cn('flex flex-col gap-5', purpose === 'register' && 'mt-6 flex-1')} onSubmit={submit} noValidate>
      <div className="grid gap-2">
        {purpose === 'register' ? (
          <PageTitle>Załóż firmę</PageTitle>
        ) : (
          <SectionTitle>Zaloguj się</SectionTitle>
        )}
        <p className="m-0 text-ink-muted">
          {purpose === 'register'
            ? 'Wpisz swój numer telefonu. Dostaniesz SMS z kodem. Potem podasz nazwę firmy, a pracowników zaprosisz później.'
            : 'Dostaniesz SMS z\u00a0kodem.'}
        </p>
        {sessionEnded && (
          <Note role="status">Sesja wygasła. Zaloguj się jeszcze raz. To, co już zapisane, zostało.</Note>
        )}
      </div>
      <div className="grid gap-2">
        <label htmlFor="phone" className="font-semibold">
          Numer telefonu
        </label>
        <PhoneInput
          id="phone"
          region={region}
          onRegionChange={(value) => form.setValue('region', value)}
          // The whole number with its "+": it works for any country (`phoneToSend`).
          autoComplete="tel"
          aria-invalid={fieldError ? true : undefined}
          aria-describedby={fieldError ? 'phone-error' : undefined}
          {...form.register('phone')}
        />
        {fieldError && (
          <p id="phone-error" className="m-0 text-sm text-cannot">
            {fieldError}
          </p>
        )}
      </div>
      {requestCode.isError && <InlineError>{errorMessage(requestCode.error, NETWORK_PROBLEM)}</InlineError>}
      <div className="mt-auto grid gap-2">
        <Button type="submit" wide disabled={requestCode.isPending}>
          {requestCode.isPending ? 'Wysyłam kod…' : 'Wyślij kod SMS'}
        </Button>
        {purpose === 'register' && (
          <>
            <Link to="/logowanie" className="inline-flex min-h-(--touch) items-center justify-center font-semibold text-accent underline underline-offset-4">
              Masz już konto? Zaloguj się
            </Link>
            <Link to="/prywatnosc" className="inline-flex min-h-(--touch) items-center justify-center text-sm text-ink-muted underline underline-offset-4">
              Polityka prywatności
            </Link>
          </>
        )}
      </div>
    </form>
  )
}

function useCountdown(seconds: number, restartKey: unknown) {
  const [left, setLeft] = useState(seconds)
  useEffect(() => {
    setLeft(seconds)
    const timer = window.setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000)
    return () => window.clearInterval(timer)
  }, [seconds, restartKey])
  return left
}

function CodeStep({
  stayAfterLogin,
  sent,
  purpose,
  onResent,
  onChangePhone,
}: {
  stayAfterLogin: boolean
  sent: RequestCodeOut
  purpose: Purpose
  onResent: (sent: RequestCodeOut) => void
  onChangePhone: () => void
}) {
  const [code, setCode] = useState('')
  const verify = useVerifyCode()
  const resend = useRequestCode()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const left = useCountdown(sent.resend_after_s, sent)

  const check = (value: string) => {
    setCode(value)
    // A new digit starts a new try: the old "wrong code" message would only confuse.
    if (verify.isError) verify.reset()
    if (value.length === 6 && !verify.isPending) {
      verify.mutate(
        { data: { phone: sent.phone, code: value } },
        {
          onSuccess: async () => {
            storeSent(null, purpose)
            await queryClient.invalidateQueries({ queryKey: getMeQueryKey() })
            if (!stayAfterLogin) await navigate({ to: purpose === 'register' ? '/rejestracja' : '/' })
          },
        },
      )
    }
  }

  // A good code: the next screen opens as soon as the server says who this is.
  const opening = verify.isPending || verify.isSuccess
  const minutes = Math.floor(left / 60)
  const seconds = String(left % 60).padStart(2, '0')

  return (
    <div className="mt-6 grid gap-5">
      <div className="grid gap-2">
        <PageTitle>Wpisz kod z SMS-a</PageTitle>
        <p className="m-0 text-ink-muted">
          SMS poszedł na numer <b className="whitespace-nowrap text-ink">{prettyPhone(sent.phone)}</b>. Kod jest ważny{' '}
          {Math.max(1, Math.round(sent.expires_in_s / 60))} min.
        </p>
        <button type="button" onClick={onChangePhone} className={cn(SMALL_BUTTON, 'justify-self-start')}>
          Zmień numer telefonu
        </button>
      </div>
      <CodeInput value={code} onChange={check} disabled={opening} invalid={verify.isError} />
      {opening ? (
        <p role="status" className="m-0 text-ink-muted">
          Sprawdzam kod…
        </p>
      ) : verify.isError ? (
        <InlineError>{errorMessage(verify.error, NETWORK_PROBLEM)}</InlineError>
      ) : null}
      {resend.isError && <InlineError>{errorMessage(resend.error, NETWORK_PROBLEM)}</InlineError>}
      {/* Right under the code: at the end of the screen the phone's keyboard covered it. */}
      {left > 0 ? (
        <p className="m-0 font-semibold" role="timer">
          Nowy kod możesz dostać za {minutes}:{seconds}.
        </p>
      ) : (
        <Button
          variant="secondary"
          wide
          disabled={resend.isPending}
          onClick={() => {
            resend.mutate(
              { data: { phone: sent.phone, purpose } },
              {
                onSuccess: (response) => {
                  setCode('')
                  verify.reset()
                  onResent(response.data as RequestCodeOut)
                },
              },
            )
          }}
        >
          Wyślij kod jeszcze raz
        </Button>
      )}
    </div>
  )
}
