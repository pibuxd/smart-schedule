import { dayAndMonth, parseDate, weekdayGenitive } from '../../lib/dates'
import { daysUntil, namesList } from './words'

/** What the crew should hear: an invitation waits, the manager asks for availability, a schedule is out. */
export type CrewMessageKind = 'invited' | 'asked' | 'published'
export type MessagePeriod = { start: string; end: string; deadline?: string }

/** "na dni od 1 do 28 lutego", "na dni od 29 stycznia do 4 lutego" */
function onDays({ start, end }: MessagePeriod): string {
  const [first, last] = [parseDate(start), parseDate(end)]
  return `na dni od ${first.getMonth() === last.getMonth() ? first.getDate() : dayAndMonth(first)} do ${dayAndMonth(last)}`
}

function tillWhen(deadline: string | undefined, today: Date): string {
  if (!deadline || daysUntil(deadline, today) < 0) return 'jak najszybciej'
  const day = parseDate(deadline)
  return `do ${weekdayGenitive(day)} ${dayAndMonth(day)}`
}

/**
 * The message a manager pastes in their own SMS or group chat, in their own voice. It goes outside Grafikomat, so it
 * says only where to go and what to do there: no names, numbers or anything about the company.
 */
export function crewMessage(kind: CrewMessageKind, period: MessagePeriod | undefined, today: Date, address = window.location.origin): string {
  const logIn = `Zaloguj się swoim numerem telefonu: ${address}`
  const firstTime = 'Jeśli widzisz zaproszenie, naciśnij „Przyjmij zaproszenie”.'
  const days = period ? ` ${onDays(period)}` : ''
  if (kind === 'invited') {
    return `Cześć! Grafik i dyspozycje mamy teraz w Grafikomacie. ${logIn}\nPotem naciśnij „Przyjmij zaproszenie”.`
  }
  if (kind === 'asked') {
    return `Cześć! Układam grafik${days}. ${logIn}\n${firstTime} Zaznacz w „Kiedy mogę”, kiedy możesz pracować, i naciśnij „Wyślij kierownikowi”. Zrób to ${tillWhen(period?.deadline, today)}.`
  }
  return `Cześć! Grafik${days} jest gotowy. ${logIn}\n${firstTime} Swoje zmiany zobaczysz w „Mój grafik”.`
}

/** Who has to be told in another way, in one sentence on the screen (never in the message). */
export function unseenWords(kind: CrewMessageKind, names: string[]): string {
  const one = names.length === 1
  if (kind === 'invited') return `${one ? 'Zaproszenie czeka' : 'Zaproszenia czekają'} na odpowiedź: ${namesList(names, 6)}.`
  return `${kind === 'asked' ? 'Prośby' : 'Grafiku'} jeszcze nie ${one ? 'widzi' : 'widzą'}: ${namesList(names, 6)}. Najpierw ${one ? 'musi' : 'muszą'} przyjąć zaproszenie.`
}
