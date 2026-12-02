import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/native/phone.dart';
import 'package:grafikomat/native/push.dart';
import 'package:grafikomat/session/prefs.dart';

import '../helpers.dart';

// The website's `push-register.test.ts` and `push.test.ts`, case by case: registering the phone with the server
// after login, the switch on "Powiadomienia", and where a tapped notification may lead.

/// The push part of the app with its native side and server, as after a start of the app. A second call with the
/// same [store] is the app started again.
class Phone {
  Phone({FakeServer? server, FakePhone? phone, MemoryStore? store, this.platform = 'ios'})
    : server = server ?? FakeServer(),
      phone = phone ?? FakePhone(available: true),
      store = store ?? MemoryStore({Prefs.sessionKey: 'session-1'});

  final FakeServer server;
  final FakePhone phone;
  final MemoryStore store;
  final String? platform;
  final opened = <PushTarget>[];
  var received = 0;
  late Prefs prefs;
  late PushService push;
  late ProviderContainer _container;

  Future<PushService> start() async {
    server
      ..byDefault('POST /api/me/push-devices', (_) => const Reply(204))
      ..byDefault('DELETE /api/me/push-devices', (_) => const Reply(204));
    prefs = await Prefs.load(store);
    final container = ProviderContainer(
      overrides: [
        prefsProvider.overrideWithValue(prefs),
        apiOriginProvider.overrideWithValue('https://grafikomat.test'),
        httpAdapterProvider.overrideWithValue(server),
        phoneBridgeProvider.overrideWithValue(phone),
        phonePlatformProvider.overrideWithValue(platform),
      ],
      retry: (_, _) => null,
    );
    _container = container;
    addTearDown(container.dispose);
    push = container.read(pushProvider);
    await push.start(open: opened.add, onReceived: () => received++);
    return push;
  }

  /// The app is closed: it hears the phone no more.
  void close() => _container.dispose();

  List<Sent> get registered => server.sent('POST /api/me/push-devices').toList();
  List<Sent> get unpinned => server.sent('DELETE /api/me/push-devices').toList();

  /// The person's choices kept on this phone (only "push off" ones are kept).
  Map<String, String> get choices => {
    for (final entry in store.values.entries)
      if (entry.key.startsWith('grafikomat.push-off.')) entry.key: entry.value,
  };
}

/// Lets the requests answer: in these tests time stands still unless the test moves it.
Future<void> flush(WidgetTester tester) async {
  for (var i = 0; i < 10; i++) {
    await tester.pump(const Duration(milliseconds: 1));
  }
}

/// Waits for [future] while letting time move, since a request in it only answers then.
Future<T> run<T>(WidgetTester tester, Future<T> future) async {
  var done = false;
  late T result;
  Object? failure;
  unawaited(
    future.then(
      (value) {
        result = value;
        done = true;
      },
      onError: (Object error) {
        failure = error;
        done = true;
      },
    ),
  );
  for (var i = 0; i < 100 && !done; i++) {
    await tester.pump(const Duration(milliseconds: 1));
  }
  if (!done) fail('Still waiting');
  if (failure != null) throw failure!;
  return result;
}

const on = PushSwitch(on: true, blocked: false);
const off = PushSwitch(on: false, blocked: false);

void main() {
  testWidgets('shows pending until the server confirms the Apple token and lets the user retry a missing token', (
    tester,
  ) async {
    final phone = FakePhone(available: true, token: null);
    final app = Phone(phone: phone);
    final push = await app.start();
    await run(tester, push.enable('p1'));
    final pending = await run(tester, push.pushSwitch('p1'));
    expect(pending.on, isFalse);
    expect(pending.registration, PushRegistration.pending);
    await tester.pump(PushService.retryFirst);
    expect((await run(tester, push.pushSwitch('p1'))).registration, PushRegistration.failed);
    final response = Completer<Reply>();
    app.server.on('POST /api/me/push-devices', (_) => response.future);
    phone.token = 'new-token';
    final retry = push.setPush('p1', on: true);
    await flush(tester);
    expect((await run(tester, push.pushSwitch('p1'))).on, isFalse);
    response.complete(const Reply(204));
    await run(tester, retry);
    await flush(tester);
    expect(await run(tester, push.pushSwitch('p1')), on);
  });
  group('pushTarget', () {
    test('opens the route and company a notification is about', () {
      expect(
        pushTarget({'path': '/grafik?dzien=2026-12-04', 'company_id': 'c1'}),
        const PushTarget('/grafik?dzien=2026-12-04', companyId: 'c1'),
      );
      expect(
        pushTarget({'path': '/kierownik/oddane-zmiany?oferta=6a1e%2F1'}),
        const PushTarget('/kierownik/oddane-zmiany?oferta=6a1e%2F1'),
      );
    });

    test('never leaves the app', () {
      for (final path in ['//evil.example/x', 'https://evil.example', 'javascript:alert(1)', '/grafik?x=<b>', '']) {
        expect(pushTarget({'path': path}), isNull, reason: path);
      }
      expect(pushTarget({}), isNull);
    });
  });

  group('registering the phone for push', () {
    testWidgets('tries again after a failed registration and stops once the server confirmed it', (tester) async {
      var failures = 1;
      final app = Phone(
        server: FakeServer()
          ..on('POST /api/me/push-devices', (_) => failures-- > 0 ? const Reply(503) : const Reply(204)),
      );
      final push = await app.start();

      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(app.registered, hasLength(1));
      expect(app.registered.single.body, {'platform': 'ios', 'token': 'phone-token'});

      await tester.pump(PushService.retryFirst);
      expect(app.registered, hasLength(2));

      await run(tester, push.enable('p1')); // the same session again: nothing to send
      await tester.pump(const Duration(minutes: 20));
      expect(app.registered, hasLength(2));
    });

    testWidgets('asks the system once and registers again for a new session of the same person', (tester) async {
      final app = Phone(phone: FakePhone(available: true, permission: PushPermission.notAsked));
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(app.registered, hasLength(1));
      expect(app.phone.calls.where((call) => call == 'askPushPermission'), hasLength(1));

      // The session ended and the same person logged in again, without restarting the app.
      app.prefs.set(Prefs.sessionKey, 'session-2');
      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(app.registered, hasLength(2));
      expect(app.phone.calls.where((call) => call == 'askPushPermission'), hasLength(1));
    });

    testWidgets('confirms a token only for the token that was sent, so a new token is still sent after a failure', (
      tester,
    ) async {
      final slow = Completer<Reply>();
      var call = 0;
      final app = Phone(
        server: FakeServer()
          ..on('POST /api/me/push-devices', (_) {
            call++;
            if (call == 1) return slow.future; // the first token, slow
            if (call == 2) return const Reply(503); // the system's new token fails to reach the server
            return const Reply(204);
          }),
      );
      final push = await app.start();

      await run(tester, push.enable('p1'));
      await flush(tester);
      app.phone.newToken('phone-token-2'); // the system replaced the token while the first request was on its way
      await flush(tester);
      slow.complete(const Reply(204)); // the server confirms the old token only now
      await flush(tester);

      await tester.pump(PushService.retryFirst);
      expect(app.registered, hasLength(3));
      expect(app.registered.last.body, {'platform': 'ios', 'token': 'phone-token-2'});
    });

    testWidgets('opens a tap handed over twice only once', (tester) async {
      final app = Phone();
      await app.start();
      app.phone
        ..tap({'path': '/grafik?dzien=2026-12-04'}, id: 'n1')
        ..tap({'path': '/grafik?dzien=2026-12-04'}, id: 'n1');
      await flush(tester);
      expect(app.opened, [const PushTarget('/grafik?dzien=2026-12-04')]);
    });

    testWidgets('opens the tap that started the app once the app listens', (tester) async {
      final phone = FakePhone(available: true)..tap({'path': '/kiedy-moge?miesiac=2027-01', 'company_id': 'c2'});
      final app = Phone(phone: phone);
      await app.start();
      await flush(tester);
      expect(app.opened, [const PushTarget('/kiedy-moge?miesiac=2027-01', companyId: 'c2')]);
    });

    testWidgets('has the screens read their data again when a notification comes while the app is open', (
      tester,
    ) async {
      final app = Phone();
      await app.start();
      app.phone.receive();
      await flush(tester);
      expect(app.received, 1);
    });

    testWidgets('lets the phone go after logout', (tester) async {
      final app = Phone();
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);

      await run(tester, push.disable());
      expect(app.phone.calls, containsAllInOrder(['clearDelivered', 'unregisterFromPush']));

      // The next person to log in registers the phone again.
      app.prefs.set(Prefs.sessionKey, 'session-2');
      await run(tester, push.enable('p2'));
      await flush(tester);
      expect(app.registered, hasLength(2));
    });

    testWidgets('does nothing in a build without push or outside a phone', (tester) async {
      final without = Phone(phone: FakePhone());
      final push = await without.start();
      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(without.registered, isEmpty);
      expect(without.phone.calls, isNot(contains('registerForPush')));
      expect(await run(tester, push.pushSwitch('p1')), const PushSwitch.unavailable());

      final preview = Phone(platform: null);
      final inBrowser = await preview.start();
      await run(tester, inBrowser.enable('p1'));
      await flush(tester);
      expect(preview.registered, isEmpty);
      expect(preview.phone.calls, isEmpty);
      expect(await run(tester, inBrowser.pushSwitch('p1')), const PushSwitch.unavailable());
    });
  });

  group('the switch on "Powiadomienia"', () {
    testWidgets('turns push off on the server and keeps it off for that person after a new login', (tester) async {
      final app = Phone();
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(app.registered, hasLength(1));
      expect(await run(tester, push.pushSwitch('p1')), on);

      expect(await run(tester, push.setPush('p1', on: false)), off);
      expect(app.unpinned, hasLength(1));

      // Log out and in again, after the app started again: the choice is read from the app's storage.
      await run(tester, push.disable());
      app.close();
      final again = Phone(server: app.server, phone: app.phone, store: app.store);
      final restarted = await again.start();
      again.prefs.set(Prefs.sessionKey, 'session-2');
      await run(tester, restarted.enable('p1'));
      await flush(tester);
      expect(app.registered, hasLength(1));
      expect(await run(tester, restarted.pushSwitch('p1')), off);

      // Someone else logs in on this phone: their own choice, on by default.
      await run(tester, restarted.disable());
      again.prefs.set(Prefs.sessionKey, 'session-3');
      await run(tester, restarted.enable('p2'));
      await flush(tester);
      expect(app.registered, hasLength(2));
      expect(await run(tester, restarted.pushSwitch('p2')), on);
    });

    testWidgets('registers the phone again when turned back on', (tester) async {
      final app = Phone();
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);
      await run(tester, push.setPush('p1', on: false));
      expect(app.choices, {PushService.offKey('p1'): '1'});

      expect(await run(tester, push.setPush('p1', on: true)), on);
      await flush(tester);
      expect(app.registered, hasLength(2));
      await flush(tester);
      expect(app.choices, isEmpty);
    });

    testWidgets('stays on when the server could not be told', (tester) async {
      final app = Phone(server: FakeServer()..on('DELETE /api/me/push-devices', (_) => const Reply(503)));
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);

      Object? failure;
      try {
        await run(tester, push.setPush('p1', on: false));
      } catch (error) {
        failure = error;
      }
      expect(failure, isNotNull);
      expect(await run(tester, push.pushSwitch('p1')), on);
      expect(app.choices, isEmpty);
    });

    testWidgets('counts as off when the session has ended, since the server sends nothing to it then', (tester) async {
      final app = Phone(
        server: FakeServer()
          ..on('DELETE /api/me/push-devices', (_) => const Reply(401, {'detail': 'Zaloguj się.'}))
          ..on('GET /api/me', (_) => const Reply(401)),
      );
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);

      expect(await run(tester, push.setPush('p1', on: false)), off);
      expect(app.choices, {PushService.offKey('p1'): '1'});
    });

    testWidgets('waits for a registration on its way, so it cannot land after the phone was unpinned', (tester) async {
      final order = <String>[];
      final slow = Completer<Reply>();
      final app = Phone(
        server: FakeServer()
          ..on('POST /api/me/push-devices', (_) => slow.future.whenComplete(() => order.add('register')))
          ..on('DELETE /api/me/push-devices', (_) {
            order.add('unregister');
            return const Reply(204);
          }),
      );
      final push = await app.start();

      await run(tester, push.enable('p1'));
      await flush(tester);
      final turningOff = push.setPush('p1', on: false);
      await flush(tester);
      expect(app.unpinned, isEmpty);
      slow.complete(const Reply(204));
      await run(tester, turningOff);
      expect(order, ['register', 'unregister']);
    });

    testWidgets('cannot be turned on while the phone blocks the notifications', (tester) async {
      final app = Phone(phone: FakePhone(available: true, permission: PushPermission.denied));
      final push = await app.start();
      await run(tester, push.enable('p1'));
      await flush(tester);
      expect(await run(tester, push.pushSwitch('p1')), const PushSwitch(on: false, blocked: true));
      expect(app.registered, isEmpty);

      // Allowed in the phone's settings: back in the app, the phone is registered without asking again.
      app.phone.permission = PushPermission.granted;
      await run(tester, push.registerIfAllowed());
      await flush(tester);
      expect(app.registered, hasLength(1));
      expect(app.phone.calls, isNot(contains('askPushPermission')));
    });
  });
}
