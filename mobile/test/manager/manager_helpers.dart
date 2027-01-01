import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

// The manager's screens in tests: a manager of one company, logged in, with the website's test data.

Map<String, Object?> managerCompany({bool readOnly = false, bool worksShifts = false, String role = 'manager'}) => {
  'id': 'c1',
  'name': 'Piekarnia Pod Lipą',
  'role': role,
  'read_only': readOnly,
  'works_shifts': worksShifts,
};

Map<String, Object?> place(String id, String name) => {
  'id': id,
  'name': name,
  'address': '',
  'group_id': null,
  'group_name': null,
  'schedule_period': 'month',
  'availability_deadline_days': 7,
  'handover_without_approval': false,
  'leave_without_approval': false,
  'archived': false,
  'employees': 5,
  'pending_invitations': 0,
  'setup_missing': [],
  'period': null,
};

Map<String, Object?> overview([List<Map<String, Object?>>? locations]) => {
  'company_id': 'c1',
  'company_name': 'Piekarnia Pod Lipą',
  'role': 'manager',
  'subscription': {
    'read_only': false,
    'read_only_message': '',
    'never_started': false,
    'trial': false,
    'days_left': 30,
    'expiring_soon': false,
  },
  'groups': [],
  'locations': locations ?? [place('l1', 'Rynek')],
  'archived': [],
};

/// The app logged in as a manager, with empty lists unless the test answers them.
FakeServer managerServer({bool readOnly = false, bool worksShifts = false, List<Map<String, Object?>>? companies}) {
  return FakeServer()
    ..on(
      'GET /api/me',
      (_) => Reply(
        200,
        meJson(
          companies: companies ?? [managerCompany(readOnly: readOnly, worksShifts: worksShifts)],
        ),
      ),
    )
    ..byDefault('GET /api/manager/offers', (_) => const Reply(200, {'offers': [], 'waiting': 0}))
    ..byDefault('GET /api/manager/leaves', (_) => Reply(200, leavesJson()))
    ..byDefault('GET /api/manager/hours-changes', (_) => const Reply(200, {'pending': [], 'recent': [], 'waiting': 0}))
    ..byDefault('GET /api/manager/overview', (_) => Reply(200, overview()))
    ..byDefault('GET /api/locations/l1/handover-shifts', (_) => const Reply(200, []))
    ..byDefault('GET /api/reports/hours', (sent) => Reply(200, hoursReport(month: sent.query['month']!)));
}

/// What "Urlopy" reads: the three lists, how many wait, and which locations approve leaves by themselves.
Map<String, Object?> leavesJson({
  List<Map<String, Object?>> pending = const [],
  List<Map<String, Object?>> approved = const [],
  List<Map<String, Object?>> rejected = const [],
  List<Map<String, Object?>> locations = const [
    {'id': 'l1', 'name': 'Rynek', 'leave_without_approval': false},
  ],
}) => {
  'pending': pending,
  'approved': approved,
  'rejected': rejected,
  'waiting': pending.length,
  'locations': locations,
};

Map<String, Object?> hoursReport({
  List<Map<String, Object?>> rows = const [],
  num? pay,
  String month = '2026-11',
  String? latest,
  List<Map<String, Object?>> weeks = const [],
}) => {
  'month': month,
  'locations': [
    {'id': 'l1', 'name': 'Rynek'},
  ],
  'rows': rows,
  'weeks': weeks,
  'total': rows.fold<num>(0, (sum, row) => sum + (row['total'] as num)),
  'latest_month': latest,
  'pay': pay,
  'supplements_pay': pay == null ? null : 36,
  'unpriced_hours': 0,
};

/// Opens the app at [at] as the manager of [server], on a phone 390 points wide; [now] is the screens' time.
Future<ProviderContainer> startManager(
  WidgetTester tester,
  FakeServer server, {
  String at = '/kierownik/oddane-zmiany',
  DateTime? now,
  DateTime Function()? clock,
  FakePhone? phone,
  bool aiConsent = true,
}) async {
  tester.view.physicalSize = const Size(1170, 2532);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final container = await pumpApp(
    tester,
    server,
    stored: {Prefs.sessionKey: 'k'},
    clock: clock ?? () => now ?? DateTime(2026, 11, 21, 12),
    phone: phone,
    aiConsent: aiConsent,
  );
  container.read(routerProvider).go(at);
  await settle(tester);
  return container;
}

String location(ProviderContainer container) =>
    container.read(routerProvider).routerDelegate.currentConfiguration.uri.toString();

/// Taps [finder] after scrolling it into view.
Future<void> tapOn(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pump();
  await tester.tap(finder);
  await settle(tester);
}

/// A button by its words (or by what it says to a screen reader).
Finder button(String label) => find.bySemanticsLabel(label);
