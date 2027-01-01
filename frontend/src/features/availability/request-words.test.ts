import { describe, expect, it } from 'vitest'

import type { MyRequestOut, RequestPartOut } from '../../api/generated/model'
import { cannotMarkWords, scheduleWords } from './request-words'

const wish = { summary: 'Chętniej rano w piątki.', calendar_only: false, can_last: true }
const hours = { summary: 'We wtorki nie możesz 9:00–11:00.', calendar_only: true, can_last: false }
const request = (parts: RequestPartOut[], lasting = false) => ({ parts, lasting }) as MyRequestOut

describe('scheduleWords', () => {
  it('says that a wish counts when the schedule is arranged, and how long', () => {
    expect(scheduleWords(request([wish]), false)).toBe(
      'Przy układaniu grafiku spróbuję to spełnić. Kalendarz się nie zmienia.',
    )
    expect(scheduleWords(request([wish], true), false)).toBe(
      'Przy układaniu grafiku spróbuję to spełnić, także w kolejnych miesiącach. Kalendarz się nie zmienia.',
    )
    // With a button for the calendar under it, "nothing changes" would say the opposite.
    expect(scheduleWords(request([wish]), true)).toBe('Przy układaniu grafiku spróbuję to spełnić.')
  })

  it('leaves the hours to the card that marks them', () => {
    expect(scheduleWords(request([hours]), true)).toBeNull()
    expect(scheduleWords(request([hours]), false)).toBe(
      'Godziny, w których nie możesz, liczą się tak, jak są w kalendarzu.',
    )
    expect(scheduleWords(request([wish, hours]), true)).toBe(
      'Przy układaniu grafiku spróbuję spełnić: chętniej rano w piątki.',
    )
  })
})

describe('cannotMarkWords', () => {
  const days = ['2027-02-02']

  it('marks the whole day when nothing of the own hours is left', () => {
    const own = [{ start: '09:00', end: '11:00' }]
    expect(cannotMarkWords({ days, hours: own, own })).toBe(
      'W kalendarzu te dni mają godziny 9:00–11:00, a prośba mówi, że nie możesz 9:00–11:00. ' +
        'Poza tymi godzinami nic nie zostaje. Zaznaczę „Nie mogę” na cały dzień: 2.02.',
    )
  })
})
