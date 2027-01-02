import { describe, expect, it } from 'vitest'

import { crewMessage, unseenWords } from './crew-message'

const TODAY = new Date(2027, 0, 10)
const february = { start: '2027-02-01', end: '2027-02-28', deadline: '2027-01-25' }
const message = (...[kind, period]: [Parameters<typeof crewMessage>[0], typeof february?]) =>
  crewMessage(kind, period, TODAY, 'https://grafikomat.app')

describe('crewMessage', () => {
  it('says where to go and what to do there', () => {
    expect(message('invited')).toBe(
      'Cześć! Grafik i dyspozycje mamy teraz w Grafikomacie. Zaloguj się swoim numerem telefonu: https://grafikomat.app\n' +
        'Potem naciśnij „Przyjmij zaproszenie”.',
    )
    expect(message('asked', february)).toBe(
      'Cześć! Układam grafik na dni od 1 do 28 lutego. Zaloguj się swoim numerem telefonu: https://grafikomat.app\n' +
        'Jeśli widzisz zaproszenie, naciśnij „Przyjmij zaproszenie”. Zaznacz w „Kiedy mogę”, kiedy możesz pracować, ' +
        'i naciśnij „Wyślij kierownikowi”. Zrób to do poniedziałku 25 stycznia.',
    )
    expect(message('published', { ...february, start: '2027-01-29' })).toBe(
      'Cześć! Grafik na dni od 29 stycznia do 28 lutego jest gotowy. Zaloguj się swoim numerem telefonu: https://grafikomat.app\n' +
        'Jeśli widzisz zaproszenie, naciśnij „Przyjmij zaproszenie”. Swoje zmiany zobaczysz w „Mój grafik”.',
    )
  })

  it('does not name a day that has passed', () => {
    expect(message('asked', { ...february, deadline: '2027-01-09' })).toContain('Zrób to jak najszybciej.')
  })

  it('is sent to this page’s own address unless told otherwise', () => {
    expect(crewMessage('invited', undefined, TODAY)).toContain(window.location.origin)
  })
})

describe('unseenWords', () => {
  it('names the people on the screen', () => {
    expect(unseenWords('published', ['Anna Wróbel'])).toBe('Grafiku jeszcze nie widzi: Anna Wróbel. Najpierw musi przyjąć zaproszenie.')
    expect(unseenWords('asked', ['Anna Wróbel', 'Marek Zając'])).toBe(
      'Prośby jeszcze nie widzą: Anna Wróbel, Marek Zając. Najpierw muszą przyjąć zaproszenie.',
    )
    expect(unseenWords('invited', ['Anna Wróbel'])).toBe('Zaproszenie czeka na odpowiedź: Anna Wróbel.')
  })
})
