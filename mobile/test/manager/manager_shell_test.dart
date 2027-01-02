import 'package:flutter/foundation.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/session.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';
import 'manager_helpers.dart';

// What only the app does for a manager: the tabs, the way between the manager's tabs and the person's own schedule,
// and the screens of the website the app does not have.

Finder badge(String count) => find.descendant(of: find.byType(Badge), matching: find.text(count));

/// The address "Na stronie" was opened with.
String? websiteAddress(String at) {
  final uri = Uri.parse(at);
  return uri.path == '/kierownik/na-stronie' ? uri.queryParameters['adres'] : null;
}

void main() {
  group('the manager', () {
    testWidgets('lands on "Oddane zmiany"', (tester) async {
      final container = await startManager(tester, managerServer(), at: '/');
      expect(location(container), managerHome);
      expect(find.text('Nikt nie oddaje teraz zmian'), findsOneWidget);
    });

    testWidgets('sees the whole page title over the column on an iPad lying down', (tester) async {
      debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
      addTearDown(() => debugDefaultTargetPlatformOverride = null);
      await startManager(tester, managerServer(), at: '/');
      tester.view.physicalSize = const Size(2752, 2064);
      tester.view.devicePixelRatio = 2;
      await settle(tester);
      final title = find.descendant(of: find.byType(AppBar), matching: find.text('Oddane zmiany'));
      final paragraph = tester.renderObject<RenderParagraph>(title);
      expect(paragraph.getMaxIntrinsicWidth(double.infinity), lessThanOrEqualTo(paragraph.size.width + 0.5));
      // It starts where the column does, in the space right of the tabs at the left edge.
      final bar = tester.getRect(find.byType(AppBar));
      expect(tester.getTopLeft(title).dx, closeTo(bar.left + (bar.width - column) / 2 + gutter, 0.5));
      expect(find.text('Nikt nie oddaje teraz zmian'), findsOneWidget);
      debugDefaultTargetPlatformOverride = null;
    });

    testWidgets('starts in the company they manage', (tester) async {
      final container = await startManager(
        tester,
        managerServer(
          companies: [
            {...managerCompany(role: 'employee'), 'id': 'c0', 'name': 'Kawiarnia'},
            managerCompany(),
          ],
        ),
        at: '/',
      );
      expect((container.read(sessionProvider) as SessionReady).company?.id, 'c1');
      expect(location(container), managerHome);
    });

    testWidgets('sees on the tabs what waits for them', (tester) async {
      await startManager(
        tester,
        managerServer()
          ..on('GET /api/manager/offers', (_) => const Reply(200, {'offers': [], 'waiting': 2}))
          ..on(
            'GET /api/manager/leaves',
            (_) => const Reply(200, {'pending': [], 'approved': [], 'rejected': [], 'waiting': 3}),
          )
          ..on('GET /api/manager/hours-changes', (_) => const Reply(200, {'pending': [], 'recent': [], 'waiting': 12})),
      );
      expect(badge('2'), findsOneWidget);
      expect(badge('3'), findsOneWidget);
      expect(badge('9+'), findsOneWidget);
    });

    testWidgets('who works shifts goes to their own schedule and back', (tester) async {
      final container = await startManager(tester, managerServer(worksShifts: true));
      await tapOn(tester, find.widgetWithText(TextButton, 'Mój grafik'));
      expect(location(container), '/grafik');
      await tapOn(tester, find.text('Przejdź do panelu kierownika'));
      expect(location(container), managerHome);
    });

    testWidgets('who does not work shifts has no schedule of their own to go to', (tester) async {
      await startManager(tester, managerServer());
      expect(find.widgetWithText(TextButton, 'Mój grafik'), findsNothing);
    });

    testWidgets('opens the manager\'s screens from notifications', (tester) async {
      final container = await startManager(
        tester,
        managerServer()..on(
          'GET /api/me/notifications',
          (_) => Reply(200, {
            'notifications': [
              {
                'id': 'n1',
                'kind': 'hours_reported',
                'text': 'Anna Wróbel zgłasza inne godziny: pt. 20.11.',
                'link': 'hours',
                'path': '/kierownik/godziny',
                'created_at': '2026-11-21T10:00:00Z',
                'read': false,
              },
            ],
            'unread': 1,
          }),
        ),
      );
      expect(badge('1'), findsOneWidget);
      await tapOn(tester, find.text('Powiadomienia'));
      expect(location(container), '/kierownik/powiadomienia');
      await tapOn(tester, find.text('Otwórz „Godziny”'));
      expect(location(container), '/kierownik/godziny');
    });

    testWidgets('opens "Urlopy" from a notification about a leave', (tester) async {
      final container = await startManager(
        tester,
        managerServer()..on(
          'GET /api/me/notifications',
          (_) => const Reply(200, {
            'notifications': [
              {
                'id': 'n1',
                'kind': 'leave_requested',
                'text': 'Ala Nowak prosi o urlop: pon. 01.02 – śr. 03.02. Zatwierdź albo odrzuć w „Urlopy”.',
                'link': 'leaves',
                'path': '/kierownik/urlopy',
                'created_at': '2026-11-21T10:00:00Z',
                'read': false,
              },
            ],
            'unread': 1,
          }),
        ),
        at: '/kierownik/powiadomienia',
      );
      await tapOn(tester, find.text('Otwórz „Urlopy”'));
      expect(location(container), '/kierownik/urlopy');
      expect(find.text('Nikt nie prosi teraz o urlop'), findsOneWidget);
    });

    testWidgets('finds the website\'s panel in "Twoje dane"', (tester) async {
      final phone = FakePhone();
      await startManager(tester, managerServer(), at: '/twoje-dane', phone: phone);
      expect(find.text('Panel kierownika na stronie'), findsOneWidget);
      await tapOn(tester, find.text('Otwórz panel na stronie'));
      expect(phone.calls, contains('openWebsite https://grafikomat.test/kierownik'));
      expect(find.text('Zaloguj się tam tym samym numerem telefonu.'), findsOneWidget);
    });
  });

  group('an employee', () {
    testWidgets('cannot open the manager\'s screens', (tester) async {
      final container = await startManager(
        tester,
        managerServer(companies: [managerCompany(role: 'employee', worksShifts: true)]),
        at: '/kierownik/godziny',
      );
      expect(location(container), '/grafik');
      expect(find.text('Przejdź do panelu kierownika'), findsNothing);
    });
  });

  group('a tapped push notification', () {
    testWidgets('about a given-away shift outlines it in "Oddane zmiany"', (tester) async {
      final phone = FakePhone(available: true);
      final container = await startManager(tester, managerServer(), at: '/kierownik/godziny', phone: phone);
      phone.tap({'recipient_id': 'u1', 'path': '/kierownik/oddane-zmiany?oferta=o1', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/kierownik/oddane-zmiany?oferta=o1');
    });

    testWidgets('about hours opens "Godziny"', (tester) async {
      final phone = FakePhone(available: true);
      final container = await startManager(tester, managerServer(), phone: phone);
      phone.tap({'recipient_id': 'u1', 'path': '/kierownik/godziny', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/kierownik/godziny');
      expect(find.text('Godziny w miesiącu'), findsOneWidget);
    });

    testWidgets('about a leave opens "Urlopy"', (tester) async {
      final phone = FakePhone(available: true);
      final container = await startManager(tester, managerServer(), phone: phone);
      phone.tap({'recipient_id': 'u1', 'path': '/kierownik/urlopy', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/kierownik/urlopy');
      expect(find.text('Gdy pracownik poprosi o urlop, decydujesz tutaj.'), findsOneWidget);
    });

    testWidgets('about a screen of the website says so and opens it in the browser', (tester) async {
      final phone = FakePhone(available: true);
      final container = await startManager(tester, managerServer(), phone: phone);
      phone.tap({'recipient_id': 'u1', 'path': '/kierownik/lokal/l1/dyspozycje', 'company_id': 'c1'});
      await settle(tester);
      expect(websiteAddress(location(container)), '/kierownik/lokal/l1/dyspozycje');
      expect(find.text('Dyspozycje i prośby'), findsOneWidget);
      expect(find.text('Rynek'), findsOneWidget);
      await tapOn(tester, find.text('Otwórz na stronie'));
      expect(phone.calls, contains('openWebsite https://grafikomat.test/kierownik/lokal/l1/dyspozycje'));
      expect(find.textContaining('Nie udało się otworzyć przeglądarki'), findsNothing);

      // Back to the manager's tabs.
      await tapOn(tester, find.byType(BackButton));
      expect(location(container), managerHome);
    });
  });

  group('"Na stronie"', () {
    testWidgets('takes any address of the manager\'s panel the app does not have', (tester) async {
      final container = await startManager(tester, managerServer(), at: '/kierownik/lokal/l1/grafik?okres=p1');
      expect(websiteAddress(location(container)), '/kierownik/lokal/l1/grafik?okres=p1');
      expect(find.text('Grafik lokalu'), findsOneWidget);
    });

    testWidgets('says which address to type when no browser opens', (tester) async {
      final phone = FakePhone()..browser = false;
      await startManager(tester, managerServer(), at: websiteRoute('/kierownik/pracownicy'), phone: phone);
      expect(find.text('Pracownicy'), findsOneWidget);
      await tapOn(tester, find.text('Otwórz na stronie'));
      expect(
        find.text('Nie udało się otworzyć przeglądarki. Wpisz w niej adres https://grafikomat.test.'),
        findsOneWidget,
      );
    });

    testWidgets('opens only addresses of the manager\'s panel', (tester) async {
      final phone = FakePhone();
      await startManager(
        tester,
        managerServer(),
        at: '/kierownik/na-stronie?adres=${Uri.encodeQueryComponent('https://example.com/kierownik')}',
        phone: phone,
      );
      expect(find.text('Panel kierownika'), findsOneWidget);
      await tapOn(tester, find.text('Otwórz na stronie'));
      expect(phone.calls, contains('openWebsite https://grafikomat.test/kierownik'));
    });
  });

  test('knows the website\'s screens by their addresses', () {
    expect(websitePath('/kierownik/lokal/l1/grafik?okres=p1'), '/kierownik/lokal/l1/grafik?okres=p1');
    expect(websitePath('/kierownik/../../konto'), '/kierownik');
    expect(websitePath('//example.com/kierownik'), '/kierownik');
    expect(websitePath(null), '/kierownik');
    expect(websitePath('/kierownik/dostep'), '/kierownik');
    expect(isManagerPath('/kierownik'), isTrue);
    expect(isManagerPath('/kierownikowi'), isFalse);
  });
}
