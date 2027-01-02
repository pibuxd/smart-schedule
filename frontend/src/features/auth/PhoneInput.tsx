import type { InputHTMLAttributes } from 'react'

import { Select } from '../../components/ui/select'
import { cn } from '../../lib/cn'
import { OTHER_COUNTRY, PHONE_COUNTRIES, phoneCountry } from './phone'

/**
 * A phone number with its country in front: "+48" unless someone picks another one; the number is typed after it. A
 * number typed with "+" is taken as it is, whatever country is picked (`phoneToSend`).
 * `variant` "main" is the big field of the login screen, "form" the size of the manager's forms.
 */
export function PhoneInput({
  region,
  onRegionChange,
  variant = 'main',
  className,
  ...input
}: InputHTMLAttributes<HTMLInputElement> & {
  region: string
  onRegionChange: (region: string) => void
  variant?: 'main' | 'form'
}) {
  const country = phoneCountry(region)
  return (
    <div
      className={cn(
        'flex overflow-hidden border-2 bg-surface focus-within:border-accent',
        variant === 'main'
          ? 'min-h-(--touch-main) rounded-sm border-control focus-within:ring-3 focus-within:ring-accent-soft'
          : 'min-h-(--touch) rounded-sm border-control',
        className,
      )}
    >
      <Select
        label="Kraj numeru"
        value={region}
        onChange={onRegionChange}
        disabled={input.disabled}
        // Straight on to the number.
        focusNext={input.id}
        shown={country ? `+${country.code}` : 'Inny'}
        options={[
          ...PHONE_COUNTRIES.map((c) => ({ value: c.region, label: `${c.name} +${c.code}` })),
          { value: OTHER_COUNTRY, label: 'Inny kraj (wpisz numer z +)' },
        ]}
        // `min-h-0`: the frame has the height, so that this field is as tall as the ones beside it.
        className="min-h-0 w-auto shrink-0 gap-1 rounded-none border-0 bg-grid font-semibold -outline-offset-3"
      />
      <input
        type="tel"
        inputMode="tel"
        placeholder={country ? country.example : '+ kierunkowy i numer'}
        className={cn(
          'min-w-0 flex-1 bg-transparent px-3.5 text-ink outline-none disabled:text-ink-muted',
          variant === 'main' ? 'text-lg tracking-wide' : 'text-base',
        )}
        {...input}
      />
    </div>
  )
}
