import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/availability/availability_calendar.dart';
import 'package:grafikomat/features/availability/state_look.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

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
}
