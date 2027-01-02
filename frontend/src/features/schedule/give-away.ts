import type { MyShiftOut, OfferMadeOut } from '../../api/generated/model'

/** Words about a shift being given away, shared by "Mój grafik" and the assistant's chat. */

export function stillMine(atOnce: boolean): string {
  return atOnce
    ? 'Dopóki nikt jej nie weźmie, to nadal Twoja zmiana.'
    : 'Dopóki kierownik nie zdecyduje, to nadal Twoja zmiana.'
}

/** How giving the shift away goes. A location without approval has no "zgłosił się": the first person takes it. */
export function offerText(shift: MyShiftOut): string {
  if (shift.offer_status === 'claimed') return 'Oddajesz tę zmianę. Ktoś chce ją wziąć, decyduje kierownik.'
  return `Oddajesz tę zmianę. ${shift.handover_at_once ? 'Nikt jej jeszcze nie wziął.' : 'Nikt się jeszcze nie zgłosił.'}`
}

/** What happened after "Oddaj zmianę": who was told and what comes next. */
export function sentText(sent: OfferMadeOut): string {
  if (sent.notified === 0)
    return 'Teraz nikt nie może wziąć tej zmiany: inni pracują, zaznaczyli „nie mogę” albo mają inne stanowisko. Zmiana czeka w „Zmiany do wzięcia”. Najlepiej porozmawiaj też z kierownikiem.'
  const next = sent.at_once
    ? 'Gdy ktoś ją weźmie, od razu będzie jego, a Ty dostaniesz powiadomienie.'
    : 'Gdy ktoś się zgłosi, dostaniesz powiadomienie. Potem zdecyduje kierownik.'
  return `${toldText(sent.notified, sent.notified_here ?? 0)} ${next}`
}

function people(count: number): string {
  return count === 1 ? 'jednej osoby' : `${count} osób`
}

/** "Powiadomienie poszło do 38 osób: 2 z Twojego lokalu i 36 z innych lokali firmy." */
function toldText(all: number, here: number): string {
  const elsewhere = all - here
  if (elsewhere === 0)
    return `Powiadomienie poszło do ${people(all)} z Twojego lokalu, ${all === 1 ? 'która może' : 'które mogą'} wziąć tę zmianę.`
  if (here === 0)
    return `Powiadomienie poszło do ${people(all)} z innych lokali firmy. Z Twojego lokalu nikt nie może teraz jej wziąć.`
  return `Powiadomienie poszło do ${people(all)}: ${here} z Twojego lokalu i ${elsewhere} z innych lokali firmy.`
}
