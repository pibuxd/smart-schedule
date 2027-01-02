import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/errors.dart';
import 'package:grafikomat/api/generated/exports.dart';
import 'package:grafikomat/features/notifications/notifications_data.dart';
import 'package:grafikomat/features/notifications/target.dart';
import 'package:grafikomat/native/phone.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/session/session.dart';
import 'package:material_ui/material_ui.dart';

import '../helpers.dart';

// The website's `NotificationsScreen.test.tsx` and `PhonePushSwitch.test.tsx`, case by case, plus what only the
// app does: the badge on the tab, and a tapped push notification opening its screen.

final now = DateTime(2026, 12, 3, 15);

Map<String, Object?> notification(
  String id,
  String text, {
  required DateTime at,
  required String kind,
  String? path,
  bool read = false,
}) => {
  'id': id,
  'kind': kind,
  'text': text,
  'link': 'none',
  'path': path,
  'created_at': at.toUtc().toIso8601String(),
  'read': read,
};

final offered = notification(
  'n1',
  'Ola Kos oddaje zmianę: pt. 04.12, 06:00–14:00, Sprzedawca, Rynek.',
  at: DateTime(2026, 12, 3, 14, 5),
  kind: 'shift_offered',
  path: '/grafik?oferta=o1',
);

final published = notification(
  'n2',
  'Jest nowy grafik na okres pon. 07.12 – niedz. 13.12 (Rynek). Sprawdź swoje zmiany.',
  at: DateTime(2026, 12, 1, 9, 30),
  kind: 'schedule_published',
  path: '/grafik?dzien=2026-12-07',
  read: true,
);

Map<String, Object?> listOf(List<Map<String, Object?>> notifications) => {
  'notifications': notifications,
  'unread': notifications.where((n) => n['read'] != true).length,
};

const firstCompany = {
  'id': 'c1',
  'name': 'Piekarnia Pod Lipą',
  'role': 'employee',
  'read_only': false,
  'works_shifts': true,
};
const secondCompany = {
  'id': 'c2',
  'name': 'Kawiarnia Róża',
  'role': 'employee',
  'read_only': false,
  'works_shifts': true,
};

/// The app logged in, with [list] answering every read of the notifications (called anew, so a test can change it).
FakeServer server({
  required List<Map<String, Object?>> Function() list,
  List<Map<String, Object?>> companies = const [firstCompany],
}) {
  return FakeServer()
    ..on('GET /api/me', (_) => Reply(200, meJson(companies: companies)))
    ..on('GET /api/me/notifications', (_) => Reply(200, listOf(list())))
    ..on(
      'GET /api/me/calendar',
      (sent) => Reply(200, {
        'start': sent.query['start'],
        'end': sent.query['end'],
        'days': [],
        'locked': [],
        'unpublished': [],
        'period': null,
        'submitted_at': null,
        'location_names': ['Rynek'],
      }),
    );
}

Future<ProviderContainer> start(
  WidgetTester tester,
  FakeServer server, {
  String at = '/powiadomienia',
  FakePhone? phone,
  String? platform = 'android',
}) async {
  tester.view.physicalSize = const Size(1170, 2532);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final container = await pumpApp(
    tester,
    server,
    stored: {Prefs.sessionKey: 'k'},
    clock: () => now,
    phone: phone,
    platform: platform,
  );
  container.read(routerProvider).go(at);
  await settle(tester);
  return container;
}

String location(ProviderContainer container) =>
    container.read(routerProvider).routerDelegate.currentConfiguration.uri.toString();

/// The number on the bell of "Powiadomienia".
Finder badge(String count) => find.descendant(of: find.byType(Badge), matching: find.text(count));

Finder get pushSwitch => find.byType(SwitchListTile);

bool switchedOn(WidgetTester tester) => tester.widget<SwitchListTile>(pushSwitch).value;

void main() {
  // The website's `target.test.ts`.
  group('the button', () {
    ({String to, String label})? target(String kind, String? path) =>
        targetOf(NotificationOut.fromJson(notification('n', '', at: now, kind: kind, path: path)));
    String? label(String kind, String? path) => target(kind, path)?.label;

    test('opens exactly what the notification is about and says what it is', () {
      expect(target('shift_offered', '/grafik?oferta=o1'), (to: '/grafik?oferta=o1', label: 'Zobacz tę zmianę'));
      expect(target('availability_requested', '/kiedy-moge?miesiac=2027-02'), (
        to: '/kiedy-moge?miesiac=2027-02',
        label: 'Zaznacz, kiedy możesz',
      ));
      expect(label('claim_approved', '/grafik?dzien=2027-02-04'), 'Zobacz tę zmianę');
      // The shift is not mine any more: its day is there to see, the shift is not.
      expect(label('shift_unassigned', '/grafik?dzien=2027-02-04'), 'Zobacz „Mój grafik”');
      expect(label('schedule_published', '/grafik?dzien=2027-02-01'), 'Zobacz „Mój grafik”');
      expect(label('leave_approved', '/kiedy-moge?miesiac=2027-04'), 'Zobacz „Kiedy mogę”');
    });

    test("names the manager's screens, and says which of them are on the website", () {
      expect(target('offer_made', '/kierownik/oddane-zmiany?oferta=o1'), (
        to: '/kierownik/oddane-zmiany?oferta=o1',
        label: 'Otwórz „Oddane zmiany”',
      ));
      expect(label('leave_requested', '/kierownik/urlopy'), 'Otwórz „Urlopy”');
      expect(label('hours_reported', '/kierownik/godziny'), 'Otwórz „Godziny”');
      expect(target('request_for_manager', '/kierownik/lokal/l1/dyspozycje'), (
        to: '/kierownik/na-stronie?adres=%2Fkierownik%2Flokal%2Fl1%2Fdyspozycje',
        label: 'Otwórz „Dyspozycje” na stronie',
      ));
      expect(label('rules_changed', '/kierownik/historia?lokal=l1'), 'Otwórz „Historia zmian” na stronie');
      expect(label('shifts_freed', '/kierownik/lokal/l1/grafik?okres=p1'), 'Otwórz „Grafik” na stronie');
      expect(label('invitation_declined', '/kierownik/lokal/l1/pracownicy'), 'Otwórz „Pracownicy” na stronie');
      expect(label('made_manager', '/kierownik'), 'Otwórz „Lokale” na stronie');
    });

    test('is not there when there is nothing to open, or nothing this app knows', () {
      expect(target('bank_account_set', null), isNull);
      expect(target('something_new', '/nowy-ekran'), isNull);
    });
  });

  group('the list', () {
    testWidgets('marks older unread items without deleting the newest page', (tester) async {
      final rows = List.generate(50, (i) => {...published, 'id': 'item-$i'});
      var unread = 2;
      rows[0] = {...offered, 'id': 'visible'};
      final api = server(list: () => rows)
        ..on('GET /api/me/notifications', (_) => Reply(200, {'notifications': rows, 'unread': unread}))
        ..on('POST /api/me/notifications/read', (sent) {
          final body = sent.body as Map;
          if (body.containsKey('ids')) {
            expect(body['ids'], ['visible']);
            rows[0] = {...rows[0], 'read': true};
            unread = 1;
          } else {
            expect(body['company_id'], 'c1');
            unread = 0;
          }
          return const Reply(204);
        });
      await start(tester, api);
      final button = find.text('Oznacz wszystkie jako przeczytane');
      expect(button, findsOneWidget);
      await tester.ensureVisible(button);
      await tester.tap(button);
      await settle(tester);
      expect(unread, 0);
      expect(button, findsNothing);
      expect(find.textContaining('Ola Kos oddaje zmianę'), findsOneWidget);
    });

    testWidgets('lists notifications, highlights new ones and marks them as seen', (tester) async {
      final api = server(list: () => [offered, published])
        ..on('POST /api/me/notifications/read', (_) => const Reply(204));
      await start(tester, api);

      expect(find.textContaining('Ola Kos oddaje zmianę'), findsOneWidget);
      expect(find.text('Nowe'), findsOneWidget);
      expect(find.text('dzisiaj, 14:05'), findsOneWidget);
      expect(find.text('1.12, 9:30'), findsOneWidget);
      expect(find.text('Zobacz tę zmianę'), findsOneWidget);
      expect(find.text('Zobacz „Mój grafik”'), findsOneWidget);
      expect(api.sent('POST /api/me/notifications/read').single.body, {
        'company_id': 'c1',
        'ids': ['n1'],
      });
      expect(badge('1'), findsNothing); // seen: the bell has no number any more
    });

    testWidgets('opens "Kiedy mogę" on the month the manager asks about', (tester) async {
      final asked = notification(
        'n3',
        'Kierownik prosi o dyspozycje na okres pt. 01.01 – niedz. 31.01 (Rynek).',
        at: DateTime(2026, 12, 1, 9, 30),
        kind: 'availability_requested',
        path: '/kiedy-moge?miesiac=2027-01',
        read: true,
      );
      final container = await start(tester, server(list: () => [asked]));
      await tester.tap(find.text('Zaznacz, kiedy możesz'));
      await settle(tester);
      expect(location(container), '/kiedy-moge?miesiac=2027-01');
    });

    testWidgets('shows the days the manager has marked, with nothing to mark', (tester) async {
      final entered = notification(
        'n4',
        'Kierownik zmienił Twoje dyspozycje: wt. 05.01.',
        at: DateTime(2026, 12, 1, 9, 30),
        kind: 'availability_set',
        path: '/kiedy-moge?miesiac=2027-01',
        read: true,
      );
      final container = await start(tester, server(list: () => [entered]));
      expect(find.text('Zaznacz, kiedy możesz'), findsNothing);
      await tester.tap(find.text('Zobacz „Kiedy mogę”'));
      await settle(tester);
      expect(location(container), '/kiedy-moge?miesiac=2027-01');
    });

    testWidgets('opens its month again after the person has looked at another one', (tester) async {
      final reminder = notification(
        'n3',
        'Zaznacz dyspozycje na okres pt. 01.01 – niedz. 31.01 (Rynek).',
        at: DateTime(2026, 12, 1, 9, 30),
        kind: 'availability_requested',
        path: '/kiedy-moge?miesiac=2027-01',
        read: true,
      );
      final phone = FakePhone(available: true);
      final container = await start(tester, server(list: () => [reminder]), phone: phone);
      await tester.tap(find.text('Zaznacz, kiedy możesz'));
      await settle(tester);
      expect(find.text('Styczeń 2027'), findsOneWidget);

      // Another month, then the reminder on the list once more.
      await tester.tap(find.byTooltip('Następny miesiąc'));
      await settle(tester);
      expect(find.text('Luty 2027'), findsOneWidget);
      container.read(routerProvider).go('/powiadomienia');
      await settle(tester);
      await tester.tap(find.text('Zaznacz, kiedy możesz'));
      await settle(tester);
      expect(find.text('Styczeń 2027'), findsOneWidget);

      // The same through the notification on the phone.
      await tester.tap(find.byTooltip('Następny miesiąc'));
      await settle(tester);
      phone.tap({'recipient_id': 'u1', 'path': '/kiedy-moge?miesiac=2027-01', 'company_id': 'c1'}, id: 'n4');
      await settle(tester);
      expect(find.text('Styczeń 2027'), findsOneWidget);
    });

    testWidgets('removes one notification with the X and all with one button', (tester) async {
      var list = [offered, published];
      final api = server(list: () => list)
        ..on('DELETE /api/me/notifications/n1', (_) {
          list = [published];
          return const Reply(204);
        })
        ..on('DELETE /api/me/notifications', (_) {
          list = [];
          return const Reply(204);
        });
      await start(tester, api);

      await tester.tap(find.byTooltip('Usuń powiadomienie').first);
      await settle(tester);
      expect(find.textContaining('Ola Kos oddaje zmianę'), findsNothing);
      expect(api.sent('DELETE /api/me/notifications/n1'), hasLength(1));
      expect(find.textContaining('Jest nowy grafik'), findsOneWidget);

      await tester.tap(find.text('Usuń wszystkie'));
      await settle(tester);
      expect(find.text('Nie masz powiadomień'), findsOneWidget);
      expect(api.sent('DELETE /api/me/notifications').single.query, {'company_id': 'c1'});
    });

    testWidgets('opens from a tap on its words, and only the X removes it', (tester) async {
      final api = server(list: () => [published])
        ..on('GET /api/me/schedule', (_) => Reply(200, scheduleJson()))
        ..on('DELETE /api/me/notifications/n2', (_) => const Reply(503));
      final container = await start(tester, api);
      await tester.tap(find.byTooltip('Usuń powiadomienie'));
      await settle(tester);
      expect(location(container), '/powiadomienia');
      await tester.tap(find.textContaining('Jest nowy grafik'));
      await settle(tester);
      expect(location(container), startsWith('/grafik'));
      expect(api.sent('DELETE /api/me/notifications/n2'), hasLength(1));
    });

    testWidgets('brings a notification back and says so when it could not be removed', (tester) async {
      final api = server(list: () => [published])..on('DELETE /api/me/notifications/n2', (_) => const Reply(503));
      await start(tester, api);
      await tester.tap(find.byTooltip('Usuń powiadomienie'));
      await settle(tester);
      expect(find.textContaining('Jest nowy grafik'), findsOneWidget);
      expect(find.text(serverProblem), findsOneWidget);
    });

    testWidgets('explains what will appear when there is nothing', (tester) async {
      await start(tester, server(list: () => []));
      expect(find.text('Nie masz powiadomień'), findsOneWidget);
      expect(find.text('Zobaczysz tu prośbę o dyspozycje, nowy grafik i zmiany do wzięcia.'), findsOneWidget);
    });

    testWidgets('shows a plain error with a retry button', (tester) async {
      var failing = true;
      final api = server(list: () => [published])
        ..on('GET /api/me/notifications', (_) => failing ? const Reply(500, {}) : Reply(200, listOf([published])));
      await start(tester, api);
      expect(find.textContaining('Nie udało się wczytać powiadomień.'), findsOneWidget);

      failing = false;
      await tester.tap(find.text('Spróbuj jeszcze raz'));
      await settle(tester);
      expect(find.textContaining('Jest nowy grafik'), findsOneWidget);
    });

    test('says when in plain words', () {
      expect(whenText(DateTime(2026, 12, 2, 9, 30), now), 'wczoraj, 9:30');
      expect(whenText(DateTime(2026, 11, 28, 18), now), '28.11, 18:00');
      expect(whenText(DateTime(2026, 12, 3, 0, 5), now), 'dzisiaj, 0:05');
    });
  });

  group('the bell on the tab', () {
    testWidgets('shows how many are new until the person opens the tab', (tester) async {
      final api = server(list: () => [offered, published])
        ..on('POST /api/me/notifications/read', (_) => const Reply(204));
      final container = await start(tester, api, at: '/grafik');
      expect(badge('1'), findsWidgets);
      expect(api.sent('POST /api/me/notifications/read'), isEmpty);

      container.read(routerProvider).go('/powiadomienia');
      await settle(tester);
      expect(api.sent('POST /api/me/notifications/read'), hasLength(1));
      expect(badge('1'), findsNothing);
    });

    testWidgets('marks as seen only what the person looks at, not a list left open on another tab', (tester) async {
      var list = [published];
      final phone = FakePhone();
      final api = server(list: () => list)..on('POST /api/me/notifications/read', (_) => const Reply(204));
      final container = await start(tester, api, phone: phone);
      container.read(routerProvider).go('/grafik');
      await settle(tester);

      list = [offered, published];
      phone.receive(); // a push comes while the app is open
      await settle(tester);
      expect(badge('1'), findsWidgets);
      expect(api.sent('POST /api/me/notifications/read'), isEmpty);

      container.read(routerProvider).go('/powiadomienia');
      await settle(tester);
      expect(api.sent('POST /api/me/notifications/read').single.body, {
        'company_id': 'c1',
        'ids': ['n1'],
      });
    });

    testWidgets('looks for new notifications every minute', (tester) async {
      final api = server(list: () => []);
      await start(tester, api, at: '/grafik');
      final before = api.sent('GET /api/me/notifications').length;
      await tester.pump(notificationsRefresh);
      await settle(tester);
      expect(api.sent('GET /api/me/notifications').length, before + 1);
    });

    testWidgets('says "9+" above nine', (tester) async {
      final many = [
        for (var i = 0; i < 12; i++)
          notification('m$i', 'Powiadomienie $i', at: DateTime(2026, 12, 3, 10, i), kind: 'shift_offered'),
      ];
      await start(tester, server(list: () => many), at: '/grafik');
      expect(badge('9+'), findsWidgets);
    });
  });

  group('"Na tym telefonie"', () {
    testWidgets('turns push off for this phone', (tester) async {
      final api = server(list: () => [])..on('DELETE /api/me/push-devices', (_) => const Reply(204));
      await start(tester, api, phone: FakePhone(available: true));
      expect(find.text('Na tym telefonie'), findsOneWidget);
      expect(switchedOn(tester), isTrue);

      await tester.tap(pushSwitch);
      await settle(tester);
      expect(switchedOn(tester), isFalse);
      expect(api.sent('DELETE /api/me/push-devices'), hasLength(1));
    });

    testWidgets('says so when the server could not be told, and stays on', (tester) async {
      final api = server(list: () => [])..on('DELETE /api/me/push-devices', (_) => const Reply(503));
      await start(tester, api, phone: FakePhone(available: true));
      await tester.tap(pushSwitch);
      await settle(tester);
      expect(find.text('Nie udało się wyłączyć. Sprawdź internet i spróbuj jeszcze raz.'), findsOneWidget);
      expect(switchedOn(tester), isTrue);
    });

    testWidgets('points to the phone settings when the phone blocks the notifications', (tester) async {
      final phone = FakePhone(available: true, permission: PushPermission.denied);
      await start(tester, server(list: () => []), phone: phone);
      expect(tester.widget<SwitchListTile>(pushSwitch).onChanged, isNull);
      expect(find.text('Zezwól na powiadomienia w ustawieniach telefonu.'), findsOneWidget);

      await tester.tap(find.text('Otwórz ustawienia telefonu'));
      await settle(tester);
      expect(phone.calls, contains('openNotificationSettings'));
    });

    testWidgets('is off until the system allowed the notifications, and turning it on asks', (tester) async {
      // A new person who left the system's question at login without an answer.
      final phone = FakePhone(available: true, permission: PushPermission.notAsked, answer: PushPermission.notAsked);
      final api = server(list: () => []);
      await start(tester, api, phone: phone);
      expect(switchedOn(tester), isFalse);
      expect(tester.widget<SwitchListTile>(pushSwitch).onChanged, isNotNull);

      phone.answer = PushPermission.granted;
      await tester.tap(pushSwitch);
      await settle(tester);
      expect(phone.calls, contains('askPushPermission'));
      expect(switchedOn(tester), isTrue);
    });

    testWidgets('offers a retry after the server rejects registration and updates the switch on success', (
      tester,
    ) async {
      final api = server(list: () => [])..on('POST /api/me/push-devices', (_) => const Reply(503));
      await start(tester, api, phone: FakePhone(available: true), platform: 'ios');
      expect(switchedOn(tester), isFalse);
      expect(find.text('Nie udało się włączyć powiadomień. Spróbuj ponownie.'), findsOneWidget);
      api.on('POST /api/me/push-devices', (_) => const Reply(204));
      await tester.tap(pushSwitch);
      await settle(tester);
      expect(switchedOn(tester), isTrue);
      expect(api.sent('POST /api/me/push-devices'), hasLength(2));
    });

    testWidgets('asks the phone again when it did not answer at first', (tester) async {
      final phone = FakePhone(available: true)..unanswered = 2;
      await start(tester, server(list: () => []), phone: phone);
      expect(find.text('Na tym telefonie'), findsNothing);
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 2));
      await settle(tester);
      expect(find.text('Na tym telefonie'), findsOneWidget);
      expect(switchedOn(tester), isTrue);
    });

    testWidgets('says "Na tym urządzeniu" on a tablet', (tester) async {
      await start(
        tester,
        server(list: () => []),
        phone: FakePhone(available: true, permission: PushPermission.denied),
      );
      tester.view.physicalSize = const Size(2048, 2732);
      tester.view.devicePixelRatio = 2;
      await settle(tester);
      expect(find.text('Na tym urządzeniu'), findsOneWidget);
      expect(find.text('Zezwól na powiadomienia w ustawieniach urządzenia.'), findsOneWidget);
    });

    testWidgets('is not there in a build without push', (tester) async {
      await start(tester, server(list: () => []), phone: FakePhone());
      expect(find.text('Nie masz powiadomień'), findsOneWidget);
      expect(find.text('Na tym telefonie'), findsNothing);
    });

    testWidgets('is not there outside a phone', (tester) async {
      await start(tester, server(list: () => []), phone: FakePhone(available: true), platform: null);
      expect(find.text('Nie masz powiadomień'), findsOneWidget);
      expect(find.text('Na tym telefonie'), findsNothing);
    });
  });

  group('a tapped push notification', () {
    testWidgets('opens its screen in its company, over whatever was open', (tester) async {
      final phone = FakePhone(available: true);
      final api = server(list: () => [], companies: [firstCompany, secondCompany]);
      final container = await start(tester, api, at: '/grafik', phone: phone);
      final navigator = container.read(routerProvider).routerDelegate.navigatorKey.currentState!;
      // Something opened over the tabs, like the chat.
      unawaited(navigator.push(MaterialPageRoute<void>(builder: (_) => const Scaffold(body: Text('Nad zakładkami')))));
      await settle(tester);
      expect(find.text('Nad zakładkami'), findsOneWidget);

      phone.tap({'recipient_id': 'u1', 'path': '/kiedy-moge?miesiac=2026-12', 'company_id': 'c2'}, id: 'n9');
      await settle(tester);
      expect(find.text('Nad zakładkami'), findsNothing);
      expect(location(container), '/kiedy-moge?miesiac=2026-12');
      expect((container.read(sessionProvider) as SessionReady).company?.id, 'c2');
    });

    testWidgets('about a former company or another person leaves the screen in place', (tester) async {
      final phone = FakePhone(available: true);
      final container = await start(
        tester,
        server(list: () => []),
        at: '/grafik',
        phone: phone,
      );
      phone.tap({'recipient_id': 'u1', 'path': '/powiadomienia', 'company_id': 'c-gone'});
      await settle(tester);
      expect(location(container), '/grafik');
      phone.tap({'recipient_id': 'other-user', 'path': '/powiadomienia', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/grafik');
      phone.tap({'path': '/powiadomienia', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/grafik');
      expect((container.read(sessionProvider) as SessionReady).company?.id, 'c1');
    });

    testWidgets('that started the app opens its screen once the person is known', (tester) async {
      final phone = FakePhone(available: true)
        ..tap({'recipient_id': 'u1', 'path': '/kiedy-moge?miesiac=2027-01', 'company_id': 'c1'}, id: 'n1');
      tester.view.physicalSize = const Size(1170, 2532);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      final container = await pumpApp(
        tester,
        server(list: () => []),
        stored: {Prefs.sessionKey: 'k'},
        clock: () => now,
        phone: phone,
      );
      expect(location(container), '/kiedy-moge?miesiac=2027-01');
    });

    testWidgets('about a screen the app does not know opens the notification on "Powiadomienia"', (tester) async {
      final phone = FakePhone(available: true);
      final container = await start(
        tester,
        server(list: () => [offered]),
        at: '/grafik',
        phone: phone,
      );
      // A screen of a newer server.
      phone.tap({'recipient_id': 'u1', 'path': '/nowy-ekran?oferta=6a1e', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/powiadomienia');
      expect(find.textContaining('Ola Kos oddaje zmianę'), findsOneWidget);
    });

    testWidgets('about the manager\'s screens takes an employee to their own schedule', (tester) async {
      final phone = FakePhone(available: true);
      final container = await start(
        tester,
        server(list: () => [offered]),
        at: '/powiadomienia',
        phone: phone,
      );
      phone.tap({'recipient_id': 'u1', 'path': '/kierownik/oddane-zmiany?oferta=6a1e', 'company_id': 'c1'});
      await settle(tester);
      expect(location(container), '/grafik');
    });

    testWidgets('that leads outside the app opens nothing', (tester) async {
      final phone = FakePhone(available: true);
      final container = await start(
        tester,
        server(list: () => []),
        at: '/grafik',
        phone: phone,
      );
      phone.tap({'recipient_id': 'u1', 'path': 'https://evil.example/grafik'});
      await settle(tester);
      expect(location(container), '/grafik');
    });

    testWidgets('registers the phone after login, for this session', (tester) async {
      final api = server(list: () => []);
      await start(tester, api, phone: FakePhone(available: true), platform: 'ios');
      final registered = api.sent('POST /api/me/push-devices').single;
      expect(registered.body, {'platform': 'ios', 'token': 'phone-token'});
      expect(registered.headers['X-Grafikomat-Session'], 'k');
    });

    testWidgets('asks a person who refused only once, also when they come back to the app', (tester) async {
      // Android still lets the app ask after the first refusal ("notAsked").
      final phone = FakePhone(available: true, permission: PushPermission.notAsked, answer: PushPermission.notAsked);
      final api = server(list: () => []);
      await start(tester, api, phone: phone);
      expect(phone.calls.where((call) => call == 'askPushPermission'), hasLength(1));
      final reads = api.sent('GET /api/me').length;
      await comeBack(tester);
      expect(api.sent('GET /api/me').length, greaterThan(reads));
      expect(phone.calls.where((call) => call == 'askPushPermission'), hasLength(1));
    });
  });
}
