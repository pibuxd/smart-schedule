import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:material_ui/material_ui.dart';

import 'package:grafikomat/features/availability/availability_bar.dart';
import 'package:grafikomat/features/availability/availability_data.dart';
import 'package:grafikomat/features/schedule/my_schedule_screen.dart';

import '../helpers.dart';

// The website's `AvailabilityScreen.test.tsx`, `AvailabilityCalendar.test.tsx` and `DayHoursSheet.test.tsx`, case by
// case. "Twoje prośby" under the calendar is tested with the chat in `test/requests/requests_test.dart`.

const period = <String, Object?>{
  'id': 'p1',
  'location_name': 'Wieliczka – Rynek',
  'start': '2026-12-01',
  'end': '2026-12-31',
  'status': 'collecting',
  'deadline': '2099-11-24',
  'editable': true,
  'assistant_reads': false,
};

final today = DateTime(2026, 11, 13);

const nightDay = <String, Object?>{
  'date': '2026-12-04',
  'state': 'prefer',
  'from_time': '22:00:00',
  'to_time': '06:00:00',
};

/// The two reads of the screen (the asked period, then one month of the calendar) and every write. The test server
/// answers for December whatever month is asked; enough for one screen.
FakeServer server({
  Map<String, Object?>? asked = period,
  String? submittedAt,
  bool byManager = false,
  List<String> locked = const [],
  List<String> unpublished = const [],
  List<Object?> days = const [nightDay],
  List<String> locationNames = const ['Rynek'],
  bool readOnly = false,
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
      (_) => Reply(200, {'period': asked, 'days': [], 'submitted_at': submittedAt, 'request_month': '2026-11-01'}),
    )
    ..on(
      'GET /api/me/calendar',
      (_) => Reply(200, {
        'start': '2026-12-01',
        'end': '2026-12-31',
        'days': days,
        'locked': locked,
        'unpublished': unpublished,
        'period': asked,
        'submitted_at': submittedAt,
        'submitted_by_manager': byManager,
        'location_names': locationNames,
      }),
    )
    ..on('PUT /api/me/calendar', (_) => const Reply(204))
    ..on(
      'POST /api/me/availability/submit',
      (_) => Reply(200, {
        'period': asked,
        'days': [],
        'submitted_at': '2026-11-13T09:00:00Z',
        'request_month': '2026-11-01',
      }),
    );
}

/// The calendar of whatever month is asked about, with the period [asked] names at that moment.
FakeServer everyMonth(Map<String, Object?> Function() asked) => server()
  ..on(
    'GET /api/me/availability',
    (_) => Reply(200, {'period': asked(), 'days': [], 'submitted_at': null, 'request_month': '2026-11-01'}),
  )
  ..on(
    'GET /api/me/calendar',
    (sent) => Reply(200, {
      'start': sent.query['start'],
      'end': sent.query['end'],
      'days': [],
      'locked': [],
      'unpublished': [],
      'period': asked(),
      'submitted_at': null,
      'location_names': ['Rynek'],
    }),
  );

/// "Kiedy mogę" on a phone-sized screen (the bar of states at the bottom shows its line of help there).
Future<ProviderContainer> open(
  WidgetTester tester,
  FakeServer server, {
  String link = '/kiedy-moge',
  DateTime? now,
  DateTime Function()? clock,
  KeyValueStore? storage,
}) async {
  tester.view.physicalSize = const Size(1170, 2532);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final container = await pumpApp(
    tester,
    server,
    storage: storage,
    stored: {Prefs.sessionKey: 'k'},
    clock: clock ?? () => now ?? today,
  );
  container.read(routerProvider).go(link);
  await settle(tester);
  return container;
}

/// A calendar day by what a screen reader says about it.
Finder day(String label) => find.byWidgetPredicate((w) => w is Semantics && w.properties.label == label);

/// Inside the sheet that slid up (the bar at the bottom has the same three states).
Finder inSheet(Finder finder) => find.descendant(of: find.byType(BottomSheet), matching: finder);

/// One of the three states in the bar at the bottom.
Finder tool(String label) => find.descendant(of: find.byType(BrushPicker), matching: find.text(label));

/// A December day by its number.
Finder cell(int number) => find.byKey(ValueKey('2026-12-${'$number'.padLeft(2, '0')}'));

Offset middle(WidgetTester tester, int number) => tester.getCenter(cell(number));

/// A finger that goes down at the first point and up at the last, in small moves like a real one.
Future<void> slide(WidgetTester tester, List<Offset> points) async {
  final finger = await tester.startGesture(points.first);
  for (var i = 1; i < points.length; i++) {
    for (var step = 1; step <= 5; step++) {
      await finger.moveTo(Offset.lerp(points[i - 1], points[i], step / 5)!);
      await tester.pump(const Duration(milliseconds: 16));
    }
  }
  await finger.up();
  await settle(tester);
}

Future<void> tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pump();
  await tester.tap(finder);
  await settle(tester);
}

/// Picks a time from the "Od"/"Do" list ([which] counts the fields with that label, top first).
Future<void> pickTime(WidgetTester tester, String label, String time, {int which = 0}) async {
  final field = find.ancestor(of: find.text(label), matching: find.byType(DropdownButtonFormField<String>)).at(which);
  final current = tester.widget<DropdownButtonFormField<String>>(field).initialValue!;
  await tap(tester, field);
  // The list opens on the chosen time; earlier times are above it.
  final earlier = time.padLeft(5, '0').compareTo(current) < 0;
  await tester.scrollUntilVisible(find.text(time), earlier ? -150 : 150, scrollable: find.byType(Scrollable).last);
  await tester.ensureVisible(find.text(time).last);
  await tester.pumpAndSettle();
  await tester.tap(find.text(time).last);
  await settle(tester);
}

Finder rich(String text) => find.textContaining(text, findRichText: true);

List<Map<String, Object?>> written(FakeServer server) => [
  for (final sent in server.sent('PUT /api/me/calendar'))
    for (final day in ((sent.body! as Map)['days'] as List)) Map<String, Object?>.from(day as Map),
];

void main() {
  testWidgets('is open for marking ahead when the manager has not asked yet', (tester) async {
    final api = server(asked: null, days: []);
    await open(tester, api);
    // No note: marking days needs no explanation.
    expect(rich('Zaznacz, kiedy możesz pracować'), findsNothing);
    expect(find.text('Listopad 2026'), findsOneWidget);
    expect(find.text('Wybierz i stuknij dni albo przejedź po nich w bok:'), findsOneWidget);
    expect(find.text('Wyślij kierownikowi'), findsNothing);
    await tap(tester, find.byTooltip('Następny miesiąc'));
    expect(find.text('Grudzień 2026'), findsOneWidget);
    final reads = api.sent('GET /api/me/calendar').toList();
    expect(reads, hasLength(2));
    expect(reads.last.query, {'company_id': 'c1', 'start': '2026-12-01', 'end': '2026-12-31'});
  });

  testWidgets('opens on the month a notification links to, but not beyond what the calendar reaches', (tester) async {
    await open(tester, server(), link: '/kiedy-moge?miesiac=2027-01');
    expect(find.text('Styczeń 2027'), findsOneWidget);
    await open(tester, server(), link: '/kiedy-moge?miesiac=2026-01');
    expect(find.text('Grudzień 2026'), findsOneWidget); // the asked period
  });

  testWidgets('opens a later month from a notification when its period is open, even past the usual reach', (
    tester,
  ) async {
    // Tests of PR #82 (26.11.2026): with December still open, a link about March opened December.
    final march = {...period, 'id': 'p3', 'start': '2027-03-01', 'end': '2027-03-31'};
    final api = server()
      ..on('GET /api/me/calendar', (sent) {
        final start = sent.query['start']!;
        final inMarch = start == '2027-03-01';
        return Reply(200, {
          'start': inMarch ? '2027-03-01' : '2026-12-01',
          'end': inMarch ? '2027-03-31' : '2026-12-31',
          'days': [],
          'locked': [],
          'unpublished': [],
          'period': inMarch ? march : (start == '2027-04-01' ? null : period),
          'submitted_at': null,
          'location_names': ['Rynek'],
        });
      });
    await open(tester, api, link: '/kiedy-moge?miesiac=2027-03');
    expect(find.text('Marzec 2027'), findsOneWidget);
    expect(rich('Zaznacz, kiedy możesz pracować w marcu'), findsOneWidget);
    // The last month that can be opened has no arrow to a further one.
    expect(find.byTooltip('Następny miesiąc').hitTestable(), findsNothing);
    expect(find.byTooltip('Poprzedni miesiąc').hitTestable(), findsOneWidget);
    expect(api.sent('GET /api/me/calendar').any((s) => s.query['start'] == '2027-03-01'), isTrue);
    // April has no open period, so its link falls back to the period the manager asked about.
    await open(tester, api, link: '/kiedy-moge?miesiac=2027-04');
    expect(find.text('Grudzień 2026'), findsOneWidget);
  });

  testWidgets('opens on the period the manager asked about and shows the deadline', (tester) async {
    await open(tester, server());
    expect(find.text('Grudzień 2026'), findsOneWidget);
    expect(rich('Zaznacz, kiedy możesz pracować w grudniu, do wtorku 24 listopada.'), findsOneWidget);
    expect(find.text('Wyślij kierownikowi'), findsOneWidget);
  });

  testWidgets('stays on the month being marked when the manager asks about another one', (tester) async {
    var asked = {...period, 'id': 'p2', 'start': '2027-02-01', 'end': '2027-02-28'};
    await open(tester, everyMonth(() => asked));
    expect(find.text('Luty 2027'), findsOneWidget);
    await tap(tester, day('poniedziałek 1 lutego: mogę'));
    // Another location asks about January while the person looks something up in another app.
    asked = {...period, 'start': '2027-01-01', 'end': '2027-01-31'};
    await comeBack(tester);
    expect(find.text('Luty 2027'), findsOneWidget);
    expect(find.text('Styczeń 2027'), findsNothing);
  });

  testWidgets('opens on the month the manager asks about again on another day', (tester) async {
    var now = today;
    final api = everyMonth(() => period);
    await open(tester, api, clock: () => now);
    await tap(tester, find.byTooltip('Następny miesiąc'));
    await comeBack(tester);
    expect(find.text('Styczeń 2027'), findsOneWidget);
    now = today.add(const Duration(days: 1));
    await comeBack(tester);
    expect(find.text('Grudzień 2026'), findsOneWidget);

    // Marks that did not save stay in view until they are saved.
    api.on('PUT /api/me/calendar', (_) => const Reply(503, {}));
    await tap(tester, find.byTooltip('Następny miesiąc'));
    await tap(tester, day('piątek 1 stycznia: mogę'));
    now = today.add(const Duration(days: 2));
    await comeBack(tester);
    expect(find.text('Styczeń 2027'), findsOneWidget);
    expect(find.text('Nie zapisano'), findsOneWidget);
  });

  testWidgets('sends with one tap also while the last day is being saved, and says what the manager has now', (
    tester,
  ) async {
    final api = server();
    final release = Completer<void>();
    api.on('PUT /api/me/calendar', (_) async {
      await release.future;
      return const Reply(204);
    });
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, find.text('Wyślij kierownikowi'));
    // The tap is not lost: it waits for the day, and the button says that it is working.
    expect(find.text('Wysyłam…'), findsOneWidget);
    expect(api.sent('POST /api/me/availability/submit'), isEmpty);
    release.complete();
    await settle(tester);
    expect(api.sent('POST /api/me/availability/submit').single.body, {'company_id': 'c1', 'period_id': 'p1'});
    expect(find.text('Wysłane. Kierownik ma Twoje dyspozycje na grudzień.'), findsOneWidget);
    expect(rich('Wysłane 13 listopada. Do wtorku 24 listopada możesz jeszcze coś zmienić.'), findsOneWidget);
    expect(find.text('Wyślij kierownikowi'), findsNothing);
  });

  testWidgets('forgets "Wyślij kierownikowi" when the last day did not save', (tester) async {
    final api = server();
    final release = Completer<void>();
    api.on('PUT /api/me/calendar', (_) async {
      await release.future;
      return const Reply(403, {'detail': 'x'});
    });
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, find.text('Wyślij kierownikowi'));
    release.complete();
    await settle(tester);
    expect(api.sent('POST /api/me/availability/submit'), isEmpty);
    // One thing to do at a time: first the days.
    expect(find.text('Wyślij kierownikowi'), findsNothing);
    expect(find.text('Zapisz jeszcze raz'), findsOneWidget);
  });

  testWidgets('says that the manager entered the availability, so there is nothing to send', (tester) async {
    await open(tester, server(submittedAt: '2026-11-13T09:00:00Z', byManager: true));
    expect(rich('Kierownik wpisał Twoje dyspozycje 13 listopada. Nie musisz ich wysyłać. Dopóki'), findsOneWidget);
    expect(find.text('Kierownik ma już Twoje dyspozycje na grudzień.'), findsOneWidget);
    expect(rich('Wysłane'), findsNothing);
    expect(find.text('Wyślij kierownikowi'), findsNothing);
  });

  testWidgets('does not let days with an arranged schedule be changed', (tester) async {
    final api = server(locked: ['2026-12-01', '2026-12-02']);
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę, nie da się zmienić'));
    expect(day('wtorek 1 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(api.sent('PUT /api/me/calendar'), isEmpty);
    expect(
      find.text('Dni z cienką ramką są zamknięte: grafik na nie jest opublikowany. Zmianę oddasz w Moim grafiku.'),
      findsOneWidget,
    );
  });

  testWidgets('answers a tap on a closed day: why it is closed and what to do', (tester) async {
    final api = server(locked: ['2026-12-01', '2026-12-02', '2026-12-03'], unpublished: ['2026-12-02'], days: const [])
      ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()));
    await open(tester, api, now: DateTime(2026, 12, 2));
    Finder closed(String name) => day('$name grudnia: mogę, nie da się zmienić');
    await tap(tester, closed('wtorek 1'));
    expect(find.text('Ten dzień już minął, więc go nie zmienisz.'), findsOneWidget);
    await tap(tester, closed('środa 2'));
    expect(find.textContaining('Kierownik układa już grafik na ten dzień.'), findsOneWidget);
    expect(find.textContaining('Ten dzień już minął'), findsNothing);

    // The answer goes away with the next mark.
    await tap(tester, day('piątek 4 grudnia: mogę'));
    expect(find.textContaining('Kierownik układa już grafik'), findsNothing);

    await tap(tester, closed('czwartek 3'));
    expect(find.textContaining('Jeśli masz wtedy zmianę, możesz ją oddać.'), findsOneWidget);
    await tap(tester, find.text('Zobacz „Mój grafik”'));
    ScheduleTab schedule() => tester.widget<ScheduleTab>(find.byType(ScheduleTab));
    expect(schedule().focusDay, '2026-12-03');

    // The same day asked for again is shown again, not the place where the person left the schedule.
    final first = schedule().key;
    await tap(tester, find.text('Kiedy mogę'));
    await tap(tester, closed('czwartek 3'));
    await tap(tester, find.text('Zobacz „Mój grafik”'));
    expect(schedule().focusDay, '2026-12-03');
    expect(schedule().key, isNot(first));
  });

  testWidgets('cannot be changed when the company is read-only, and says so after a tap', (tester) async {
    final api = server(readOnly: true);
    await open(tester, api);
    expect(find.byType(BrushPicker), findsNothing);
    expect(find.textContaining('Firma ma teraz wstrzymany dostęp do aplikacji'), findsOneWidget);
    await tap(tester, day('wtorek 1 grudnia: mogę, nie da się zmienić'));
    expect(find.text('Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz.'), findsOneWidget);
    expect(api.sent('PUT /api/me/calendar'), isEmpty);
  });

  testWidgets('lets a person answer when another location has already arranged every asked day', (tester) async {
    // Otherwise the manager who asks waits for them for good and "Przypomnij" keeps sending reminders.
    final december = [for (var d = 1; d <= 31; d++) '2026-12-${'$d'.padLeft(2, '0')}'];
    final api = server(
      asked: {...period, 'start': '2026-12-28', 'end': '2027-01-03'},
      locked: december,
      locationNames: const ['Rynek', 'Dworcowa'],
    );
    await open(tester, api);
    expect(rich('ale grafik na dni z tego ekranu jest już ułożony. Wyślij odpowiedź bez zaznaczania.'), findsOneWidget);
    expect(rich('Zaznacz, kiedy możesz pracować'), findsNothing);
    expect(find.byType(BrushPicker), findsNothing);
    expect(rich('Wszystko zapisuje się samo'), findsNothing);
    await tap(tester, find.text('Wyślij kierownikowi'));
    expect(api.sent('POST /api/me/availability/submit').single.body, {'company_id': 'c1', 'period_id': 'p1'});
    expect(rich('Wysłane 13 listopada. Grafik na dni z tego ekranu jest już ułożony.'), findsOneWidget);
    expect(rich('Wyślij odpowiedź'), findsNothing);
    expect(rich('możesz jeszcze coś zmienić'), findsNothing);
  });

  testWidgets('starts at the first day of the asked period when the days before it are arranged', (tester) async {
    // Piotr, 30.11.2026: the calendar shows from the moment availability is collected for, else from today.
    final first = [for (var d = 1; d <= 14; d++) '2026-12-${'$d'.padLeft(2, '0')}'];
    await open(tester, server(asked: {...period, 'start': '2026-12-15'}, locked: first));
    expect(find.text('Grudzień 2026'), findsOneWidget);
    expect(day('niedziela 13 grudnia: mogę, nie da się zmienić'), findsNothing);
    expect(day('wtorek 1 grudnia: mogę, nie da się zmienić'), findsNothing);
    // The week of 15 December starts on Monday the 14th, already arranged.
    expect(day('poniedziałek 14 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(day('wtorek 15 grudnia: mogę'), findsOneWidget);
  });

  testWidgets("starts at today's week when nothing is asked for", (tester) async {
    final past = [for (var d = 1; d <= 9; d++) '2026-12-0$d'];
    await open(
      tester,
      server(asked: null, locked: past, days: []),
      now: DateTime(2026, 12, 10),
    );
    expect(find.text('Grudzień 2026'), findsOneWidget);
    expect(day('niedziela 6 grudnia: mogę, nie da się zmienić'), findsNothing);
    expect(day('poniedziałek 7 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(day('czwartek 10 grudnia: mogę'), findsOneWidget);
  });

  testWidgets('says when the locked days are still being arranged, not published', (tester) async {
    // Piotr, 23.11.2026: "Kiedy mogę" said December was arranged while "Mój grafik" showed nothing of it.
    await open(tester, server(locked: ['2026-12-01', '2026-12-02'], unpublished: ['2026-12-01', '2026-12-02']));
    expect(
      find.text(
        'Dni z cienką ramką są zamknięte: grafik na nie jest w przygotowaniu. Zobaczysz go w Moim grafiku, gdy '
        'kierownik go opublikuje.',
      ),
      findsOneWidget,
    );
  });

  testWidgets('says in one sentence when the whole month is closed', (tester) async {
    final december = [for (var d = 1; d <= 31; d++) '2026-12-${'$d'.padLeft(2, '0')}'];
    await open(tester, server(asked: null, locked: december, unpublished: december));
    expect(
      find.textContaining('Grafik na grudzień jest w przygotowaniu, więc tych dni już nie zmienisz.'),
      findsOneWidget,
    );
    expect(find.byType(BrushPicker), findsNothing);
  });

  testWidgets('says that availability is shared when the person works in several locations', (tester) async {
    await open(tester, server(locationNames: ['Rynek', 'Dworcowa']));
    expect(rich('Pracujesz w kilku lokalach (Rynek, Dworcowa). Dyspozycje są wspólne'), findsOneWidget);
  });

  testWidgets('shows states with words for screen readers, including night hours', (tester) async {
    await open(tester, server());
    final night = day('piątek 4 grudnia: chętnie, tylko 22:00–06:00 (do rana)');
    expect(night, findsOneWidget);
    expect(find.descendant(of: night, matching: find.text('22–6')), findsOneWidget);
    expect(day('wtorek 1 grudnia: mogę'), findsOneWidget);
    expect(find.text('Dni z godzinami'), findsOneWidget);
  });

  testWidgets('marks a day with the chosen state and saves it', (tester) async {
    final api = server();
    await open(tester, api);
    await tap(tester, tool('Nie mogę'));
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    expect(day('wtorek 1 grudnia: nie mogę'), findsOneWidget);
    expect(written(api), [
      {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false},
    ]);
    expect(find.text('Zapisane'), findsOneWidget);
    expect(find.text('Cofnij'), findsNothing);
  });

  testWidgets('lets a finger scroll: one that starts up or down marks nothing', (tester) async {
    final api = server();
    await open(tester, api);
    final first = day('wtorek 1 grudnia: mogę');
    final before = tester.getTopLeft(first).dy;
    await slide(tester, [
      middle(tester, 1),
      middle(tester, 1) + const Offset(4, -60),
      middle(tester, 1) + const Offset(100, -90),
    ]);
    expect(tester.getTopLeft(first).dy, lessThan(before - 40));
    expect(api.sent('PUT /api/me/calendar'), isEmpty);
    expect(first, findsOneWidget);
  });

  testWidgets('marks every day a finger slides across sideways, in one save, also in other weeks', (tester) async {
    final api = server(locked: ['2026-12-03']);
    await open(tester, api);
    final top = tester.getTopLeft(cell(1)).dy;
    // A thumb moves in an arc: halfway it is already over the week below.
    final arc = Offset(middle(tester, 4).dx, middle(tester, 11).dy - 20);
    await slide(tester, [middle(tester, 1), arc, middle(tester, 5), middle(tester, 12), middle(tester, 11)]);
    expect(tester.getTopLeft(cell(1)).dy, top);
    expect(api.sent('PUT /api/me/calendar'), hasLength(1));
    expect(
      [for (final day in written(api)) (day as Map)['date']],
      [
        for (final n in ['01', '02', '04', '05', '12', '11']) '2026-12-$n',
      ],
    );
    expect(day('sobota 12 grudnia: nie mogę'), findsOneWidget);
    expect(day('czwartek 3 grudnia: mogę, nie da się zmienić'), findsOneWidget);
  });

  testWidgets('puts hours chosen once on every day of a stroke, then opens a day that already has them', (
    tester,
  ) async {
    final api = server();
    await open(tester, api);
    await tap(tester, tool('Godziny'));
    // Always hours, so neither "Nie mogę" (a whole day) nor "Cały dzień".
    expect(inSheet(find.text('Nie mogę')), findsNothing);
    expect(find.text('Cały dzień'), findsNothing);
    await pickTime(tester, 'Od', '5:00');
    await pickTime(tester, 'Do', '14:00');
    expect(find.text('Zmiany spoza godzin 5:00–14:00 w te dni nie dostaniesz.'), findsOneWidget);
    await tap(tester, find.text('Wybierz dni'));
    expect(find.text('Mogę 5–14: przejedź w bok po dniach'), findsOneWidget);
    expect(api.sent('PUT /api/me/calendar'), isEmpty);

    await slide(tester, [middle(tester, 7), middle(tester, 11)]);
    expect(written(api), [
      for (final n in ['07', '08', '09', '10', '11'])
        {'date': '2026-12-$n', 'state': 'neutral', 'from_time': '05:00', 'to_time': '14:00', 'one_shift': false},
    ]);
    // Six days with hours now: the list under the calendar folds.
    expect(find.text('Dni z godzinami (6)'), findsOneWidget);
    expect(find.text('Zmień'), findsNothing);

    await tap(tester, day('wtorek 8 grudnia: mogę, tylko 05:00–14:00'));
    expect(inSheet(find.text('wtorek 8 grudnia')), findsOneWidget);
  });

  testWidgets('keeps the chosen hours in the next month and offers them again after another state', (tester) async {
    await open(tester, everyMonth(() => period));
    await tap(tester, tool('Godziny'));
    await pickTime(tester, 'Od', '5:00');
    await tap(tester, inSheet(find.text('Chętnie')));
    await tap(tester, find.text('Wybierz dni'));
    await tap(tester, find.byTooltip('Następny miesiąc'));
    expect(find.text('Styczeń 2027'), findsOneWidget);
    expect(find.text('Chętnie 5–22: przejedź w bok po dniach'), findsOneWidget);
    await tap(tester, tool('Nie mogę'));
    expect(find.text('Wybierz i stuknij dni albo przejedź po nich w bok:'), findsOneWidget);
    await tap(tester, tool('Godziny'));
    expect(inSheet(find.text('5:00')), findsOneWidget);
  });

  testWidgets('finishes a delayed write before sending the next choice for the same day', (tester) async {
    final api = server();
    final release = Completer<void>();
    var writes = 0;
    api.on('PUT /api/me/calendar', (_) async {
      if (++writes == 1) await release.future;
      return const Reply(204);
    });
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    expect(writes, 1);
    expect(find.text('Zapisuję…'), findsOneWidget);
    await tap(tester, tool('Chętnie'));
    await tap(tester, day('wtorek 1 grudnia: nie mogę'));
    expect(writes, 1); // the second waits for the first
    release.complete();
    await settle(tester);
    expect(find.text('Zapisane'), findsOneWidget);
    expect([for (final day in written(api)) day['state']], ['cannot', 'prefer']);
  });

  testWidgets('keeps a failed mark on screen and saves it again', (tester) async {
    final api = server();
    var fail = true;
    api.on('PUT /api/me/calendar', (_) => fail ? const Reply(503, {'detail': 'x'}) : const Reply(204));
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    expect(find.text('Nie zapisano'), findsOneWidget);
    expect(day('wtorek 1 grudnia: nie mogę'), findsOneWidget);
    fail = false;
    await tap(tester, find.text('Zapisz jeszcze raz'));
    expect(find.text('Zapisane'), findsOneWidget);
    expect(written(api).last, {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false});
  });

  testWidgets('restores only the final failed mark after the process is recreated', (tester) async {
    final store = MemoryStore({Prefs.sessionKey: 'k'});
    final offline = server()..on('PUT /api/me/calendar', (_) => const Reply(503, {}));
    await open(tester, offline, storage: store);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, tool('Chętnie'));
    await tap(tester, day('wtorek 1 grudnia: nie mogę'));
    expect(find.text('Nie zapisano'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
    final online = server();
    await open(tester, online, storage: store);
    expect(written(online), [
      {'date': '2026-12-01', 'state': 'prefer', 'one_shift': false},
    ]);
    expect(day('wtorek 1 grudnia: chętnie'), findsOneWidget);
    expect(store.values.keys.where((key) => key.startsWith('grafikomat.pending-days.')), isEmpty);
  });

  testWidgets('lets go of a mark on a day the manager arranged meanwhile', (tester) async {
    const refusal = 'Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi.';
    final locked = <String>[];
    final api = server(days: const [], locked: locked);
    api.on('PUT /api/me/calendar', (_) {
      locked.add('2026-12-01');
      return const Reply(409, {'detail': refusal});
    });
    final store = MemoryStore({Prefs.sessionKey: 'k'});
    await open(tester, api, storage: store);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    expect(find.text('Nie zapisano'), findsOneWidget);
    expect(find.text(refusal), findsOneWidget);
    expect(find.text('Zapisz jeszcze raz'), findsNothing);
    expect(day('wtorek 1 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(store.values.keys.where((key) => key.startsWith('grafikomat.pending-days.')), isEmpty);

    // The next mark is saved and the message goes away.
    api.on('PUT /api/me/calendar', (_) => const Reply(204));
    await tap(tester, day('środa 2 grudnia: mogę'));
    expect(find.text('Zapisane'), findsOneWidget);
    expect(find.text(refusal), findsNothing);
  });

  testWidgets('saves the rest when some of the marks kept on the phone are on days closed since then', (tester) async {
    final store = MemoryStore({Prefs.sessionKey: 'k'});
    final offline = server(days: const [])..on('PUT /api/me/calendar', (_) => const Reply(503, {}));
    await open(tester, offline, storage: store);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, day('środa 2 grudnia: mogę'));
    await tester.pumpWidget(const SizedBox());

    final online = server(days: const [], locked: const ['2026-12-01']);
    await open(tester, online, storage: store);
    expect(written(online), [
      {'date': '2026-12-02', 'state': 'cannot', 'one_shift': false},
    ]);
    expect(day('wtorek 1 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(day('środa 2 grudnia: nie mogę'), findsOneWidget);
    expect(find.textContaining('Grafik na te dni jest już ułożony'), findsOneWidget);
    expect(store.values.keys.where((key) => key.startsWith('grafikomat.pending-days.')), isEmpty);
  });

  testWidgets('refreshes other days and the deadline on resume while retrying the pending day', (tester) async {
    final asked = Map.of(period);
    final days = <Object?>[];
    final api = server(asked: asked, days: days);
    var fail = true;
    api.on('PUT /api/me/calendar', (_) => fail ? const Reply(503, {'detail': 'x'}) : const Reply(204));
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    expect(find.text('Nie zapisano'), findsOneWidget);

    final reads = api.sent('GET /api/me/availability').length;
    final calendars = api.sent('GET /api/me/calendar').length;
    asked['deadline'] = '2099-11-25';
    days.add({'date': '2026-12-02', 'state': 'cannot'});
    fail = false;
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
    await tester.pump();
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.hidden);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await settle(tester);
    expect(api.sent('GET /api/me/availability').length, greaterThan(reads));
    expect(api.sent('GET /api/me/calendar').length, greaterThan(calendars));
    expect(find.textContaining('25 listopada', findRichText: true), findsOneWidget);
    expect(day('środa 2 grudnia: nie mogę'), findsOneWidget);
    expect(day('wtorek 1 grudnia: nie mogę'), findsOneWidget);
    expect(find.text('Zapisane'), findsOneWidget);
    expect(written(api).last, {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false});
  });

  testWidgets('says why pulling down does not refresh while a mark is unsaved', (tester) async {
    final api = server();
    var fail = true;
    api.on('PUT /api/me/calendar', (_) => fail ? const Reply(503, {'detail': 'x'}) : const Reply(204));
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    final reads = api.sent('GET /api/me/calendar').length;
    final list = find.descendant(of: find.byType(RefreshIndicator), matching: find.byType(Scrollable)).first;
    await tester.drag(list, const Offset(0, 3000)); // back to the top
    await settle(tester);
    await tester.fling(list, const Offset(0, 400), 1000);
    await settle(tester);
    expect(find.text('Masz niezapisane zmiany. Zapisz je, zanim odświeżysz.'), findsOneWidget);
    expect(api.sent('GET /api/me/calendar').length, reads);
    expect(day('wtorek 1 grudnia: nie mogę'), findsOneWidget);
    fail = false;
    await tap(tester, find.widgetWithText(SnackBarAction, 'Zapisz jeszcze raz'));
    expect(find.text('Zapisane'), findsOneWidget);
  });

  testWidgets('asks before another month drops marks that did not save', (tester) async {
    final api = server();
    var fail = true;
    api.on('PUT /api/me/calendar', (_) => fail ? const Reply(503, {'detail': 'x'}) : const Reply(204));
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    expect(find.text('Nie zapisano'), findsOneWidget);

    await tap(tester, find.byTooltip('Następny miesiąc'));
    expect(find.text('Zmiany się nie zapisały'), findsOneWidget);
    fail = false;
    await tap(tester, inSheet(find.text('Zapisz jeszcze raz')));
    expect(find.text('Grudzień 2026'), findsOneWidget);
    expect(find.text('Zapisane'), findsOneWidget);
    expect(written(api).last, {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false});

    fail = true;
    await tap(tester, day('środa 2 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30));
    await settle(tester);
    await tap(tester, find.byTooltip('Następny miesiąc'));
    await tap(tester, inSheet(find.text('Zmień miesiąc bez zapisu')));
    expect(find.text('Styczeń 2027'), findsOneWidget);
    expect(find.text('Zapisane'), findsOneWidget);
  });

  testWidgets('asks once about marks that did not save, however often the arrow was tapped meanwhile', (tester) async {
    final answer = Completer<Reply>();
    final api = server()..on('PUT /api/me/calendar', (_) => answer.future);
    await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 2));
    for (var i = 0; i < 3; i++) {
      await tap(tester, find.byTooltip('Następny miesiąc'));
    }
    api.on('PUT /api/me/calendar', (_) => const Reply(503, {'detail': 'x'}));
    answer.complete(const Reply(503, {'detail': 'x'}));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    expect(find.text('Zmiany się nie zapisały', skipOffstage: false), findsOneWidget);
    await tap(tester, inSheet(find.text('Zmień miesiąc bez zapisu')));
    expect(find.text('Styczeń 2027'), findsOneWidget);
  });

  testWidgets('keeps a mark that did not save when the calendar is read again', (tester) async {
    final api = server();
    var fail = true;
    api.on('PUT /api/me/calendar', (_) => fail ? const Reply(503, {'detail': 'x'}) : const Reply(204));
    final container = await open(tester, api);
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tester.pump(const Duration(seconds: 30)); // the app's own retries
    await settle(tester);
    expect(find.text('Nie zapisano'), findsOneWidget);

    // Meanwhile a day is marked from "Twoje prośby", which reads the calendar again.
    api.on(
      'GET /api/me/calendar',
      (_) => const Reply(200, {
        'start': '2026-12-01',
        'end': '2026-12-31',
        'days': [
          {'date': '2026-12-02', 'state': 'cannot'},
        ],
        'locked': [],
        'unpublished': [],
        'period': period,
        'submitted_at': null,
        'location_names': ['Rynek'],
      }),
    );
    container.invalidate(myCalendarProvider);
    await settle(tester);
    expect(day('środa 2 grudnia: nie mogę'), findsOneWidget);
    expect(day('wtorek 1 grudnia: nie mogę'), findsOneWidget);
    expect(find.text('Nie zapisano'), findsOneWidget);
    fail = false;
    await tap(tester, find.text('Zapisz jeszcze raz'));
    expect(find.text('Zapisane'), findsOneWidget);
    expect(written(api).last, {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false});
  });

  testWidgets('opens the calendar when the unsent marks on the phone cannot be read', (tester) async {
    const key = 'grafikomat.pending-days.u1.c1.2026-12';
    for (final damaged in ['[{"date":', '{"date": "2026-12-01"}', '[{"day": 1}]']) {
      final store = MemoryStore({Prefs.sessionKey: 'k', key: damaged});
      await open(tester, server(), storage: store);
      expect(day('wtorek 1 grudnia: mogę'), findsOneWidget, reason: damaged);
      expect(store.values[key], isNull);
      await tester.pumpWidget(const SizedBox());
    }
  });

  testWidgets('warns plainly that "chętnie" with hours blocks other shifts that day', (tester) async {
    await open(tester, server());
    await tap(tester, tool('Mogę'));
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, inSheet(find.text('Chętnie')));
    await tap(tester, find.text('Mogę tylko w tych godzinach'));
    expect(find.text('Zmiany spoza godzin 14:00–22:00 tego dnia nie dostaniesz.'), findsOneWidget);
  });

  testWidgets('keeps "nie mogę" for the whole day and points to "mogę" for part of a day', (tester) async {
    final api = server();
    await open(tester, api);
    await tap(tester, tool('Mogę'));
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, find.text('Mogę tylko w tych godzinach'));
    await tap(tester, inSheet(find.text('Nie mogę')));
    expect(find.textContaining('w tych godzinach'), findsNothing);
    expect(find.textContaining('Możesz w części dnia? Wybierz „Mogę” i godziny'), findsOneWidget);
    await tap(tester, find.text('Zapisz ten dzień'));
    expect(written(api), [
      {'date': '2026-12-01', 'state': 'cannot', 'one_shift': false},
    ]);
  });

  testWidgets('saves two windows in a day with "albo" (only one shift)', (tester) async {
    final api = server();
    await open(tester, api);
    await tap(tester, tool('Mogę'));
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, find.text('Mogę tylko w tych godzinach'));
    await pickTime(tester, 'Od', '6:00');
    await pickTime(tester, 'Do', '10:00');
    await tap(tester, find.text('Dodaj drugi przedział'));
    await pickTime(tester, 'Od', '16:00', which: 1);
    await tap(tester, find.text('Albo: tylko jedna zmiana'));
    expect(find.text('Zmiany spoza godzin 6:00–10:00 i 16:00–22:00 tego dnia nie dostaniesz.'), findsOneWidget);
    await tap(tester, find.text('Zapisz ten dzień'));
    expect(written(api), [
      {
        'date': '2026-12-01',
        'state': 'neutral',
        'from_time': '06:00',
        'to_time': '10:00',
        'from_time_2': '16:00',
        'to_time_2': '22:00',
        'one_shift': true,
      },
    ]);
    expect(day('wtorek 1 grudnia: mogę, tylko 06:00–10:00 albo 16:00–22:00 (jedna zmiana)'), findsOneWidget);
  });

  testWidgets('asks again about a long night, which is more likely swapped hours', (tester) async {
    await open(tester, server());
    await tap(tester, tool('Mogę'));
    await tap(tester, day('wtorek 1 grudnia: mogę'));
    await tap(tester, find.text('Mogę tylko w tych godzinach'));
    await pickTime(tester, 'Od', '20:00');
    await pickTime(tester, 'Do', '16:00');
    expect(find.textContaining('To 20 godz.: od 20:00 do 16:00 następnego dnia'), findsOneWidget);
    await pickTime(tester, 'Do', '8:30');
    expect(find.textContaining('To 12,5 godz.: od 20:00 do 8:30 następnego dnia'), findsOneWidget);
    await pickTime(tester, 'Do', '16:00');
    await tap(tester, find.text('Zamień: od 16:00 do 20:00'));
    expect(find.textContaining('następnego dnia. Może godziny są zamienione?'), findsNothing);
    expect(find.text('Zapisz ten dzień'), findsOneWidget);
  });

  testWidgets('opens a day with its hours when it is tapped with the state it already has', (tester) async {
    await open(tester, server());
    await tap(tester, tool('Chętnie'));
    await tap(tester, day('piątek 4 grudnia: chętnie, tylko 22:00–06:00 (do rana)'));
    expect(inSheet(find.text('piątek 4 grudnia')), findsOneWidget);
    expect(inSheet(find.text('22:00')), findsOneWidget);
    expect(inSheet(find.text('6:00')), findsOneWidget);
  });

  testWidgets('shows saved hours between the half hours as they are', (tester) async {
    // Tests of PR #82 (26.11.2026): "nie mogę 9:15–11:45" saved windows the lists could not show, so they read 0:00.
    final rest = {
      'date': '2026-12-07',
      'state': 'neutral',
      'from_time': '00:00:00',
      'to_time': '09:15:00',
      'from_time_2': '11:45:00',
      'to_time_2': '00:00:00',
    };
    await open(tester, server(days: [rest]));
    await tap(tester, find.text('Zmień'));
    expect(inSheet(find.text('9:15')), findsOneWidget);
    expect(inSheet(find.text('11:45')), findsOneWidget);
  });

  testWidgets('opens hours saved without a start as starting at midnight', (tester) async {
    await open(
      tester,
      server(
        days: [
          {'date': '2026-12-07', 'state': 'neutral', 'to_time': '15:00:00'},
        ],
      ),
    );
    expect(find.text('mogę, tylko do 15:00'), findsOneWidget);
    await tap(tester, find.text('Zmień'));
    expect(inSheet(find.text('0:00')), findsOneWidget);
    expect(find.text('Zmiany spoza godzin 0:00–15:00 tego dnia nie dostaniesz.'), findsOneWidget);
  });

  testWidgets('cannot be changed when the company is read-only', (tester) async {
    await open(tester, server(readOnly: true));
    expect(rich('wstrzymany dostęp'), findsOneWidget);
    expect(day('wtorek 1 grudnia: mogę, nie da się zmienić'), findsOneWidget);
    expect(find.text('Wybierz i stuknij dni albo przejedź po nich w bok:'), findsNothing);
    expect(find.text('Wyślij kierownikowi'), findsNothing);
  });
}
