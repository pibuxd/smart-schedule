import 'package:flutter/semantics.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/requests/request_status.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/ui/sheet.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import '../manager/manager_helpers.dart';

// What a screen reader says, in the order of its swipes.

List<String> readAloud(WidgetTester tester) => [
  for (final node in tester.semantics.simulatedAccessibilityTraversal())
    if (node.getSemanticsData() case final data when data.label.isNotEmpty) data.label,
];

/// [part] is read in this order, with nothing in between.
Matcher readsInOrder(List<String> part) => predicate<List<String>>((all) {
  final from = all.indexOf(part.first);
  return from >= 0 && all.skip(from).take(part.length).join('|') == part.join('|');
}, 'reads ${part.join(' | ')}');

Map<String, Object?> shift(String id, String date, [Map<String, Object?> over = const {}]) => {
  'id': id,
  'date': date,
  'start_at': '${date}T06:00:00+01:00',
  'end_at': '${date}T14:00:00+01:00',
  'start_time': '06:00',
  'end_time': '14:00',
  'hours': 8,
  'location_name': 'Rynek',
  'position_name': 'Sprzedawca',
  'shift_type_name': 'Ranna',
  'away': false,
  'coworkers': ['Anna Wróbel', 'Marek Zając'],
  'coworker_shifts': [
    for (final name in ['Anna Wróbel', 'Marek Zając'])
      {'name': name, 'position_name': 'Sprzedawca', 'start_time': '06:00', 'end_time': '14:00'},
  ],
  ...over,
};

void main() {
  testWidgets('"Mój grafik" is read shift by shift, each with its whole date', (tester) async {
    final semantics = tester.ensureSemantics();
    tester.view.physicalSize = const Size(390, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson()))
      ..on(
        'GET /api/me/schedule',
        (_) => Reply(
          200,
          scheduleJson(
            shifts: [shift('a1', '2026-12-18'), shift('a2', '2026-12-20')],
            recent: [
              shift('p1', '2026-12-16', {'can_report': true}),
            ],
            months: [
              {'month': '2026-12', 'hours': 172.5, 'unpriced_hours': 0, 'pay': 5175},
            ],
            publishedUntil: '2026-12-31',
          ),
        ),
      );
    final container = await pumpApp(
      tester,
      server,
      stored: {Prefs.sessionKey: 'k'},
      clock: () => DateTime(2026, 12, 17, 9),
    );
    container.read(routerProvider).go('/grafik');
    await settle(tester);
    await tester.tap(find.text('Minione zmiany'));
    await settle(tester);
    final read = readAloud(tester);
    const people = 'Z Tobą: Anna Wróbel, Marek Zając';
    expect(
      read,
      readsInOrder([
        'Najbliższa zmiana\njutro',
        'piątek 18 grudnia',
        '6:00–14:00\nSprzedawca, ranna\nRynek',
        people,
        'Oddaj tę zmianę',
      ]),
    );
    expect(
      read,
      readsInOrder([
        'Kolejne dni',
        'grafik do 31 grudnia',
        // With the shift of 16 December, which is over.
        'Tydzień 14–20 grudnia\n3 zmiany · 24 godz.',
        'sobota 19 grudnia: wolne',
        'niedziela 20 grudnia\n6:00–14:00\nSprzedawca, ranna',
        'Tydzień 21–27 grudnia',
        'poniedziałek 21 grudnia: wolne',
      ]),
    );
    expect(read.where((words) => words.startsWith('Razem')).map((words) => words.replaceAll('\u00a0', ' ')), [
      'Razem w grudniu\n172,5 godz.\nWypłata brutto\n5175,00 zł',
    ]);
    expect(read, readsInOrder(['środa 16 grudnia', '6:00–14:00\nSprzedawca, ranna', 'Inne godziny']));
    semantics.dispose();
  });

  testWidgets('the manager hears a long name before its hours', (tester) async {
    final semantics = tester.ensureSemantics();
    Map<String, Object?> row(String id, String name) => {
      'id': id,
      'version_id': 'v1',
      'shift': {
        'date': '2026-11-21',
        'start_time': '06:00',
        'end_time': '14:00',
        'hours': 8,
        'location_id': 'l1',
        'location_name': 'Rynek',
        'position_name': 'Kelner',
        'shift_type_name': 'Ranna',
      },
      'employee_id': 'e$id',
      'employee_name': name,
      'started': false,
      'offer_id': null,
      'changed_from': null,
      'hours_report': null,
    };
    final server = managerServer()
      ..on(
        'GET /api/locations/l1/handover-shifts',
        (_) => Reply(200, [row('1', 'Magdalena Brzęczyszczykiewicz'), row('2', 'Jan Kos')]),
      );
    final container = await startManager(tester, server);
    expect(
      readAloud(tester),
      readsInOrder([
        'Magdalena Brzęczyszczykiewicz\n6:00–14:00, Kelner',
        'Zmień: Magdalena Brzęczyszczykiewicz, 6:00–14:00',
        'Jan Kos\n6:00–14:00, Kelner',
        'Zmień: Jan Kos, 6:00–14:00',
      ]),
    );
    container.read(routerProvider).go('/kierownik/godziny');
    await settle(tester);
    await tapOn(tester, find.text('Zmień godziny sam'));
    expect(
      readAloud(tester),
      readsInOrder([
        'Magdalena Brzęczyszczykiewicz\n6:00–14:00, Kelner',
        'Zmień godziny: Magdalena Brzęczyszczykiewicz',
        'Jan Kos\n6:00–14:00, Kelner',
        'Zmień godziny: Jan Kos',
      ]),
    );
    semantics.dispose();
  });

  /// Everything that can be tapped, chosen or written in has a name.
  void expectNames(WidgetTester tester) {
    for (final node in tester.semantics.simulatedAccessibilityTraversal()) {
      final data = node.getSemanticsData();
      final flags = data.flagsCollection;
      if (!flags.isButton && !flags.isTextField && !data.hasAction(SemanticsAction.tap)) continue;
      expect(data.label + data.tooltip, isNotEmpty, reason: '$data');
    }
  }

  testWidgets('says which of "Tylko w styczniu" and "Na stałe" is chosen', (tester) async {
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(
      MaterialApp(
        theme: appTheme(),
        home: Material(
          child: LastingChoice(lasting: false, only: 'w styczniu', disabled: false, onChanged: (_) {}),
        ),
      ),
    );
    expect(readAloud(tester), ['Jak długo obowiązuje prośba', 'Tylko w styczniu', 'Na stałe']);
    expectNames(tester);
    expect(tester.getSemantics(find.text('Tylko w styczniu')), isSemantics(isButton: true, isSelected: true));
    expect(tester.getSemantics(find.text('Na stałe')), isSemantics(isButton: true, isSelected: false));
    semantics.dispose();
  });

  testWidgets('the code from the text message has one field, with a name', (tester) async {
    final semantics = tester.ensureSemantics();
    final server = FakeServer()
      ..on('GET /api/me', (_) => const Reply(401))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 60}),
      );
    await pumpApp(tester, server);
    await tester.enterText(find.byType(TextField), '511200002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    expect(readAloud(tester), contains('Kod z SMS-a, 6 cyfr'));
    expectNames(tester);
    semantics.dispose();
  });

  testWidgets('what is behind a sheet says that it closes it', (tester) async {
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(
      MaterialApp(
        locale: const Locale('pl'),
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        supportedLocales: const [Locale('pl')],
        theme: appTheme(),
        home: Builder(
          builder: (context) => TextButton(
            onPressed: () => showAppSheet<void>(context, title: 'Oddaj zmianę', builder: (_) => const Text('Treść')),
            child: const Text('Otwórz'),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Otwórz'));
    await tester.pumpAndSettle();
    expect(readAloud(tester), ['Zamknij', 'Oddaj zmianę', 'Treść', 'Zamknij okno']);
    semantics.dispose();
  });
}
