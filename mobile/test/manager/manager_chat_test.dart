import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/requests/chat_parts.dart';
import 'package:grafikomat/ui/status.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'manager_helpers.dart';

// The website's `Assistant.test.tsx` and `AssistantDrawer.test.tsx`, case by case. The app sends no files (the
// website does), so the file cases are not here.

final now = DateTime(2026, 11, 21, 12);

String at(Duration from) => now.add(from).toIso8601String();

Map<String, Object?> change(String title, String text, {String before = ''}) => {
  'title': title,
  'text': text,
  'before': before,
};

Map<String, Object?> command([Map<String, Object?> over = const {}]) => {
  'id': 'cmd1',
  'text': 'Ania i Kasia nie razem',
  'file_name': null,
  'status': 'ready',
  'reply': 'Proponuję osobne zmiany.',
  'question': null,
  'changes': [change('Ania i Kasia', 'osobno, nie na tej samej zmianie.')],
  'effects': [],
  'already': [],
  'warnings': [],
  'info': [],
  'lines': [],
  'notes': [],
  'can_apply': true,
  'to_confirm': [],
  'informational': false,
  'created_at': at(const Duration(minutes: -5)),
  'expires_at': at(const Duration(days: 1)),
  'rule_set_id': 'set1',
  'period_label': 'Grudzień 2026',
  'consumed_at': null,
  'outcome': <String>[],
  'has_hours': false,
  'hours_only': false,
  'has_invites': false,
  'has_availability': false,
  'shifts_in': null,
  'has_reminder': false,
  'asks_availability': false,
  'decides_claims': false,
  'changes_company_rules': false,
  'changes_days': false,
  'outside_agreements': false,
  'changes_agreements': true,
  'arranges': false,
  'run_id': null,
  ...over,
};

Map<String, Object?> instructions({bool enabled = true, bool closed = false}) => {
  'assistant_enabled': enabled,
  'items': [],
  'rule_set_id': 'set1',
  'period_id': 'p1',
  'period_label': 'Grudzień 2026',
  'period_requested': true,
  'consumed_at': null,
  'closed': closed,
  'rules': [],
};

const saved = 'Zapisane w ustaleniach. Zmienisz je albo usuniesz na stronie, w „Ustaleniach”.';
const nothingChanged = 'Propozycja odrzucona. Nic się nie zmieniło.';

/// The assistant of location l1 (and of [locations]), keeping what was sent and decided like the server.
/// [says]: the sentences the server puts under a plan after 'apply' and after 'dismiss' (`outcome`).
FakeServer chatApi({
  List<Map<String, Object?>> history = const [],
  List<Map<String, Object?>>? locations,
  bool enabled = true,
  bool closed = false,
  bool readOnly = false,
  Map<String, List<String>> says = const {},
}) {
  var rows = [...history];
  final server = managerServer(readOnly: readOnly)
    ..on('GET /api/manager/overview', (_) => Reply(200, overview(locations)));
  for (final location in locations ?? [place('l1', 'Rynek')]) {
    final id = location['id'];
    server
      ..on('GET /api/locations/$id/instructions', (_) => Reply(200, instructions(enabled: enabled, closed: closed)))
      ..on('GET /api/locations/$id/assistant-commands', (_) => Reply(200, rows))
      ..on('POST /api/locations/$id/assistant-commands', (sent) {
        final row = command({
          'id': 'cmd${rows.length + 1}',
          'text': (sent.body! as Map)['text'],
          'created_at': at(Duration.zero),
        });
        rows = [...rows, row];
        return Reply(201, row);
      });
  }
  for (final decision in ['apply', 'dismiss']) {
    for (final row in [
      ...history,
      for (var i = 1; i < 4; i++) command({'id': 'cmd$i'}),
    ]) {
      server.byDefault('POST /api/assistant-commands/${row['id']}/$decision', (_) {
        rows = [
          for (final old in rows)
            old['id'] == row['id']
                ? {
                    ...old,
                    'status': decision == 'apply' ? 'applied' : 'dismissed',
                    'can_apply': false,
                    'outcome':
                        says[decision] ??
                        [decision == 'apply' ? saved : 'Propozycja odrzucona. Ustawienia pozostały bez zmian.'],
                    if (decision == 'dismiss')
                      'to_confirm': [
                        for (final change in old['to_confirm']! as List) {...change as Map, 'state': 'closed'},
                      ],
                  }
                : old,
        ];
        return Reply(200, rows.firstWhere((old) => old['id'] == row['id']));
      });
    }
  }
  server.byDefault('POST /api/assistant-commands/cmd1/confirm/1', (_) {
    rows = [
      for (final old in rows)
        {
          ...old,
          'to_confirm': [
            for (final change in old['to_confirm']! as List) {...change as Map, 'state': 'done'},
          ],
        },
    ];
    return Reply(200, rows.first);
  });
  return server;
}

Future<void> openChat(WidgetTester tester, FakeServer server, {FakePhone? phone, bool aiConsent = true}) async {
  await startManager(tester, server, now: now, phone: phone, aiConsent: aiConsent);
  await tapOn(tester, find.text('Asystent'));
}

Finder get field => find.widgetWithText(TextField, 'Twoja wiadomość');

String fieldText(WidgetTester tester) => tester.widget<TextField>(field).controller!.text;

Iterable<Sent> posts(FakeServer server) =>
    server.requests.where((r) => r.method == 'POST' && !r.path.startsWith('/api/me/'));

ButtonStyleButton buttonWith(WidgetTester tester, String text) => tester.widget<ButtonStyleButton>(
  find.ancestor(of: find.text(text), matching: find.bySubtype<ButtonStyleButton>()).first,
);

void main() {
  testWidgets('says how the assistant works from one button, under the field', (tester) async {
    await openChat(tester, chatApi());
    expect(find.byIcon(Icons.info_outline), findsOneWidget);
    await tapOn(tester, find.text('Jak działa asystent'));
    expect(find.textContaining('Ty decydujesz: to, co proponuje asystent'), findsOneWidget);
  });

  group('Consent to the assistant', () {
    testWidgets('is asked before the first message and opens the chat on „Zgadzam się”', (tester) async {
      final server = chatApi();
      await openChat(tester, server, aiConsent: false);
      expect(find.text('Zgoda na asystenta AI'), findsOneWidget);
      expect(find.textContaining('godziny, stawki i wypłaty'), findsOneWidget);
      expect(field, findsNothing);
      await tapOn(tester, find.text('Zgadzam się'));
      expect(find.text('Zgoda na asystenta AI'), findsNothing);
      expect(field, findsOneWidget);
      expect(posts(server), isEmpty);
    });

    testWidgets('is not asked when the assistant is off', (tester) async {
      await openChat(tester, chatApi(enabled: false), aiConsent: false);
      expect(find.text('Zgoda na asystenta AI'), findsNothing);
      expect(
        find.text('Asystent jest wyłączony. Możesz przejrzeć rozmowę, a zasady zmienić na stronie.'),
        findsOneWidget,
      );
    });
  });

  group('Assistant chat', () {
    testWidgets('keeps the message and the proposal after approving, and approves only on the button', (tester) async {
      final server = chatApi();
      await openChat(tester, server);
      await tester.enterText(field, 'Ania i Kasia nie razem');
      await tapOn(tester, find.text('Wyślij'));
      expect(server.sent('POST /api/locations/l1/assistant-commands').single.body, {
        'text': 'Ania i Kasia nie razem',
        'client_message_id': isA<String>(),
      });
      expect(find.text('Ania i Kasia: osobno, nie na tej samej zmianie.'), findsOneWidget);
      expect(server.sent('POST /api/assistant-commands/cmd1/apply'), isEmpty);
      expect(fieldText(tester), isEmpty);

      await tapOn(tester, find.text('Zatwierdź zmiany'));
      expect(server.sent('POST /api/assistant-commands/cmd1/apply'), hasLength(1));
      expect(find.textContaining('Zapisane w ustaleniach'), findsOneWidget);
      expect(find.text('Ania i Kasia nie razem'), findsOneWidget);
      expect(find.text('Ania i Kasia: osobno, nie na tej samej zmianie.'), findsOneWidget);
      expect(find.text('Zatwierdź zmiany'), findsNothing);
    });

    testWidgets('loads earlier answers and keeps the conversation after reopening', (tester) async {
      final server = chatApi(
        history: [
          command({
            'can_apply': false,
            'informational': true,
            'changes': [],
            'reply': 'Odpoczynek między zmianami określa minimalną przerwę.',
          }),
        ],
      );
      await openChat(tester, server);
      expect(find.text('Odpoczynek między zmianami określa minimalną przerwę.'), findsOneWidget);
      await tester.enterText(field, 'A Kasia?');
      await tapOn(tester, find.text('Wyślij'));
      expect(find.text('A Kasia?'), findsOneWidget);

      await tester.tap(find.byType(BackButton));
      await settle(tester);
      await tapOn(tester, find.text('Asystent'));
      expect(find.text('A Kasia?'), findsOneWidget);
      expect(find.text('Odpoczynek między zmianami określa minimalną przerwę.'), findsOneWidget);
    });

    testWidgets('puts a starter in the field without sending it', (tester) async {
      final server = chatApi();
      await openChat(tester, server);
      expect(find.text('W czym mogę pomóc?'), findsOneWidget);
      await tapOn(tester, find.text('Ustal odpoczynek'));
      expect(fieldText(tester), 'Ustaw co najmniej 11 godzin odpoczynku między zmianami.');
      expect(posts(server), isEmpty);
    });

    testWidgets('keeps the message after a failed send', (tester) async {
      final server = chatApi()..on('POST /api/locations/l1/assistant-commands', (_) => const Reply(500, {}));
      await openChat(tester, server);
      await tester.enterText(field, 'Moja ważna wiadomość');
      await tapOn(tester, find.text('Wyślij'));
      expect(find.textContaining('Tekst pozostał w polu wiadomości'), findsOneWidget);
      expect(fieldText(tester), 'Moja ważna wiadomość');
      await tapOn(tester, find.text('Wyślij'));
      final attempts = server
          .sent('POST /api/locations/l1/assistant-commands')
          .map((s) => (s.body as Map)['client_message_id'])
          .toList();
      expect(attempts, hasLength(2));
      expect(attempts.last, attempts.first);
    });

    testWidgets('keeps the message of each location apart while the app is open', (tester) async {
      final server = chatApi(locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')]);
      await openChat(tester, server);
      await tapOn(tester, find.text('Rynek'));
      await tester.enterText(field, 'O Rynku');
      // The button above the chat names its location and opens the list of them.
      await tapOn(tester, find.text('Rynek'));
      await tapOn(tester, find.text('Dworzec'));
      expect(fieldText(tester), isEmpty);
      await tapOn(tester, find.text('Dworzec'));
      await tapOn(tester, find.text('Rynek'));
      expect(fieldText(tester), 'O Rynku');
    });

    testWidgets('moves a message about another location to that location\'s chat, unsent', (tester) async {
      const text = 'W Dworcu wpisz Ewę jutro na rano';
      final moved = command({
        'text': text,
        'reply': 'To sprawa lokalu Dworzec, a ta rozmowa jest o lokalu Rynek.',
        'changes': [],
        'can_apply': false,
        'other_location': {'id': 'l2', 'name': 'Dworzec'},
      });
      final server = chatApi(history: [moved], locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')]);
      await openChat(tester, server);
      await tapOn(tester, find.text('Rynek'));
      await tapOn(tester, find.text('Przejdź do rozmowy: Dworzec'));
      expect(find.widgetWithText(OutlinedButton, 'Dworzec'), findsOneWidget);
      expect(fieldText(tester), text);
      // Only put into the field: the manager sends it. In that location's own chat the button is gone.
      expect(server.requests.where((r) => r.method == 'POST'), isEmpty);
      expect(find.text('Przejdź do rozmowy: Dworzec'), findsNothing);
    });

    testWidgets('offers no chat of a location that is no longer the manager\'s', (tester) async {
      final gone = command({
        'reply': 'To sprawa lokalu Huta.',
        'changes': [],
        'can_apply': false,
        'other_location': {'id': 'l9', 'name': 'Huta'},
      });
      await openChat(tester, chatApi(history: [gone]));
      expect(find.text('To sprawa lokalu Huta.'), findsOneWidget);
      expect(find.textContaining('Przejdź do rozmowy'), findsNothing);
    });

    testWidgets('keeps informational replies without approval buttons', (tester) async {
      await openChat(
        tester,
        chatApi(
          history: [
            command({
              'reply': 'Odpoczynek między zmianami określa minimalną przerwę.',
              'changes': [],
              'can_apply': false,
            }),
          ],
        ),
      );
      expect(find.text('Odpoczynek między zmianami określa minimalną przerwę.'), findsOneWidget);
      expect(find.text('Zatwierdź zmiany'), findsNothing);
      expect(find.text('Odrzuć'), findsNothing);
    });

    testWidgets('keeps rejected plans in the conversation', (tester) async {
      final server = chatApi(history: [command()]);
      await openChat(tester, server);
      await tapOn(tester, find.text('Odrzuć'));
      expect(server.sent('POST /api/assistant-commands/cmd1/dismiss'), hasLength(1));
      expect(find.textContaining('Propozycja odrzucona'), findsOneWidget);
      expect(find.text('Ania i Kasia: osobno, nie na tej samej zmianie.'), findsOneWidget);
    });

    for (final (button, action, words) in [
      ('Zatwierdź zmiany', 'apply', 'Dyspozycje są zmienione. Zobaczysz je na stronie, w „Dyspozycjach”.'),
      ('Odrzuć', 'dismiss', nothingChanged),
    ]) {
      testWidgets('says what "$button" did to availability, also in a closed period', (tester) async {
        final server = chatApi(
          closed: true,
          says: {
            action: [words],
          },
          history: [
            command({
              'changes': [change('Ewa Nowak', 'wt. 05.01: „nie mogę”.')],
              'consumed_at': at(const Duration(hours: -1)),
              'has_availability': true,
              'outside_agreements': true,
              'changes_agreements': false,
            }),
          ],
        );
        await openChat(tester, server);
        await tapOn(tester, find.text(button));
        expect(server.sent('POST /api/assistant-commands/cmd1/$action'), hasLength(1));
        expect(find.text(words), findsOneWidget);
        expect(find.textContaining('Zapisane w ustaleniach'), findsNothing);
      });
    }

    testWidgets('says under an accepted plan every sentence the server sends', (tester) async {
      // Which sentence belongs to which change is the server's list (docs/plan.md 99): a new skill needs no new app.
      const sentences = [
        'Opublikowany grafik jest zmieniony. Osoby z tych zmian dostały powiadomienie.',
        'Przypomnienie wysłane.',
        'Decyzja o urlopie zapisana. Zobaczysz ją na stronie, w „Urlopach”.',
      ];
      final server = chatApi(
        says: {'apply': sentences},
        history: [
          command({'shifts_in': 'published', 'outside_agreements': true, 'changes_agreements': false}),
          command({
            'id': 'cmd2',
            'status': 'dismissed',
            'can_apply': false,
            'outcome': [nothingChanged],
          }),
        ],
      );
      await openChat(tester, server);
      expect(find.text(sentences[1]), findsNothing);
      expect(find.text(nothingChanged), findsOneWidget);
      await tapOn(tester, find.text('Zatwierdź zmiany'));
      for (final sentence in sentences) {
        expect(find.text(sentence), findsOneWidget);
      }
      expect(find.textContaining('Zapisane w ustaleniach'), findsNothing);
    });

    testWidgets('says nothing of its own when the server says nothing', (tester) async {
      final server = chatApi(history: [command()], says: {'apply': []});
      await openChat(tester, server);
      await tapOn(tester, find.text('Zatwierdź zmiany'));
      expect(find.text('Zatwierdzona'), findsOneWidget);
      expect(find.textContaining('Zapisane'), findsNothing);
    });

    group('a change with a button of its own', () {
      const jan = {
        'number': 1,
        'line': 'Zaproszę jako kierownika lokalu Rynek: Jan Nowak, 600 100 200.',
        'before': '',
        'after': '',
        'button': 'Zaproś kierownika',
        'state': 'waiting',
        'saved': 'Zaproszenie zapisane.',
      };

      testWidgets('waits for that button also after the plan was accepted', (tester) async {
        final server = chatApi(
          history: [
            command({
              'to_confirm': [jan],
            }),
          ],
        );
        await openChat(tester, server);
        expect(find.text('Do osobnego potwierdzenia'), findsOneWidget);
        await tapOn(tester, find.text('Zatwierdź zmiany'));
        expect(find.text('Zatwierdzona'), findsOneWidget);

        await tapOn(tester, find.text('Zaproś kierownika'));

        expect(server.sent('POST /api/assistant-commands/cmd1/confirm/1'), hasLength(1));
        expect(find.text('Zaproszenie zapisane.'), findsOneWidget);
        expect(find.text('Zaproś kierownika'), findsNothing);
      });

      testWidgets('alone in a plan can be rejected and shows both values', (tester) async {
        final server = chatApi(
          history: [
            command({
              'changes': [],
              'can_apply': false,
              'to_confirm': [
                {...jan, 'before': '31,00 zł', 'after': '34,00 zł'},
              ],
            }),
          ],
        );
        await openChat(tester, server);
        expect(find.text('Teraz: 31,00 zł. Po zmianie: 34,00 zł.'), findsOneWidget);
        expect(find.text('Zatwierdź zmiany'), findsNothing);

        await tapOn(tester, find.text('Odrzuć'));

        expect(server.sent('POST /api/assistant-commands/cmd1/dismiss'), hasLength(1));
        expect(find.text('Odrzucone.'), findsOneWidget);
      });

      testWidgets('has no button once the plan is too old', (tester) async {
        await openChat(
          tester,
          chatApi(
            history: [
              command({
                'changes': [],
                'can_apply': false,
                'expires_at': at(const Duration(minutes: -1)),
                'to_confirm': [jan],
              }),
            ],
          ),
        );
        expect(find.text('Zaproś kierownika'), findsNothing);
        expect(find.textContaining('Nikt tego nie potwierdził na czas'), findsOneWidget);
      });
    });

    testWidgets('lets nothing be sent or approved once the period is closed', (tester) async {
      final server = chatApi(history: [command()], closed: true);
      await openChat(tester, server);
      expect(buttonWith(tester, 'Zatwierdź zmiany').onPressed, isNull);
      expect(buttonWith(tester, 'Odrzuć').onPressed, isNull);
      expect(tester.widget<TextField>(field).enabled, isFalse);
      expect(find.textContaining('wykorzystano w opublikowanym grafiku'), findsOneWidget);
      expect(posts(server), isEmpty);
    });

    testWidgets('keeps the conversation readable when the assistant is off', (tester) async {
      await openChat(tester, chatApi(history: [command()], enabled: false));
      expect(find.textContaining('Asystent jest wyłączony'), findsOneWidget);
      expect(tester.widget<TextField>(field).enabled, isFalse);
      expect(find.text('Ania i Kasia nie razem'), findsOneWidget);
    });

    testWidgets('says it is thinking while a fresh message waits for an answer', (tester) async {
      await openChat(
        tester,
        chatApi(
          history: [
            command({'status': 'queued', 'created_at': at(const Duration(seconds: -10))}),
          ],
        ),
      );
      expect(find.descendant(of: find.byType(ChatTyping), matching: find.text('Myślę…')), findsOneWidget);
      // Nothing is sent while the answer is coming.
      await tester.enterText(field, 'Jeszcze jedno');
      await settle(tester);
      expect(buttonWith(tester, 'Wyślij').onPressed, isNull);
    });

    testWidgets('goes on waiting for the answer when the server was away for a while', (tester) async {
      final queued = command({'status': 'queued', 'created_at': at(const Duration(seconds: -10))});
      final server = chatApi(history: [queued]);
      await openChat(tester, server);
      server.on('GET /api/locations/l1/assistant-commands', (_) => const Reply(503, {}));
      await tester.pump(const Duration(seconds: 2));
      await settle(tester);
      expect(find.text('Myślę…'), findsOneWidget);

      server.on('GET /api/locations/l1/assistant-commands', (_) => Reply(200, [command()]));
      await tester.pump(const Duration(seconds: 10));
      await settle(tester);
      expect(find.text('Myślę…'), findsNothing);
      expect(find.text('Proponuję osobne zmiany.'), findsOneWidget);
    });

    testWidgets('offers to ask for a late answer again without sending the message again', (tester) async {
      final server = chatApi(
        history: [
          command({'status': 'queued', 'created_at': at(const Duration(seconds: -100))}),
        ],
      );
      await openChat(tester, server);
      final asked = server.sent('GET /api/locations/l1/assistant-commands').length;
      await tapOn(tester, find.text('Sprawdź odpowiedź'));
      expect(posts(server), isEmpty);
      expect(server.sent('GET /api/locations/l1/assistant-commands').length, greaterThan(asked));
    });

    testWidgets('lets an expired proposal be written again without sending it', (tester) async {
      final server = chatApi(
        history: [
          command({'expires_at': at(const Duration(seconds: -1)), 'can_apply': false}),
        ],
      );
      await openChat(tester, server);
      expect(find.text('Wygasła'), findsOneWidget);
      await tapOn(tester, find.text('Przygotuj ponownie'));
      expect(fieldText(tester), 'Ania i Kasia nie razem');
      expect(find.text('Zatwierdź zmiany'), findsNothing);
      expect(posts(server), isEmpty);
    });

    testWidgets('marks only the last ten messages of the period as remembered', (tester) async {
      await openChat(
        tester,
        chatApi(
          history: [
            command({'id': 'other', 'rule_set_id': 'older-set', 'created_at': at(const Duration(days: -12))}),
            // Older than a day: still remembered when among the last ten.
            for (var i = 0; i < 11; i++)
              command({'id': 'recent-$i', 'created_at': at(Duration(days: i - 11)), 'reply': null, 'changes': []}),
          ],
        ),
      );
      // The list starts at the newest message; the oldest are above it.
      await tester.dragUntilVisible(
        find.text('Starsze wiadomości. Asystent ich nie pamięta.'),
        find.byType(ListView),
        const Offset(0, 300),
      );
      await settle(tester);
      expect(find.text('Starsze wiadomości. Asystent ich nie pamięta.'), findsOneWidget);
      // The period is said once, above the first message, not above every one.
      expect(find.text('Grudzień 2026', skipOffstage: false), findsOneWidget);
    });

    testWidgets('names a proposal of a published period without approving it', (tester) async {
      await openChat(
        tester,
        chatApi(
          history: [
            command({'consumed_at': at(const Duration(hours: -1)), 'can_apply': false}),
          ],
        ),
      );
      expect(find.text('Okres zamknięty'), findsOneWidget);
      expect(find.text('Zatwierdź zmiany'), findsNothing);
    });

    testWidgets('lists the changes by who they are about and keeps yellow for warnings', (tester) async {
      final server = chatApi(
        history: [
          command({
            'already': ['To już jest ustawione: dyspozycje osoby Tomasz Wójcik, wt. 09.02: „nie mogę”.'],
            'changes': [change('Dni pracy z rzędu', 'liczba dni: 4.', before: 'Teraz: 6')],
            'warnings': ['Nie znalazłem osoby „Olek”.'],
            'info': ['Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu.'],
            // What an older app reads is not shown a second time.
            'lines': ['Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6).'],
            'notes': ['Nie znalazłem osoby „Olek”.'],
          }),
        ],
      );
      await openChat(tester, server);
      expect(find.text('Dni pracy z rzędu: liczba dni: 4.'), findsOneWidget);
      expect(find.text('Teraz: 6'), findsOneWidget);
      expect(find.textContaining('To już jest ustawione: dyspozycje'), findsOneWidget);
      expect(find.text('Zasada „Dni pracy z rzędu”: liczba dni: 4 (teraz 6).'), findsNothing);
      Color? color(String words) => tester.widget<Text>(find.text(words)).style?.color;
      NoteBox note(String words) =>
          tester.widget<NoteBox>(find.ancestor(of: find.text(words), matching: find.byType(NoteBox)));
      expect(note('Nie znalazłem osoby „Olek”.').tone, NoteTone.warn);
      expect(find.bySemanticsLabel(RegExp('^Uwaga')), findsOneWidget);
      expect(color('Dyspozycje zapiszę w kalendarzu od razu po zatwierdzeniu.'), AppColors.inkMuted);
      expect(find.text('Po zatwierdzeniu'), findsOneWidget);
      // The warning is read before the button.
      final accept = tester.getTopLeft(find.text('Zatwierdź zmiany')).dy;
      expect(tester.getTopLeft(find.text('Nie znalazłem osoby „Olek”.')).dy, lessThan(accept));
    });

    testWidgets('keeps a plan of hours open after publishing and says where the hours are', (tester) async {
      final server = chatApi(
        history: [
          command({
            'text': 'Ewa wyszła dziś o 12',
            'changes': [change('Ewa Nowak', 'sob. 21.11, 06:00–12:00 zamiast 06:00–14:00 (krócej o 2 h).')],
            'consumed_at': at(const Duration(hours: -1)),
            'has_hours': true,
            'hours_only': true,
            'outside_agreements': true,
            'changes_agreements': false,
          }),
        ],
        says: {
          'apply': ['Zapisane. Godziny liczą się od razu, zobaczysz je w „Godzinach”.'],
        },
      );
      await openChat(tester, server);
      expect(find.text('Do zatwierdzenia'), findsOneWidget);
      expect(find.text('Okres zamknięty'), findsNothing);
      await tapOn(tester, find.text('Zatwierdź zmiany'));
      expect(find.text('Zapisane. Godziny liczą się od razu, zobaczysz je w „Godzinach”.'), findsOneWidget);
      expect(server.sent('POST /api/assistant-commands/cmd1/apply'), hasLength(1));
    });

    testWidgets('follows the arranging an approved plan started and opens the draft on the website', (tester) async {
      var status = 'running';
      final phone = FakePhone();
      final plan = command({
        'text': 'Ten grafik mi nie pasuje, ułóż inny',
        'changes': [
          change('', 'Po zatwierdzeniu ułożę nowy grafik na okres 01.12–31.12.2026, wyraźnie inny niż obecny.'),
        ],
        'changes_agreements': false,
        'arranges': true,
      });
      final server = chatApi(history: [plan])
        ..on(
          'POST /api/assistant-commands/cmd1/apply',
          (_) => Reply(200, {...plan, 'status': 'applied', 'can_apply': false, 'run_id': 'r1'}),
        )
        ..on('GET /api/generation-runs/r1', (_) {
          if (status == 'away') return const Reply(503, {});
          return Reply(200, {
            'id': 'r1',
            'status': status,
            'different': true,
            'solver_status': '',
            'period_ids': ['p1'],
            'created_at': at(Duration.zero),
            'started_at': null,
            'finished_at': null,
            'time_ms': null,
            'error': '',
            'versions': [],
          });
        });
      await openChat(tester, server, phone: phone);
      await tapOn(tester, find.text('Zatwierdź zmiany'));
      expect(find.text('Układam grafik…'), findsOneWidget);
      expect(find.textContaining('Zapisane'), findsNothing);
      // The server away for a while does not end the waiting.
      status = 'away';
      await tester.pump(const Duration(seconds: 2));
      await settle(tester);
      expect(find.text('Układam grafik…'), findsOneWidget);
      status = 'succeeded';
      await tester.pump(const Duration(seconds: 10));
      await settle(tester);
      expect(find.text('Grafik ułożony.'), findsOneWidget);
      await tapOn(tester, find.text('Zobacz szkic na stronie'));
      expect(phone.calls, contains('openWebsite https://grafikomat.test/kierownik/lokal/l1/grafik'));
    });
  });

  group('Assistant tab', () {
    testWidgets('opens the chat of the only location at once', (tester) async {
      final server = chatApi();
      await openChat(tester, server);
      expect(field, findsOneWidget);
      expect(server.sent('GET /api/locations/l1/assistant-commands'), isNotEmpty);
      expect(find.text('Lokal'), findsNothing); // one location: nothing to choose from
    });

    testWidgets('asks which location first when there are several, and lets the manager switch', (tester) async {
      final server = chatApi(locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')]);
      await openChat(tester, server);
      expect(find.text('O którym lokalu rozmawiamy?'), findsOneWidget);
      expect(server.requests.where((r) => r.path.endsWith('/assistant-commands')), isEmpty);

      await tapOn(tester, find.text('Dworzec'));
      expect(find.text('Lokal'), findsOneWidget);
      expect(find.widgetWithText(OutlinedButton, 'Dworzec'), findsOneWidget);
      expect(server.sent('GET /api/locations/l2/assistant-commands'), isNotEmpty);
      expect(server.sent('GET /api/locations/l1/assistant-commands'), isEmpty);
      // One tap on the name opens the list, one on a location moves to its chat.
      await tapOn(tester, find.text('Dworzec'));
      expect(find.text('O którym lokalu rozmawiamy?'), findsOneWidget);
      await tapOn(tester, find.text('Rynek'));
      expect(find.widgetWithText(OutlinedButton, 'Rynek'), findsOneWidget);
      expect(server.sent('GET /api/locations/l1/assistant-commands'), isNotEmpty);

      // The chat remembers the last location while the app is open.
      await tester.tap(find.byType(BackButton));
      await settle(tester);
      await tapOn(tester, find.text('Asystent'));
      expect(find.widgetWithText(OutlinedButton, 'Rynek'), findsOneWidget);
    });

    testWidgets('is not there while the company has no access', (tester) async {
      await startManager(tester, chatApi(readOnly: true), now: now);
      expect(find.text('Oddane zmiany'), findsWidgets);
      expect(find.text('Asystent'), findsNothing);
    });
  });

  group('On a small screen', () {
    testWidgets('the field and "Wyślij" stay above the keyboard of a phone on its side', (tester) async {
      final server = chatApi(locations: [place('l1', 'Rynek'), place('l2', 'Dworzec')]);
      await openChat(tester, server);
      await tapOn(tester, find.text('Rynek'));
      await tester.showKeyboard(field);
      await turnPhone(tester, const Size(844, 390), keyboard: 200);
      for (final text in [1.5, 1.0]) {
        tester.platformDispatcher.textScaleFactorTestValue = text;
        addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
        await settle(tester);
        expectAboveKeyboard(tester, find.widgetWithText(FilledButton, 'Wyślij'));
        expectAboveKeyboard(tester, field);
      }
      await tester.enterText(field, 'Ania i Kasia nie razem');
      await settle(tester);
      await tester.tap(find.text('Wyślij'));
      await settle(tester);
      expect(posts(server), hasLength(1));
    });

    testWidgets('a long message leaves "Wyślij" above the keyboard of a small phone', (tester) async {
      await openChat(tester, chatApi());
      await tester.showKeyboard(field);
      await turnPhone(tester, const Size(320, 568), keyboard: 260);
      await tester.enterText(field, List.filled(6, 'Ania i Kasia nie razem').join('\n'));
      await settle(tester);
      expectAboveKeyboard(tester, find.widgetWithText(FilledButton, 'Wyślij'));
    });

    testWidgets('waiting for the conversation and trying again fit a phone on its side', (tester) async {
      final answer = Completer<Reply>();
      final server = chatApi()..on('GET /api/locations/l1/assistant-commands', (_) => answer.future);
      await openChat(tester, server);
      expect(find.text('Wczytuję rozmowę…'), findsOneWidget);
      await turnPhone(tester, const Size(740, 340));
      expect(tester.takeException(), isNull);
      server.on('GET /api/locations/l1/assistant-commands', (_) => const Reply(200, []));
      answer.complete(const Reply(500));
      await settle(tester);
      await tapOn(tester, find.text('Spróbuj jeszcze raz'));
      expect(find.text('W czym mogę pomóc?'), findsOneWidget);
    });
  });
}
