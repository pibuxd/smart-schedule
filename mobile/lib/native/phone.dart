import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// What the phone's system allows for Grafikomat's notifications.
enum PushPermission {
  granted,

  /// Refused when asked, or switched off in the phone's settings: only the settings can allow them again.
  denied,

  /// Never asked yet (or Android may ask once more).
  notAsked,
}

/// A tapped push notification: its id (so a tap that comes twice opens once) and what the backend put in it
/// (`path`, `company_id`).
class PushTap {
  const PushTap({this.id, required this.data});

  final String? id;
  final Map<String, String> data;
}

/// The app's own small native code (`ios/Runner/AppDelegate.swift`, `android/app/src/main/kotlin/…/MainActivity.kt`),
/// like the Capacitor app's `GrafikomatPlugin`: push notifications without a Firebase SDK on the iPhone (the server
/// sends to Apple directly), and the SMS code on Android. Tests and the browser preview use their own.
abstract class PhoneBridge {
  /// Start hearing the phone; taps and a token that came before (the tap that started the app) are handed over now.
  Future<void> listen();

  /// This build can get push at all (Android: built with the Firebase file of the project).
  Future<bool> pushAvailable();

  Future<PushPermission> pushPermission();

  /// The system's own question, when it was never asked; otherwise the current state.
  Future<PushPermission> askPushPermission();

  /// Ask the system for this phone's token (Apple's or Firebase's); it comes in [pushTokens].
  Future<void> registerForPush();

  /// No more tokens and notifications for this app until it registers again (after logout).
  Future<void> unregisterFromPush();

  /// Take Grafikomat's notifications off the phone's notification list.
  Future<void> clearDelivered();

  /// The phone's settings page for Grafikomat's notifications.
  Future<void> openNotificationSettings();

  /// A page of Grafikomat's website in the phone's browser; false when no browser took it.
  Future<bool> openWebsite(String url);

  Stream<String> get pushTokens;

  /// The system could not give a token (no network on the first start, no Google Play services).
  Stream<void> get pushTokenFailures;

  Stream<PushTap> get pushTaps;

  /// A notification came while the app is open (it is shown at the top of the screen too).
  Stream<void> get pushReceived;

  /// Android: wait for the next SMS with a code (SMS User Consent API). The system shows that one message and asks
  /// whether Grafikomat may read it; the 6 digits come back, or null when refused, after 5 minutes, or on iOS.
  Future<String?> waitForSmsCode();

  /// Stop waiting (the code was typed by hand, or the login was left).
  Future<void> stopSmsCode();
}

/// The phone's side over a method channel. Calls from the phone: `pushToken`, `pushTokenFailed`, `pushTap`,
/// `pushReceived`.
class ChannelBridge implements PhoneBridge {
  ChannelBridge([MethodChannel? channel]) : _channel = channel ?? const MethodChannel(channelName) {
    _channel.setMethodCallHandler(_fromPhone);
  }

  static const channelName = 'pl.grafikomat.app/phone';

  final MethodChannel _channel;
  final _tokens = StreamController<String>.broadcast();
  final _failures = StreamController<void>.broadcast();
  final _taps = StreamController<PushTap>.broadcast();
  final _received = StreamController<void>.broadcast();

  Future<Object?> _fromPhone(MethodCall call) async {
    switch (call.method) {
      case 'pushToken':
        final token = call.arguments;
        if (token is String && token.isNotEmpty) _tokens.add(token);
      case 'pushTokenFailed':
        _failures.add(null);
      case 'pushTap':
        final tap = call.arguments;
        if (tap is Map) {
          _taps.add(
            PushTap(
              id: tap['id'] is String ? tap['id'] as String : null,
              data: {
                for (final entry in (tap['data'] is Map ? tap['data'] as Map : const {}).entries)
                  if (entry.key is String && entry.value is String) entry.key as String: entry.value as String,
              },
            ),
          );
        }
      case 'pushReceived':
        _received.add(null);
    }
    return null;
  }

  Future<T?> _call<T>(String method) => _channel.invokeMethod<T>(method);

  @override
  Future<void> listen() => _call<void>('listen');

  @override
  Future<bool> pushAvailable() async => await _call<bool>('pushAvailable') ?? false;

  @override
  Future<PushPermission> pushPermission() async => _permission(await _call<String>('pushPermission'));

  @override
  Future<PushPermission> askPushPermission() async => _permission(await _call<String>('askPushPermission'));

  static PushPermission _permission(String? value) => switch (value) {
    'granted' => PushPermission.granted,
    'denied' => PushPermission.denied,
    _ => PushPermission.notAsked,
  };

  @override
  Future<void> registerForPush() => _call<void>('registerForPush');

  @override
  Future<void> unregisterFromPush() => _call<void>('unregisterFromPush');

  @override
  Future<void> clearDelivered() => _call<void>('clearDelivered');

  @override
  Future<void> openNotificationSettings() => _call<void>('openNotificationSettings');

  @override
  Future<bool> openWebsite(String url) async {
    try {
      return await _channel.invokeMethod<bool>('openWebsite', url) ?? false;
    } on PlatformException {
      return false;
    }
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
  Future<String?> waitForSmsCode() async {
    try {
      return await _call<String>('waitForSmsCode');
    } on PlatformException {
      return null; // refused, no SMS within 5 minutes, or a newer wait took over
    }
  }

  @override
  Future<void> stopSmsCode() => _call<void>('stopSmsCode');
}

/// The browser preview (and anything else without the app's native code): no push, no SMS.
class NoPhone implements PhoneBridge {
  const NoPhone();

  @override
  Future<void> listen() async {}

  @override
  Future<bool> pushAvailable() async => false;

  @override
  Future<PushPermission> pushPermission() async => PushPermission.denied;

  @override
  Future<PushPermission> askPushPermission() async => PushPermission.denied;

  @override
  Future<void> registerForPush() async {}

  @override
  Future<void> unregisterFromPush() async {}

  @override
  Future<void> clearDelivered() async {}

  @override
  Future<void> openNotificationSettings() async {}

  @override
  Future<bool> openWebsite(String url) async => false;

  @override
  Stream<String> get pushTokens => const Stream.empty();

  @override
  Stream<void> get pushTokenFailures => const Stream.empty();

  @override
  Stream<PushTap> get pushTaps => const Stream.empty();

  @override
  Stream<void> get pushReceived => const Stream.empty();

  @override
  Future<String?> waitForSmsCode() async => null;

  @override
  Future<void> stopSmsCode() async {}
}

/// `ios` or `android` in the phone apps, null in the browser preview.
String? phonePlatform() {
  if (kIsWeb) return null;
  return switch (defaultTargetPlatform) {
    TargetPlatform.iOS => 'ios',
    TargetPlatform.android => 'android',
    _ => null,
  };
}

final phoneBridgeProvider = Provider<PhoneBridge>((ref) => phonePlatform() == null ? const NoPhone() : ChannelBridge());

/// Which phone the app runs on (tests set it).
final phonePlatformProvider = Provider<String?>((ref) => phonePlatform());
