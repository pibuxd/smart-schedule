import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/auth/invitations_screen.dart';
import 'package:grafikomat/features/availability/availability_calendar.dart';
import 'package:grafikomat/features/availability/state_look.dart';
import 'package:grafikomat/features/manager/change_staffing.dart';
import 'package:grafikomat/features/manager/worked_hours.dart';
import 'package:grafikomat/features/schedule/hours_sheet.dart';
import 'package:grafikomat/features/schedule/my_schedule_screen.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/ui/app_tabs.dart';
import 'package:grafikomat/ui/status.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import '../manager/manager_helpers.dart';

// Narrow phones (320 points wide) and large system text: no word or number is cut or breaks in the middle, and the
// bars do not run over their space. With the app's own typeface: the tests' usual one is far wider.

Future<void> loadAppFont() async {
  final font = FontLoader(appFont);
  for (final weight in ['Regular', 'Medium', 'SemiBold', 'Bold', 'ExtraBold']) {
    font.addFont(rootBundle.load('assets/fonts/AtkinsonHyperlegibleNext-$weight.ttf'));
  }
  await font.load();
}

/// A screen of [width] × [height] points with the phone's text [scale] times the usual size.
void phone(WidgetTester tester, double width, {double height = 568, double scale = 1}) {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = Size(width, height);
  tester.platformDispatcher.textScaleFactorTestValue = scale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
}

/// The texts under [where] that end in "…" or break inside a word or a number.
List<String> badlyBroken(WidgetTester tester, Finder where) {
  final letter = RegExp(r'[\p{L}\p{N}]', unicode: true);
  final bad = <String>[];
  for (final element in find.descendant(of: where, matching: find.byType(RichText)).evaluate()) {
    final text = element.renderObject! as RenderParagraph;
    final words = text.text.toPlainText();
    if (text.didExceedMaxLines) {
      bad.add('$words (cut)');
      continue;
    }
    final painter = TextPainter(text: text.text, textDirection: TextDirection.ltr, textScaler: text.textScaler)
      ..layout(maxWidth: text.softWrap ? text.constraints.maxWidth : double.infinity);
    for (var at = 0; at < words.length;) {
      final end = painter.getLineBoundary(TextPosition(offset: at)).end;
      if (end <= at) break;
      if (end < words.length && letter.hasMatch(words[end - 1]) && letter.hasMatch(words[end])) {
        bad.add('${words.substring(at, end)}/${words.substring(end)}');
        break;
      }
      at = end;
    }
    painter.dispose();
  }
  return bad;
}

Map<String, Object?> shift(String id, String date, [Map<String, Object?> over = const {}]) => {
  'id': id,
  'date': date,
  'start_at': '${date}T13:30:00+01:00',
  'end_at': '${date}T22:15:00+01:00',
  'start_time': '13:30',
  'end_time': '22:15',
  'hours': 8.75,
  'location_name': 'Wieliczka – Rynek',
  'position_name': 'Sprzedawca-kasjer',
  'shift_type_name': 'Popołudniowa',
  'away': false,
  'coworkers': ['Aleksandra Krzyżanowska', 'Marek Zając'],
  'can_report': true,
  ...over,
};

/// Opens what is folded on the screen.
Future<void> openFolds(WidgetTester tester) async {
  final folded = find.byWidgetPredicate((w) => w is Semantics && w.properties.expanded == false);
  while (folded.evaluate().isNotEmpty) {
    await tester.ensureVisible(folded.first);
    await tester.pump();
    await tester.tap(folded.first);
    await settle(tester);
  }
}

void main() {
  setUpAll(loadAppFont);

  group('"Kiedy mogę"', () {
    Future<void> open(WidgetTester tester) async {
      final server = FakeServer()
        ..on('GET /api/me', (_) => Reply(200, meJson()))
        ..on(
          'GET /api/me/calendar',
          (_) => const Reply(200, {
            'start': '2026-12-01',
            'end': '2026-12-31',
            'days': [
              {'date': '2026-12-02', 'state': 'neutral', 'from_time': '13:30:00', 'to_time': '22:15:00'},
              {
                'date': '2026-12-03',
                'state': 'prefer',
                'from_time': '06:00:00',
                'to_time': '10:30:00',
                'from_time_2': '16:30:00',
                'to_time_2': '22:15:00',
                'one_shift': false,
              },
            ],
            'locked': [],
            'unpublished': [],
            'period': null,
            'submitted_at': null,
            'location_names': ['Rynek'],
          }),
        );
      final container = await pumpApp(
        tester,
        server,
        stored: {Prefs.sessionKey: 'k'},
        clock: () => DateTime(2026, 12, 1, 9),
      );
      container.read(routerProvider).go('/kiedy-moge');
      await settle(tester);
    }

    for (final (width, scale) in [(320.0, 1.0), (360.0, 1.3), (320.0, 2.0)]) {
      testWidgets('shows "Nie mogę", "Mogę" and "Chętnie" whole on a $width wide phone, text × $scale', (tester) async {
        phone(tester, width, scale: scale);
        await open(tester);
        expect(find.descendant(of: find.byType(StateButtons), matching: find.text('Nie mogę')), findsOneWidget);
        expect(badlyBroken(tester, find.byType(StateButtons)), isEmpty);
      });

      testWidgets('breaks the hours of a day between numbers on a $width wide phone, text × $scale', (tester) async {
        phone(tester, width, scale: scale);
        await open(tester);
        expect(find.descendant(of: find.byType(AvailabilityCalendar), matching: find.text('13:30–22:15')), findsOne);
        expect(badlyBroken(tester, find.byType(AvailabilityCalendar)), isEmpty);
      });
    }
  });

  testWidgets('the times in "Od" and "Do" stay whole in large text', (tester) async {
    phone(tester, 320, height: 1800, scale: 2);
    const waiting = {
      'id': 'h1',
      'start_time': '13:30',
      'end_time': '23:45',
      'hours': 10.25,
      'difference_minutes': 90,
      'reason': '',
    };
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson()))
      ..on(
        'GET /api/me/schedule',
        (_) => Reply(
          200,
          scheduleJson(
            shifts: [
              shift('a1', '2026-12-18', {'report': waiting}),
            ],
          ),
        ),
      )
      ..on(
        'GET /api/me/calendar',
        (_) => const Reply(200, {
          'start': '2026-12-01',
          'end': '2026-12-31',
          'days': [
            {
              'date': '2026-12-20',
              'state': 'neutral',
              'from_time': '06:00:00',
              'to_time': '10:30:00',
              'from_time_2': '16:30:00',
              'to_time_2': '22:45:00',
              'one_shift': false,
            },
          ],
          'locked': [],
          'unpublished': [],
          'period': null,
          'submitted_at': null,
          'location_names': ['Rynek'],
        }),
      );
    final container = await pumpApp(
      tester,
      server,
      stored: {Prefs.sessionKey: 'k'},
      clock: () => DateTime(2026, 12, 18, 15),
    );
    container.read(routerProvider).go('/grafik');
    await settle(tester);
    await tapOn(tester, find.text('Zgłoszone inne godziny: zmień albo wycofaj'));
    expect(find.byType(TimeField), findsNWidgets(2));
    expect(badlyBroken(tester, find.byType(TimeField)), isEmpty);
    Navigator.of(tester.element(find.byType(TimeField).first)).pop();
    await settle(tester);
    container.read(routerProvider).go('/kiedy-moge');
    await settle(tester);
    await tapOn(tester, find.descendant(of: find.byType(StateButtons), matching: find.text('Mogę')));
    await tapOn(tester, find.text('20').first);
    final times = find.byType(DropdownButtonFormField<String>);
    expect(times, findsNWidgets(4));
    expect(badlyBroken(tester, times), isEmpty);
  });

  for (final (width, scale) in [(320.0, 1.3), (360.0, 1.6), (360.0, 2.0)]) {
    testWidgets('"Mój grafik" breaks no word on a $width wide phone, text × $scale', (tester) async {
      phone(tester, width, height: 3000, scale: scale);
      const waiting = {
        'id': 'h1',
        'start_time': '13:30',
        'end_time': '23:45',
        'hours': 10.25,
        'difference_minutes': 90,
        'reason': '',
      };
      final server = FakeServer()
        ..on('GET /api/me', (_) => Reply(200, meJson()))
        ..on(
          'GET /api/me/schedule',
          (_) => Reply(
            200,
            scheduleJson(
              shifts: [
                shift('a1', '2026-12-18', {'report': waiting}),
                shift('a2', '2026-12-20'),
              ],
              recent: [
                shift('p1', '2026-12-16', {'report': waiting}),
              ],
              months: [
                {'month': '2026-10', 'hours': 172.5, 'unpriced_hours': 0, 'pay': 12345.67},
              ],
              publishedUntil: '2026-12-23',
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
      await openFolds(tester);
      expect(find.text('Oddaj'), findsOneWidget);
      expect(find.text('Inne godziny'), findsOneWidget);
      expect(badlyBroken(tester, find.byType(ScheduleTab)), isEmpty);
    });
  }

  for (final (width, scale) in [(320.0, 1.3), (360.0, 1.3), (360.0, 2.0)]) {
    testWidgets('the manager reads whole names beside the buttons on a $width wide phone, text × $scale', (
      tester,
    ) async {
      phone(tester, width, height: 3000, scale: scale);
      final row = {
        'id': 'a1',
        'version_id': 'v1',
        'shift': {
          'date': '2026-12-17',
          'start_time': '13:30',
          'end_time': '22:15',
          'hours': 8.75,
          'location_id': 'l1',
          'location_name': 'Rynek',
          'position_name': 'Sprzedawca-kasjer',
          'shift_type_name': 'Ranna',
        },
        'employee_id': 'e1',
        'employee_name': 'Aleksandra Krzyżanowska',
        'started': false,
        'offer_id': null,
        'changed_from': null,
        'hours_report': null,
      };
      final server = managerServer()..on('GET /api/locations/l1/handover-shifts', (_) => Reply(200, [row]));
      final container = await pumpApp(
        tester,
        server,
        stored: {Prefs.sessionKey: 'k'},
        clock: () => DateTime(2026, 12, 17, 9),
      );
      container.read(routerProvider).go('/kierownik/oddane-zmiany');
      await settle(tester);
      expect(find.text('Aleksandra Krzyżanowska'), findsOneWidget);
      expect(badlyBroken(tester, find.byType(ChangeStaffing)), isEmpty);
      container.read(routerProvider).go('/kierownik/godziny');
      await settle(tester);
      await openFolds(tester);
      expect(find.text('Aleksandra Krzyżanowska'), findsOneWidget);
      expect(badlyBroken(tester, find.byType(ChangeHours)), isEmpty);
    });
  }

  for (final (width, scale) in [(320.0, 1.0), (360.0, 1.0), (390.0, 1.3), (320.0, 2.0)]) {
    testWidgets('the manager\'s five tabs say their whole names on a $width wide phone, text × $scale', (tester) async {
      phone(tester, width, height: 800, scale: scale);
      await pumpApp(tester, managerServer(), stored: {Prefs.sessionKey: 'k'});
      await settle(tester);
      final tabs = find.byType(BottomTabs);
      for (final name in ['Oddane zmiany', 'Urlopy', 'Godziny', 'Powiadomienia', 'Asystent']) {
        final label = find.descendant(of: tabs, matching: find.text(name));
        expect(label, findsOneWidget);
        // On one line, apart from its neighbours, and not much smaller than usual.
        expect(tester.getSize(label).height, lessThan(24), reason: name);
      }
      expect(badlyBroken(tester, tabs), isEmpty);
      final text = MediaQuery.textScalerOf(tester.element(find.descendant(of: tabs, matching: find.text('Urlopy'))));
      expect(text.scale(12), greaterThanOrEqualTo(width < 360 ? 10.2 : 11));
    });
  }

  for (final (width, scale) in [(320.0, 1.0), (360.0, 1.3), (320.0, 2.0)]) {
    testWidgets('the bar at the top says the whole title on a $width wide phone, text × $scale', (tester) async {
      phone(tester, width, height: 800, scale: scale);
      final server = managerServer(worksShifts: true)
        ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()))
        ..on('GET /api/me/invitations', (_) => const Reply(200, []))
        ..on('GET /api/notifications', (_) => const Reply(200, []));
      final container = await pumpApp(
        tester,
        server,
        stored: {Prefs.sessionKey: 'k'},
        clock: () => DateTime(2026, 12, 17, 9),
      );
      for (final (at, title) in [
        ('/kierownik/oddane-zmiany', 'Oddane zmiany'),
        ('/kierownik/powiadomienia', 'Powiadomienia'),
        ('/kiedy-moge', 'Kiedy mogę pracować'),
        ('/zaproszenia', 'Zaproszenia do pracy'),
      ]) {
        container.read(routerProvider).go(at);
        await settle(tester);
        expect(find.descendant(of: find.byType(AppBar), matching: find.text(title)), findsOneWidget);
        expect(badlyBroken(tester, find.byType(AppBar)), isEmpty, reason: at);
        // Smaller where it must be, but never smaller than the smallest text of the app.
        final line = find.descendant(of: find.byType(AppBar), matching: find.text(title));
        expect(tester.getRect(line).height, greaterThan(14), reason: at);
      }
      container.read(routerProvider).go('/kierownik/oddane-zmiany');
      await settle(tester);
      await tester.tap(find.text('Asystent'));
      await settle(tester);
      expect(find.text('Ustal zasadę w rozmowie i zatwierdź ją.'), findsOneWidget);
      expect(badlyBroken(tester, find.byType(AppBar)), isEmpty);
    });
  }

  for (final (width, scale) in [(320.0, 1.0), (360.0, 1.3), (320.0, 2.0)]) {
    testWidgets(
      'an employee\'s bar has "Twoje dane" and the title in its own size on a $width wide phone, text × $scale',
      (tester) async {
        phone(tester, width, height: 800, scale: scale);
        final server = FakeServer()
          ..on('GET /api/me', (_) => Reply(200, meJson()))
          ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()))
          ..on('GET /api/me/invitations', (_) => const Reply(200, []))
          ..on('GET /api/notifications', (_) => const Reply(200, []));
        final container = await pumpApp(
          tester,
          server,
          stored: {Prefs.sessionKey: 'k'},
          clock: () => DateTime(2026, 12, 17, 9),
        );
        for (final (at, title) in [
          ('/grafik', 'Mój grafik'),
          ('/powiadomienia', 'Powiadomienia'),
          ('/kiedy-moge', 'Kiedy mogę pracować'),
        ]) {
          container.read(routerProvider).go(at);
          await settle(tester);
          final bar = find.byType(AppBar);
          final line = find.descendant(of: bar, matching: find.text(title));
          expect(line, findsOneWidget);
          expect(badlyBroken(tester, bar), isEmpty, reason: at);
          // In words where they leave the title room, else its icon in a frame.
          final words = find.descendant(of: bar, matching: find.text('Twoje dane')).evaluate().length;
          final icon = find.descendant(of: bar, matching: find.byTooltip('Twoje dane')).evaluate().length;
          expect(words + icon, 1, reason: at);
          if (at == '/grafik' && scale < 2) expect(words, 1);
          final shrunk = tester.getRect(line).height / tester.getSize(line).height;
          expect(shrunk, greaterThan(0.75), reason: at); // the longest one, × 2.0 on 320 points: still 22 points
        }
      },
    );
  }

  for (final (width, scale) in [(360.0, 1.3), (320.0, 2.0)]) {
    testWidgets('an invitation breaks no word on a $width wide phone, text × $scale', (tester) async {
      phone(tester, width, height: 1600, scale: scale);
      final invitation = {
        'id': 'i1',
        'company_name': 'Piekarnia Pod Lipą',
        'location_name': 'Wieliczka – Rynek',
        'location_address': 'ul. Dembowskiego 12, 32-020 Wieliczka',
        'invited_by_name': 'Aleksandra Nowakowska',
        'role': 'employee',
        'created_at': '2026-12-17T10:00:00Z',
      };
      final server = FakeServer()
        ..on('GET /api/me', (_) => Reply(200, meJson(pendingInvitations: 1)))
        ..on('GET /api/me/invitations', (_) => Reply(200, [invitation]))
        ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()));
      final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      container.read(routerProvider).go('/zaproszenia');
      await settle(tester);
      expect(badlyBroken(tester, find.byType(InvitationsScreen)), isEmpty);
      final (label, name) = (find.text('Zaprasza'), find.text('Aleksandra Nowakowska'));
      final words = tester.renderObject<RenderParagraph>(find.descendant(of: label, matching: find.byType(RichText)));
      final gap =
          tester.getTopLeft(name).dx - (tester.getTopLeft(label).dx + words.getMaxIntrinsicWidth(double.infinity));
      expect(gap > 6 || tester.getTopLeft(name).dy >= tester.getBottomLeft(label).dy, isTrue, reason: 'gap $gap');
    });
  }

  testWidgets('"Usuń konto" keeps to the column on an iPad', (tester) async {
    phone(tester, 1180, height: 820);
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson()))
      ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()))
      ..on('GET /api/me/deletion', (_) => const Reply(500));
    final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    container.read(routerProvider).go('/twoje-dane/usun-konto');
    await settle(tester);
    expect(tester.getSize(find.byType(ErrorView)).width, lessThanOrEqualTo(560));
  });
}
