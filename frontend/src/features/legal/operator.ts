import { fullDate, parseDate } from '../../lib/dates'

/**
 * Who runs Grafikomat: the data controller named in the privacy policy and on the account deletion page (Piotr,
 * 30.11.2026; the address as in the App Store and Google Play accounts, 1.12.2026). The apps link to these pages,
 * and the stores show their addresses.
 */
export const OPERATOR = {
  name: 'Piotr Bublik',
  address: 'ul. Poznańska 5/1, 30-012 Kraków',
  email: 'bublikpiotr@gmail.com',
} as const

/** The day the current text of the policy took effect. */
export const POLICY_DATE = '26 grudnia 2026'

/**
 * The version of the data processing agreement (`DataAgreement.tsx`): the day of its text, the same as `CURRENT_VERSION`
 * in `backend/apps/tenancy/data_agreement.py`. Change both when a word of the agreement changes: every owner is then
 * asked to accept it again.
 */
export const DATA_AGREEMENT_VERSION = '2026-12-26'

/** A version as people read it, e.g. "26 grudnia 2026". */
export function agreementDate(version: string): string {
  return fullDate(parseDate(version))
}
