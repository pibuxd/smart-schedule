import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import '../api/client.dart';
import '../api/config.dart';
import '../native/phone.dart';
import 'prefs.dart';

/// The old Android app used CapacitorStorage. Import opt-outs before Flutter can register push.
/// Retire its separate login on the server without using or replacing the current Flutter session.
Future<void> migrateLegacyAndroid(
  KeyValueStore store, {
  MethodChannel channel = const MethodChannel(ChannelBridge.channelName),
  Future<void> Function(String) revoke = _revokeSession,
}) async {
  final old = await channel.invokeMapMethod<String, String>('legacyPreferences') ?? {};
  Future<void> remove(String key) async {
    if (await channel.invokeMethod<bool>('removeLegacyPreference', key) != true) {
      throw StateError('Nie udało się przenieść ustawień.');
    }
  }

  for (final entry in old.entries) {
    if (entry.key.startsWith('grafikomat.push-off.') && entry.value == '1') {
      await store.write(entry.key, '1');
      await remove(entry.key);
    }
  }
  final token = old[Prefs.sessionKey];
  if (token == null) return;
  final current = await store.read(Prefs.sessionKey);
  if (token == current || token.isEmpty) {
    await remove(Prefs.sessionKey);
  } else {
    // Offline upgrades keep the old token for revocation on the next launch.
    unawaited(revoke(token).then((_) => remove(Prefs.sessionKey)).catchError((Object _) {}));
  }
}

Future<void> _revokeSession(String token) async {
  final origin = apiOrigin();
  if (apiOriginProblem(origin, release: kReleaseMode) != null) throw StateError('Brak adresu serwera.');
  final http = Dio(
    BaseOptions(
      baseUrl: origin,
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 15),
      followRedirects: false,
    ),
  );
  try {
    await http.post<void>(
      '/api/auth/logout',
      options: Options(
        headers: {clientHeader: 'android', sessionHeader: token},
        validateStatus: (status) => status == 204 || status == 401,
      ),
    );
  } finally {
    http.close();
  }
}
