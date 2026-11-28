import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'phone.dart';

/// Fill the login code from the SMS on Android: the system shows the message and asks whether to let Grafikomat
/// read it; one tap and the code is in. Typing it by hand always works too. iOS offers the code above the keyboard
/// by itself (`CodeInput` has `AutofillHints.oneTimeCode`).
///
/// Android offers only an SMS that comes after the waiting began, and the server sends the SMS before it answers
/// "request-code". So the wait starts before the request ([start], also for "Wyślij kod jeszcze raz"), and the code
/// step takes the code ([listen]), also one that came while the request was still on its way.
class SmsCodeWait {
  SmsCodeWait(this._bridge, {required this.enabled});

  final PhoneBridge _bridge;

  /// Only on Android.
  final bool enabled;

  Object? _wait;
  String? _caught;
  void Function(String code)? _taker;

  static final _code = RegExp(r'^\d{6}$');

  /// Right before asking the server for a code: from now on the next SMS with a code is caught.
  void start() {
    if (!enabled) return;
    final mine = Object();
    _wait = mine;
    _caught = null;
    unawaited(
      _bridge.waitForSmsCode().then((code) {
        if (!identical(_wait, mine) || code == null || !_code.hasMatch(code)) return;
        final taker = _taker;
        if (taker != null) {
          taker(code);
        } else {
          _caught = code;
        }
      }, onError: (Object _) {}),
    );
  }

  /// The code was not sent after all, or the code step was left: stop waiting.
  void stop() {
    _caught = null;
    if (_wait == null) return;
    _wait = null;
    unawaited(_bridge.stopSmsCode().catchError((Object _) {}));
  }

  /// The code step: get the code from the SMS, at once when it came already. A code step opened without a request
  /// starts waiting now. Returns a function that stops listening; leaving the step stops the wait too.
  void Function() listen(void Function(String code) onCode) {
    if (!enabled) return () {};
    if (_wait == null) start();
    _taker = onCode;
    final caught = _caught;
    if (caught != null) {
      _caught = null;
      onCode(caught);
    }
    return () {
      if (identical(_taker, onCode)) _taker = null;
      // A step that replaces this one (a new code was sent) listens before this one is gone.
      scheduleMicrotask(() {
        if (_taker == null) stop();
      });
    };
  }
}

final smsCodeProvider = Provider<SmsCodeWait>(
  (ref) => SmsCodeWait(ref.watch(phoneBridgeProvider), enabled: ref.watch(phonePlatformProvider) == 'android'),
);
