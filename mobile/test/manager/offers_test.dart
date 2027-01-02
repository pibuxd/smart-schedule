import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/sheet.dart';
import 'package:grafikomat/ui/tag.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'manager_helpers.dart';

// The website's `OffersScreen.test.tsx`, case by case.

const shift = {
  'date': '2026-12-04',
  'start_time': '06:00',
  'end_time': '14:00',
  'hours': 8,
  'location_id': 'l1',
  'location_name': 'Rynek',
  'position_name': 'Sprzedawca',
  'shift_type_name': 'Ranna',
};

final offer = {
  'id': 'o1',
  'assignment_id': 'a1',
  'status': 'claimed',
  'shift': shift,
  'offered_by_name': 'Ola Kos',
  'created_at': '2026-12-01T10:00:00+01:00',
  'decided_at': null,
  'auto_approved': false,
  'claims': [
    {
      'id': 'c1',
      'employee_id': 'e1',
      'name': 'Ala Nowak',
      'home_location_name': 'Bochnia',
      'status': 'pending',
      'created_at': '2026-12-01T11:00:00+01:00',
      'problems': [],
    },
    {
      'id': 'c2',
      'employee_id': 'e2',
      'name': 'Jan Wrona',
      'home_location_name': 'Rynek',
      'status': 'pending',
      'created_at': '2026-12-01T12:00:00+01:00',
      'problems': ['Jan Wrona ma zaznaczone „nie mogę” (04.12 Ranna 06:00–14:00).'],
    },
  ],
};

Map<String, Object?> row(String id, String employee, [String date = '2026-12-04']) => {
  'id': id,
  'version_id': 'v1',
  'shift': {...shift, 'date': date},
  'employee_id': 'e-$id',
  'employee_name': employee,
  'started': false,
  'offer_id': null,
  'changed_from': null,
  'hours_report': null,
};

const candidates = [
  {
    'employee_id': 'e1',
    'name': 'Ala Nowak',
    'home_location_name': 'Bochnia',
    'here': false,
    'wants': true,
    'problems': [],
  },
  {
    'employee_id': 'e2',
    'name': 'Jan Wrona',
    'home_location_name': 'Rynek',
    'here': true,
    'wants': false,
    'problems': ['Jan Wrona ma zaznaczone „nie mogę”.'],
  },
];

const decided = Reply(200, {'id': 'o1', 'status': 'rejected', 'notified': 0});

/// Answers for the screen with one offer and two published shifts on different days.
FakeServer api({bool readOnly = false}) => managerServer(readOnly: readOnly)
  ..on(
    'GET /api/manager/offers',
    (_) => Reply(200, {
      'offers': [offer],
      'waiting': 2,
    }),
  )
  ..on(
    'GET /api/locations/l1/handover-shifts',
    (_) => Reply(200, [row('a1', 'Ola Kos'), row('a2', 'Ewa Lis', '2026-12-05')]),
  )
  ..on('GET /api/assignments/a1/handover-candidates', (_) => const Reply(200, candidates))
  ..on('POST /api/shift-swaps/check', (_) => const Reply(200, {'problems': []}))
  ..on('POST /api/shift-swaps', (_) => const Reply(204))
  ..on('POST /api/assignments/a1/reassign', (_) => Reply(200, row('a1', 'Jan Wrona')))
  ..on('POST /api/offers/o1/close', (_) => decided)
  ..on('POST /api/claims/c1/approve', (_) => const Reply(200, {'id': 'o1', 'status': 'approved', 'notified': 0}));

ButtonStyleButton buttonWith(WidgetTester tester, String text) => tester.widget<ButtonStyleButton>(
  find.ancestor(of: find.text(text), matching: find.bySubtype<ButtonStyleButton>()).first,
);

final now = DateTime(2026, 12, 3, 12);

void main() {
  testWidgets('outlines the shift a tapped notification is about', (tester) async {
    await startManager(tester, api(), at: '/kierownik/oddane-zmiany?oferta=o1', now: now);
    final outline = tester.widget<FocusOutline>(
      find.ancestor(of: find.text('Oddaje: Ola Kos'), matching: find.byType(FocusOutline)),
    );
    expect(outline.focused, isTrue);
  });

  testWidgets('lets the manager pick any person for an offered shift, also against the rules', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    await tapOn(tester, find.text('Wybierz osobę sam'));
    expect(find.text('chce wziąć: 1'), findsOneWidget);
    await tapOn(tester, find.text('Wpisz mimo to: Jan Wrona'));
    expect(server.sent('POST /api/assignments/a1/reassign').single.body, {'employee_id': 'e2', 'force': true});
    // The sheet closes after the change.
    expect(find.text('Zmień osobę'), findsNothing);
  });

  testWidgets('tags who wants the shift as on the website, in the size of the phone\'s text', (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 1.5;
    addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
    await startManager(tester, api(), now: now);
    await tapOn(tester, find.text('Wybierz osobę sam'));
    Tag tag(String text) => tester.widget<Tag>(find.widgetWithText(Tag, text));
    expect(tag('chce wziąć: 1').tone, TagTone.done);
    expect(tag('mogą przyjść: 1').tone, TagTone.fact);
    // One line of 14 px text half as big again.
    expect(tester.getSize(find.widgetWithText(Tag, 'chce wziąć: 1')).height, lessThan(36));
  });

  testWidgets('folds people from other locations under "Z innych lokali" and puts one of them on the shift', (
    tester,
  ) async {
    final server = api();
    await startManager(tester, server, now: now);
    await tapOn(tester, find.text('Wybierz osobę sam'));
    expect(find.textContaining('Z innych lokali (1)', findRichText: true), findsOneWidget);
    expect(find.text('chce wziąć: 1'), findsOneWidget);
    expect(find.text('mogą przyjść: 1'), findsOneWidget);
    expect(find.text('Wpisz: Ala Nowak'), findsNothing);
    // Open it as the manager does, then pick the person from the other location.
    await tapOn(tester, find.textContaining('Z innych lokali (1)', findRichText: true));
    expect(find.text('Bochnia'), findsOneWidget);
    await tapOn(tester, find.text('Wpisz: Ala Nowak'));
    expect(server.sent('POST /api/assignments/a1/reassign').single.body, {'employee_id': 'e1', 'force': false});
  });

  testWidgets('opens "Z innych lokali" at once when nobody from the location can be put there', (tester) async {
    final server = api()..on('GET /api/assignments/a1/handover-candidates', (_) => Reply(200, [candidates[0]]));
    await startManager(tester, server, now: now);
    await tapOn(tester, find.text('Wybierz osobę sam'));
    expect(find.text('Z tego lokalu nie ma kogo tu wpisać.'), findsOneWidget);
    expect(find.text('Wpisz: Ala Nowak'), findsOneWidget);
  });

  testWidgets('ends an offer for the employee', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    await tapOn(tester, find.text('Zakończ oddawanie'));
    expect(server.sent('POST /api/offers/o1/close'), hasLength(1));
  });

  testWidgets('keeps the screen when the sheet was closed just before the change was saved', (tester) async {
    final answer = Completer<Reply>();
    final server = api()..on('POST /api/assignments/a1/reassign', (_) => answer.future);
    await startManager(tester, server, now: now);

    await tapOn(tester, find.text('Wybierz osobę sam'));
    await tapOn(tester, find.text('Wpisz mimo to: Jan Wrona'));
    // A tap above the sheet closes it, and the answer comes while it is still sliding down.
    await tester.tapAt(const Offset(200, 10));
    await tester.pump(const Duration(milliseconds: 60));
    answer.complete(Reply(200, row('a1', 'Jan Wrona')));
    await settle(tester);
    expect(find.text('Zatwierdź: Ala Nowak'), findsOneWidget);
  });

  testWidgets('swaps two people from the list of published shifts', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    await tapOn(tester, find.bySemanticsLabel(RegExp(r'^Zmień: Ola Kos')));
    await tapOn(tester, find.text('Zamień z inną zmianą').last);
    await tapOn(tester, find.textContaining('Ewa Lis'));
    await tapOn(tester, find.text('Zamień'));
    expect(server.sent('POST /api/shift-swaps').single.body, {'first_id': 'a1', 'second_id': 'a2', 'force': false});
  });

  testWidgets('shows volunteers and approves one who can take the shift', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    expect(find.text('Czeka na Twoją decyzję'), findsOneWidget);
    expect(find.text('Na co dzień: Bochnia'), findsOneWidget);
    expect(find.textContaining('Jan Wrona ma zaznaczone „nie mogę”'), findsOneWidget);
    expect(buttonWith(tester, 'Zatwierdź: Jan Wrona').onPressed, isNull);
    await tapOn(tester, find.text('Zatwierdź: Ala Nowak'));
    expect(server.sent('POST /api/claims/c1/approve'), hasLength(1));
    // The list is asked again after the decision.
    expect(server.sent('GET /api/manager/offers').length, greaterThan(1));
  });

  testWidgets('takes a request off the list when someone else has already decided about it', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    server
      ..on('POST /api/claims/c1/approve', (_) => const Reply(409, {'detail': 'Ktoś już zdecydował o tej zmianie.'}))
      ..on('GET /api/manager/offers', (_) => const Reply(200, {'offers': [], 'waiting': 0}));
    await tapOn(tester, find.text('Zatwierdź: Ala Nowak'));
    expect(find.text('Zatwierdź: Ala Nowak'), findsNothing);
    // Without a word it would look as if the tap had given Ala the shift.
    expect(find.text('Ktoś już zdecydował o tej zmianie.'), findsOneWidget);
  });

  testWidgets('switches to read-only when the access of the company ended meanwhile', (tester) async {
    final server = api();
    await startManager(tester, server, now: now);
    server
      ..on('POST /api/claims/c1/approve', (_) => const Reply(402, {'detail': 'Dostęp firmy wygasł.'}))
      ..on('GET /api/me', (_) => Reply(200, meJson(companies: [managerCompany(readOnly: true)])));
    await tapOn(tester, find.text('Zatwierdź: Ala Nowak'));
    expect(find.text('Dostęp firmy wygasł.'), findsOneWidget);
    expect(find.text('Grafiki możesz teraz tylko oglądać.'), findsOneWidget);
    expect(buttonWith(tester, 'Zatwierdź: Ala Nowak').onPressed, isNull);
  });

  testWidgets('explains an empty list', (tester) async {
    await startManager(tester, managerServer(), now: now);
    expect(find.text('Nikt nie oddaje teraz zmian'), findsOneWidget);
  });

  testWidgets('shows a plain error with a retry button', (tester) async {
    final server = api()..on('GET /api/manager/offers', (_) => const Reply(400, {'detail': 'Coś nie tak.'}));
    await startManager(tester, server, now: now);
    expect(find.text('Coś nie tak.'), findsOneWidget);
    expect(find.text('Spróbuj jeszcze raz'), findsOneWidget);
  });

  testWidgets('does not decide in read-only mode', (tester) async {
    await startManager(tester, api(readOnly: true), now: now);
    expect(buttonWith(tester, 'Zatwierdź: Ala Nowak').onPressed, isNull);
    expect(find.text('Wybierz osobę sam'), findsNothing);
    expect(find.text('Grafiki możesz teraz tylko oglądać.'), findsOneWidget);
  });
}
