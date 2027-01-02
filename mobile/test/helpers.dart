import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/app.dart';
import 'package:grafikomat/features/requests/ai_consent.dart';
import 'package:grafikomat/features/schedule/schedule_data.dart';
import 'package:grafikomat/native/phone.dart';
import 'package:grafikomat/session/prefs.dart';

/// One answer of the fake server.
class Reply {
  const Reply(this.status, [this.body, this.headers = const {}]);

  final int status;
  final Object? body;
  final Map<String, String> headers;
}

/// A request the app sent, as the fake server saw it.
class Sent {
  Sent(this.method, this.path, this.headers, this.body, [this.query = const {}]);

  final String method;
  final String path;
  final Map<String, dynamic> headers;
  final Object? body;

  /// `?start=2026-12-01&end=…`
  final Map<String, String> query;
}

/// Answers the app's API calls in tests: `on('GET /api/me', (sent) => Reply(200, {...}))`. A call nobody answers
/// fails the test with its address. An answer may come later (a `Future<Reply>`), like a slow network.
class FakeServer implements HttpClientAdapter {
  final _routes = <String, FutureOr<Reply> Function(Sent sent)>{};
  final List<Sent> requests = [];

  void on(String route, FutureOr<Reply> Function(Sent sent) reply) => _routes[route] = reply;

  /// An answer used only when the test gave none for [route].
  void byDefault(String route, FutureOr<Reply> Function(Sent sent) reply) => _routes.putIfAbsent(route, () => reply);

  Iterable<Sent> sent(String route) => requests.where((r) => '${r.method} ${r.path}' == route);

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    Object? body;
    if (options.data is String) body = jsonDecode(options.data as String);
    final sent = Sent(options.method, options.uri.path, Map.of(options.headers), body, options.uri.queryParameters);
    requests.add(sent);
    final route = '${options.method} ${options.uri.path}';
    final handler = _routes[route];
    if (handler == null) fail('Nothing answers $route');
    final reply = await handler(sent);
    return ResponseBody.fromString(
      reply.body == null ? '' : jsonEncode(reply.body),
      reply.status,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
        for (final entry in reply.headers.entries) entry.key.toLowerCase(): [entry.value],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

Map<String, Object?> meJson({
  String firstName = 'Ola',
  String lastName = 'Nowak',
  List<Map<String, Object?>>? companies,
  int pendingInvitations = 0,
  String bankAccount = '',
}) => {
  'id': 'u1',
  'phone': '+48511200002',
  'first_name': firstName,
  'last_name': lastName,
  'bank_account': bankAccount,
  'companies':
      companies ??
      [
        {'id': 'c1', 'name': 'Piekarnia Pod Lipą', 'role': 'employee', 'read_only': false, 'works_shifts': true},
      ],
  'pending_invitations': pendingInvitations,
};

/// "Mój grafik" with nothing in it, for tests about other screens.
Map<String, Object?> scheduleJson({
  List<Object?> shifts = const [],
  List<Object?>? recent,
  List<Object?>? months,
  String? publishedUntil,
  List<Object?>? published,
  List<Object?>? preparing,
}) => {
  'home_location_name': 'Wieliczka – Rynek',
  'shifts': shifts,
  'recent': ?recent,
  'published_until': ?publishedUntil,
  'published': ?published,
  'months':
      months ??
      [
        {'month': '2026-11', 'hours': 112, 'unpriced_hours': 0},
      ],
  'preparing': ?preparing,
};

/// The app's native side in tests: push and the SMS code behave as the test sets them, and what the app asked
/// for is in [calls].
class FakePhone implements PhoneBridge {
  FakePhone({
    this.available = false,
    this.permission = PushPermission.granted,
    this.answer = PushPermission.granted,
    this.token = 'phone-token',
  });

  /// The build has push at all.
  bool available;
  PushPermission permission;

  /// What the person answers when the system asks.
  PushPermission answer;

  /// The token the system gives on `registerForPush`.
  String? token;
  final List<String> calls = [];
  final _tokens = StreamController<String>.broadcast();
  final _failures = StreamController<void>.broadcast();
  final _taps = StreamController<PushTap>.broadcast();
  final _received = StreamController<void>.broadcast();
  final _waitingTaps = <PushTap>[];
  bool _listening = false;
  Completer<String?>? _sms;

  /// The person taps a notification; before the app listens it waits, like the tap that starts the app.
  void tap(Map<String, String> data, {String? id}) {
    final tap = PushTap(id: id, data: data);
    if (_listening) {
      _taps.add(tap);
    } else {
      _waitingTaps.add(tap);
    }
  }

  /// A notification comes while the app is open.
  void receive() => _received.add(null);

  /// The system hands over a new token.
  void newToken(String token) => _tokens.add(token);

  /// An SMS with [code] came and the person let the app read it.
  void smsArrives(String code) => _sms?.complete(code);

  bool get waitingForSms => _sms != null && !_sms!.isCompleted;

  @override
  Future<void> listen() async {
    calls.add('listen');
    _listening = true;
    for (final tap in _waitingTaps) {
      _taps.add(tap);
    }
    _waitingTaps.clear();
  }

  @override
  Future<bool> pushAvailable() async => available;

  /// The next this many questions about the permission fail, as on an iPad whose native side is not ready yet.
  int unanswered = 0;

  @override
  Future<PushPermission> pushPermission() async {
    if (unanswered > 0) {
      unanswered--;
      throw PlatformException(code: 'not-ready');
    }
    return permission;
  }

  @override
  Future<PushPermission> askPushPermission() async {
    calls.add('askPushPermission');
    if (permission == PushPermission.notAsked) permission = answer;
    return permission;
  }

  @override
  Future<void> registerForPush() async {
    calls.add('registerForPush');
    final token = this.token;
    if (token != null) scheduleMicrotask(() => _tokens.add(token));
  }

  @override
  Future<void> unregisterFromPush() async => calls.add('unregisterFromPush');

  @override
  Future<void> clearDelivered() async => calls.add('clearDelivered');

  @override
  Future<void> openNotificationSettings() async => calls.add('openNotificationSettings');

  /// A browser takes the website's address.
  bool browser = true;

  @override
  Future<bool> openWebsite(String url) async {
    calls.add('openWebsite $url');
    return browser;
  }

  @override
  Stream<String> get pushTokens => _tokens.stream;

  @override
  Stream<void> get pushTokenFailures => _failures.stream;

  @override
  Stream<PushTap> get pushTaps => _taps.stream;

  @override
  Stream<void> get pushReceived => _received.stream;

  @override
  Future<String?> waitForSmsCode() {
    calls.add('waitForSmsCode');
    final previous = _sms;
    if (previous != null && !previous.isCompleted) previous.complete(null); // a newer wait takes over
    final sms = Completer<String?>();
    _sms = sms;
    return sms.future;
  }

  @override
  Future<void> stopSmsCode() async {
    calls.add('stopSmsCode');
    final sms = _sms;
    if (sms != null && !sms.isCompleted) sms.complete(null);
  }
}

/// The whole app with its router, talking to [server]; [stored] is what secure storage holds at start, [clock] the
/// time the screens go by, [phone] the native side on [platform]. The person of [meJson] agreed to the assistant
/// on this phone unless [aiConsent] is false.
Future<ProviderContainer> pumpApp(
  WidgetTester tester,
  FakeServer server, {
  Map<String, String>? stored,
  KeyValueStore? storage,
  DateTime Function()? clock,
  FakePhone? phone,
  String? platform = 'android',
  bool aiConsent = true,
}) async {
  server
    ..byDefault('GET /api/me/schedule', (_) => Reply(200, scheduleJson()))
    ..byDefault('GET /api/me/offers', (_) => const Reply(200, []))
    ..byDefault(
      'GET /api/me/availability',
      (_) => const Reply(200, {
        'period': null,
        'days': [],
        'submitted_at': null,
        'assistant_reads': true,
        'request_month': '2026-11-01',
      }),
    )
    ..byDefault('GET /api/me/requests', (_) => const Reply(200, []))
    ..byDefault('GET /api/me/notifications', (_) => const Reply(200, {'notifications': [], 'unread': 0}))
    ..byDefault('POST /api/me/notifications/read', (_) => const Reply(204))
    ..byDefault('POST /api/me/push-devices', (_) => const Reply(204));
  final prefs = await Prefs.load(
    storage ??
        MemoryStore({
          if (aiConsent)
            for (final scope in AiScope.values) AiConsent.key('u1', scope): '2026-11-01T08:00:00.000Z',
          ...?stored,
        }),
  );
  final container = ProviderContainer(
    overrides: [
      prefsProvider.overrideWithValue(prefs),
      apiOriginProvider.overrideWithValue('https://grafikomat.test'),
      httpAdapterProvider.overrideWithValue(server),
      if (clock != null) clockProvider.overrideWithValue(clock),
      phoneBridgeProvider.overrideWithValue(phone ?? FakePhone()),
      phonePlatformProvider.overrideWithValue(platform),
    ],
    retry: (_, _) => null,
  );
  addTearDown(container.dispose);
  await tester.pumpWidget(UncontrolledProviderScope(container: container, child: const GrafikomatApp()));
  await settle(tester);
  return container;
}

/// Lets requests answer and screens change. Spinners never stop, so `pumpAndSettle` would wait forever.
Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 12; i++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
}

/// The person leaves the app and comes back to it.
Future<void> comeBack(WidgetTester tester) async {
  for (final state in const [
    AppLifecycleState.inactive,
    AppLifecycleState.hidden,
    AppLifecycleState.paused,
    AppLifecycleState.hidden,
    AppLifecycleState.inactive,
    AppLifecycleState.resumed,
  ]) {
    tester.binding.handleAppLifecycleStateChanged(state);
    await tester.pump();
  }
  await settle(tester);
}

/// Turns the phone to [size] points, with a keyboard of [keyboard] points at the bottom.
Future<void> turnPhone(WidgetTester tester, Size size, {double keyboard = 0}) async {
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = size;
  tester.view.viewInsets = FakeViewPadding(bottom: keyboard);
  addTearDown(tester.view.reset);
  await settle(tester);
}

/// The app's screen shows the whole of [finder] above the keyboard.
void expectAboveKeyboard(WidgetTester tester, Finder finder) {
  final keyboard = tester.view.physicalSize.height - tester.view.viewInsets.bottom;
  final place = tester.getRect(finder);
  expect(place.top, greaterThanOrEqualTo(0), reason: '$finder');
  expect(place.bottom, lessThanOrEqualTo(keyboard), reason: '$finder');
  expect(finder.hitTestable(), findsOneWidget);
}
