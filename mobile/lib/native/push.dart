import 'dart:async';
import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/client.dart';
import '../api/errors.dart';
import '../api/generated/exports.dart';
import '../session/prefs.dart';
import 'phone.dart';

/// Push notifications on the phone (docs/mobile.md, the Flutter version of the Capacitor app's `src/native/push.ts`).
/// After login the app asks the system for permission once and registers the phone with the server
/// (`POST /api/me/push-devices`); the server unpins it on logout. Every notification carries the screen it is about
/// (`path`, from the backend's `push_path`) and its company; tapping it opens that screen, also when the app was
/// closed (the native side keeps the tap until the app listens).
///
/// The server ties a phone to the session it registered from, so the app remembers a registration only once the
/// server confirmed it, and for that session and that token: a new login (also of the same person after the session
/// ended) or a new token from the system registers again, and a failed try is tried again later.
///
/// The switch on "Powiadomienia" (`PhonePushSwitch`) turns push off for the person on this phone: the server unpins
/// the phone first (`DELETE /api/me/push-devices`), and the choice is kept in the app's storage per person, so a new
/// login of that person here does not register the phone again; someone else logging in on it gets their own choice.
class PushTarget {
  const PushTarget(this.path, {this.companyId, this.recipientId});

  final String path;
  final String? companyId;
  final String? recipientId;

  @override
  bool operator ==(Object other) =>
      other is PushTarget && other.path == path && other.companyId == companyId && other.recipientId == recipientId;

  @override
  int get hashCode => Object.hash(path, companyId, recipientId);

  @override
  String toString() => 'PushTarget($path, $companyId)';
}

/// Only the app's own routes: "/grafik?dzien=2026-12-04", never another site or a scheme.
final _safePath = RegExp(r'^/(?!/)[\w\-/.%]*(\?[\w\-=&.%]*)?$');

PushTarget? pushTarget(Map<String, String> data) {
  final path = data['path'];
  if (path == null || !_safePath.hasMatch(path)) return null;
  final company = data['company_id'];
  return PushTarget(
    path,
    recipientId: data['recipient_id'],
    companyId: company == null || company.isEmpty ? null : company,
  );
}

/// The switch on "Powiadomienia". [available]: this build can get push at all. [blocked]: the phone's settings do
/// not allow Grafikomat's notifications (refused when asked, or switched off there), so the switch cannot turn them
/// on.
enum PushRegistration { idle, pending, failed }

class PushSwitch {
  const PushSwitch.unavailable()
    : available = false,
      on = false,
      blocked = false,
      unanswered = false,
      registration = PushRegistration.idle;

  /// The phone did not answer this time (its native side not ready yet, as on an iPad just opened): ask again soon
  /// rather than hide the switch for good.
  const PushSwitch.unanswered()
    : available = false,
      on = false,
      blocked = false,
      unanswered = true,
      registration = PushRegistration.idle;

  const PushSwitch({required this.on, required this.blocked, this.registration = PushRegistration.idle})
    : available = true,
      unanswered = false;

  final bool available;
  final bool on;
  final bool blocked;
  final bool unanswered;
  final PushRegistration registration;

  @override
  bool operator ==(Object other) =>
      other is PushSwitch &&
      other.available == available &&
      other.on == on &&
      other.blocked == blocked &&
      other.unanswered == unanswered &&
      other.registration == registration;

  @override
  int get hashCode => Object.hash(available, on, blocked, unanswered, registration);
}

typedef _Pair = ({String session, String token});

class PushService {
  PushService({required this.bridge, required this.platform, required this.prefs, required this.notifications});

  final PhoneBridge bridge;

  /// `ios` or `android`; null where there is no push (the browser preview).
  final String? platform;
  final Prefs prefs;

  /// The API's notifications part (read when used, so it follows a new server address in tests).
  final NotificationsClient Function() notifications;

  static const retryFirst = Duration(seconds: 30);
  static const retryMax = Duration(minutes: 15);

  final _registrationChanges = StreamController<void>.broadcast();
  Stream<void> get registrationChanges => _registrationChanges.stream;
  Timer? _tokenTimeout;
  bool _registrationFailed = false;

  void _changed() {
    if (!_registrationChanges.isClosed) _registrationChanges.add(null);
  }

  void _tokenFailed() {
    _tokenTimeout?.cancel();
    _enabled = false;
    _registrationFailed = true;
    _changed();
  }

  final _subscriptions = <StreamSubscription<Object?>>[];
  void Function(PushTarget target)? _opener;
  final _tapped = <String>{};

  /// The phone asked the system for push (permission given, registered) in this run of the app.
  bool _enabled = false;
  Future<void>? _enabling;

  /// The phone's token from Apple or Google, once the system gave it.
  String? _token;

  /// The session and token the server confirmed for this phone, and the pair on its way there.
  _Pair? _registered;
  _Pair? _inFlight;
  Timer? _retryTimer;
  Duration _retryDelay = retryFirst;

  /// The logged-in person turned push off on this phone (their choice, read once per person).
  bool _off = false;
  ({String person, Future<void> loaded})? _choice;

  /// A registration on its way to the server: turning push off waits for it, so it cannot land after the unpinning.
  Future<void>? _sending;

  static String offKey(String person) => 'grafikomat.push-off.$person';

  /// Hear the phone: a tap opens its screen through [open], a notification that comes while the app is open calls
  /// [onReceived] (screens read their data again). Taps from before (the one that started the app) come now.
  Future<void> start({required void Function(PushTarget target) open, required void Function() onReceived}) async {
    _opener = open;
    _subscriptions
      ..add(
        bridge.pushTokens.listen((token) {
          _tokenTimeout?.cancel();
          _token = token;
          unawaited(_sendToken());
        }),
      )
      ..add(bridge.pushTokenFailures.listen((_) => _tokenFailed()))
      ..add(bridge.pushReceived.listen((_) => onReceived()))
      ..add(bridge.pushTaps.listen(_tap));
    if (platform == null) return;
    try {
      await bridge.listen();
    } catch (_) {
      // A build without the native side: nothing to hear.
    }
  }

  void _tap(PushTap tap) {
    // A tap may come twice (the system's way and the scene's way at a cold start): open it once.
    final id = tap.id;
    if (id != null && !_tapped.add(id)) return;
    final target = pushTarget(tap.data);
    if (target != null) _opener?.call(target);
  }

  /// Tell the server this phone's token for the current session, unless it already confirmed this pair.
  Future<void> _sendToken() async {
    final choice = _choice;
    if (choice == null) return;
    await choice.loaded;
    if (!identical(_choice, choice)) return;
    final kind = platform;
    final session = prefs.get(Prefs.sessionKey);
    final token = _token;
    if (_off || kind == null || token == null || session == null) return;
    final pair = (session: session, token: token);
    if (_registered == pair || _inFlight == pair) return;
    _retryTimer?.cancel();
    _retryTimer = null;
    _inFlight = pair;
    _registrationFailed = false;
    _changed();
    final request = notifications().registerPushDevice(
      body: PushDeviceIn(platform: PushDeviceInPlatform.fromJson(kind), token: token),
    );
    _sending = request.then<void>((_) {}, onError: (Object _) {});
    try {
      await request;
      if (_inFlight == pair) _inFlight = null;
      // An answer about a pair that changed meanwhile confirms nothing now: the newer pair is sent on its own.
      if (!_off && _current == pair) {
        _registered = pair;
        _changed();
        _retryDelay = retryFirst;
      }
    } catch (_) {
      if (_inFlight == pair) _inFlight = null;
      // No network for a moment, or the server failed: try again later while this session and token last.
      if (_off || _current != pair) return;
      _registrationFailed = true;
      _changed();
      _retryTimer = Timer(_retryDelay, () => unawaited(_sendToken()));
      _retryDelay = Duration(milliseconds: math.min(_retryDelay.inMilliseconds * 2, retryMax.inMilliseconds));
    }
  }

  _Pair? get _current {
    final session = prefs.get(Prefs.sessionKey);
    final token = _token;
    return session == null || token == null ? null : (session: session, token: token);
  }

  /// After login (and whenever the logged-in person is known again): ask for permission (only the first time) and
  /// register this phone for this session. Already registered for this session, or push turned off by this person
  /// on this phone: nothing happens.
  Future<void> enable(String person) async {
    if (platform == null) return;
    await _loadChoice(person);
    if (_off) return;
    if (_enabled) return _sendToken();
    return _enabling ??= _askSystem().whenComplete(() => _enabling = null);
  }

  Future<void> _askSystem() async {
    try {
      // Without the Firebase file in the build, registering would stop the Android app.
      if (!await bridge.pushAvailable()) return;
      var permission = await bridge.pushPermission();
      if (permission == PushPermission.notAsked) permission = await bridge.askPushPermission();
      if (permission != PushPermission.granted) return;
      // The token comes in `pushTokens`, which sends it to the server.
      if (prefs.get(Prefs.sessionKey) == null || _off) return;
      _registrationFailed = false;
      _enabled = true;
      _tokenTimeout?.cancel();
      if (_token == null) _tokenTimeout = Timer(retryFirst, _tokenFailed);
      _changed();
      await bridge.registerForPush();
    } catch (_) {
      _tokenFailed();
    }
  }

  /// The person's choice on this phone, read from the app's storage once (switched to another person: theirs).
  Future<void> _loadChoice(String person) {
    final choice = _choice;
    if (choice != null && choice.person == person) return choice.loaded;
    final loaded = prefs.read(offKey(person)).then((value) => value == '1', onError: (Object _) => false).then((value) {
      if (_choice?.person == person) _off = value;
    });
    _choice = (person: person, loaded: loaded);
    return loaded;
  }

  /// Back in the app: allowed in the phone's settings after being refused, so register now. Never asks the system
  /// itself, and does nothing for a person who turned push off here.
  Future<void> registerIfAllowed() async {
    final choice = _choice;
    if (_enabled || choice == null || platform == null) return;
    await choice.loaded;
    if (_off) return;
    try {
      if (await bridge.pushPermission() != PushPermission.granted) return;
    } catch (_) {
      return;
    }
    await enable(choice.person);
  }

  Future<PushSwitch> pushSwitch(String person) async {
    if (platform == null) return const PushSwitch.unavailable();
    try {
      if (!await bridge.pushAvailable()) return const PushSwitch.unavailable();
      await _loadChoice(person);
      final permission = await bridge.pushPermission();
      if (_off || permission != PushPermission.granted) {
        return PushSwitch(on: false, blocked: permission == PushPermission.denied);
      }
      if (_current != null && _current == _registered) return const PushSwitch(on: true, blocked: false);
      return PushSwitch(
        on: false,
        blocked: false,
        registration: _registrationFailed
            ? PushRegistration.failed
            : (_enabled || _enabling != null || _inFlight != null ? PushRegistration.pending : PushRegistration.idle),
      );
    } catch (_) {
      return const PushSwitch.unanswered();
    }
  }

  /// Turn push on or off for this person on this phone. Off: the server unpins the phone first, and only then the
  /// choice is saved; when that fails (no network), push stays on and the error is thrown for the screen to show.
  /// On: the phone is registered again (asking the system for permission if it never was).
  Future<PushSwitch> setPush(String person, {required bool on}) async {
    await _loadChoice(person);
    if (on) {
      _off = false;
      prefs.set(offKey(person), null);
      await enable(person);
      await _sending;
      return pushSwitch(person);
    }
    _off = true;
    _retryTimer?.cancel();
    _retryTimer = null;
    _retryDelay = retryFirst;
    await _sending;
    try {
      await notifications().unregisterPushDevice();
    } catch (error) {
      // 401: the session has ended, so the server sends nothing to this phone already.
      if (errorStatus(error) != 401) {
        _off = false;
        unawaited(_sendToken()); // a registration that was waiting to be tried again goes on
        rethrow;
      }
    }
    _registered = null;
    prefs.set(offKey(person), '1');
    return pushSwitch(person);
  }

  /// After a confirmed logout (the server unpins the phone too): no more notifications until someone logs in again.
  Future<void> disable() async {
    _retryTimer?.cancel();
    _retryTimer = null;
    _retryDelay = retryFirst;
    _registered = null;
    _inFlight = null;
    _choice = null;
    _tokenTimeout?.cancel();
    _registrationFailed = false;
    _off = false;
    if (platform == null) return;
    _enabled = false;
    _token = null;
    try {
      await bridge.clearDelivered();
      await bridge.unregisterFromPush();
    } catch (_) {
      // Logged out anyway; the server no longer sends to this phone.
    }
  }

  void dispose() {
    _tokenTimeout?.cancel();
    unawaited(_registrationChanges.close());
    _retryTimer?.cancel();
    for (final subscription in _subscriptions) {
      unawaited(subscription.cancel());
    }
  }
}

final pushProvider = Provider<PushService>((ref) {
  final service = PushService(
    bridge: ref.watch(phoneBridgeProvider),
    platform: ref.watch(phonePlatformProvider),
    prefs: ref.watch(prefsProvider),
    notifications: () => ref.read(apiProvider).notifications,
  );
  ref.onDispose(service.dispose);
  return service;
});
