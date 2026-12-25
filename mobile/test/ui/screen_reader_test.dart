import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/router.dart';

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

void main() {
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
      'worked': null,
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
}
