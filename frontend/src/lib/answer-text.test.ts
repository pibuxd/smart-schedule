import { expect, test } from 'vitest'

import { answerBlocks } from './answer-text'

// The app has the same cases in `mobile/test/shared/answer_text_test.dart`.
test('words without a list stay paragraphs', () => {
  expect(answerBlocks('Masz 13 zmian, 95 godzin.\n\nCały weekend 9–10.01 masz wolny.')).toEqual([
    { kind: 'text', text: 'Masz 13 zmian, 95 godzin.' },
    { kind: 'text', text: 'Cały weekend 9–10.01 masz wolny.' },
  ])
  expect(answerBlocks('  \n')).toEqual([])
})

test('lines with a dash are one list, with the day or the person apart', () => {
  expect(
    answerBlocks(
      'W styczniu masz 3 zmiany.\n- sob. 2.01: 14:00–21:00\n– wt. 5.01, 6:00–14:00: Ewa Nowak\n\n• Jedna zmiana dziennie\nRazem 22 h.',
    ),
  ).toEqual([
    { kind: 'text', text: 'W styczniu masz 3 zmiany.' },
    {
      kind: 'list',
      items: [
        { label: 'sob. 2.01', text: '14:00–21:00' },
        { label: 'wt. 5.01, 6:00–14:00', text: 'Ewa Nowak' },
        { label: '', text: 'Jedna zmiana dziennie' },
      ],
    },
    { kind: 'text', text: 'Razem 22 h.' },
  ])
})

test('steps are numbered from one, and a date is no step', () => {
  expect(answerBlocks('1. Otwórz „Grafik”.\n2. Wybierz: dziś albo jutro.\n5. To nie jest krok.')).toEqual([
    { kind: 'steps', items: ['Otwórz „Grafik”.', 'Wybierz: dziś albo jutro.'] },
    { kind: 'text', text: '5. To nie jest krok.' },
  ])
  expect(answerBlocks('14 stycznia pracujesz.\n2.01 masz wolne.')).toEqual([
    { kind: 'text', text: '14 stycznia pracujesz.' },
    { kind: 'text', text: '2.01 masz wolne.' },
  ])
})

test('where to look is a hint only on a line of its own', () => {
  expect(answerBlocks('Masz 95 godzin. Sprawdzisz to w „Mój grafik”.')).toEqual([
    { kind: 'text', text: 'Masz 95 godzin. Sprawdzisz to w „Mój grafik”.' },
  ])
  expect(answerBlocks('Sprawdzisz to w „Godzinach”.\n(Zakres: styczeń 2027.)')).toEqual([
    { kind: 'hint', text: 'Sprawdzisz to w „Godzinach”.' },
    { kind: 'hint', text: '(Zakres: styczeń 2027.)' },
  ])
  expect(answerBlocks('Sprawdzisz to w „Godzinach”. (Zakres: 1.01–31.01.)')[0].kind).toBe('hint')
})
