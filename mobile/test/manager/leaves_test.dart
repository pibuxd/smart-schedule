import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'manager_helpers.dart';

// The website's `LeavesScreen.test.tsx`, case by case.

const leave = {
  'id': 'u1',
  'status': 'pending',
  'employee_id': 'e1',
  'employee_name': 'Ala Nowak',
  'location_name': 'Rynek',
  'days': ['2027-02-01', '2027-02-02', '2027-02-03', '2027-02-08'],
  'created_at': '2026-12-30T10:00:00+01:00',
  'decided_at': null,
  'decided_by_name': '',
  'own_decision': false,
  'auto_approved': false,
};
final approved = {
  ...leave,
  'id': 'u2',
  'status': 'approved',
  'employee_name': 'Jan Wrona',
  'decided_by_name': 'Teresa Gawlik',
};

const tooLate = 'Ten urlop jest już rozpatrzony albo wycofany.';

/// A server with these leaves; after any decision nothing waits any more. [refuse]: somebody was first.
FakeServer api({
  List<Map<String, Object?>> pending = const [],
  List<Map<String, Object?>> approved = const [],
  List<Map<String, Object?>> rejected = const [],
  bool readOnly = false,
  bool refuse = false,
}) {
  var waiting = pending;
  Reply decide(Object? _) {
    waiting = [];
    return refuse ? const Reply(409, {'detail': tooLate}) : const Reply(200, leave);
  }

  return managerServer(readOnly: readOnly)
    ..on(
      'GET /api/manager/leaves',
      (_) => Reply(200, leavesJson(pending: waiting, approved: approved, rejected: rejected)),
    )
    ..on('POST /api/leaves/u1/approve', decide)
    ..on('POST /api/leaves/u1/reject', decide)
    ..on('POST /api/leaves/u2/reject', decide);
}

Future<void> open(WidgetTester tester, FakeServer server) async =>
    startManager(tester, server, at: '/kierownik/urlopy', now: DateTime(2027, 1, 2, 12));

void main() {
  testWidgets('says what will appear here when nobody asks', (tester) async {
    await open(tester, api());
    expect(find.text('Nikt nie prosi teraz o urlop'), findsOneWidget);
  });

  testWidgets('names the person and the days, and approves', (tester) async {
    final server = api(pending: [leave]);
    await open(tester, server);
    expect(find.text('Ala Nowak'), findsOneWidget);
    expect(find.text('1–3 lutego, 8 lutego (4 dni)'), findsOneWidget);
    expect(find.text('Rynek, prośba z śr 30 grudnia'), findsOneWidget);
    await tapOn(tester, find.text('Zatwierdź urlop'));
    expect(server.sent('POST /api/leaves/u1/approve'), hasLength(1));
    expect(find.text('Ala Nowak'), findsNothing);
  });

  testWidgets('refuses with one button', (tester) async {
    final server = api(pending: [leave]);
    await open(tester, server);
    await tapOn(tester, find.text('Odrzuć'));
    expect(server.sent('POST /api/leaves/u1/reject'), hasLength(1));
    expect(find.text('Ala Nowak'), findsNothing);
  });

  testWidgets('says why when the leave was withdrawn a moment ago', (tester) async {
    await open(tester, api(pending: [leave], refuse: true));
    await tapOn(tester, find.text('Zatwierdź urlop'));
    expect(find.text('Ala Nowak'), findsNothing);
    expect(find.text(tooLate), findsOneWidget);
  });

  testWidgets('takes an approval back only after a question', (tester) async {
    final server = api(approved: [approved]);
    await open(tester, server);
    expect(find.text('Nic nie czeka na decyzję.'), findsOneWidget);
    expect(find.text('Zatwierdzone'), findsOneWidget);
    expect(find.textContaining('decyzja: Teresa Gawlik'), findsOneWidget);
    await tapOn(tester, find.text('Cofnij zgodę'));
    expect(find.text('Cofnąć zgodę na urlop?'), findsOneWidget);
    await tapOn(tester, find.text('Zostaw urlop'));
    expect(server.sent('POST /api/leaves/u2/reject'), isEmpty);
    await tapOn(tester, find.text('Cofnij zgodę'));
    await tapOn(tester, find.widgetWithText(FilledButton, 'Cofnij zgodę'));
    expect(server.sent('POST /api/leaves/u2/reject'), hasLength(1));
  });

  testWidgets('shows a manager\'s own leave without a way to take it back', (tester) async {
    await open(
      tester,
      api(
        approved: [
          {...approved, 'own_decision': true, 'decided_by_name': 'Jan Wrona'},
        ],
      ),
    );
    expect(find.text('Rynek, własny urlop kierownika'), findsOneWidget);
    expect(find.textContaining('decyzja:'), findsNothing);
    expect(find.text('Cofnij zgodę'), findsNothing);
  });

  testWidgets('shows what was refused lately, without buttons', (tester) async {
    await open(
      tester,
      api(
        rejected: [
          {...approved, 'status': 'rejected'},
        ],
      ),
    );
    expect(find.text('Odrzucone w ostatnich dwóch tygodniach'), findsOneWidget);
    expect(find.text('Jan Wrona'), findsOneWidget);
    expect(find.text('Zatwierdź urlop'), findsNothing);
    expect(find.text('Cofnij zgodę'), findsNothing);
  });

  testWidgets('only shows the lists when the company is read-only', (tester) async {
    await open(tester, api(pending: [leave], approved: [approved], readOnly: true));
    expect(find.text('Ala Nowak'), findsOneWidget);
    expect(find.text('Zatwierdź urlop'), findsNothing);
    expect(find.text('Odrzuć'), findsNothing);
    expect(find.text('Cofnij zgodę'), findsNothing);
  });

  testWidgets('lets a location approve leaves automatically', (tester) async {
    var locations = [
      {'id': 'l1', 'name': 'Rynek', 'leave_without_approval': false},
      {'id': 'l2', 'name': 'Centrum', 'leave_without_approval': true},
    ];
    final server = managerServer()
      ..on('GET /api/manager/leaves', (_) => Reply(200, leavesJson(locations: locations)))
      ..on('PATCH /api/locations/l1', (sent) {
        locations = [
          for (final location in locations) {...location, 'leave_without_approval': true},
        ];
        return Reply(200, place('l1', 'Rynek'));
      });
    await open(tester, server);
    expect(find.textContaining('włączone w 1 z 2 lokali'), findsOneWidget);
    expect(find.textContaining('W części lokali'), findsOneWidget);
    await tapOn(tester, find.textContaining('Automatyczne zatwierdzanie'));
    await tapOn(tester, find.text('Rynek'));
    // Only the switch is sent: a location's other settings stay as they are.
    expect(server.sent('PATCH /api/locations/l1').single.body, {'leave_without_approval': true});
    expect(tester.widgetList<SwitchListTile>(find.byType(SwitchListTile)).map((tile) => tile.value), [true, true]);
    expect(find.textContaining('Urlopy zatwierdzają się automatycznie.'), findsOneWidget);
  });

  testWidgets('keeps the switch as it was when saving fails', (tester) async {
    final server = api()..on('PATCH /api/locations/l1', (_) => const Reply(403, {'detail': 'Nie kierujesz lokalem.'}));
    await open(tester, server);
    await tapOn(tester, find.textContaining('Automatyczne zatwierdzanie'));
    await tapOn(tester, find.text('Zatwierdzaj urlopy automatycznie'));
    expect(find.text('Nie kierujesz lokalem.'), findsOneWidget);
    expect(tester.widget<SwitchListTile>(find.byType(SwitchListTile)).value, isFalse);
  });

  testWidgets('says that a leave was approved automatically, and it can be taken back', (tester) async {
    await open(
      tester,
      api(
        approved: [
          {...approved, 'auto_approved': true, 'decided_by_name': ''},
        ],
      ),
    );
    expect(find.textContaining('zatwierdzony automatycznie'), findsOneWidget);
    expect(find.text('Cofnij zgodę'), findsOneWidget);
  });

  testWidgets('shows a plain error with a retry button', (tester) async {
    await open(
      tester,
      managerServer()..on('GET /api/manager/leaves', (_) => const Reply(400, {'detail': 'Coś nie tak.'})),
    );
    expect(find.text('Coś nie tak.'), findsOneWidget);
    expect(find.text('Spróbuj jeszcze raz'), findsOneWidget);
  });
}
