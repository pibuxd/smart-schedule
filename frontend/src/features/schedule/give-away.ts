import type { OfferMadeOut } from '../../api/generated/model'

/** Words about a shift being given away, shared by "Mój grafik" and the assistant's chat. */

export function stillMine(atOnce: boolean): string {
  return atOnce
    ? 'Dopóki nikt jej nie weźmie, to nadal Twoja zmiana.'
    : 'Dopóki kierownik nie zdecyduje, to nadal Twoja zmiana.'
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

function dative(count: number): string {
  return count === 1 ? 'jednej osobie' : `${count} osobom`
}

/** "Daliśmy znać 38 osobom: 2 z Twojego lokalu i 36 z innych lokali firmy." */
function toldText(all: number, here: number): string {
  const elsewhere = all - here
  if (elsewhere === 0)
    return `Daliśmy znać ${dative(all)} z Twojego lokalu, ${all === 1 ? 'która może' : 'które mogą'} wziąć tę zmianę.`
  if (here === 0) return `Daliśmy znać ${dative(all)} z innych lokali firmy. Z Twojego lokalu nikt nie może teraz jej wziąć.`
  return `Daliśmy znać ${dative(all)}: ${here} z Twojego lokalu i ${elsewhere} z innych lokali firmy.`
}
