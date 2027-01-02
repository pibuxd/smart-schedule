import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/features/requests/ai_consent.dart';
import 'package:grafikomat/features/requests/chat_parts.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/session/session.dart';
import 'package:grafikomat/ui/app_tabs.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

// The website's `RequestsSection.test.tsx` and `EmployeeChat.test.tsx`, case by case: "Twoje prośby" under the
// calendar of "Kiedy mogę", and the chat that opens from it or from the "Asystent" tab.

const december = <String, Object?>{
  'id': 'p1',
  'location_name': 'Wieliczka – Rynek',
  'start': '2026-12-01',
  'end': '2026-12-31',
  'status': 'collecting',
  'deadline': '2099-11-24',
  'editable': true,
  'assistant_reads': false,
};

final january = <String, Object?>{...december, 'start': '2027-01-01', 'end': '2027-01-31'};

final today = DateTime(2026, 11, 13, 9);

Map<String, Object?> request([Map<String, Object?> over = const {}]) => {
  'id': 'r1',
  'text': 'Wolałabym nie pracować w piątki.',
  'status': 'interpreted',
  'summary': 'Wolne w piątki, jeśli się da.',
  'reply': null,
  'cannot_marks': [],
  'notes': [],
  'created_at': '2026-11-01T10:00:00Z',
  ...over,
};

/// "Kiedy mogę" with its requests: [rows] answers every read of the list (called anew, so a test can change it).
FakeServer server({
  required List<Object?> Function() rows,
  Map<String, Object?>? asked = december,
  bool assistantReads = false,
  bool readOnly = false,
  String requestMonth = '2026-11-01',
}) {
  return FakeServer()
    ..on(
      'GET /api/me',
      (_) => Reply(
        200,
        meJson(
          companies: [
            {'id': 'c1', 'name': 'Piekarnia Pod Lipą', 'role': 'employee', 'read_only': readOnly, 'works_shifts': true},
          ],
        ),
      ),
    )
    ..on(
      'GET /api/me/availability',
      (_) => Reply(200, {
        'period': asked,
        'days': [],
        'submitted_at': null,
        'assistant_reads': assistantReads,
        'request_month': requestMonth,
      }),
    )
    ..on(
      'GET /api/me/calendar',
      (sent) => Reply(200, {
        'start': sent.query['start'],
        'end': sent.query['end'],
        'days': [],
        'locked': [],
        'unpublished': [],
        'period': asked,
        'submitted_at': null,
        'location_names': ['Rynek'],
      }),
    )
    ..on('GET /api/me/requests', (_) => Reply(200, rows()))
    ..on('PUT /api/me/calendar', (_) => const Reply(204));
}

/// "Kiedy mogę" on a phone-sized screen, scrolled to "Twoje prośby".
Future<ProviderContainer> open(
  WidgetTester tester,
  FakeServer server, {
  bool aiConsent = true,
  FakePhone? phone,
}) async {
  tester.view.physicalSize = const Size(1170, 2532);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final container = await pumpApp(
    tester,
    server,
    stored: {Prefs.sessionKey: 'k'},
    clock: () => today,
    aiConsent: aiConsent,
    phone: phone,
  );
  container.read(routerProvider).go('/kiedy-moge');
  await settle(tester);
  await tester.ensureVisible(find.text('Twoje prośby'));
  await settle(tester);
  return container;
}

Future<void> tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pump();
  await tester.tap(finder);
  await settle(tester);
}

/// The button of "Twoje prośby" that opens the chat on its month.
Future<void> openChat(WidgetTester tester) =>
    tap(tester, find.textContaining(RegExp(r'^(Napisz do asystenta|Napisz prośbę|Pokaż rozmowę)$')));

/// What a part of the screen is called for screen readers ("Zapisane prośby").
Finder part(String label) => find.byWidgetPredicate((w) => w is Semantics && w.properties.label == label);

Finder within(Finder parent, Finder child) => find.descendant(of: parent, matching: child);

Finder rich(String text) => find.textContaining(text, findRichText: true);

Finder field(String label) => find.widgetWithText(TextField, label);

/// The tab at the bottom that opens the chat.
Finder chatTab(String label) => find.descendant(
  of: find.byWidgetPredicate((w) => w is BottomTabs || w is NavigationRail),
  matching: find.text(label),
);

/// Leaves the chat with the arrow at its top.
Future<void> back(WidgetTester tester) => tap(tester, find.byType(BackButton));

Object? body(FakeServer server, String route) => server.sent(route).single.body;

class _FailingReceiptStore extends MemoryStore {
  _FailingReceiptStore() : super({for (final scope in AiScope.values) AiConsent.key('u1', scope): 'saved'});
  bool failRemoval = true;

  @override
  Future<void> write(String key, String? value) async {
    if (failRemoval && key == AiConsent.key('u1', AiScope.manager) && value == null) {
      throw StateError('storage unavailable');
    }
    await super.write(key, value);
  }
}

void main() {
  test('partial withdrawal blocks both chats until a durable retry, including after restart', () async {
    final store = _FailingReceiptStore();
    Future<ProviderContainer> restart() async {
      final prefs = await Prefs.load(store);
      final container = ProviderContainer(overrides: [prefsProvider.overrideWithValue(prefs)]);
      addTearDown(container.dispose);
      return container;
    }

    final consent = aiConsentProvider('u1');
    final app = await restart();
    expect(await app.read(consent.future), AiScope.values.toSet());
    await app.read(consent.notifier).withdraw();
    expect(app.read(consent).hasError, isTrue);
    expect(app.read(consent).value, isEmpty);
    expect(store.values.containsKey(AiConsent.key('u1', AiScope.manager)), isTrue);
    store.failRemoval = false;
    await app.read(consent.notifier).withdraw();
    expect(app.read(consent).requireValue, isEmpty);
    expect(await (await restart()).read(consent.future), isEmpty);
  });
  testWidgets('a legacy or employee consent cannot open the manager chat', (tester) async {
    final prefs = await Prefs.load(MemoryStore({'grafikomat.ai-consent.u1': '2026-11-01'}));
    final role = ValueNotifier(false);
    addTearDown(role.dispose);
    final container = ProviderContainer(overrides: [prefsProvider.overrideWithValue(prefs)]);
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: MaterialApp(
          home: Scaffold(
            body: ValueListenableBuilder<bool>(
              valueListenable: role,
              builder: (context, manager, _) =>
                  AiConsentGate(person: 'u1', manager: manager, needed: true, child: const Text('Otwarta rozmowa')),
            ),
          ),
        ),
      ),
    );
    await settle(tester);
    Future<void> accept() async {
      expect(find.text('Zgoda na asystenta AI'), findsOneWidget);
      await tester.ensureVisible(find.text('Zgadzam się'));
      await tester.tap(find.text('Zgadzam się'));
      await settle(tester);
      expect(find.text('Otwarta rozmowa'), findsOneWidget);
    }

    await accept();
    role.value = true;
    await settle(tester);
    await accept();
    await container.read(aiConsentProvider('u1').notifier).withdraw();
    await settle(tester);
    expect(find.text('Zgoda na asystenta AI'), findsOneWidget);
    for (final scope in AiScope.values) {
      expect(prefs.get(AiConsent.key('u1', scope)), isNull);
    }
  });

  group('consent to the assistant', () {
    testWidgets('is asked before the first message, names who gets what, and is remembered', (tester) async {
      final api = server(rows: () => [], assistantReads: true);
      final phone = FakePhone();
      final container = await open(tester, api, aiConsent: false, phone: phone);
      await openChat(tester);
      expect(find.text('Zgoda na asystenta AI'), findsOneWidget);
      expect(find.textContaining('Twój grafik, godziny, wypłatę'), findsOneWidget);
      expect(
        find.text('Pola telefonu i rachunku pomijamy. Nie wpisuj danych kontaktowych ani bankowych do czatu.'),
        findsOneWidget,
      );
      expect(find.textContaining('przez OpenRouter do dostawcy modelu'), findsOneWidget);
      expect(find.byType(ChatComposer), findsNothing);
      await tester.scrollUntilVisible(find.text('Polityka prywatności'), 200, scrollable: find.byType(Scrollable).last);
      await tap(tester, find.text('Polityka prywatności'));
      expect(phone.calls, contains('openWebsite https://grafikomat.test/prywatnosc'));

      await tap(tester, find.text('Zgadzam się'));
      expect(find.byType(ChatComposer), findsOneWidget);
      expect(container.read(prefsProvider).get(AiConsent.key('u1', AiScope.employee)), today.toUtc().toIso8601String());

      await back(tester);
      await openChat(tester);
      expect(find.text('Zgoda na asystenta AI'), findsNothing);
      expect(find.byType(ChatComposer), findsOneWidget);
      expect(api.sent('POST /api/me/requests'), isEmpty);
    });

    testWidgets('"Nie teraz" closes the chat and sends nothing', (tester) async {
      final api = server(rows: () => [], assistantReads: true);
      final container = await open(tester, api, aiConsent: false);
      await openChat(tester);
      await tap(tester, find.text('Nie teraz'));
      expect(find.text('Zgoda na asystenta AI'), findsNothing);
      expect(find.text('Twoje prośby'), findsOneWidget);
      expect(container.read(prefsProvider).get(AiConsent.key('u1', AiScope.employee)), isNull);
      expect(api.sent('POST /api/me/requests'), isEmpty);
    });

    testWidgets('is not asked when only the manager reads the requests', (tester) async {
      await open(tester, server(rows: () => []), aiConsent: false);
      await openChat(tester);
      expect(find.text('Zgoda na asystenta AI'), findsNothing);
      expect(find.byType(ChatComposer), findsOneWidget);
    });
  });

  group('the chat', () {
    testWidgets('shows how the request was understood and lets the person say it is wrong', (tester) async {
      var rows = <Object?>[request()];
      final api = server(rows: () => rows)
        ..on('PATCH /api/me/requests/r1', (_) {
          rows = [
            request({'status': 'needs_manager', 'summary': null}),
          ];
          return Reply(200, rows.first);
        });
      await open(tester, api);
      expect(find.text('Asystent zrozumiał: Wolne w piątki, jeśli się da.'), findsOneWidget);

      await openChat(tester);
      expect(rich('Rozumiem to tak: Wolne w piątki, jeśli się da.'), findsOneWidget);
      await tap(tester, find.text('Nie o to mi chodziło'));
      // First a chance to write it again; handing it to the manager is the second choice.
      expect(tester.widget<TextField>(field('Napisz to inaczej')).controller!.text, 'Wolałabym nie pracować w piątki.');
      expect(api.sent('PATCH /api/me/requests/r1'), isEmpty);
      await tap(tester, find.text('Niech przeczyta kierownik'));
      expect(find.textContaining('Kierownik przeczyta tę prośbę sam'), findsOneWidget);
      expect(body(api, 'PATCH /api/me/requests/r1'), {'understood': false});
    });

    testWidgets('lets the person write a misunderstood request again', (tester) async {
      final api = server(rows: () => [request()], assistantReads: true)
        ..on('PATCH /api/me/requests/r1', (_) => Reply(200, request({'status': 'new', 'summary': null})));
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Nie o to mi chodziło'));
      await tester.enterText(field('Napisz to inaczej'), 'Wolne tylko w piątki po południu.');
      await tap(tester, find.text('Wyślij poprawioną'));
      expect(body(api, 'PATCH /api/me/requests/r1'), {'text': 'Wolne tylko w piątki po południu.'});
    });

    testWidgets('shows a reading robot while the assistant reads a message, then the answer', (tester) async {
      var reading = true;
      final api = server(
        assistantReads: true,
        rows: () => [
          reading
              ? request({'status': 'new', 'summary': null, 'created_at': today.toUtc().toIso8601String()})
              : request({'created_at': today.toUtc().toIso8601String()}),
        ],
      );
      await open(tester, api);
      expect(find.text('Asystent myśli…'), findsOneWidget);
      await openChat(tester);
      expect(within(find.byType(ChatTyping), find.text('Myślę…')), findsOneWidget);
      expect(find.byType(ReadingRobot), findsOneWidget);
      expect(find.text('Wysłane'), findsOneWidget);

      // The list is asked again every 2 seconds while the assistant reads.
      reading = false;
      await tester.pump(const Duration(seconds: 2));
      await settle(tester);
      expect(find.text('Myślę…'), findsNothing);
      expect(rich('Rozumiem to tak'), findsOneWidget);
      expect(find.text('Zapisane w Twoich prośbach'), findsOneWidget);
    });

    testWidgets('goes on waiting for the answer when there was no network for a while', (tester) async {
      var reading = true;
      var offline = false;
      final api = server(
        assistantReads: true,
        rows: () {
          if (offline) throw DioException.connectionError(requestOptions: RequestOptions(), reason: 'no network');
          final sent = {'created_at': today.toUtc().toIso8601String()};
          return [
            reading ? request({'status': 'new', 'summary': null, ...sent}) : request(sent),
          ];
        },
      );
      await open(tester, api);
      await openChat(tester);
      offline = true;
      await tester.pump(const Duration(seconds: 2));
      await settle(tester);
      expect(find.text('Myślę…'), findsOneWidget);

      offline = false;
      reading = false;
      await tester.pump(const Duration(seconds: 10));
      await settle(tester);
      expect(find.text('Myślę…'), findsNothing);
      expect(rich('Rozumiem to tak'), findsOneWidget);
    });

    testWidgets('says when the answer takes longer than usual and looks again on request', (tester) async {
      var read = false;
      final sent = today.subtract(const Duration(seconds: 61)).toUtc().toIso8601String();
      final api = server(
        assistantReads: true,
        rows: () => [
          read ? request({'created_at': sent}) : request({'status': 'new', 'summary': null, 'created_at': sent}),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      expect(find.text('Odpowiedź zajmuje więcej czasu niż zwykle.'), findsOneWidget);
      expect(find.text('Myślę…'), findsNothing);

      read = true;
      await tap(tester, find.text('Sprawdź odpowiedź'));
      expect(find.text('Odpowiedź zajmuje więcej czasu niż zwykle.'), findsNothing);
      expect(rich('Rozumiem to tak'), findsOneWidget);
    });

    testWidgets('offers to mark the days the person cannot work and shows calendar notes', (tester) async {
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'reply': 'Powodzenia na sesji.',
            'summary': 'Wolne 14.12–16.12 („nie mogę”).',
            'cannot_marks': [
              {
                'days': ['2026-12-14', '2026-12-15'],
              },
            ],
            'notes': ['W kalendarzu masz „Chętnie” w dni, w które prośba mówi o wolnym: 15.12.'],
          }),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      expect(find.text('Powodzenia na sesji.'), findsOneWidget);
      expect(find.textContaining('masz „Chętnie”'), findsOneWidget);
      expect(
        find.text('W kalendarzu te dni są nadal do pracy. Zaznaczę „Nie mogę” na cały dzień: 14.12, 15.12.'),
        findsOneWidget,
      );
      await tap(tester, find.text('Zapisz w kalendarzu'));
      expect(body(api, 'PUT /api/me/calendar'), {
        'company_id': 'c1',
        'days': [
          {'date': '2026-12-14', 'state': 'cannot', 'one_shift': false},
          {'date': '2026-12-15', 'state': 'cannot', 'one_shift': false},
        ],
      });
      // The calendar of "Kiedy mogę" is read again, so it shows the marks once the chat is closed.
      final reads = api.sent('GET /api/me/calendar').length;
      await back(tester);
      expect(api.sent('GET /api/me/calendar').length, reads + 1);
    });

    testWidgets('has the calendar read again when the chat was closed before the marks were saved', (tester) async {
      final saved = Completer<Reply>();
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'summary': 'Wolne 14.12 („nie mogę”).',
            'cannot_marks': [
              {
                'days': ['2026-12-14'],
              },
            ],
          }),
        ],
      )..on('PUT /api/me/calendar', (_) => saved.future);
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Zapisz w kalendarzu'));
      await back(tester);
      final reads = api.sent('GET /api/me/calendar').length;

      saved.complete(const Reply(204));
      await settle(tester);
      expect(api.sent('GET /api/me/calendar').length, reads + 1);
    });

    testWidgets('marks the rest of the day as „Mogę” when the person cannot work some hours', (tester) async {
      // "We wtorki nie mogę od 9:00 do 11:00": "nie mogę" is always a whole day, so those days get "mogę do 9 i od 11".
      const rest = [
        {'start': '00:00', 'end': '09:00'},
        {'start': '11:00', 'end': '00:00'},
      ];
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'summary': '1.12, 8.12 „Mogę” tylko do 9:00 i od 11:00 (nie może 9:00–11:00).',
            'cannot_marks': [
              {
                'days': ['2026-12-01'],
                'from_time': '09:00',
                'to_time': '11:00',
                'windows': rest,
                'prefer_days': [],
                'whole_day': true,
              },
              {
                'days': ['2026-12-08', '2026-12-15'],
                'from_time': '09:00',
                'to_time': '11:00',
                'windows': rest,
                'prefer_days': ['2026-12-15'],
                'whole_day': false,
              },
            ],
          }),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      // Opening a whole day says what it costs, and that a whole day off can stay.
      expect(
        find.text(
          'W kalendarzu te dni mają „Nie mogę” przez cały dzień, a prośba mówi tylko o godzinach 9:00–11:00. '
          'Zaznaczę „Mogę” do 9:00 i od 11:00: 1.12. Nie możesz przez cały dzień? Zostaw tak, jak jest.',
        ),
        findsOneWidget,
      );
      // Until the button is pressed the schedule knows nothing about those hours, so the text says so.
      expect(
        find.text('Te godziny liczą się dopiero w kalendarzu. Zaznaczę „Mogę” do 9:00 i od 11:00: 8.12, 15.12.'),
        findsOneWidget,
      );
      final buttons = find.text('Zapisz w kalendarzu');
      expect(buttons, findsNWidgets(2));
      await tap(tester, buttons.first);
      expect(body(api, 'PUT /api/me/calendar'), {
        'company_id': 'c1',
        'days': [
          {
            'date': '2026-12-01',
            'state': 'neutral',
            'from_time': '00:00',
            'to_time': '09:00',
            'from_time_2': '11:00',
            'to_time_2': '00:00',
            'one_shift': false,
          },
        ],
      });
      await tap(tester, buttons.last);
      final days = (api.sent('PUT /api/me/calendar').last.body! as Map)['days'] as List;
      expect(
        [for (final day in days) ((day as Map)['date'], day['state'])],
        [
          ('2026-12-08', 'neutral'),
          ('2026-12-15', 'prefer'), // "chętnie" stays
        ],
      );
    });

    testWidgets("cuts the person's own hours and says which hours the calendar cannot keep", (tester) async {
      // Tests of PR #82 (26.11.2026): own hours 8–18 and "nie mogę od 9 do 11" gave no offer; 9–11 and 14–16 the
      // same day gave only the first.
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'summary': '7.12 „Mogę” tylko do 9:00 i od 11:00 (nie może 9:00–11:00).',
            'parts': [
              {'summary': '7.12 „Mogę” tylko do 9:00 i od 11:00.', 'calendar_only': true, 'can_last': false},
            ],
            'cannot_marks': [
              {
                'days': ['2026-12-07'],
                'from_time': '09:00',
                'to_time': '11:00',
                'hours': [
                  {'start': '09:00', 'end': '11:00'},
                ],
                'windows': [
                  {'start': '08:00', 'end': '09:00'},
                  {'start': '11:00', 'end': '18:00'},
                ],
                'own': [
                  {'start': '08:00', 'end': '18:00'},
                ],
              },
              {
                'days': ['2026-12-08'],
                'from_time': '09:00',
                'to_time': '11:00',
                'hours': [
                  {'start': '09:00', 'end': '11:00'},
                  {'start': '14:00', 'end': '16:00'},
                ],
                'windows': [
                  {'start': '00:00', 'end': '09:00'},
                  {'start': '16:00', 'end': '00:00'},
                ],
                'dropped': [
                  {'start': '11:00', 'end': '14:00'},
                ],
              },
            ],
          }),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      expect(
        find.text(
          'W kalendarzu te dni mają godziny 8:00–18:00, a prośba mówi, że nie możesz 9:00–11:00. Zaznaczę „Mogę” '
          '8:00–9:00 i 11:00–18:00: 7.12.',
        ),
        findsOneWidget,
      );
      expect(
        find.text(
          'Te godziny liczą się dopiero w kalendarzu. Zaznaczę „Mogę” do 9:00 i od 16:00: 8.12. Kalendarz mieści dwa '
          'przedziały godzin dziennie, więc 11:00–14:00 też będzie bez pracy.',
        ),
        findsOneWidget,
      );
      // Nothing counts until the button, so nothing promises that the schedule will keep it.
      expect(find.textContaining('spróbuję'), findsNothing);
      expect(find.text('Na stałe'), findsNothing);
      await tap(tester, find.text('Zapisz w kalendarzu').first);
      expect(body(api, 'PUT /api/me/calendar'), {
        'company_id': 'c1',
        'days': [
          {
            'date': '2026-12-07',
            'state': 'neutral',
            'from_time': '08:00',
            'to_time': '09:00',
            'from_time_2': '11:00',
            'to_time_2': '18:00',
            'one_shift': false,
          },
        ],
      });
    });

    testWidgets('in a mixed request says what the schedule will try to keep and what counts only here', (tester) async {
      // Piotr, 26.11.2026: "w piątki wolę salę, a we wtorki nie mogę od 9 do 11" may last only in its position wish.
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'summary':
                'Chętniej stanowisko „Sala” w piątki (inne też mogą być); we wtorki „Mogę” tylko do 9:00 i od 11:00.',
            'can_last': true,
            'parts': [
              {
                'summary': 'Chętniej stanowisko „Sala” w piątki (inne też mogą być).',
                'calendar_only': false,
                'can_last': true,
              },
              {'summary': 'We wtorki „Mogę” tylko do 9:00 i od 11:00.', 'calendar_only': true, 'can_last': false},
            ],
          }),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      expect(
        find.text(
          'Przy układaniu grafiku spróbuję spełnić: chętniej stanowisko „Sala” w piątki (inne też mogą być). Godziny, '
          'w których nie możesz, liczą się tak, jak są w kalendarzu.',
        ),
        findsOneWidget,
      );
      expect(find.text('Na stałe'), findsOneWidget);
      expect(find.text('Tylko w grudniu: we wtorki „Mogę” tylko do 9:00 i od 11:00.'), findsOneWidget);
    });

    testWidgets('a request nobody interpreted simply goes to the manager', (tester) async {
      final api = server(
        asked: {...december, 'editable': false},
        rows: () => [
          request({'status': 'needs_manager', 'summary': null}),
        ],
      );
      await open(tester, api);
      await openChat(tester);
      expect(find.textContaining('Kierownik przeczyta tę prośbę sam'), findsOneWidget);
      expect(rich('Rozumiem to tak'), findsNothing);
      expect(
        find.text('Prośby na ten okres są już zamknięte. Jeśli coś się zmieniło, porozmawiaj z kierownikiem.'),
        findsOneWidget,
      );
      expect(find.byType(ChatComposer), findsNothing);
    });

    testWidgets('starts with examples that fill the field and send nothing', (tester) async {
      final api = server(rows: () => [], assistantReads: true);
      await open(tester, api);
      await openChat(tester);
      expect(find.text('W czym mogę pomóc?'), findsOneWidget);
      await tap(tester, find.text('Poproś o urlop'));
      final composer = tester.widget<TextField>(field('Twoja wiadomość'));
      expect(composer.controller!.text, 'Chcę urlop od ');
      // The person ends the sentence: the cursor stands at its end.
      expect(composer.controller!.selection, const TextSelection.collapsed(offset: 14));
      expect(composer.focusNode!.hasFocus, isTrue);
      expect(api.sent('POST /api/me/requests'), isEmpty);
    });

    testWidgets('keeps who reads the messages one tap away under the field, in short parts', (tester) async {
      await open(tester, server(rows: () => [], assistantReads: true));
      await openChat(tester);
      await tap(tester, find.text('O prośbach i Twoich danych'));
      for (final title in ['Co napisać', 'Co czyta asystent AI', 'Kto to widzi', 'Jak długo', 'Jak usunąć']) {
        expect(find.textContaining('$title\n', findRichText: true), findsOneWidget);
      }
      expect(rich('sprawdza to, co widzisz w aplikacji'), findsOneWidget);
      expect(rich('Reszty rozmowy nie widzą'), findsOneWidget);
      expect(rich('Przeczyta to tylko kierownik'), findsNothing);
    });

    testWidgets('says that only the manager reads the request when the assistant is off', (tester) async {
      await open(tester, server(rows: () => []));
      expect(find.text('Napisz prośbę'), findsOneWidget);
      await openChat(tester);
      expect(find.text('Prośby do kierownika'), findsOneWidget);
      expect(find.text('Co warto uwzględnić w Twoim grafiku?'), findsOneWidget);
      expect(find.text('Wiadomość dla kierownika.'), findsOneWidget);
      // Examples of questions are for the assistant.
      expect(find.text('Ile zarobię w tym miesiącu?'), findsNothing);
      await tap(tester, find.text('O prośbach i Twoich danych'));
      expect(rich('Przeczyta to tylko kierownik'), findsOneWidget);
      expect(rich('sprawdza to, co widzisz'), findsNothing);
    });

    testWidgets('keeps superseded requests visible without an edit action', (tester) async {
      await open(
        tester,
        server(
          rows: () => [
            request({'status': 'superseded', 'summary': null}),
          ],
        ),
      );
      await openChat(tester);
      expect(find.textContaining('Ta prośba została zastąpiona'), findsOneWidget);
      expect(find.text('Historia prośby'), findsOneWidget);
      expect(find.text('Zmień'), findsNothing);
      expect(find.text('Nie o to mi chodziło'), findsNothing);
    });

    testWidgets('shows an answer without claiming it was sent to the manager', (tester) async {
      await open(
        tester,
        server(
          rows: () => [
            request({'status': 'answered', 'summary': null, 'reply': 'W listopadzie masz 120 godzin.'}),
            request({
              'id': 'old',
              'status': 'answered',
              'summary': 'Starsza odpowiedź zapisana jako opis.',
              'created_at': '2026-11-02T10:00:00Z',
            }),
          ],
        ),
      );
      await openChat(tester);
      expect(find.text('W listopadzie masz 120 godzin.'), findsOneWidget);
      expect(find.text('Starsza odpowiedź zapisana jako opis.'), findsOneWidget);
      expect(find.text('Niech przeczyta kierownik'), findsNWidgets(2));
      expect(find.text('Zapisane w Twoich prośbach'), findsNothing);
    });

    testWidgets("shows the assistant's question and asks for an answer in the field", (tester) async {
      await open(
        tester,
        server(
          assistantReads: true,
          rows: () => [
            request({
              'text': 'Chcę mniej pracować.',
              'status': 'answered',
              'summary': null,
              'question': 'Ile najwyżej godzin w tygodniu chcesz pracować?',
              'waiting': true,
              'can_answer': true,
            }),
          ],
        ),
      );
      // "Twoje prośby" says it is not saved yet, so it is not lost quietly.
      final waiting = part('Czekają na Twoją odpowiedź');
      expect(
        within(waiting, find.text('Nie jest zapisana. Asystent pyta: Ile najwyżej godzin w tygodniu chcesz pracować?')),
        findsOneWidget,
      );
      expect(part('Zapisane prośby'), findsNothing);
      await tap(tester, within(waiting, find.text('Odpowiedz')));
      expect(find.text('Ile najwyżej godzin w tygodniu chcesz pracować?'), findsOneWidget);
      expect(find.text('Odpowiedz niżej. Do tego czasu niczego nie zapisuję.'), findsOneWidget);
      final composer = tester.widget<TextField>(find.byType(TextField));
      expect(composer.decoration!.labelText, 'Twoja wiadomość');
      expect(composer.decoration!.hintText, 'Odpowiedz asystentowi…');
    });

    testWidgets('lets the employee forward a misclassified question to the manager', (tester) async {
      var row = request({'status': 'answered', 'summary': 'Odpowiedź asystenta.'});
      final api = server(rows: () => [row])
        ..on('PATCH /api/me/requests/r1', (_) {
          row = request({'status': 'needs_manager', 'summary': null});
          return Reply(200, row);
        });
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Niech przeczyta kierownik'));
      expect(find.textContaining('Kierownik przeczyta tę prośbę sam'), findsOneWidget);
      expect(body(api, 'PATCH /api/me/requests/r1'), {'understood': false});
    });

    testWidgets('does not send on Enter, only with the button, and keeps an unsent message', (tester) async {
      var rows = <Object?>[];
      final api = server(rows: () => rows, assistantReads: true)
        ..on('POST /api/me/requests', (sent) {
          rows = [
            request({'text': (sent.body! as Map)['text'], 'status': 'new', 'summary': null}),
          ];
          return Reply(201, rows.first);
        });
      await open(tester, api);
      await openChat(tester);
      await tester.enterText(field('Twoja wiadomość'), 'Wolę piątki rano');
      await tester.testTextInput.receiveAction(TextInputAction.newline);
      await settle(tester);
      expect(api.sent('POST /api/me/requests'), isEmpty);

      // Leaving the chat keeps what was written.
      await back(tester);
      await openChat(tester);
      expect(tester.widget<TextField>(field('Twoja wiadomość')).controller!.text, startsWith('Wolę piątki rano'));

      await tester.enterText(field('Twoja wiadomość'), 'Wolę piątki rano');
      await tap(tester, find.text('Wyślij'));
      expect(body(api, 'POST /api/me/requests'), {
        'company_id': 'c1',
        'period_id': 'p1',
        'text': 'Wolę piątki rano',
        'client_message_id': isA<String>(),
      });
      expect(find.text('Wolę piątki rano'), findsOneWidget);
      expect(tester.widget<TextField>(field('Twoja wiadomość')).controller!.text, '');
    });

    testWidgets('clears a sent message also when the chat was closed before the server answered', (tester) async {
      var rows = <Object?>[];
      final answer = Completer<Reply>();
      final api = server(rows: () => rows, assistantReads: true)
        ..on('POST /api/me/requests', (sent) {
          rows = [
            request({'text': (sent.body! as Map)['text'], 'status': 'new', 'summary': null}),
          ];
          return answer.future;
        });
      await open(tester, api);
      await openChat(tester);
      await tester.enterText(field('Twoja wiadomość'), 'Wolę piątki rano');
      await tap(tester, find.text('Wyślij'));
      await back(tester); // a weak signal: the chat is closed while the message is on its way

      answer.complete(Reply(201, rows.first));
      await settle(tester);
      await openChat(tester);
      expect(find.text('Wolę piątki rano'), findsOneWidget);
      // Not in the field again, ready to be sent twice.
      expect(tester.widget<TextField>(field('Twoja wiadomość')).controller!.text, '');
    });

    testWidgets('keeps the message of each company apart', (tester) async {
      final api = server(rows: () => [], assistantReads: true)
        ..on(
          'GET /api/me',
          (_) => Reply(
            200,
            meJson(
              companies: [
                {
                  'id': 'c1',
                  'name': 'Piekarnia Pod Lipą',
                  'role': 'employee',
                  'read_only': false,
                  'works_shifts': true,
                },
                {'id': 'c2', 'name': 'Kawiarnia Rynek', 'role': 'employee', 'read_only': false, 'works_shifts': true},
              ],
            ),
          ),
        );
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final container = await pumpApp(tester, api, stored: {Prefs.sessionKey: 'k'}, clock: () => today);
      await tap(tester, chatTab('Asystent'));
      await tester.enterText(field('Twoja wiadomość'), 'Wolne 24 grudnia');
      await back(tester);

      // The same December in another company: its own, empty field, so nothing goes there by mistake.
      container.read(companyChoiceProvider.notifier).choose('c2');
      await settle(tester);
      await tap(tester, chatTab('Asystent'));
      expect(tester.widget<TextField>(field('Twoja wiadomość')).controller!.text, '');
      await back(tester);

      container.read(companyChoiceProvider.notifier).choose('c1');
      await settle(tester);
      await tap(tester, chatTab('Asystent'));
      expect(tester.widget<TextField>(field('Twoja wiadomość')).controller!.text, 'Wolne 24 grudnia');
    });

    testWidgets('lets the employee forward a rejected request to the manager without claiming it was sent', (
      tester,
    ) async {
      final api = server(
        assistantReads: true,
        rows: () => [
          request({'status': 'rejected', 'summary': 'Pomagam tylko ustalać preferencje.'}),
        ],
      )..on('PATCH /api/me/requests/r1', (_) => Reply(200, request({'status': 'needs_manager', 'summary': null})));
      await open(tester, api);
      await openChat(tester);
      expect(find.text('Pomagam tylko ustalać preferencje.'), findsOneWidget);
      expect(find.text('Odrzucona'), findsOneWidget);
      expect(find.text('Zapisane w Twoich prośbach'), findsNothing);
      await tap(tester, find.text('Niech przeczyta kierownik'));
      expect(body(api, 'PATCH /api/me/requests/r1'), {'understood': false});
    });

    testWidgets('removes a message that is not a request after a confirmation', (tester) async {
      var rows = <Object?>[
        request({'status': 'answered', 'summary': null, 'reply': 'Masz 120 godzin.'}),
      ];
      final api = server(rows: () => rows, assistantReads: true)
        ..on('DELETE /api/me/requests/r1', (_) {
          rows = [];
          return const Reply(204);
        });
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Usuń'));
      expect(find.text('Usunąć tę wiadomość?'), findsOneWidget);
      expect(api.sent('DELETE /api/me/requests/r1'), isEmpty);
      await tap(tester, find.text('Tak, usuń'));
      expect(api.sent('DELETE /api/me/requests/r1'), hasLength(1));
      expect(find.text('W czym mogę pomóc?'), findsOneWidget);
    });
  });

  group('"Twoje prośby"', () {
    testWidgets('lists only understood and forwarded requests, outside the chat', (tester) async {
      await open(
        tester,
        server(
          assistantReads: true,
          rows: () => [
            request(),
            request({'id': 'r2', 'text': 'Ile mam godzin?', 'status': 'answered', 'summary': 'Masz 120 godzin.'}),
            request({'id': 'r3', 'text': 'Kup mi kawę', 'status': 'rejected', 'summary': 'Pomagam tylko z grafikiem.'}),
            request({'id': 'r4', 'text': 'Potrzebuję wolnej soboty.', 'status': 'needs_manager', 'summary': null}),
          ],
        ),
      );
      final saved = part('Zapisane prośby');
      expect(within(saved, find.text('Asystent zrozumiał: Wolne w piątki, jeśli się da.')), findsOneWidget);
      expect(within(saved, find.text('Potrzebuję wolnej soboty.')), findsOneWidget);
      expect(within(saved, find.text('Kierownik przeczyta ją sam.')), findsOneWidget);
      expect(find.textContaining('Masz 120 godzin.'), findsNothing);
      expect(find.text('Kup mi kawę'), findsNothing);
      expect(find.textContaining('nie jest prośbą'), findsNothing);
    });

    testWidgets('leaves a trace in the window when the newest message was rejected', (tester) async {
      await open(
        tester,
        server(
          assistantReads: true,
          rows: () => [
            request(),
            request({
              'id': 'r3',
              'text': 'Kup mi kawę',
              'status': 'rejected',
              'summary': 'Pomagam tylko z grafikiem.',
              'created_at': '2026-11-02T10:00:00Z',
            }),
          ],
        ),
      );
      expect(find.textContaining('została odrzucona i nie jest prośbą'), findsOneWidget);
      await tap(tester, find.text('Pokaż odpowiedź'));
      expect(find.text('Pomagam tylko z grafikiem.'), findsOneWidget);
    });

    testWidgets('shows the earlier messages of a request the assistant asks about again', (tester) async {
      await open(
        tester,
        server(
          assistantReads: true,
          rows: () => [
            request({
              'id': 'q2',
              'text': 'Trochę mniej.',
              'status': 'answered',
              'summary': null,
              'question': 'Ile najwyżej w tygodniu?',
              'waiting': true,
              'can_answer': true,
              'exchange': [
                {'text': 'Chcę mniej pracować.', 'question': 'Ile godzin?'},
              ],
            }),
          ],
        ),
      );
      final waiting = part('Czekają na Twoją odpowiedź');
      final texts = [for (final text in tester.widgetList<Text>(within(waiting, find.byType(Text)))) text.data];
      expect(texts.take(3), [
        'Chcę mniej pracować.',
        'Trochę mniej.',
        'Nie jest zapisana. Asystent pyta: Ile najwyżej w tygodniu?',
      ]);
    });

    testWidgets('lets a question the assistant no longer remembers be written again', (tester) async {
      final api = server(
        assistantReads: true,
        rows: () => [
          request({
            'id': 'q',
            'text': 'Chcę mniej pracować.',
            'status': 'answered',
            'summary': null,
            'question': 'Ile godzin?',
            'waiting': true,
          }),
          request({'id': 'later', 'created_at': '2026-11-02T10:00:00Z'}),
        ],
      )..on('PATCH /api/me/requests/q', (_) => Reply(200, request({'status': 'new', 'summary': null})));
      await open(tester, api);
      final waiting = part('Czekają na Twoją odpowiedź');
      // Older than the assistant remembers: the chat would not take the next message as its answer.
      expect(within(waiting, find.text('Odpowiedz')), findsNothing);
      await tap(tester, within(waiting, find.text('Napisz ją od nowa')));
      expect(find.textContaining('Napisz całą prośbę razem z odpowiedzią na pytanie.'), findsOneWidget);
      await tester.enterText(field('Treść prośby'), 'Najwyżej 30 godzin w tygodniu.');
      await settle(tester); // the page scrolls to the field first
      await tap(tester, find.text('Zapisz prośbę'));
      expect(body(api, 'PATCH /api/me/requests/q'), {'text': 'Najwyżej 30 godzin w tygodniu.'});
    });

    testWidgets('edits a saved request in the window', (tester) async {
      final api = server(rows: () => [request()], assistantReads: true)
        ..on('PATCH /api/me/requests/r1', (_) => Reply(200, request()));
      await open(tester, api);
      await tap(tester, find.text('Zmień'));
      expect(
        find.textContaining('Po zmianie tekstu zewnętrzny asystent AI przeczyta prośbę ponownie.'),
        findsOneWidget,
      );
      await tester.enterText(field('Treść prośby'), 'Wolę piątki rano.');
      await tap(tester, find.text('Zapisz prośbę'));
      expect(body(api, 'PATCH /api/me/requests/r1'), {'text': 'Wolę piątki rano.'});
      expect(field('Treść prośby'), findsNothing);
    });

    testWidgets('keeps "Zmień" and "Usuń" on the card of a narrow phone with large text', (tester) async {
      await open(tester, server(rows: () => [request()]));
      tester.view.physicalSize = const Size(960, 1704);
      tester.platformDispatcher.textScaleFactorTestValue = 2;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      await settle(tester);
      // An overflow fails the test by itself.
      for (final words in ['Zmień', 'Usuń']) {
        expect(tester.getRect(find.text(words)).right, lessThan(320 - 16), reason: words);
      }
    });

    testWidgets('removes a saved request after a confirmation', (tester) async {
      final api = server(rows: () => [request()])..on('DELETE /api/me/requests/r1', (_) => const Reply(204));
      await open(tester, api);
      await tap(tester, find.text('Usuń'));
      expect(find.text('Usunąć tę prośbę?'), findsOneWidget);
      expect(api.sent('DELETE /api/me/requests/r1'), isEmpty);
      await tap(tester, find.text('Tak, usuń'));
      expect(api.sent('DELETE /api/me/requests/r1'), hasLength(1));
    });

    testWidgets('shows a request of an arranged schedule without buttons that would be refused', (tester) async {
      final closed = request({
        'id': 'r2',
        'text': 'Wolne 24.12.',
        'summary': 'Wolne 24.12.',
        'can_last': true,
        'closed': true,
      });
      await open(
        tester,
        server(
          assistantReads: true,
          rows: () => [
            closed,
            request({'can_last': true}),
          ],
        ),
      );
      expect(rich('Grafik jest już ułożony, więc tej prośby nie zmienisz.'), findsOneWidget);
      // Only the other request has them.
      expect(find.text('Zmień'), findsOneWidget);
      expect(find.text('Usuń'), findsOneWidget);
      expect(find.text('Na stałe'), findsOneWidget);
      await openChat(tester);
      expect(find.text('Nie o to mi chodziło'), findsOneWidget);
    });

    testWidgets('offers no edits once the period is closed', (tester) async {
      await open(tester, server(asked: {...december, 'editable': false}, rows: () => [request()]));
      expect(find.text('Asystent zrozumiał: Wolne w piątki, jeśli się da.'), findsOneWidget);
      expect(find.text('Zmień'), findsNothing);
      expect(find.text('Usuń'), findsNothing);
      expect(find.text('Pokaż rozmowę'), findsOneWidget);
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(find.textContaining('Prośby na ten okres są już zamknięte.'), findsOneWidget);
    });

    testWidgets('says why nothing can be written while the company has no access', (tester) async {
      await open(tester, server(rows: () => [request()], readOnly: true));
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(find.text('Wolałabym nie pracować w piątki.'), findsOneWidget);
      expect(find.textContaining('Firma ma teraz wstrzymany dostęp do aplikacji, więc nie napiszesz'), findsOneWidget);
      expect(find.textContaining('Prośby na ten okres są już zamknięte.'), findsNothing);
    });

    testWidgets('says plainly when there are no requests yet', (tester) async {
      await open(tester, server(rows: () => []));
      expect(find.textContaining('Nie masz jeszcze próśb. Napisz, czego kalendarz nie powie'), findsOneWidget);
    });

    testWidgets('says when the requests could not be read and reads them again', (tester) async {
      var fail = true;
      final api = server(rows: () => [request()])
        ..on('GET /api/me/requests', (_) => fail ? const Reply(500) : Reply(200, [request()]));
      await open(tester, api);
      expect(find.text('Nie udało się wczytać Twoich próśb.'), findsOneWidget);
      fail = false;
      await tap(tester, find.text('Spróbuj ponownie'));
      expect(find.text('Asystent zrozumiał: Wolne w piątki, jeśli się da.'), findsOneWidget);
    });
  });

  group('reports of other hours in the chat', () {
    Map<String, Object?> proposal([Map<String, Object?> over = const {}]) => {
      'assignment_id': 'as1',
      'date': '2026-11-20',
      'start_time': '06:00',
      'end_time': '11:00',
      'planned_start_time': '06:00',
      'planned_end_time': '14:00',
      'difference_minutes': -180,
      'location_name': 'Rynek',
      'position_name': 'Sprzedawca',
      'reason': 'źle się czuję',
      'sent_status': null,
      ...over,
    };

    testWidgets('sends a prepared report only when the person presses the button', (tester) async {
      var sent = false;
      final api =
          server(
            asked: null,
            assistantReads: true,
            rows: () => [
              request({
                'text': 'Źle się czuję, wyjdę o 11.',
                'status': 'answered',
                'summary': null,
                'reply': 'Przygotowałem zgłoszenie innych godzin.',
                'hours_reports': [
                  proposal(sent ? {'sent_status': 'pending'} : {}),
                ],
              }),
            ],
          )..on('POST /api/me/hours-changes', (_) {
            sent = true;
            return const Reply(201, {
              'id': 'h1',
              'status': 'pending',
              'employee_id': 'e1',
              'employee_name': 'Ola Nowak',
              'location_id': 'l1',
              'location_name': 'Rynek',
              'date': '2026-11-20',
              'position_name': 'Sprzedawca',
              'planned_start_time': '06:00',
              'planned_end_time': '14:00',
              'planned_hours': 8,
              'start_time': '06:00',
              'end_time': '11:00',
              'hours': 5,
              'difference_minutes': -180,
              'reason': 'źle się czuję',
              'by_manager': false,
              'created_at': '2026-11-13T10:15:00Z',
              'decided_at': null,
              'decided_by_name': '',
              'assignment_id': 'as1',
            });
          });
      await open(tester, api);
      await openChat(tester);
      expect(api.sent('GET /api/me/requests').last.query, {'company_id': 'c1', 'month': '2026-11-01'});
      final card = part('Zgłoszenia innych godzin');
      expect(within(card, rich('piątek 20 listopada: 6:00–11:00 zamiast 6:00–14:00 (krócej o 3 h)')), findsOneWidget);
      expect(within(card, find.textContaining('Powód: źle się czuję')), findsOneWidget);
      expect(api.sent('POST /api/me/hours-changes'), isEmpty); // nothing goes by itself

      await tap(tester, within(card, find.text('Wyślij kierownikowi')));
      expect(within(card, find.text('Wysłane. Czeka na kierownika.')), findsOneWidget);
      expect(body(api, 'POST /api/me/hours-changes'), {
        'assignment_id': 'as1',
        'start_time': '06:00',
        'end_time': '11:00',
        'reason': 'źle się czuję',
        'request_id': 'r1',
      });
    });

    testWidgets('sends nothing while the company has no access', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          readOnly: true,
          rows: () => [
            request(),
            request({
              'id': 'r2',
              'text': 'Źle się czuję, wyjdę o 11.',
              'status': 'answered',
              'summary': null,
              'reply': 'Przygotowałem zgłoszenie innych godzin.',
              'hours_reports': [proposal()],
            }),
          ],
        ),
      );
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(part('Zgłoszenia innych godzin'), findsOneWidget);
      expect(find.text('Wyślij kierownikowi'), findsNothing);
      expect(
        find.text('Firma ma teraz wstrzymany dostęp do aplikacji, więc tego zgłoszenia nie wyślesz.'),
        findsOneWidget,
      );
    });

    testWidgets('says when the shift is gone or the manager decided', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          rows: () => [
            request({
              'status': 'answered',
              'summary': null,
              'reply': 'Gotowe.',
              'hours_reports': [
                proposal({'assignment_id': null}),
                proposal({'date': '2026-11-19', 'sent_status': 'approved'}),
              ],
            }),
          ],
        ),
      );
      await openChat(tester);
      expect(find.textContaining('nie masz już tej zmiany, więc tego zgłoszenia nie wyślesz'), findsOneWidget);
      expect(find.text('Kierownik zatwierdził te godziny.'), findsOneWidget);
      expect(find.text('Wyślij kierownikowi'), findsNothing);
    });
  });

  group('shifts to give away in the chat', () {
    Map<String, Object?> shift([Map<String, Object?> over = const {}]) => {
      'assignment_id': 'as1',
      'date': '2026-11-20',
      'start_time': '06:00',
      'end_time': '14:00',
      'location_name': 'Rynek',
      'position_name': 'Sprzedawca',
      'at_once': false,
      'status': null,
      ...over,
    };
    Map<String, Object?> answer(List<Map<String, Object?>> shifts) => request({
      'text': 'Oddaj moją zmianę w piątek.',
      'status': 'answered',
      'summary': null,
      'reply': 'Ta zmiana jest nadal Twoja.',
      'give_away': shifts,
    });

    testWidgets('gives a shift away only when the person presses the button', (tester) async {
      var offered = false;
      final api =
          server(
            asked: null,
            assistantReads: true,
            rows: () => [
              answer([
                shift(offered ? {'status': 'open'} : {}),
              ]),
            ],
          )..on('POST /api/me/shifts/as1/offer', (_) {
            offered = true;
            return const Reply(201, {
              'id': 'o1',
              'status': 'open',
              'notified': 2,
              'notified_here': 2,
              'at_once': false,
            });
          });
      await open(tester, api);
      await openChat(tester);
      final card = part('Zmiany do oddania');
      expect(within(card, find.text('piątek 20 listopada, 6:00–14:00')), findsOneWidget);
      expect(within(card, find.text('Sprzedawca, Rynek')), findsOneWidget);
      expect(within(card, find.textContaining('Dopóki kierownik nie zdecyduje', findRichText: true)), findsOneWidget);
      expect(api.sent('POST /api/me/shifts/as1/offer'), isEmpty); // nothing goes by itself

      await tap(tester, within(card, find.text('Oddaj zmianę')));
      expect(api.sent('POST /api/me/shifts/as1/offer'), hasLength(1));
      expect(
        within(card, find.textContaining('Powiadomienie poszło do 2 osób z Twojego lokalu', findRichText: true)),
        findsOneWidget,
      );
      expect(within(card, find.text('Oddaj zmianę')), findsNothing);
    });

    testWidgets('says why a shift was not given away', (tester) async {
      final api = server(
        asked: null,
        assistantReads: true,
        rows: () => [
          answer([shift()]),
        ],
      )..on('POST /api/me/shifts/as1/offer', (_) => const Reply(409, {'detail': 'Ta zmiana jest już oddawana.'}));
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Oddaj zmianę'));
      expect(find.text('Ta zmiana jest już oddawana.'), findsOneWidget);
    });

    testWidgets('shows what became of the shifts', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          rows: () => [
            answer([
              shift({'status': 'claimed'}),
              shift({'status': 'given', 'assignment_id': null}),
              shift({'status': 'gone', 'assignment_id': null}),
            ]),
          ],
        ),
      );
      await openChat(tester);
      expect(find.text('Ktoś chce wziąć tę zmianę. Teraz decyduje kierownik.'), findsOneWidget);
      expect(find.text('Ktoś inny wziął tę zmianę. Nie jest już Twoja.'), findsOneWidget);
      expect(find.text('Grafik się zmienił i nie masz już tej zmiany.'), findsOneWidget);
      expect(find.text('Oddaj zmianę'), findsNothing);
    });

    testWidgets('gives nothing away while the company has no access', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          readOnly: true,
          rows: () => [
            request(),
            {
              ...answer([shift()]),
              'id': 'r2',
            },
          ],
        ),
      );
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(part('Zmiany do oddania'), findsOneWidget);
      expect(find.text('Oddaj zmianę'), findsNothing);
      expect(find.textContaining('wstrzymany dostęp do aplikacji, więc tej zmiany nie oddasz'), findsOneWidget);
    });
  });

  group('shifts to take in the chat', () {
    Map<String, Object?> shift([Map<String, Object?> over = const {}]) => {
      'offer_id': 'o1',
      'date': '2026-11-20',
      'start_time': '06:00',
      'end_time': '14:00',
      'location_name': 'Rynek',
      'position_name': 'Sprzedawca',
      'offered_by_name': 'Ewa Nowak',
      'at_once': false,
      'status': null,
      ...over,
    };
    Map<String, Object?> answer(List<Map<String, Object?>> shifts) => request({
      'text': 'Wezmę zmianę Ewy w piątek.',
      'status': 'answered',
      'summary': null,
      'reply': 'Zmianę weźmiesz przyciskiem.',
      'take_shifts': shifts,
    });

    testWidgets('takes a shift only when the person presses the button', (tester) async {
      var taken = false;
      final api =
          server(
            asked: null,
            assistantReads: true,
            rows: () => [
              answer([
                shift(taken ? {'status': 'waiting'} : {}),
              ]),
            ],
          )..on('POST /api/offers/o1/claim', (_) {
            taken = true;
            return Reply(201, {
              'id': 'o1',
              'offered_by_name': 'Ewa Nowak',
              'away': false,
              'at_once': false,
              'my_claim_id': 'cl1',
              'my_claim_status': 'pending',
              'shift': {
                'date': '2026-11-20',
                'start_time': '06:00',
                'end_time': '14:00',
                'hours': 8,
                'location_id': 'l1',
                'location_name': 'Rynek',
                'position_name': 'Sprzedawca',
                'shift_type_name': 'Ranna',
              },
            });
          });
      await open(tester, api);
      await openChat(tester);
      final card = part('Zmiany do wzięcia');
      expect(within(card, find.text('piątek 20 listopada, 6:00–14:00')), findsOneWidget);
      expect(within(card, find.text('Sprzedawca, Rynek. Oddaje: Ewa Nowak')), findsOneWidget);
      expect(within(card, find.textContaining('dopiero, gdy kierownik się zgodzi')), findsOneWidget);
      expect(api.sent('POST /api/offers/o1/claim'), isEmpty); // nothing goes by itself

      await tap(tester, within(card, find.text('Weź zmianę')));
      expect(api.sent('POST /api/offers/o1/claim'), hasLength(1));
      expect(within(card, find.textContaining('Kierownik musi to zatwierdzić')), findsOneWidget);
      expect(within(card, find.text('Weź zmianę')), findsNothing);
    });

    testWidgets('says why a shift was not taken', (tester) async {
      final api = server(
        asked: null,
        assistantReads: true,
        rows: () => [
          answer([shift()]),
        ],
      )..on('POST /api/offers/o1/claim', (_) => const Reply(409, {'detail': 'Masz wtedy inną zmianę.'}));
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Weź zmianę'));
      expect(find.text('Masz wtedy inną zmianę.'), findsOneWidget);
    });

    testWidgets('shows what became of the shifts', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          rows: () => [
            answer([
              shift({'status': 'mine'}),
              shift({'offer_id': 'o2', 'status': 'rejected'}),
              shift({'offer_id': 'o3', 'status': 'started'}),
              shift({'offer_id': 'o4', 'status': 'gone'}),
            ]),
          ],
        ),
      );
      await openChat(tester);
      expect(find.text('Ta zmiana jest Twoja. Zobaczysz ją w „Mój grafik”.'), findsOneWidget);
      expect(find.text('Kierownik nie zgodził się na to zgłoszenie.'), findsOneWidget);
      expect(find.text('Ta zmiana już się zaczęła, więc nie można jej wziąć.'), findsOneWidget);
      expect(find.textContaining('Tej zmiany nie można już wziąć'), findsOneWidget);
      expect(find.text('Weź zmianę'), findsNothing);
    });

    testWidgets('takes nothing while the company has no access', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          readOnly: true,
          rows: () => [
            request(),
            {
              ...answer([shift()]),
              'id': 'r2',
            },
          ],
        ),
      );
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(part('Zmiany do wzięcia'), findsOneWidget);
      expect(find.text('Weź zmianę'), findsNothing);
      expect(find.textContaining('więc tej zmiany nie weźmiesz'), findsOneWidget);
    });
  });

  group('days to mark in the chat', () {
    Map<String, Object?> answer(String? status, {List<Map<String, Object?>> days = const []}) => request({
      'text': 'Zaznacz, że 21 listopada nie mogę.',
      'status': 'answered',
      'summary': null,
      'reply': 'Dni zapiszesz przyciskiem.',
      'calendar_marks': {
        'days': days,
        'lines': ['sob. 21.11: „nie mogę”'],
        'status': status,
      },
    });
    const saturday = {'date': '2026-11-21', 'state': 'cannot'};

    testWidgets('saves the days only when the person presses the button', (tester) async {
      var saved = false;
      final api =
          server(
            asked: null,
            assistantReads: true,
            rows: () => [
              saved ? answer('done') : answer(null, days: const [saturday]),
            ],
          )..on('PUT /api/me/calendar', (_) {
            saved = true;
            return const Reply(204);
          });
      await open(tester, api);
      await openChat(tester);
      final card = part('Dni do zaznaczenia');
      expect(within(card, find.text('sob. 21.11: „nie mogę”')), findsOneWidget);
      expect(api.sent('PUT /api/me/calendar'), isEmpty);
      // The card's button comes first, the way round the assistant after it.
      expect(
        tester.getTopLeft(find.text('Niech przeczyta kierownik')).dy,
        greaterThan(tester.getBottomLeft(within(card, find.text('Zapisz w kalendarzu'))).dy),
      );

      await tap(tester, within(card, find.text('Zapisz w kalendarzu')));
      final put = api.sent('PUT /api/me/calendar').single;
      final body = put.body as Map<String, Object?>;
      expect(body['company_id'], 'c1');
      expect((body['days'] as List).single, containsPair('state', 'cannot'));
      expect((body['days'] as List).single, containsPair('date', '2026-11-21'));
      expect(within(card, find.text('Zapisane w „Kiedy mogę”.')), findsOneWidget);
      expect(within(card, find.text('Zapisz w kalendarzu')), findsNothing);
    });

    testWidgets('says why the days were not saved', (tester) async {
      final api = server(
        asked: null,
        assistantReads: true,
        rows: () => [
          answer(null, days: const [saturday]),
        ],
      )..on('PUT /api/me/calendar', (_) => const Reply(409, {'detail': 'Grafik na te dni jest już ułożony.'}));
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Zapisz w kalendarzu'));
      expect(find.text('Grafik na te dni jest już ułożony.'), findsOneWidget);
    });

    for (final (status, words) in [
      ('closed', 'Tych dni nie można już zmienić: minęły albo ich grafik jest już ułożony.'),
      ('expired', 'Ta propozycja wygasła po 24 godzinach. Napisz o tych dniach jeszcze raz.'),
    ]) {
      testWidgets('shows what became of the days: $status', (tester) async {
        await open(tester, server(asked: null, assistantReads: true, rows: () => [answer(status)]));
        await openChat(tester);
        expect(find.text(words), findsOneWidget);
        expect(find.text('Zapisz w kalendarzu'), findsNothing);
      });
    }

    testWidgets('saves nothing while the company has no access', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          readOnly: true,
          rows: () => [
            request(),
            {
              ...answer(null, days: const [saturday]),
              'id': 'r2',
            },
          ],
        ),
      );
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(part('Dni do zaznaczenia'), findsOneWidget);
      expect(find.text('Zapisz w kalendarzu'), findsNothing);
      expect(find.textContaining('więc tych dni nie zapiszesz'), findsOneWidget);
    });
  });

  group('a leave to ask for in the chat', () {
    const days = ['2026-12-10', '2026-12-11'];
    Map<String, Object?> answer(String? status, {bool marked = false, bool needsApproval = true}) => request({
      'text': 'Chcę urlop 10 i 11 grudnia.',
      'status': 'answered',
      'summary': null,
      // Nothing to press any more, nothing to say: the card says it (`leave_asking.ready_now`).
      'reply': status == null ? 'Sprawdź dni niżej i naciśnij „Poproś o urlop”.' : null,
      'leave_ask': {
        'days': days,
        'mark': marked
            ? const <Object?>[]
            : [
                for (final day in days) {'date': day, 'state': 'cannot'},
              ],
        'needs_approval': needsApproval,
        'status': status,
      },
    });
    Reply leaveSaved(Sent sent) =>
        const Reply(201, {'id': 'l1', 'days': days, 'status': 'pending', 'own_decision': false});

    testWidgets('marks the days and asks only when the person presses the button', (tester) async {
      var asked = false;
      final api = server(asked: null, assistantReads: true, rows: () => [asked ? answer('done') : answer(null)])
        ..on('POST /api/me/leaves', (sent) {
          asked = true;
          return leaveSaved(sent);
        });
      await open(tester, api);
      await openChat(tester);
      final card = part('Prośba o urlop');
      expect(within(card, find.text('10–11 grudnia (2 dni)')), findsOneWidget);
      expect(within(card, find.text('Te dni będą „nie mogę”, a prośbę dostanie kierownik.')), findsOneWidget);
      expect(api.sent('PUT /api/me/calendar'), isEmpty);
      expect(api.sent('POST /api/me/leaves'), isEmpty);

      await tap(tester, within(card, find.text('Poproś o urlop')));
      final marks = api.sent('PUT /api/me/calendar').single.body as Map<String, Object?>;
      expect(marks['company_id'], 'c1');
      expect([for (final day in marks['days'] as List) (day as Map)['date']], days);
      expect((marks['days'] as List).first, containsPair('state', 'cannot'));
      expect(api.sent('POST /api/me/leaves').single.body, {'company_id': 'c1', 'days': days});
      expect(
        within(card, find.text('Gotowe. Ten urlop znajdziesz w „Kiedy mogę”, w części „Twoje urlopy”.')),
        findsOneWidget,
      );
      expect(within(card, find.text('Poproś o urlop')), findsNothing);
      // The days are "nie mogę" already, so the schedule counts them.
      expect(find.textContaining('Kierownik przeczyta tę prośbę sam'), findsNothing);
    });

    testWidgets('only asks when the days are "nie mogę" already', (tester) async {
      final api = server(asked: null, assistantReads: true, rows: () => [answer(null, marked: true)])
        ..on('POST /api/me/leaves', leaveSaved);
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Poproś o urlop'));
      expect(api.sent('PUT /api/me/calendar'), isEmpty);
      expect(api.sent('POST /api/me/leaves'), hasLength(1));
    });

    testWidgets('a leave nobody has to approve says so', (tester) async {
      final api = server(asked: null, assistantReads: true, rows: () => [answer(null, needsApproval: false)]);
      await open(tester, api);
      await openChat(tester);
      final card = part('Prośba o urlop');
      expect(within(card, find.text('Urlop')), findsOneWidget);
      expect(within(card, find.text('Te dni będą „nie mogę”. Nikt nie musi zatwierdzać tego urlopu.')), findsOneWidget);
      expect(within(card, find.text('Zapisz urlop')), findsOneWidget);
    });

    testWidgets('says why the leave was not asked for, and asks nothing after refused marks', (tester) async {
      final api = server(asked: null, assistantReads: true, rows: () => [answer(null)])
        ..on('PUT /api/me/calendar', (_) => const Reply(409, {'detail': 'Grafik na te dni jest już ułożony.'}))
        ..on('POST /api/me/leaves', leaveSaved);
      await open(tester, api);
      await openChat(tester);
      await tap(tester, find.text('Poproś o urlop'));
      expect(find.text('Grafik na te dni jest już ułożony.'), findsOneWidget);
      expect(api.sent('POST /api/me/leaves'), isEmpty);
    });

    for (final (status, words) in [
      (
        'closed',
        'O urlop na te dni już tu nie poprosisz: minęły, kierownik zbiera na nie dyspozycje albo ich grafik jest '
            'ułożony.',
      ),
      ('expired', 'Ta propozycja wygasła po 24 godzinach. Napisz o urlopie jeszcze raz.'),
    ]) {
      testWidgets('shows what became of the leave: $status', (tester) async {
        await open(tester, server(asked: null, assistantReads: true, rows: () => [answer(status)]));
        await openChat(tester);
        expect(find.text(words), findsOneWidget);
        expect(find.text('Poproś o urlop'), findsNothing);
      });
    }

    testWidgets('asks for nothing while the company has no access', (tester) async {
      await open(
        tester,
        server(
          asked: null,
          assistantReads: true,
          readOnly: true,
          rows: () => [
            request(),
            {...answer(null), 'id': 'r2'},
          ],
        ),
      );
      await tap(tester, find.text('Pokaż rozmowę'));
      expect(part('Prośba o urlop'), findsOneWidget);
      expect(find.text('Poproś o urlop'), findsNothing);
      expect(find.textContaining('więc o urlop tu nie poprosisz'), findsOneWidget);
    });
  });

  group('requests that last', () {
    testWidgets('switches a saved request between this month only and lasting', (tester) async {
      final api = server(
        asked: january,
        rows: () => [
          request({'can_last': true, 'lasting': false}),
        ],
      )..on('PATCH /api/me/requests/r1', (sent) => Reply(200, request({'can_last': true, ...sent.body! as Map})));
      await open(tester, api);
      final only = find
          .ancestor(
            of: find.text('Tylko w styczniu'),
            matching: find.byWidgetPredicate((w) => w is Semantics && w.properties.selected != null),
          )
          .first;
      expect(tester.widget<Semantics>(only).properties.selected, isTrue);
      await tap(tester, find.text('Na stałe'));
      expect(body(api, 'PATCH /api/me/requests/r1'), {'lasting': true});
    });

    testWidgets('offers no choice for a request about concrete days', (tester) async {
      await open(
        tester,
        server(
          asked: january,
          rows: () => [
            request({'can_last': false}),
          ],
        ),
      );
      expect(find.text('Asystent zrozumiał: Wolne w piątki, jeśli się da.'), findsOneWidget);
      expect(find.text('Na stałe'), findsNothing);
    });

    testWidgets('lists a lasting request from an earlier month and ends it from this one', (tester) async {
      const carried = {'lasting': true, 'carried_from': '2026-12-01'};
      var rows = <Object?>[request(carried)];
      final api = server(asked: january, rows: () => rows)
        ..on('POST /api/me/requests/r1/end', (_) {
          rows = [
            request({...carried, 'ended': true, 'ended_by': 'employee', 'ends_from': '2027-01-01'}),
          ];
          return Reply(200, rows.first);
        });
      await open(tester, api);
      expect(find.textContaining(RegExp(r'^Na stałe od grudnia\. Asystent zrozumiał')), findsOneWidget);
      // It belongs to December: here it can only be ended, not edited or removed.
      expect(find.text('Zmień'), findsNothing);
      await tap(tester, find.text('Zakończ'));
      expect(find.text('Zakończyć od stycznia?'), findsOneWidget);
      await tap(tester, find.text('Tak, zakończ'));
      expect(find.text('Zakończona: nie obowiązuje od stycznia.'), findsOneWidget);
      expect(body(api, 'POST /api/me/requests/r1/end'), {'company_id': 'c1', 'period_id': 'p1', 'ended': true});
      expect(find.text('Przywróć'), findsOneWidget);
    });

    testWidgets("offers this month's days of a lasting „nie mogę” written earlier", (tester) async {
      // 27.11.2026: "na stałe we wtorki nie mogę od 9 do 11" may last; each month offers its own Tuesdays.
      const rest = [
        {'start': '00:00', 'end': '09:00'},
        {'start': '11:00', 'end': '00:00'},
      ];
      final api = server(
        asked: january,
        rows: () => [
          request({
            'text': 'Na stałe we wtorki nie mogę od 9 do 11.',
            'summary': 'We wtorki „Mogę” tylko do 9:00 i od 11:00.',
            'lasting': true,
            'carried_from': '2026-12-01',
            'cannot_marks': [
              {
                'days': ['2027-01-05', '2027-01-12'],
                'from_time': '09:00',
                'to_time': '11:00',
                'windows': rest,
                'prefer_days': [],
                'whole_day': false,
              },
            ],
          }),
        ],
      );
      await open(tester, api);
      final calendarReads = api.sent('GET /api/me/calendar').length;
      await tap(tester, find.text('Zapisz w kalendarzu'));
      expect(body(api, 'PUT /api/me/calendar'), {
        'company_id': 'c1',
        'days': [
          for (final date in ['2027-01-05', '2027-01-12'])
            {
              'date': date,
              'state': 'neutral',
              'from_time': '00:00',
              'to_time': '09:00',
              'from_time_2': '11:00',
              'to_time_2': '00:00',
              'one_shift': false,
            },
        ],
      });
      // "Kiedy mogę" above reads its calendar again, so the days show the new hours.
      expect(api.sent('GET /api/me/calendar').length, greaterThan(calendarReads));
    });

    testWidgets('offers no days of a lasting „nie mogę” once it is ended', (tester) async {
      await open(
        tester,
        server(
          asked: january,
          rows: () => [
            request({
              'lasting': true,
              'carried_from': '2026-12-01',
              'ended': true,
              'ended_by': 'employee',
              'ends_from': '2027-01-01',
              'cannot_marks': [
                {
                  'days': ['2027-01-05'],
                  'from_time': null,
                  'to_time': null,
                  'windows': [],
                  'prefer_days': [],
                  'whole_day': false,
                },
              ],
            }),
          ],
        ),
      );
      expect(find.text('Zapisz w kalendarzu'), findsNothing);
    });

    testWidgets('does not bring back a request the manager ended', (tester) async {
      await open(
        tester,
        server(
          asked: january,
          rows: () => [
            request({
              'lasting': true,
              'carried_from': '2026-12-01',
              'ended': true,
              'ended_by': 'manager',
              'ends_from': '2027-01-01',
            }),
          ],
        ),
      );
      expect(find.textContaining('Zakończył ją kierownik.'), findsOneWidget);
      expect(find.text('Przywróć'), findsNothing);
    });

    testWidgets("keeps lasting requests from earlier months out of this month's chat", (tester) async {
      await open(
        tester,
        server(
          asked: january,
          assistantReads: true,
          rows: () => [
            request({'id': 'old', 'text': 'Nie z Zuzanną.', 'lasting': true, 'carried_from': '2026-12-01'}),
            request({'id': 'new', 'text': 'Wolę ranne zmiany.'}),
          ],
        ),
      );
      await openChat(tester);
      final chat = part('Twoje prośby o grafiku');
      expect(within(chat, find.text('Wolę ranne zmiany.')), findsOneWidget);
      expect(within(chat, find.text('Nie z Zuzanną.')), findsNothing);
    });
  });

  group('the "Asystent" tab', () {
    List<Map<String, String>> asked(FakeServer api) => [
      for (final sent in api.sent('GET /api/me/requests')) sent.query,
    ];

    Future<void> openApp(WidgetTester tester, FakeServer api) async {
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      await pumpApp(tester, api, stored: {Prefs.sessionKey: 'k'}, clock: () => today);
    }

    testWidgets('opens the conversation of the period the manager asked for', (tester) async {
      final api = server(rows: () => [], assistantReads: true)
        ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()));
      await openApp(tester, api);
      await tap(tester, chatTab('Asystent'));
      expect(field('Twoja wiadomość'), findsOneWidget);
      expect(asked(api), [
        {'company_id': 'c1', 'period_id': 'p1'},
      ]);
      // Written on another screen, a request still says which month it is for.
      expect(find.text('Prośby na grudzień 2026.'), findsOneWidget);
      expect(find.text('Asystent'), findsWidgets);
    });

    testWidgets('talks about the month the server names when no period collects availability', (tester) async {
      final api = server(rows: () => [], asked: null, assistantReads: true, requestMonth: '2027-01-01');
      await openApp(tester, api);
      await tap(tester, chatTab('Asystent'));
      expect(asked(api), [
        {'company_id': 'c1', 'month': '2027-01-01'},
      ]);
      expect(find.text('Prośby na styczeń 2027.'), findsOneWidget);
    });

    testWidgets('on "Kiedy mogę" talks about the month on screen', (tester) async {
      final api = server(rows: () => [], assistantReads: true);
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final container = await pumpApp(tester, api, stored: {Prefs.sessionKey: 'k'}, clock: () => today);
      container.read(routerProvider).go('/kiedy-moge');
      await settle(tester);
      // December (the asked period) first, then January: no period there yet, so the month itself.
      await tap(tester, find.byTooltip('Następny miesiąc'));
      expect(find.text('Styczeń 2027'), findsOneWidget);
      await tap(tester, chatTab('Asystent'));
      expect(find.text('W czym mogę pomóc?'), findsOneWidget);
      expect(find.text('Prośby na styczeń 2027.'), findsOneWidget);
      expect(asked(api).last, {'company_id': 'c1', 'month': '2027-01-01'});

      // Elsewhere the chat goes back to the period the manager asked for.
      await back(tester);
      await tap(tester, chatTab('Mój grafik'));
      await tap(tester, chatTab('Asystent'));
      expect(find.text('Prośby na grudzień 2026.'), findsOneWidget);
    });

    testWidgets('on "Kiedy mogę" opens a closed month to read, like "Pokaż rozmowę"', (tester) async {
      final api = server(asked: {...december, 'editable': false}, rows: () => [request()], assistantReads: true);
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final container = await pumpApp(tester, api, stored: {Prefs.sessionKey: 'k'}, clock: () => today);
      container.read(routerProvider).go('/kiedy-moge');
      await settle(tester);
      expect(find.text('Grudzień 2026'), findsOneWidget);
      await tap(tester, chatTab('Asystent'));
      expect(find.text('Prośby na grudzień 2026.'), findsOneWidget);
      expect(asked(api).last, {'company_id': 'c1', 'period_id': 'p1'});
      expect(find.text('Wolałabym nie pracować w piątki.'), findsOneWidget);
      expect(find.textContaining('Prośby na ten okres są już zamknięte.'), findsOneWidget);
      expect(field('Twoja wiadomość'), findsNothing);
    });

    testWidgets('is called "Prośby" when the assistant is off', (tester) async {
      await openApp(tester, server(rows: () => []));
      expect(chatTab('Prośby'), findsOneWidget);
      expect(chatTab('Asystent'), findsNothing);
    });

    testWidgets('has no tab while the company has no access', (tester) async {
      await openApp(tester, server(rows: () => [], readOnly: true));
      expect(chatTab('Mój grafik'), findsOneWidget);
      expect(chatTab('Asystent'), findsNothing);
      expect(chatTab('Prośby'), findsNothing);
    });

    testWidgets('puts the tabs at the left edge on a phone on its side, and keeps the labels within their tabs', (
      tester,
    ) async {
      tester.platformDispatcher.textScaleFactorTestValue = 1.3;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      double labelSize() => MediaQuery.textScalerOf(tester.element(chatTab('Asystent'))).scale(12);

      // A phone held upright: the bar at the bottom. "Powiadomienia" (in the tests' wide font) does not fit its tab,
      // so the labels do not grow with the text size, and get only a little smaller.
      await openApp(tester, server(rows: () => [], assistantReads: true));
      expect(find.byType(BottomTabs), findsOneWidget);
      expect(labelSize(), inInclusiveRange(12 * 0.85, 12));

      // On its side: the bar at the left edge, so the low screen keeps its height for the content.
      tester.view.physicalSize = const Size(2532, 1170);
      await settle(tester);
      expect(find.byType(BottomTabs), findsNothing);
      expect(find.byType(NavigationRail), findsOneWidget);
      expect(chatTab('Asystent'), findsOneWidget);
    });
  });

  testWidgets('the chat keeps the field and "Wyślij" above the keyboard of a phone on its side', (tester) async {
    await open(tester, server(rows: () => [], assistantReads: true));
    await openChat(tester);
    final message = field('Twoja wiadomość');
    await tester.showKeyboard(message);
    await turnPhone(tester, const Size(844, 390), keyboard: 200);
    expectAboveKeyboard(tester, message);
    await tester.enterText(message, List.filled(6, 'Wolę ranne zmiany').join('\n'));
    await settle(tester);
    expectAboveKeyboard(tester, find.widgetWithText(FilledButton, 'Wyślij'));
  });
}
