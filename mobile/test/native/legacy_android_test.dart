import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/session/legacy_android.dart';
import 'package:grafikomat/session/prefs.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('legacy-upgrade-test');
  final messenger = TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;

  test('imports opt-outs before push and retires only the old session, retrying after an offline launch', () async {
    final old = {Prefs.sessionKey: 'old', 'grafikomat.push-off.A': '1'};
    messenger.setMockMethodCallHandler(channel, (call) async {
      if (call.method == 'legacyPreferences') return Map.of(old);
      old.remove(call.arguments);
      return true;
    });
    addTearDown(() => messenger.setMockMethodCallHandler(channel, null));
    final store = MemoryStore({Prefs.sessionKey: 'current'});
    await migrateLegacyAndroid(store, channel: channel, revoke: (_) async => throw StateError('offline'));
    expect(old, {Prefs.sessionKey: 'old'});
    expect(store.values, {Prefs.sessionKey: 'current', 'grafikomat.push-off.A': '1'});
    final confirmed = Completer<void>();
    await migrateLegacyAndroid(
      store,
      channel: channel,
      revoke: (token) {
        expect(token, 'old');
        return confirmed.future;
      },
    );
    expect(old[Prefs.sessionKey], 'old');
    confirmed.complete();
    await Future<void>.delayed(Duration.zero);
    expect(old, isEmpty);
    expect(store.values[Prefs.sessionKey], 'current');
  });
}
