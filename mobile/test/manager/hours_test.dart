import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/manager/hours_screen.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'manager_helpers.dart';

// The website's `HoursScreen.test.tsx`, case by case; the month's table is a list of rows on a phone.

Map<String, Object?> change([Map<String, Object?> over = const {}]) => {
  'id': 'h1',
  'status': 'pending',
  'employee_id': 'e1',
  'employee_name': 'Anna Wróbel',
  'location_id': 'l1',
  'location_name': 'Rynek',
  'position_name': 'Sprzedawca',
  'date': '2026-11-20',
  'planned_start_time': '06:00',
  'planned_end_time': '14:00',
  'planned_hours': 8,
  'start_time': '06:00',
  'end_time': '15:30',
  'hours': 9.5,
  'difference_minutes': 90,
  'reason': 'Inwentaryzacja',
  'by_manager': false,
  'created_at': '2026-11-20T15:00:00Z',
  'decided_at': null,
  'decided_by_name': '',
  'assignment_id': 'as1',
  ...over,
};

Map<String, Object?> row([Map<String, Object?> over = const {}]) => {
  'employee_id': 'e1',
  'name': 'Anna Wróbel',
  'home_location_name': 'Rynek',
  'shifts': 10,
  'total': 81.5,
  'longer': 1.5,
  'shorter': 0,
  'by_location': [
    {'location_id': 'l1', 'hours': 81.5},
  ],
  'elsewhere': false,
  ...over,
};

final handoverShift = {
  'id': 'as1',
  'version_id': 'v1',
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
  'employee_id': 'e1',
  'employee_name': 'Anna Wróbel',
  'started': true,
  'offer_id': null,
  'changed_from': null,
  'hours_report': null,
};

FakeServer api({
  List<Map<String, Object?>>? pending,
  List<Map<String, Object?>> recent = const [],
  List<Map<String, Object?>>? rows,
  num? pay,
  String month = '2026-11',
  List<Map<String, Object?>> weeks = const [],
  bool readOnly = false,
  List<String> problems = const [],
  Map<String, Object?>? published,
}) {
  final waiting = pending ?? [change()];
  return managerServer(readOnly: readOnly)
    ..on(
      'GET /api/manager/hours-changes',
      (_) => Reply(200, {'pending': waiting, 'recent': recent, 'waiting': waiting.length}),
    )
    ..on('POST /api/hours-changes/h1/approve', (_) => Reply(200, change({'status': 'approved'})))
    ..on('POST /api/hours-changes/h1/reject', (_) => Reply(200, change({'status': 'rejected'})))
    ..on(
      'POST /api/assignments/as1/hours',
      (_) => const Reply(200, {
        'assignment_id': 'as1',
        'start_time': '06:00',
        'end_time': '12:00',
        'changed_from': null,
        'planned_start_time': '06:00',
        'planned_end_time': '12:00',
      }),
    )
    ..on('POST /api/assignments/as1/hours/check', (_) => Reply(200, {'problems': problems}))
    ..on(
      'GET /api/reports/hours',
      (_) => Reply(200, hoursReport(rows: rows ?? [row()], pay: pay, month: month, weeks: weeks)),
    )
    ..on('GET /api/locations/l1/handover-shifts', (_) => Reply(200, [published ?? handoverShift]));
}

Future<void> show(WidgetTester tester, FakeServer server) =>
    startManager(tester, server, at: '/kierownik/godziny', now: DateTime(2026, 11, 21, 12));

/// The row of one person in the hours of the month.
Finder card(String name) => find.ancestor(of: find.text(name), matching: find.byType(Padding)).first;

ButtonStyleButton buttonFor(WidgetTester tester, String label) => tester.widget<ButtonStyleButton>(
  find.ancestor(of: find.bySemanticsLabel(label), matching: find.bySubtype<ButtonStyleButton>()).first,
);

void main() {
  testWidgets('resuming refreshes the displayed payroll month and passes its scope to Safari', (tester) async {
    final server = api();
    final phone = FakePhone();
    await startManager(tester, server, at: '/kierownik/godziny', now: DateTime(2026, 11, 21), phone: phone);
    await tapOn(tester, find.byTooltip('Poprzedni miesiąc'));
    final calls = server.sent('GET /api/reports/hours');
    expect(calls.last.query['month'], '2026-10');
    final before = calls.length;
    await comeBack(tester);
    expect(calls.length, greaterThan(before));
    expect(calls.last.query['month'], '2026-10');
    final afterResume = calls.length;
    phone.receive();
    await settle(tester);
    expect(calls.length, greaterThan(afterResume));
    expect(calls.last.query['month'], '2026-10');
    await tapOn(tester, find.text('Otwórz „Godziny” na stronie'));
    final url = Uri.parse(phone.calls.lastWhere((call) => call.startsWith('openWebsite ')).substring(12));
    expect(url.path, '/kierownik/godziny');
    expect(url.queryParameters, {'firma': 'c1', 'miesiac': '2026-10'});
  });
  testWidgets('lists a waiting report with its reason and approves it', (tester) async {
    final server = api();
    await show(tester, server);
    expect(find.text('6:00–15:30 zamiast 6:00–14:00: nadgodziny: +1 h 30 min', findRichText: true), findsOneWidget);
    expect(find.text('Powód: Inwentaryzacja'), findsOneWidget);
    await tapOn(tester, find.bySemanticsLabel('Zatwierdź: Anna Wróbel'));
    expect(server.sent('POST /api/hours-changes/h1/approve').single.body, {'force': false});
    expect(server.sent('POST /api/assignments/as1/hours/check').single.body, {
      'start_time': '06:00',
      'end_time': '15:30',
    });
  });

  testWidgets('names what the reported hours break and approves them only after "Zatwierdź mimo to"', (tester) async {
    const problem = 'Anna Wróbel ma za mało odpoczynku.';
    final server = api(problems: [problem]);
    await show(tester, server);
    await tapOn(tester, find.bySemanticsLabel('Zatwierdź: Anna Wróbel'));
    expect(find.text('Zatwierdzić mimo to?'), findsOneWidget);
    expect(find.text(problem), findsOneWidget);
    await tapOn(tester, find.text('Anuluj'));
    expect(find.text(problem), findsNothing);
    await tapOn(tester, find.bySemanticsLabel('Zatwierdź: Anna Wróbel'));
    expect(server.sent('POST /api/hours-changes/h1/approve'), isEmpty);
    await tapOn(tester, find.text('Zatwierdź mimo to'));
    expect(server.sent('POST /api/hours-changes/h1/approve').single.body, {'force': true});
  });

  testWidgets('tells a changed plan from overtime among the decisions', (tester) async {
    final plan = change({
      'id': 'h0',
      'status': 'approved',
      'by_manager': true,
      'in_advance': true,
      'decided_by_name': 'Menedżer',
      'start_time': '11:00',
      'end_time': '18:00',
      'difference_minutes': 0,
    });
    await show(tester, api(pending: [], recent: [plan]));
    await tapOn(tester, find.textContaining('Ostatnie decyzje', findRichText: true));
    expect(find.textContaining('11:00–18:00 zamiast 6:00–14:00', findRichText: true), findsOneWidget);
    expect(find.textContaining('tyle samo', findRichText: true), findsNothing);
  });

  testWidgets('rejects a report, and shows decisions in a fold', (tester) async {
    final server = api(
      recent: [
        change({'id': 'h0', 'status': 'rejected', 'decided_by_name': 'Menedżer', 'date': '2026-11-18'}),
      ],
    );
    await show(tester, server);
    await tapOn(tester, find.bySemanticsLabel('Odrzuć: Anna Wróbel'));
    expect(server.sent('POST /api/hours-changes/h1/reject'), hasLength(1));
    expect(find.text('Odrzucone (Menedżer)'), findsNothing);
    await tapOn(tester, find.textContaining('Ostatnie decyzje', findRichText: true));
    expect(find.text('Odrzucone (Menedżer)'), findsOneWidget);
  });

  testWidgets('says that someone else has decided about the hours meanwhile', (tester) async {
    final server = api();
    await show(tester, server);
    server
      ..on(
        'POST /api/hours-changes/h1/reject',
        (_) => const Reply(409, {'detail': 'To zgłoszenie jest już rozpatrzone.'}),
      )
      ..on('GET /api/manager/hours-changes', (_) => const Reply(200, {'pending': [], 'recent': [], 'waiting': 0}));
    await tapOn(tester, find.bySemanticsLabel('Odrzuć: Anna Wróbel'));
    expect(find.bySemanticsLabel('Odrzuć: Anna Wróbel'), findsNothing);
    // The card is gone; without a word it would look as if the tap had turned the hours down.
    expect(find.text('To zgłoszenie jest już rozpatrzone.'), findsOneWidget);
  });

  testWidgets('says when nobody waits and shows overtime only when there is some', (tester) async {
    await show(tester, api(pending: []));
    expect(find.text('Nikt nie czeka na decyzję o godzinach.'), findsOneWidget);
    expect(find.text('nadgodziny +1,5 h'), findsOneWidget);
    expect(find.textContaining('nie nadgodziny z Kodeksu pracy'), findsOneWidget);
  });

  testWidgets('keeps the list short without other hours', (tester) async {
    await show(
      tester,
      api(
        pending: [],
        rows: [
          row({'longer': 0, 'shorter': 0}),
        ],
      ),
    );
    expect(find.text('81,5 h'), findsNWidgets(2)); // the person and "Razem"
    expect(find.textContaining('nadgodziny +'), findsNothing);
    expect(find.textContaining('Kodeksu pracy'), findsNothing);
  });

  testWidgets('shows the pay per person and in total once there are rates', (tester) async {
    await show(
      tester,
      api(
        pending: [],
        rows: [
          row({'longer': 0, 'pay': 2559.1, 'unpriced_hours': 0}),
          row({
            'employee_id': 'e2',
            'name': 'Ewa Nowak',
            'longer': 0,
            'pay': 120,
            'unpriced_hours': 16,
            'total': 20,
            'elsewhere': true,
          }),
        ],
        pay: 2679.1,
      ),
    );
    expect(find.text('Wypłata brutto: 2559,10 zł'), findsOneWidget);
    expect(find.text('Wypłata brutto: 120,00 zł'), findsOneWidget);
    expect(find.text('16 h bez stawki'), findsOneWidget);
    // Next to the amount: the other locations are missing (only for Ewa).
    expect(find.text('bez innych lokali'), findsOneWidget);
    expect(find.text('Wypłata brutto: 2679,10 zł'), findsOneWidget);
    expect(find.text('w tym dodatki 36,00 zł'), findsOneWidget);
    expect(find.textContaining('Miesiąc jeszcze trwa'), findsOneWidget);
    expect(find.textContaining('szacunek'), findsNothing);
    expect(find.textContaining('Wpisz stawki'), findsNothing);
  });

  testWidgets('switches between the whole month and every week apart, also after the month is changed', (tester) async {
    await show(
      tester,
      api(
        pending: [],
        rows: [
          row({
            'longer': 0,
            'pay': 2559.1,
            'by_week': [0, 33.5, 48, 0, 0, 0],
          }),
          row({
            'employee_id': 'e2',
            'name': 'Ewa Nowak',
            'longer': 0,
            'total': 20,
            'by_week': [0, 20, 0, 0, 0, 0],
            'elsewhere': true,
          }),
        ],
        pay: 2559.1,
        weeks: [
          {'start': '2026-11-01', 'end': '2026-11-01', 'hours': 0},
          {'start': '2026-11-02', 'end': '2026-11-08', 'hours': 53.5},
          {'start': '2026-11-09', 'end': '2026-11-15', 'hours': 48},
          {'start': '2026-11-16', 'end': '2026-11-22', 'hours': 0},
          {'start': '2026-11-23', 'end': '2026-11-29', 'hours': 0},
          {'start': '2026-11-30', 'end': '2026-11-30', 'hours': 0},
        ],
      ),
    );
    expect(find.textContaining('Wypłata brutto: 2559,10'), findsNWidgets(2));
    await tapOn(tester, find.text('Tygodnie'));
    Finder inCard(String name, String text) => find.descendant(of: card(name), matching: find.text(text));
    expect(inCard('Anna Wróbel', '2–8.11'), findsOneWidget);
    expect(inCard('Anna Wróbel', '33,5 h'), findsOneWidget);
    expect(inCard('Anna Wróbel', '81,5 h'), findsOneWidget);
    expect(inCard('Anna Wróbel', '–'), findsNWidgets(4));
    expect(
      inCard('Ewa Nowak', 'Pracuje też w lokalach, których nie prowadzisz, więc suma jest niepełna.'),
      findsOneWidget,
    );
    expect(inCard('Razem', '53,5 h'), findsOneWidget);
    expect(inCard('Razem', '101,5 h'), findsOneWidget);
    expect(find.text('Tydzień na przełomie miesięcy ma tu tylko dni z tego miesiąca.'), findsOneWidget);
    expect(find.textContaining('Wypłata brutto'), findsNothing);
    await tapOn(tester, find.byTooltip('Poprzedni miesiąc'));
    expect(inCard('Razem', '53,5 h'), findsOneWidget);
    await tapOn(tester, find.text('Cały miesiąc'));
    expect(find.text('53,5 h'), findsNothing);
    expect(find.textContaining('Wypłata brutto: 2559,10'), findsNWidgets(2));
  });

  testWidgets('says nothing about shifts ahead in a month that has ended', (tester) async {
    await show(
      tester,
      api(
        pending: [],
        rows: [
          row({'longer': 0, 'pay': 2559.1}),
        ],
        pay: 2559.1,
        month: '2026-10',
      ),
    );
    expect(find.text('Wypłata brutto: 2559,10 zł'), findsNWidgets(2));
    expect(find.textContaining('Miesiąc jeszcze trwa'), findsNothing);
  });

  testWidgets('does not say that a month still ahead is under way', (tester) async {
    final rows = [
      row({'longer': 0, 'pay': 2559.1}),
    ];
    await show(tester, api(pending: [], rows: rows, pay: 2559.1, month: '2026-12'));
    expect(find.textContaining('Ten miesiąc jeszcze się nie zaczął: wypłata liczy zmiany'), findsOneWidget);
    expect(find.textContaining('Miesiąc jeszcze trwa'), findsNothing);
  });

  testWidgets('goes on to the new month when the app has been open since the last one', (tester) async {
    var now = DateTime(2026, 11, 30, 20);
    final server = api(pending: []);
    await startManager(tester, server, at: '/kierownik/godziny', clock: () => now);
    expect(find.text('Listopad 2026'), findsOneWidget);
    // Picked with the arrows and then back on this month: still "this month".
    await tapOn(tester, find.byTooltip('Poprzedni miesiąc'));
    await tapOn(tester, find.byTooltip('Następny miesiąc'));
    now = DateTime(2026, 12, 1, 8);
    await comeBack(tester);
    expect(find.text('Grudzień 2026'), findsOneWidget);
    expect(server.sent('GET /api/reports/hours').last.query['month'], '2026-12');
    await tapOn(tester, find.text('Zmień godziny sam'));
    expect(find.text('Grudzień 2026'), findsNWidgets(2));
    // A month picked by hand stays.
    await tapOn(tester, find.byTooltip('Poprzedni miesiąc'));
    await comeBack(tester);
    expect(find.text('Listopad 2026'), findsOneWidget);
  });

  testWidgets('says where to set rates when no shift has one', (tester) async {
    await show(
      tester,
      api(
        pending: [],
        rows: [
          row({'longer': 0}),
        ],
      ),
    );
    expect(find.textContaining('Wypłata brutto'), findsNothing);
    expect(find.textContaining('Wpisz stawki na stronie, w ustawieniach lokalu'), findsOneWidget);
  });

  testWidgets('lets the manager set the hours of a published shift alone', (tester) async {
    final server = api(pending: []);
    await show(tester, server);
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    await tapOn(tester, find.bySemanticsLabel('Zmień godziny: Anna Wróbel'));
    await tester.enterText(find.widgetWithText(TextField, 'Do'), '1200');
    await tester.enterText(find.widgetWithText(TextField, 'Powód (nie musisz pisać)'), 'źle się czuła');
    await settle(tester);
    expect(find.text('Krócej o 2 h'), findsOneWidget);
    await tapOn(tester, find.text('Zapisz godziny'));
    expect(server.sent('POST /api/assignments/as1/hours').single.body, {
      'employee_id': 'e1',
      'start_time': '06:00',
      'end_time': '12:00',
      'reason': 'źle się czuła',
      'force': false,
    });
    // The sheet closes after saving.
    expect(find.text('Zapisz godziny'), findsNothing);
  });

  testWidgets('asks before saving hours that break a rule, and forgets the question when they change', (tester) async {
    const problem = 'Anna Wróbel ma za mało odpoczynku.';
    final server = api(pending: [], problems: [problem]);
    await show(tester, server);
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    await tapOn(tester, find.bySemanticsLabel('Zmień godziny: Anna Wróbel'));
    await tester.enterText(find.widgetWithText(TextField, 'Do'), '2200');
    await settle(tester);
    await tapOn(tester, find.text('Zapisz godziny'));
    expect(find.text('Zapisać mimo to?'), findsOneWidget);
    expect(find.text(problem), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Do'), '2100');
    await settle(tester);
    expect(find.text(problem), findsNothing);
    expect(server.sent('POST /api/assignments/as1/hours'), isEmpty);
    await tapOn(tester, find.text('Zapisz godziny'));
    await tapOn(tester, find.text('Zapisz mimo to'));
    expect(server.sent('POST /api/assignments/as1/hours').single.body, {
      'employee_id': 'e1',
      'start_time': '06:00',
      'end_time': '21:00',
      'reason': '',
      'force': true,
    });
    expect(find.text('Zapisz mimo to'), findsNothing);
  });

  testWidgets('says a shift ahead gets longer or shorter, with no word of overtime', (tester) async {
    await show(tester, api(pending: [], published: {...handoverShift, 'started': false}));
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    await tapOn(tester, find.bySemanticsLabel('Zmień godziny: Anna Wróbel'));
    await tester.enterText(find.widgetWithText(TextField, 'Do'), '1600');
    await settle(tester);
    expect(find.text('Zmiana dłuższa o 2 h.'), findsOneWidget);
  });

  testWidgets('counts from the hours before the change and brings them back', (tester) async {
    final changed = {
      ...handoverShift,
      'shift': {...handoverShift['shift']! as Map<String, Object?>, 'end_time': '15:00', 'hours': 9},
      'changed_from': {'start_time': '06:00', 'end_time': '14:00', 'difference_minutes': 60, 'by_manager': true},
    };
    final server = api(pending: [], published: changed);
    await show(tester, server);
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    expect(find.text('6:00–15:00 (wcześniej 6:00–14:00), Sprzedawca'), findsOneWidget);
    await tapOn(tester, find.bySemanticsLabel('Zmień godziny: Anna Wróbel'));
    expect(find.text('Teraz w grafiku 6:00–15:00. Wcześniej było 6:00–14:00.'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Do'), '1600');
    await settle(tester);
    expect(find.text('Nadgodziny: +2 h'), findsOneWidget);
    await tapOn(tester, find.text('Przywróć 6:00–14:00'));
    final sent = server.sent('POST /api/assignments/as1/hours').single.body! as Map<String, Object?>;
    expect((sent['start_time'], sent['end_time']), ('06:00', '14:00'));
  });

  testWidgets("says the person's report in the sheet with one full stop after their reason", (tester) async {
    final server = api(pending: [])
      ..on(
        'GET /api/locations/l1/handover-shifts',
        (_) => Reply(200, [
          {
            ...handoverShift,
            'hours_report': {
              'id': 'h1',
              'start_time': '06:00',
              'end_time': '15:30',
              'hours': 9.5,
              'difference_minutes': 90,
              'reason': 'Inwentaryzacja.',
            },
          },
        ]),
      );
    await show(tester, server);
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    await tapOn(tester, find.bySemanticsLabel('Zmień godziny: Anna Wróbel'));
    expect(find.textContaining('Powód: Inwentaryzacja. Twoje godziny zastąpią to zgłoszenie'), findsOneWidget);
  });

  testWidgets('reaches older shifts month by month', (tester) async {
    final server = api(pending: []);
    await show(tester, server);
    await tapOn(tester, find.textContaining('Zmień godziny sam', findRichText: true));
    expect(find.bySemanticsLabel('Zmień godziny: Anna Wróbel'), findsOneWidget);
    expect(server.sent('GET /api/locations/l1/handover-shifts').last.query, {'month': '2026-11'});
    await tapOn(tester, find.byTooltip('Zmiany z poprzedniego miesiąca'));
    expect(server.sent('GET /api/locations/l1/handover-shifts').last.query, {'month': '2026-10'});
  });

  testWidgets('cannot decide in read-only mode', (tester) async {
    await show(tester, api(readOnly: true));
    expect(buttonFor(tester, 'Zatwierdź: Anna Wróbel').onPressed, isNull);
  });

  testWidgets('moves between months and offers the last month with hours', (tester) async {
    final server = api(pending: [])
      ..on(
        'GET /api/reports/hours',
        (sent) => Reply(
          200,
          sent.query['month'] == '2026-12'
              ? hoursReport(month: '2026-12', latest: '2026-11')
              : hoursReport(rows: [row()], month: sent.query['month']!),
        ),
      );
    await show(tester, server);
    await tapOn(tester, find.byTooltip('Następny miesiąc'));
    expect(find.text('W tym miesiącu nie ma opublikowanych zmian'), findsOneWidget);
    await tapOn(tester, find.text('Pokaż godziny za listopad 2026'));
    expect(find.text('Listopad 2026'), findsOneWidget);
    expect(find.text('Anna Wróbel'), findsWidgets);
  });

  test('writes hours as the website does', () {
    expect(hoursNumber(81.5), '81,5');
    expect(hoursNumber(8), '8');
    expect(hoursNumber(1.25), '1,25');
    expect(hoursNumber(12345.5), '12 345,5');
  });
}
