import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/shared/answer_text.dart';

/// "text|…", "hint|…", "list|label=text;…", "steps|…;…": a block in one line, to compare.
List<String> shown(String answer) => [
  for (final block in answerBlocks(answer))
    switch (block) {
      AnswerWords(:final text, :final hint) => '${hint ? 'hint' : 'text'}|$text',
      AnswerList(:final items) => 'list|${items.map((item) => '${item.label}=${item.text}').join(';')}',
      AnswerSteps(:final items) => 'steps|${items.join(';')}',
    },
];

// The website has the same cases in `frontend/src/lib/answer-text.test.ts`.
void main() {
  test('words without a list stay paragraphs', () {
    expect(shown('Masz 13 zmian, 95 godzin.\n\nCały weekend 9–10.01 masz wolny.'), [
      'text|Masz 13 zmian, 95 godzin.',
      'text|Cały weekend 9–10.01 masz wolny.',
    ]);
    expect(shown('  \n'), isEmpty);
  });

  test('lines with a dash are one list, with the day or the person apart', () {
    expect(
      shown(
        'W styczniu masz 3 zmiany.\n- sob. 2.01: 14:00–21:00\n– wt. 5.01, 6:00–14:00: Ewa Nowak\n\n'
        '• Jedna zmiana dziennie\nRazem 22 h.',
      ),
      [
        'text|W styczniu masz 3 zmiany.',
        'list|sob. 2.01=14:00–21:00;wt. 5.01, 6:00–14:00=Ewa Nowak;=Jedna zmiana dziennie',
        'text|Razem 22 h.',
      ],
    );
  });

  test('steps are numbered from one, and a date is no step', () {
    expect(shown('1. Otwórz „Grafik”.\n2. Wybierz: dziś albo jutro.\n5. To nie jest krok.'), [
      'steps|Otwórz „Grafik”.;Wybierz: dziś albo jutro.',
      'text|5. To nie jest krok.',
    ]);
    expect(shown('14 stycznia pracujesz.\n2.01 masz wolne.'), ['text|14 stycznia pracujesz.', 'text|2.01 masz wolne.']);
  });

  test('where to look is a hint only on a line of its own', () {
    expect(shown('Masz 95 godzin. Sprawdzisz to w „Mój grafik”.'), [
      'text|Masz 95 godzin. Sprawdzisz to w „Mój grafik”.',
    ]);
    expect(shown('Sprawdzisz to w „Godzinach”.\n(Zakres: styczeń 2027.)'), [
      'hint|Sprawdzisz to w „Godzinach”.',
      'hint|(Zakres: styczeń 2027.)',
    ]);
    expect(shown('Sprawdzisz to w „Godzinach”. (Zakres: 1.01–31.01.)').single, startsWith('hint|'));
  });
}
