import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/api/errors.dart';
import 'package:grafikomat/api/generated/exports.dart';
import 'package:grafikomat/router.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/session/session.dart';
import 'package:grafikomat/session/sign_out.dart';

import 'helpers.dart';

Future<ProviderContainer> container(FakeServer server, {Map<String, String>? stored}) async {
  final prefs = await Prefs.load(MemoryStore(stored));
  final c = ProviderContainer(
    overrides: [
      prefsProvider.overrideWithValue(prefs),
      apiOriginProvider.overrideWithValue('https://grafikomat.test'),
      httpAdapterProvider.overrideWithValue(server),
    ],
    retry: (_, _) => null,
  );
  addTearDown(c.dispose);
  return c;
}

void main() {
  group('the session key in a header', () {
    test('every request says it is the app and carries the stored key', () async {
      final server = FakeServer()..on('GET /api/me', (_) => Reply(200, meJson()));
      final c = await container(server, stored: {Prefs.sessionKey: 'k1'});
      await c.read(meProvider.future);
      final sent = server.requests.single;
      expect(sent.headers['X-Grafikomat-Client'], isNotNull);
      // The buttons of important changes are in this version, so the server need not word its answer around them.
      expect(sent.headers['X-Grafikomat-Shows'], 'confirm leave manager_leaves');
      expect(sent.headers['X-Grafikomat-Session'], 'k1');
    });

    test('keeps the key the server hands over and forgets an emptied one', () async {
      final server = FakeServer()
        ..on('POST /api/auth/verify-code', (_) => Reply(200, meJson(), {'X-Grafikomat-Session': 'new-key'}))
        ..on('POST /api/auth/logout', (_) => const Reply(204, null, {'X-Grafikomat-Session': ''}));
      final c = await container(server);
      final api = c.read(apiProvider);
      await api.auth.verifyCode(
        body: const VerifyCodeIn(phone: '+48511200002', code: '123456'),
      );
      expect(c.read(prefsProvider).get(Prefs.sessionKey), 'new-key');
      await api.auth.logout();
      expect(c.read(prefsProvider).get(Prefs.sessionKey), isNull);
    });

    test('a 401 with a key means the session ended: the key goes and the login screen will say why', () async {
      final server = FakeServer()..on('GET /api/me', (_) => const Reply(401, {'detail': 'Zaloguj się.'}));
      final c = await container(server, stored: {Prefs.sessionKey: 'old'});
      expect(await c.read(meProvider.future), isNull);
      expect(c.read(prefsProvider).get(Prefs.sessionKey), isNull);
      expect(c.read(sessionEndedProvider), isTrue);
    });

    for (final status in [200, 401]) {
      test('ignores a late response from the previous login ($status)', () async {
        final started = Completer<void>();
        final delayed = Completer<Reply>();
        final server = FakeServer()
          ..on('GET /api/me', (_) {
            started.complete();
            return delayed.future;
          });
        final c = await container(server, stored: {Prefs.sessionKey: 'old'});
        final request = c.read(dioProvider).get<dynamic>('/api/me');
        await started.future;
        c.read(prefsProvider).set(Prefs.sessionKey, 'new');
        delayed.complete(Reply(status, null, {sessionHeader: ''}));
        await expectLater(request, throwsA(isA<DioException>().having((e) => e.type, 'type', DioExceptionType.cancel)));
        expect(c.read(prefsProvider).get(Prefs.sessionKey), 'new');
        expect(c.read(sessionEndedProvider), isFalse);
      });
    }

    test('a 401 without a key is just being logged out', () async {
      final server = FakeServer()..on('GET /api/me', (_) => const Reply(401, {'detail': 'Zaloguj się.'}));
      final c = await container(server);
      expect(await c.read(meProvider.future), isNull);
      expect(c.read(sessionEndedProvider), isFalse);
      expect(c.read(sessionProvider), isA<SessionLoggedOut>());
    });
  });

  test('a read begun before the logout does not bring the person back', () async {
    var answer = Completer<Reply>();
    final server = FakeServer()
      ..on('GET /api/me', (_) => answer.future)
      ..on('POST /api/auth/logout', (_) => const Reply(204, null, {'X-Grafikomat-Session': ''}));
    final c = await container(server, stored: {Prefs.sessionKey: 'k'});
    final session = c.listen(sessionProvider, (_, _) {});
    answer.complete(Reply(200, meJson()));
    await c.read(meProvider.future);
    expect(session.read(), isA<SessionReady>());

    answer = Completer<Reply>();
    c.invalidate(meProvider); // the app came back to the front
    await c.pump();
    expect(await signOut(c), isTrue);
    expect(session.read(), isA<SessionLoggedOut>());
    answer.complete(Reply(200, meJson()));
    await pumpEventQueue();
    expect(server.sent('GET /api/me'), hasLength(2));
    expect(session.read(), isA<SessionLoggedOut>());
  });

  test('shows the chosen company, else the first one', () async {
    final companies = [
      {'id': 'c1', 'name': 'Piekarnia', 'role': 'employee', 'read_only': false},
      {'id': 'c2', 'name': 'Kawiarnia', 'role': 'manager', 'read_only': false},
    ];
    final server = FakeServer()..on('GET /api/me', (_) => Reply(200, meJson(companies: companies)));
    final c = await container(server, stored: {Prefs.companyKey: 'c2'});
    await c.read(meProvider.future);
    final session = c.read(sessionProvider) as SessionReady;
    expect(session.company!.name, 'Kawiarnia');
    expect(session.isManager, isTrue);
    c.read(companyChoiceProvider.notifier).choose('c1');
    expect((c.read(sessionProvider) as SessionReady).company!.name, 'Piekarnia');
    expect(c.read(prefsProvider).get(Prefs.companyKey), 'c1');
  });

  group('where the router sends the person', () {
    final me = MeOut.fromJson(meJson());
    final company = me.companies.first;

    test('logged out: only the login screen', () {
      expect(sessionRedirect(const SessionLoggedOut(), Uri.parse('/grafik?dzien=2026-12-01')), '/logowanie');
      expect(sessionRedirect(const SessionLoggedOut(), Uri.parse('/logowanie')), isNull);
    });

    test('logged in: the schedule, or invitations when one waits or there is no company', () {
      expect(sessionRedirect(SessionReady(me, company), Uri.parse('/logowanie')), '/grafik');
      expect(sessionRedirect(SessionReady(me, company), Uri.parse('/')), '/grafik');
      expect(sessionRedirect(SessionReady(me, company), Uri.parse('/kiedy-moge')), isNull);
      final invited = MeOut.fromJson(meJson(pendingInvitations: 1));
      expect(sessionRedirect(SessionReady(invited, company), Uri.parse('/')), '/zaproszenia');
      final alone = MeOut.fromJson(meJson(companies: []));
      expect(sessionRedirect(SessionReady(alone, null), Uri.parse('/grafik')), '/zaproszenia');
      expect(sessionRedirect(SessionReady(alone, null), Uri.parse('/twoje-dane')), isNull);
    });

    test('while loading nothing moves, so a link that opened the app stays', () {
      expect(sessionRedirect(const SessionLoading(), Uri.parse('/grafik?dzien=2026-12-01')), isNull);
    });
  });

  group('error messages', () {
    test('a restarting server is asked again, a final answer is not', () {
      expect(retryDelay(0, Exception('not dio')), isNull);
    });
    testWidgets('every break in the network gets its own retries, also weeks after the first one', (tester) async {
      var now = DateTime(2026, 11, 13, 8);
      var reads = 0;
      var offline = false;
      final read = FutureProvider.autoDispose<int>((ref) async {
        reads++;
        if (offline) {
          throw DioException.connectionError(
            requestOptions: RequestOptions(path: '/x'),
            reason: 'none',
          );
        }
        return reads;
      });
      final container = ProviderContainer(retry: ReadRetries(() => now).call);
      addTearDown(container.dispose);
      container.listen(read, (_, _) {});
      await tester.pump();

      // The network comes back while the app still asks (after two retries), then is lost for longer, twice.
      for (final (seconds, tries) in [(1, 2), (20, 5), (20, 5)]) {
        now = now.add(const Duration(hours: 3));
        final before = reads;
        offline = true;
        container.invalidate(read);
        for (var i = 0; i < seconds * 10; i++) {
          await tester.pump(const Duration(milliseconds: 100));
          now = now.add(const Duration(milliseconds: 100));
        }
        expect(reads - before, tries);
        offline = false;
        container.invalidate(read);
        await settle(tester);
        expect(container.read(read).hasError, isFalse);
      }
    });
    test('network problems keep the fallback', () {
      expect(errorMessage(Exception('offline'), networkProblem), networkProblem);
    });
  });
}
