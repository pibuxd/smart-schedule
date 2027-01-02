import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/features/requests/ai_consent.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/session/session.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers.dart';

/// "Twoje dane" at the top right: a button with the words (an icon only beside a manager's "Mój grafik").
final myDataButton = find.ancestor(
  of: find.text('Twoje dane'),
  matching: find.byWidgetPredicate((widget) => widget is ButtonStyleButton),
);

void main() {
  testWidgets('logs in with the phone number and the SMS code, then opens "Mój grafik"', (tester) async {
    var loggedIn = false;
    final server = FakeServer()
      ..on('GET /api/me', (_) => loggedIn ? Reply(200, meJson()) : const Reply(401, {'detail': 'Zaloguj się.'}))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 60}),
      )
      ..on('POST /api/auth/verify-code', (_) {
        loggedIn = true;
        return Reply(200, meJson(), {'X-Grafikomat-Session': 'fresh'});
      });
    final container = await pumpApp(tester, server);

    expect(find.text('Zaloguj się'), findsOneWidget);
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    expect(find.text('Wpisz 9 cyfr numeru, na przykład 512 345 678.'), findsOneWidget);
    expect(server.sent('POST /api/auth/request-code'), isEmpty);

    await tester.enterText(find.byType(TextField), '511 200 002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    expect(server.sent('POST /api/auth/request-code').single.body, {'phone': '+48511200002', 'purpose': 'login'});
    expect(find.text('Wpisz kod z SMS-a'), findsOneWidget);
    final semantics = tester.ensureSemantics();
    expect(find.bySemanticsLabel('Kod z SMS-a, 6 cyfr'), findsOneWidget);
    semantics.dispose();
    expect(find.textContaining('+48\u00a0511\u00a0200\u00a0002', findRichText: true), findsOneWidget);
    expect(find.text('Nowy kod możesz dostać za 1:00.'), findsOneWidget);

    await tester.enterText(find.byType(TextField), '123456');
    await settle(tester);
    expect(server.sent('POST /api/auth/verify-code').single.body, {'phone': '+48511200002', 'code': '123456'});
    expect(container.read(prefsProvider).get(Prefs.sessionKey), 'fresh');
    expect(find.text('Mój grafik'), findsWidgets);
    expect(find.text('Kiedy mogę'), findsOneWidget);
    expect(find.text('Powiadomienia'), findsOneWidget);
  });

  testWidgets('the new code waits right under the boxes, above the keyboard, and another number right over them', (
    tester,
  ) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => const Reply(401))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 2}),
      );
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(390, 844);
    addTearDown(tester.view.reset);
    await pumpApp(tester, server);
    await tester.enterText(find.byType(TextField), '511 200 002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    expect(find.textContaining('SMS poszedł na numer ', findRichText: true), findsOneWidget);

    tester.view.viewInsets = const FakeViewPadding(bottom: 336);
    await tester.pump(const Duration(seconds: 3));
    final again = tester.getRect(find.widgetWithText(OutlinedButton, 'Wyślij kod jeszcze raz'));
    final boxes = tester.getRect(find.byType(TextField));
    expect(again.top, greaterThan(boxes.bottom));
    expect(again.bottom, lessThan(844 - 336));
    expect(tester.getRect(find.text('Zmień numer telefonu')).bottom, lessThan(boxes.top));

    await tester.tap(find.text('Zmień numer telefonu'));
    await settle(tester);
    expect(find.text('Zaloguj się'), findsOneWidget);
  });

  testWidgets('restores a live SMS challenge with the remaining cooldown and forgets an expired one', (tester) async {
    final store = MemoryStore();
    var now = DateTime.utc(2026, 12, 2, 12);
    final server = FakeServer()
      ..on('GET /api/me', (_) => const Reply(401))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 60}),
      );
    Future<void> start() => pumpApp(tester, server, storage: store, clock: () => now);
    await start();
    await tester.enterText(find.byType(TextField), '511 200 002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    await tester.enterText(find.byType(TextField), '123');
    await tester.pumpWidget(const SizedBox());
    now = now.add(const Duration(seconds: 25));
    await start();
    expect(find.text('Wpisz kod z SMS-a'), findsOneWidget);
    expect(find.text('Nowy kod możesz dostać za 0:35.'), findsOneWidget);
    expect(tester.widget<TextField>(find.byType(TextField)).controller!.text, isEmpty);
    expect(server.sent('POST /api/auth/request-code'), hasLength(1));
    await tester.pumpWidget(const SizedBox());
    now = now.add(const Duration(minutes: 10));
    await start();
    expect(find.text('Zaloguj się'), findsOneWidget);
    expect(store.values.containsKey(Prefs.challengeKey), isFalse);
  });

  testWidgets('the number field has one even grey frame like the code\'s boxes, in the accent while typing', (
    tester,
  ) async {
    await pumpApp(tester, FakeServer()..on('GET /api/me', (_) => const Reply(401, {'detail': 'Zaloguj się.'})));
    BoxDecoration frame() => tester
        .widgetList<Container>(find.byType(Container))
        .map((c) => c.foregroundDecoration)
        .whereType<BoxDecoration>()
        .single;
    // Drawn over the grey country part, so the frame is the same all round.
    expect((frame().border! as Border).left.color, AppColors.control);
    await tester.tap(find.byType(TextField));
    await settle(tester);
    expect((frame().border! as Border).left.color, AppColors.accent);
  });

  testWidgets('the number and its country can be found and used with a screen reader', (tester) async {
    final semantics = tester.ensureSemantics();
    await pumpApp(tester, FakeServer()..on('GET /api/me', (_) => const Reply(401)));
    // By its name, not only by the example inside it ("512 345 678").
    expect(find.bySemanticsLabel(RegExp('^Numer telefonu\n')), findsOneWidget);
    tester.semantics.tap(find.semantics.byLabel('Kraj numeru: Polska'));
    await settle(tester);
    expect(find.text('Ukraina +380'), findsOneWidget);
    semantics.dispose();
  });

  testWidgets('a wrong code says what the server said', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => const Reply(401))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 0}),
      )
      ..on('POST /api/auth/verify-code', (_) => const Reply(400, {'detail': 'Kod jest nieprawidłowy.'}));
    await pumpApp(tester, server);
    await tester.enterText(find.byType(TextField), '511200002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    await tester.enterText(find.byType(TextField), '000000');
    await settle(tester);
    expect(find.text('Kod jest nieprawidłowy.'), findsOneWidget);
    expect(find.text('Wyślij kod jeszcze raz'), findsOneWidget);
  });

  testWidgets('touching the boxes after a wrong code does not send it again', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => const Reply(401))
      ..on(
        'POST /api/auth/request-code',
        (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 300, 'resend_after_s': 60}),
      )
      ..on(
        'POST /api/auth/verify-code',
        (_) => const Reply(400, {'detail': 'Ten kod jest nieprawidłowy. Pozostało prób: 4.'}),
      );
    await pumpApp(tester, server);
    await tester.enterText(find.byType(TextField), '511 200 002');
    await tester.tap(find.text('Wyślij kod SMS'));
    await settle(tester);
    await tester.enterText(find.byType(TextField), '123456');
    await settle(tester);

    // Putting the cursor where the wrong digit is: every touch used up one of the five tries.
    final boxes = tester.getRect(find.byType(TextField));
    for (final x in [10.0, 40.0, 10.0]) {
      await tester.tapAt(Offset(boxes.left + x, boxes.center.dy));
      await tester.pump(const Duration(milliseconds: 400));
      await settle(tester);
    }
    expect(server.sent('POST /api/auth/verify-code'), hasLength(1));
    expect(find.textContaining('Pozostało prób: 4'), findsOneWidget);

    await tester.enterText(find.byType(TextField), '12345');
    await tester.enterText(find.byType(TextField), '123457');
    await settle(tester);
    expect(server.sent('POST /api/auth/verify-code').last.body, {'phone': '+48511200002', 'code': '123457'});
  });

  testWidgets('an ended session sends the person to login and says why', (tester) async {
    final server = FakeServer()..on('GET /api/me', (_) => const Reply(401, {'detail': 'Zaloguj się.'}));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'expired'});
    expect(find.text('Zaloguj się'), findsOneWidget);
    expect(find.text('Sesja wygasła. Zaloguj się jeszcze raz. To, co już zapisane, zostało.'), findsOneWidget);
  });

  testWidgets('a person without a company accepts an invitation and gets the tabs', (tester) async {
    var accepted = false;
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, accepted ? meJson() : meJson(companies: [], pendingInvitations: 1)))
      ..on(
        'GET /api/me/invitations',
        (_) => Reply(200, [
          if (!accepted)
            {
              'id': 'i1',
              'company_name': 'Piekarnia Pod Lipą',
              'location_name': 'Lipowa',
              'location_address': 'ul. Lipowa 1',
              'role': 'employee',
              'invited_by_name': 'Ewa Malinowska',
              'created_at': '2026-11-27T10:00:00Z',
            },
        ]),
      )
      ..on('POST /api/invitations/i1/accept', (_) {
        accepted = true;
        return const Reply(200, {
          'id': 'i1',
          'company_name': 'Piekarnia Pod Lipą',
          'location_name': 'Lipowa',
          'location_address': 'ul. Lipowa 1',
          'role': 'employee',
          'invited_by_name': 'Ewa Malinowska',
          'created_at': '2026-11-27T10:00:00Z',
        });
      });
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    expect(find.text('Zaproszenia do pracy'), findsOneWidget);
    expect(find.text('Ewa Malinowska'), findsOneWidget);
    await tester.tap(find.text('Przyjmij zaproszenie'));
    await settle(tester);
    expect(find.text('Mój grafik'), findsWidgets);
  });

  testWidgets('an invitation says who it is for only to a new person, and asks before it is declined', (tester) async {
    var waiting = true;
    final answers = <String>[];
    const invitation = {
      'id': 'i1',
      'company_name': 'Piekarnia Pod Lipą',
      'location_name': 'Lipowa',
      'location_address': '',
      'role': 'employee',
      'invited_by_name': '',
      'first_name': 'Zofia',
      'created_at': '2026-11-27T10:00:00Z',
    };
    FakeServer server(Map<String, dynamic> me) => FakeServer()
      ..on('GET /api/me', (_) => Reply(200, me))
      ..on('GET /api/me/invitations', (_) => Reply(200, [if (waiting) invitation]))
      ..on('POST /api/invitations/i1/decline', (_) {
        answers.add('no');
        waiting = false;
        return const Reply(200, invitation);
      });
    final newcomer = meJson(companies: [], pendingInvitations: 1)..['first_name'] = '';
    await pumpApp(tester, server(newcomer), stored: {Prefs.sessionKey: 'k'});
    expect(find.text('Piekarnia Pod Lipą zaprasza Cię do pracy'), findsOneWidget);
    expect(find.text('Dla'), findsOneWidget);
    expect(find.text('Zofia'), findsOneWidget);
    await tester.tap(find.text('Odrzuć zaproszenie'));
    await settle(tester);
    expect(answers, isEmpty);
    await tester.tap(find.text('Tak, odrzucam'));
    await settle(tester);
    expect(answers, ['no']);
    expect(find.text('Nie masz żadnych zaproszeń'), findsOneWidget);

    waiting = true;
    await pumpApp(tester, server(meJson(companies: [], pendingInvitations: 1)), stored: {Prefs.sessionKey: 'k'});
    expect(find.text('Lipowa'), findsOneWidget);
    expect(find.text('Dla'), findsNothing);
  });

  testWidgets('someone who works elsewhere too sees the company they have just joined', (tester) async {
    var joined = false;
    final companies = Completer<void>(); // the invitations are read first, so the card is gone before this answer
    const invitation = {
      'id': 'i1',
      'company_name': 'Kawiarnia Ratuszowa',
      'location_name': 'Ratusz',
      'location_address': '',
      'role': 'employee',
      'invited_by_name': '',
      'created_at': '2026-11-27T10:00:00Z',
    };
    final works = {'id': 'c1', 'name': 'Piekarnia Pod Lipą', 'role': 'employee', 'read_only': false};
    final server = FakeServer()
      ..on('GET /api/me', (_) async {
        if (joined) await companies.future;
        return Reply(
          200,
          meJson(
            companies: [
              works,
              if (joined) {...works, 'id': 'c2', 'name': 'Kawiarnia Ratuszowa'},
            ],
            pendingInvitations: joined ? 0 : 1,
          ),
        );
      })
      ..on('GET /api/me/invitations', (_) => Reply(200, [if (!joined) invitation]))
      ..on('POST /api/invitations/i1/accept', (_) {
        joined = true;
        return const Reply(200, invitation);
      });
    final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.ensureVisible(find.text('Przyjmij zaproszenie'));
    await tester.tap(find.text('Przyjmij zaproszenie'));
    await settle(tester);
    expect(find.text('Przyjmij zaproszenie'), findsNothing);
    companies.complete();
    await settle(tester);
    expect((container.read(sessionProvider) as SessionReady).company?.id, 'c2');
    expect(find.text('Mój grafik'), findsWidgets);
  });

  group('invited to several locations at once', () {
    const places = ['Rynek', 'Dworcowa', 'Kazimierz', 'Podgórze'];

    /// The server with a manager's invitation to each of [places]; [refuse] answers for those that cannot be accepted.
    (FakeServer, Set<String>) invited({Map<String, Reply> refuse = const {}}) {
      final waiting = {...places};
      var joined = false;
      final server = FakeServer()
        ..on(
          'GET /api/me',
          (_) => Reply(
            200,
            meJson(
              companies: [
                if (joined) {'id': 'c1', 'name': 'Piekarnia', 'role': 'employee', 'read_only': false},
              ],
              pendingInvitations: waiting.length,
            ),
          ),
        )
        ..on(
          'GET /api/me/invitations',
          (_) => Reply(200, [
            for (final place in places)
              if (waiting.contains(place)) _managerInvitation(place),
          ]),
        );
      for (final (i, place) in places.indexed) {
        server.on('POST /api/invitations/i$i/accept', (_) {
          final refusal = refuse[place];
          if (refusal == null || refusal.status == 409) waiting.remove(place);
          if (refusal != null) return refusal;
          joined = true;
          return Reply(200, _managerInvitation(place));
        });
      }
      return (server, waiting);
    }

    testWidgets('says first how many wait and where, and accepts them with one button', (tester) async {
      final (server, waiting) = invited();
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      expect(find.text('Masz 4 zaproszenia'), findsOneWidget);
      for (final place in places) {
        expect(find.text('$place, kierownik', findRichText: true), findsOneWidget);
      }
      await tester.tap(find.text('Przyjmij wszystkie'));
      await settle(tester);
      expect(waiting, isEmpty);
      expect(find.text('Mój grafik'), findsWidgets);
    });

    testWidgets('accepts the rest when one has been taken back, and says which', (tester) async {
      final (server, waiting) = invited(
        refuse: {
          'Dworcowa': const Reply(409, {'detail': 'To zaproszenie nie jest już aktualne.'}),
        },
      );
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(find.text('Przyjmij wszystkie'));
      await settle(tester);
      expect(waiting, isEmpty);
      expect(find.text('Dworcowa: To zaproszenie nie jest już aktualne.'), findsOneWidget);
    });

    testWidgets('stops when the server fails and keeps what still waits', (tester) async {
      final (server, waiting) = invited(refuse: {'Kazimierz': const Reply(500, {})});
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(find.text('Przyjmij wszystkie'));
      await settle(tester);
      expect(waiting, {'Kazimierz', 'Podgórze'});
      expect(find.text('Masz 2 zaproszenia'), findsOneWidget);
      expect(find.textContaining('Kazimierz: '), findsOneWidget);
    });
  });

  testWidgets('an invitation taken back meanwhile goes away with a reason', (tester) async {
    var cancelled = false;
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson(companies: [], pendingInvitations: cancelled ? 0 : 1)))
      ..on(
        'GET /api/me/invitations',
        (_) => Reply(200, [
          if (!cancelled)
            {
              'id': 'i1',
              'company_name': 'Piekarnia Pod Lipą',
              'location_name': 'Lipowa',
              'location_address': 'ul. Lipowa 1',
              'role': 'employee',
              'invited_by_name': 'Ewa Malinowska',
              'created_at': '2026-11-27T10:00:00Z',
            },
        ]),
      )
      ..on('POST /api/invitations/i1/accept', (_) {
        cancelled = true;
        return const Reply(409, {'detail': 'To zaproszenie jest już nieaktualne.'});
      });
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.tap(find.text('Przyjmij zaproszenie'));
    await settle(tester);
    expect(find.text('Przyjmij zaproszenie'), findsNothing);
    expect(find.text('To zaproszenie jest już nieaktualne.'), findsOneWidget);
  });

  testWidgets('an invitation from the Grafikomat team says the person will own the company', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson(companies: [], pendingInvitations: 1)))
      ..on(
        'GET /api/me/invitations',
        (_) => const Reply(200, [
          {
            'id': 'i3',
            'company_name': 'Bistro Pod Mostem',
            'location_name': 'Most',
            'location_address': 'ul. Mostowa 3',
            'role': 'owner',
            'invited_by_name': 'Zespół Grafikomatu',
            'created_at': '2026-12-14T10:00:00Z',
          },
        ]),
      );
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    expect(find.text('właściciel firmy'), findsOneWidget);
    expect(find.textContaining('ułożysz grafik i zaprosisz pracowników'), findsOneWidget);
    expect(find.text('Zespół Grafikomatu'), findsOneWidget);
  });

  testWidgets('a person with no company and no invitation learns where companies are set up', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson(companies: [])))
      ..on('GET /api/me/invitations', (_) => const Reply(200, []));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    expect(find.text('Nie masz żadnych zaproszeń'), findsOneWidget);
    expect(find.text('Prowadzisz lokal? Firmę założysz na stronie Grafikomatu.'), findsOneWidget);
    expect(find.text('Wróć do grafiku'), findsNothing);
  });

  testWidgets('a person who already works somewhere can leave an invitation for later', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson(pendingInvitations: 1)))
      ..on(
        'GET /api/me/invitations',
        (_) => const Reply(200, [
          {
            'id': 'i2',
            'company_name': 'Kawiarnia Pod Lipami',
            'location_name': 'Kazimierz',
            'location_address': 'ul. Szeroka 2',
            'role': 'employee',
            'invited_by_name': 'Rafał Kubacki',
            'created_at': '2026-11-27T10:00:00Z',
          },
        ]),
      );
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    expect(find.text('Zaproszenia do pracy'), findsOneWidget);
    await tester.tap(find.text('Wróć do grafiku'));
    await settle(tester);
    expect(find.text('Mój grafik'), findsWidgets);
    expect(find.text('Masz nowe zaproszenie do pracy. Zobacz'), findsOneWidget);
  });

  testWidgets('"Twoje dane" saves the name and sends the account number only when it changed', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson(bankAccount: '12 3456')))
      ..on('PATCH /api/me', (sent) => Reply(200, meJson(firstName: 'Aleksandra', bankAccount: '12 3456')));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.tap(myDataButton);
    await settle(tester);
    expect(find.text('Logujesz się numerem +48 511 200 002.'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Imię'), 'Aleksandra');
    await tester.tap(find.text('Zapisz dane'));
    await settle(tester);
    expect(server.sent('PATCH /api/me').single.body, {'first_name': 'Aleksandra', 'last_name': 'Nowak'});
    expect(find.text('Zapisane'), findsOneWidget);
  });

  testWidgets('"Twoje dane" withdraws the consent to the assistant on this phone', (tester) async {
    final server = FakeServer()..on('GET /api/me', (_) => Reply(200, meJson()));
    final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.tap(myDataButton);
    await settle(tester);
    final withdraw = find.text('Wycofaj zgodę na asystenta');
    await tester.scrollUntilVisible(withdraw, 200, scrollable: find.byType(Scrollable).first);
    // When the button is already built below the edge, the scroll above only jumps; lay it out before the tap.
    await tester.pump();
    await tester.tap(withdraw);
    await settle(tester);
    expect(container.read(prefsProvider).get(AiConsent.key('u1', AiScope.employee)), isNull);
    expect(withdraw, findsNothing);
  });

  testWidgets('"Twoje dane" says nothing about the assistant before the person agreed to it', (tester) async {
    final server = FakeServer()..on('GET /api/me', (_) => Reply(200, meJson()));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'}, aiConsent: false);
    await tester.tap(myDataButton);
    await settle(tester);
    expect(find.text('Wycofaj zgodę na asystenta'), findsNothing);
  });

  testWidgets('the login screen opens the privacy policy in the browser', (tester) async {
    final phone = FakePhone();
    final server = FakeServer()..on('GET /api/me', (_) => const Reply(401, {'detail': 'Zaloguj się.'}));
    await pumpApp(tester, server, phone: phone);
    final link = find.text('Polityka prywatności');
    await tester.ensureVisible(link);
    await tester.tap(link);
    await settle(tester);
    expect(phone.calls, contains('openWebsite https://grafikomat.test/prywatnosc'));
  });

  testWidgets('"Twoje dane" opens the privacy policy, or gives its address when no browser takes it', (tester) async {
    final phone = FakePhone()..browser = false;
    final server = FakeServer()..on('GET /api/me', (_) => Reply(200, meJson()));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'}, phone: phone);
    await tester.tap(myDataButton);
    await settle(tester);
    final link = find.text('Polityka prywatności');
    await tester.scrollUntilVisible(link, 200, scrollable: find.byType(Scrollable).first);
    await tester.tap(link);
    await settle(tester);
    expect(phone.calls, contains('openWebsite https://grafikomat.test/prywatnosc'));
    expect(find.textContaining('Wpisz w niej adres https://grafikomat.test/prywatnosc.'), findsOneWidget);
  });

  testWidgets('keeps a phone\'s line length in the middle of an iPad, standing and lying', (tester) async {
    addTearDown(tester.view.reset);
    Future<(double, double)> nameField(Size size, double ratio) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = ratio;
      await settle(tester);
      final rect = tester.getRect(find.widgetWithText(TextField, 'Imię'));
      return (rect.left, rect.width);
    }

    await pumpApp(
      tester,
      FakeServer()..on('GET /api/me', (_) => Reply(200, meJson())),
      stored: {Prefs.sessionKey: 'k'},
    );
    await tester.tap(myDataButton);
    await settle(tester);
    // A phone keeps the usual margin; an iPad 13" (1032 × 1376 points) the website's 560 px column.
    expect(await nameField(const Size(1170, 2532), 3), (16, 358));
    expect(await nameField(const Size(2064, 2752), 2), (252, 528));
    expect(await nameField(const Size(2752, 2064), 2), (424, 528));
  });

  testWidgets('"Wyloguj" that does not reach the server keeps the person logged in and says so', (tester) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson()))
      ..on('POST /api/auth/logout', (_) => const Reply(503));
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.tap(myDataButton);
    await settle(tester);
    await tester.tap(find.text('Wyloguj'));
    await settle(tester);
    expect(find.text('Nie udało się wylogować. Sesja trwa dalej. Sprawdź internet.'), findsOneWidget);
    expect(find.text('Twoje dane'), findsWidgets);
  });

  testWidgets('"Wyloguj" ends the session and opens the login screen', (tester) async {
    var loggedIn = true;
    final server = FakeServer()
      ..on('GET /api/me', (_) => loggedIn ? Reply(200, meJson()) : const Reply(401))
      ..on('POST /api/auth/logout', (_) {
        loggedIn = false;
        return const Reply(204, null, {'X-Grafikomat-Session': ''});
      });
    final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await tester.tap(myDataButton);
    await settle(tester);
    await tester.tap(find.text('Wyloguj'));
    await settle(tester);
    expect(find.text('Zaloguj się'), findsOneWidget);
    expect(container.read(prefsProvider).get(Prefs.sessionKey), isNull);
  });

  testWidgets('"Wyloguj" lets the phone go, so its notifications stop', (tester) async {
    var loggedIn = true;
    final phone = FakePhone(available: true);
    final server = FakeServer()
      ..on('GET /api/me', (_) => loggedIn ? Reply(200, meJson()) : const Reply(401))
      ..on('POST /api/auth/logout', (_) {
        loggedIn = false;
        return const Reply(204, null, {'X-Grafikomat-Session': ''});
      });
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'}, phone: phone);
    expect(server.sent('POST /api/me/push-devices').single.body, {'platform': 'android', 'token': 'phone-token'});

    await tester.tap(myDataButton);
    await settle(tester);
    await tester.tap(find.text('Wyloguj'));
    await settle(tester);
    expect(phone.calls, containsAllInOrder(['clearDelivered', 'unregisterFromPush']));
  });

  // The answer is what counts: the network may go right after it, and the person may have left the screen before it.
  group('takes the server at its word', () {
    late bool online;
    late bool loggedIn;
    late Completer<Reply> answer;

    /// Called inside a test, so that [answer] lives in the test's own time.
    FakeServer unsteady() {
      online = true;
      loggedIn = true;
      answer = Completer<Reply>();
      return FakeServer()..on('GET /api/me', (sent) {
        if (!online) throw DioException.connectionError(requestOptions: RequestOptions(), reason: 'no network');
        return loggedIn ? Reply(200, meJson()) : const Reply(401);
      });
    }

    testWidgets('and opens the app after the code', (tester) async {
      final server = unsteady()
        ..on(
          'POST /api/auth/request-code',
          (_) => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 60}),
        )
        ..on('POST /api/auth/verify-code', (_) {
          online = false;
          return Reply(200, meJson(), {'X-Grafikomat-Session': 'fresh'});
        });
      loggedIn = false;
      await pumpApp(tester, server);
      await tester.enterText(find.byType(TextField), '511 200 002');
      await tester.tap(find.text('Wyślij kod SMS'));
      await settle(tester);
      await tester.enterText(find.byType(TextField), '123456');
      await settle(tester);
      expect(find.text('Mój grafik'), findsWidgets);
    });

    testWidgets('and leaves nobody\'s data on the screen after "Wyloguj"', (tester) async {
      final server = unsteady()
        ..on('POST /api/auth/logout', (_) {
          online = false;
          return const Reply(204, null, {'X-Grafikomat-Session': ''});
        });
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(myDataButton);
      await settle(tester);
      await tester.tap(find.text('Wyloguj'));
      await settle(tester);
      expect(find.text('Zaloguj się'), findsOneWidget);
    });

    testWidgets('and leaves nobody\'s data on the screen when the session has ended', (tester) async {
      final server = unsteady();
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      server.on('GET /api/me/schedule', (_) {
        online = false;
        return const Reply(401, {'detail': 'Zaloguj się.'});
      });
      await comeBack(tester);
      expect(find.text('Zaloguj się'), findsOneWidget);
      expect(find.textContaining('Sesja wygasła.'), findsOneWidget);
    });

    testWidgets('and logs out also when the person went back before the answer', (tester) async {
      final server = unsteady()..on('POST /api/auth/logout', (_) => answer.future);
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(myDataButton);
      await settle(tester);
      await tester.tap(find.text('Wyloguj'));
      await settle(tester);
      await tester.binding.handlePopRoute();
      await settle(tester);
      expect(find.text('Wyloguj'), findsNothing);
      answer.complete(const Reply(204, null, {'X-Grafikomat-Session': ''}));
      await settle(tester);
      expect(find.text('Zaloguj się'), findsOneWidget);
    });

    testWidgets('and lets a deleted account go also when the person went back before the answer', (tester) async {
      final server = unsteady()
        ..on('GET /api/me/account-deletion', (_) => const Reply(200, {'keeps_history': false, 'handovers': []}))
        ..on('POST /api/me/delete-account', (_) => answer.future);
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(myDataButton);
      await settle(tester);
      await tester.ensureVisible(find.text('Usuń konto'));
      await settle(tester);
      await tester.tap(find.text('Usuń konto'));
      await settle(tester);
      await tester.tap(find.text('Usuń konto na zawsze'));
      await settle(tester);
      await tester.binding.handlePopRoute();
      await settle(tester);
      answer.complete(const Reply(204, null, {'X-Grafikomat-Session': ''}));
      await settle(tester);
      expect(find.text('Zaloguj się'), findsOneWidget);
    });

    testWidgets('and shows the saved data also when the person went back before the answer', (tester) async {
      final server = unsteady()..on('PATCH /api/me', (_) => answer.future);
      await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.tap(myDataButton);
      await settle(tester);
      await tester.enterText(find.widgetWithText(TextField, 'Numer konta do wypłaty'), '1111 2222');
      await tester.ensureVisible(find.text('Zapisz dane'));
      await tester.tap(find.text('Zapisz dane'));
      await settle(tester);
      await tester.binding.handlePopRoute();
      await settle(tester);
      online = false;
      answer.complete(Reply(200, meJson(bankAccount: '1111 2222')));
      await settle(tester);
      await tester.tap(myDataButton);
      await settle(tester);
      expect(find.widgetWithText(TextField, '1111 2222'), findsOneWidget);
    });

    testWidgets('and shows a new workplace also when the person went back before the answer', (tester) async {
      var joined = false;
      const invitation = {
        'id': 'i1',
        'company_name': 'Kawiarnia Ratuszowa',
        'location_name': 'Ratusz',
        'location_address': '',
        'role': 'employee',
        'invited_by_name': '',
        'created_at': '2026-11-27T10:00:00Z',
      };
      final works = {'id': 'c1', 'name': 'Piekarnia Pod Lipą', 'role': 'employee', 'read_only': false};
      final server = unsteady()
        ..on(
          'GET /api/me',
          (_) => Reply(
            200,
            meJson(
              companies: [
                works,
                if (joined) {...works, 'id': 'c2', 'name': 'Kawiarnia Ratuszowa'},
              ],
              pendingInvitations: joined ? 0 : 1,
            ),
          ),
        )
        ..on('GET /api/me/invitations', (_) => Reply(200, [if (!joined) invitation]))
        ..on('POST /api/invitations/i1/accept', (_) => answer.future);
      final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
      await tester.ensureVisible(find.text('Przyjmij zaproszenie'));
      await tester.tap(find.text('Przyjmij zaproszenie'));
      await settle(tester);
      await tester.ensureVisible(find.text('Wróć do grafiku'));
      await tester.tap(find.text('Wróć do grafiku'));
      await settle(tester);
      joined = true;
      answer.complete(const Reply(200, invitation));
      await settle(tester);
      expect((container.read(sessionProvider) as SessionReady).me.companies.map((c) => c.id), ['c1', 'c2']);
    });
  });

  Future<void> openDeletion(WidgetTester tester) async {
    await tester.tap(myDataButton);
    await settle(tester);
    await tester.ensureVisible(find.text('Usuń konto'));
    await settle(tester);
    await tester.tap(find.text('Usuń konto'));
    await settle(tester);
  }

  testWidgets('"Usuń konto" lets an owner pick who takes the company over, then opens the login screen', (
    tester,
  ) async {
    var loggedIn = true;
    final server = FakeServer()
      ..on('GET /api/me', (_) => loggedIn ? Reply(200, meJson()) : const Reply(401))
      ..on(
        'GET /api/me/account-deletion',
        (_) => const Reply(200, {
          'keeps_history': true,
          'handovers': [
            {
              'company_id': 'c1',
              'company_name': 'Piekarnia Pod Lipą',
              'candidates': [
                {'user_id': 'u2', 'name': 'Ewa Zastępczyni'},
              ],
            },
          ],
        }),
      )
      ..on('POST /api/me/delete-account', (_) {
        loggedIn = false;
        return const Reply(204, null, {'X-Grafikomat-Session': ''});
      });
    final container = await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await openDeletion(tester);

    expect(find.text('Usunąć konto na zawsze?'), findsOneWidget);
    expect(find.textContaining('„Osoba usunięta”'), findsOneWidget);
    final confirm = find.widgetWithText(FilledButton, 'Usuń konto na zawsze');
    expect(tester.widget<FilledButton>(confirm).onPressed, isNull);

    await tester.tap(find.text('Ewa Zastępczyni'));
    await settle(tester);
    await tester.tap(confirm);
    await settle(tester);

    expect(server.sent('POST /api/me/delete-account').single.body, {
      'new_owners': [
        {'company_id': 'c1', 'user_id': 'u2'},
      ],
    });
    expect(find.text('Zaloguj się'), findsOneWidget);
    expect(container.read(prefsProvider).get(Prefs.sessionKey), isNull);
  });

  testWidgets('"Usuń konto" says why the only manager cannot delete it yet, and "Nie usuwaj" goes back', (
    tester,
  ) async {
    final server = FakeServer()
      ..on('GET /api/me', (_) => Reply(200, meJson()))
      ..on(
        'GET /api/me/account-deletion',
        (_) => const Reply(200, {
          'keeps_history': false,
          'handovers': [
            {'company_id': 'c1', 'company_name': 'Piekarnia Pod Lipą', 'candidates': []},
          ],
        }),
      );
    await pumpApp(tester, server, stored: {Prefs.sessionKey: 'k'});
    await openDeletion(tester);

    expect(find.textContaining('W firmie „Piekarnia Pod Lipą” nie ma innego kierownika.'), findsOneWidget);
    expect(find.textContaining('Osoba usunięta'), findsNothing);
    final confirm = find.widgetWithText(FilledButton, 'Usuń konto na zawsze');
    expect(tester.widget<FilledButton>(confirm).onPressed, isNull);

    await tester.tap(find.text('Nie usuwaj'));
    await settle(tester);
    expect(find.text('Zapisz dane'), findsOneWidget);
    expect(server.sent('POST /api/me/delete-account'), isEmpty);
  });

  group('the code from the SMS', () {
    FakeServer login(FutureOr<Reply> Function() requestCode) {
      var loggedIn = false;
      return FakeServer()
        ..on('GET /api/me', (_) => loggedIn ? Reply(200, meJson()) : const Reply(401))
        ..on('POST /api/auth/request-code', (_) => requestCode())
        ..on('POST /api/auth/verify-code', (_) {
          loggedIn = true;
          return Reply(200, meJson(), {'X-Grafikomat-Session': 'fresh'});
        });
    }

    const sent = Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 60});

    Future<void> askForCode(WidgetTester tester) async {
      await tester.enterText(find.byType(TextField), '511 200 002');
      await tester.tap(find.text('Wyślij kod SMS'));
      await settle(tester);
    }

    testWidgets('is filled in on Android, also when the SMS came before the code step opened', (tester) async {
      final answer = Completer<Reply>();
      final phone = FakePhone();
      final server = login(() => answer.future);
      await pumpApp(tester, server, phone: phone);
      await askForCode(tester);
      expect(phone.waitingForSms, isTrue);

      phone.smsArrives('123456'); // the SMS is faster than the server's answer
      answer.complete(sent);
      await settle(tester);
      expect(server.sent('POST /api/auth/verify-code').single.body, {'phone': '+48511200002', 'code': '123456'});
      expect(find.text('Mój grafik'), findsWidgets);
    });

    testWidgets('is waited for again after "Wyślij kod jeszcze raz"', (tester) async {
      final phone = FakePhone();
      final server = login(() => const Reply(200, {'phone': '+48511200002', 'expires_in_s': 600, 'resend_after_s': 0}));
      await pumpApp(tester, server, phone: phone);
      await askForCode(tester);
      await tester.tap(find.text('Wyślij kod jeszcze raz'));
      await settle(tester);
      expect(phone.calls.where((call) => call == 'waitForSmsCode'), hasLength(2));

      phone.smsArrives('654321');
      await settle(tester);
      expect(server.sent('POST /api/auth/verify-code').single.body, {'phone': '+48511200002', 'code': '654321'});
    });

    testWidgets('is not waited for when no code was sent', (tester) async {
      final phone = FakePhone();
      final server = login(() => const Reply(429, {'detail': 'Za dużo prób. Spróbuj za godzinę.'}));
      await pumpApp(tester, server, phone: phone);
      await askForCode(tester);
      expect(find.text('Za dużo prób. Spróbuj za godzinę.'), findsOneWidget);
      expect(phone.calls, contains('stopSmsCode'));
      expect(phone.waitingForSms, isFalse);
    });

    testWidgets('is left to the keyboard on an iPhone', (tester) async {
      final phone = FakePhone();
      await pumpApp(tester, login(() => sent), phone: phone, platform: 'ios');
      await askForCode(tester);
      expect(find.text('Wpisz kod z SMS-a'), findsOneWidget);
      expect(phone.calls, isNot(contains('waitForSmsCode')));
    });
  });
}

Map<String, Object?> _managerInvitation(String place) => {
  'id': 'i${const ['Rynek', 'Dworcowa', 'Kazimierz', 'Podgórze'].indexOf(place)}',
  'company_name': 'Piekarnia',
  'location_name': place,
  'location_address': '',
  'role': 'manager',
  'invited_by_name': '',
  'created_at': '2026-12-28T10:00:00Z',
};
