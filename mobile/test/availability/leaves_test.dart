import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/shared/dates.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'availability_screen_test.dart' show day, inSheet, open, rich, server, tap;

// The website's `MyLeaves.test.tsx`.

/// December, where nobody has asked about any day after the 7th. The server keeps marks and leaves.
FakeServer december([List<Map<String, Object?>> already = const [], bool manager = false]) {
  var leaves = [...already];
  final marks = <String, Object?>{
    for (final leave in already)
      for (final date in leave['days']! as List) '$date': 'cannot',
  };
  return server(asked: null)
    ..on(
      'GET /api/me/calendar',
      (_) => Reply(200, {
        'start': '2026-12-01',
        'end': '2026-12-31',
        'days': [
          for (final MapEntry(:key, :value) in marks.entries) {'date': key, 'state': value},
        ],
        'locked': [],
        'period': null,
        'submitted_at': null,
        'location_names': ['Rynek'],
        'leave_askable': [for (var i = 8; i <= 31; i++) '2026-12-${'$i'.padLeft(2, '0')}'],
        'leaves': leaves,
        'leave_needs_approval': !manager,
      }),
    )
    ..on('PUT /api/me/calendar', (sent) {
      for (final day in (sent.body! as Map)['days'] as List) {
        marks['${(day as Map)['date']}'] = day['state'];
      }
      return const Reply(204);
    })
    ..on('POST /api/me/leaves', (sent) {
      final leave = {
        'id': 'u9',
        'status': manager ? 'approved' : 'pending',
        'days': (sent.body! as Map)['days'],
        'own_decision': manager,
      };
      leaves = [...leaves, leave];
      return Reply(201, leave);
    })
    ..on('POST /api/leaves/u1/cancel', (_) {
      final leave = leaves.removeAt(0);
      return Reply(200, {...leave, 'status': 'cancelled'});
    })
    ..on('POST /api/leaves/u9/cancel', (_) {
      final leave = leaves.removeLast();
      return Reply(200, {...leave, 'status': 'cancelled'});
    });
}

void main() {
  test('neighbouring days are joined', () {
    expect(dayRanges(['2027-02-10']), '10 lutego');
    expect(dayRanges(['2027-02-01', '2027-02-02', '2027-02-03', '2027-02-10']), '1–3 lutego, 10 lutego');
    expect(dayRanges(['2027-03-27', '2027-03-28', '2027-03-29']), '27–29 marca');
    expect(dayRanges(['2027-01-31', '2027-02-01']), '31 stycznia – 1 lutego');
  });

  testWidgets('asks once about all days marked "nie mogę", and sends them to the manager', (tester) async {
    final api = december();
    await open(tester, api);
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    await tap(tester, day('środa 9 grudnia: mogę'));
    await tap(tester, day('piątek 11 grudnia: mogę'));
    expect(rich('8–9 grudnia, 11 grudnia: czy to urlop?'), findsOneWidget);
    // One filled button at a time.
    expect(find.text('Wyślij kierownikowi'), findsNothing);
    await tap(tester, find.text('Poproś o urlop'));
    expect(api.sent('POST /api/me/leaves').single.body, {
      'company_id': 'c1',
      'days': ['2026-12-08', '2026-12-09', '2026-12-11'],
    });
    expect(rich('czy to urlop?'), findsNothing);
    expect(rich('Wysłane. Prośba o urlop 8–9 grudnia, 11 grudnia czeka na kierownika.'), findsOneWidget);
    expect(day('wtorek 8 grudnia: nie mogę, urlop'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Czeka na kierownika'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('8–9 grudnia, 11 grudnia'), findsOneWidget);
    // The answer goes away with the next mark.
    await tap(tester, day('poniedziałek 7 grudnia: mogę'));
    expect(rich('Prośba o urlop'), findsNothing);
  });

  testWidgets('says that a leave waits also where leaves are approved automatically', (tester) async {
    final api = december(const [], true)
      ..on(
        'POST /api/me/leaves',
        (sent) =>
            Reply(201, {'id': 'u9', 'status': 'pending', 'days': (sent.body! as Map)['days'], 'own_decision': false}),
      );
    await open(tester, api);
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    await tap(tester, find.text('Tak, urlop'));
    expect(rich('Wysłane. Urlop 8 grudnia musi zatwierdzić kierownik.'), findsOneWidget);
  });

  testWidgets('keeps the question when sending fails', (tester) async {
    final api = december()..on('POST /api/me/leaves', (_) => const Reply(409, {'detail': 'Te dni już minęły.'}));
    await open(tester, api);
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    await tap(tester, find.text('Poproś o urlop'));
    expect(find.text('Te dni już minęły.'), findsOneWidget);
    expect(find.text('Poproś o urlop'), findsOneWidget);
  });

  testWidgets('does not ask about days the manager has asked about, and forgets a day changed back', (tester) async {
    final api = december();
    await open(tester, api);
    await tap(tester, day('poniedziałek 7 grudnia: mogę'));
    expect(rich('czy to urlop?'), findsNothing);
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    expect(rich('8 grudnia: czy to urlop?'), findsOneWidget);
    await tap(tester, find.text('Mogę'));
    await tap(tester, day('wtorek 8 grudnia: nie mogę'));
    expect(rich('czy to urlop?'), findsNothing);
    await tap(tester, find.text('Nie mogę'));
    await tap(tester, day('środa 9 grudnia: mogę'));
    await tap(tester, find.text('Nie'));
    expect(rich('czy to urlop?'), findsNothing);
    expect(api.sent('POST /api/me/leaves'), isEmpty);
  });

  testWidgets('leaves the days of a leave alone until it is withdrawn', (tester) async {
    final api = december([
      {
        'id': 'u1',
        'status': 'approved',
        'days': ['2026-12-08'],
      },
    ]);
    await open(tester, api);
    await tap(tester, find.text('Mogę'));
    await tap(tester, day('wtorek 8 grudnia: nie mogę, urlop'));
    expect(api.sent('PUT /api/me/calendar'), isEmpty);
    expect(find.textContaining('Na ten dzień masz urlop.'), findsOneWidget);
    // The manager agreed to it, so withdrawing asks first.
    final withdraw = find.text('Wycofaj urlop');
    await tester.scrollUntilVisible(withdraw, 200, scrollable: find.byType(Scrollable).first);
    await tap(tester, withdraw);
    expect(api.sent('POST /api/leaves/u1/cancel'), isEmpty);
    await tap(tester, inSheet(withdraw));
    expect(api.sent('POST /api/leaves/u1/cancel'), hasLength(1));
    expect(find.text('Twoje urlopy'), findsNothing);
    expect(find.textContaining('Na ten dzień masz urlop.'), findsNothing);
  });

  testWidgets("does not ask anybody about a manager's own leave", (tester) async {
    final api = december(const [], true);
    await open(tester, api);
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    await tap(tester, find.text('Tak, urlop'));
    expect(rich('Zapisane. Urlop 8 grudnia jest zatwierdzony.'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Wycofaj urlop'), 200, scrollable: find.byType(Scrollable).first);
    expect(find.text('Zatwierdzony'), findsOneWidget);
    // Nobody else agreed to it, so withdrawing needs no question.
    await tap(tester, find.text('Wycofaj urlop'));
    expect(api.sent('POST /api/leaves/u9/cancel'), hasLength(1));
  });

  testWidgets('fits a small phone with large text', (tester) async {
    await open(
      tester,
      december([
        {
          'id': 'u1',
          'status': 'rejected',
          'days': ['2026-12-21', '2026-12-23', '2026-12-25'],
        },
        {
          'id': 'u2',
          'status': 'pending',
          'days': ['2026-12-28', '2026-12-29'],
        },
      ]),
    );
    tester.view.physicalSize = const Size(960, 1900);
    tester.platformDispatcher.textScaleFactorTestValue = 1.6;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await settle(tester);
    // An overflow fails the test by itself.
    await tap(tester, day('wtorek 8 grudnia: mogę'));
    expect(rich('czy to urlop?'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Wycofaj urlop'), 150, scrollable: find.byType(Scrollable).first);
    expect(find.text('Niezatwierdzony'), findsOneWidget);
  });
}
