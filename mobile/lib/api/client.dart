import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../session/prefs.dart';
import 'config.dart';
import 'generated/grafikomat_api.dart';

/// Every request says it comes from the app (`ios`, `android`; `web` only in the browser preview) and carries the
/// session key instead of a cookie (backend `apps/core/native.py`). The server hands a new key (login) or an empty
/// one (logout, ended session) back in the same header.
const clientHeader = 'X-Grafikomat-Client';
const sessionHeader = 'X-Grafikomat-Session';

/// What this version shows that an older one did not, as words apart by spaces. A phone keeps an older app for a
/// while, so the server words its answer for a screen that names nothing here (`native.app_shows`):
/// `confirm` = a button of its own for each important change in the assistant's chat; `leave` = the card "Poproś
/// o urlop" under the assistant's answer; `manager_leaves` = the manager's own tab "Urlopy".
const showsHeader = 'X-Grafikomat-Shows';
const shows = 'confirm leave manager_leaves';

String clientPlatform() {
  if (kIsWeb) return 'web';
  return switch (defaultTargetPlatform) {
    TargetPlatform.iOS => 'ios',
    TargetPlatform.android => 'android',
    _ => 'app',
  };
}

class SessionInterceptor extends Interceptor {
  SessionInterceptor(this._prefs, {required this.onSessionEnded, required this.onOutdated});

  final Prefs _prefs;

  /// A request made with a session key was refused with 401: the session ended (logged out elsewhere, expired,
  /// number changed by the superadmin).
  final void Function() onSessionEnded;

  /// A change was refused with 404 or 409 (the screen shows something that someone else has changed meanwhile) or 402
  /// (the company's access has ended meanwhile).
  final void Function() onOutdated;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    options.headers[clientHeader] = clientPlatform();
    options.headers[showsHeader] = shows;
    final key = _prefs.get(Prefs.sessionKey);
    if (key != null) options.headers[sessionHeader] = key;
    handler.next(options);
  }

  @override
  void onResponse(Response<dynamic> response, ResponseInterceptorHandler handler) {
    if (!_current(response)) {
      handler.reject(DioException(requestOptions: response.requestOptions, type: DioExceptionType.cancel));
      return;
    }
    _takeKey(response);
    handler.next(response);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    final response = err.response;
    if (response != null && !_current(response)) {
      handler.reject(DioException(requestOptions: err.requestOptions, type: DioExceptionType.cancel));
      return;
    }
    if (response != null) {
      _takeKey(response);
      if (response.statusCode == 401 && err.requestOptions.headers[sessionHeader] != null) {
        // The key is worth nothing now, even if the server did not say so in the header.
        _prefs.set(Prefs.sessionKey, null);
        onSessionEnded();
      }
      if (err.requestOptions.method != 'GET' && const [402, 404, 409].contains(response.statusCode)) onOutdated();
    }
    handler.next(err);
  }

  bool _current(Response<dynamic> response) =>
      response.requestOptions.headers[sessionHeader] == _prefs.get(Prefs.sessionKey);

  void _takeKey(Response<dynamic> response) {
    final handed = response.headers.value(sessionHeader);
    if (handed != null) _prefs.set(Prefs.sessionKey, handed.isEmpty ? null : handed);
  }
}

/// The values read from secure storage at start (`main.dart` overrides it).
final prefsProvider = Provider<Prefs>((ref) => throw UnimplementedError('Prefs are loaded in main()'));

/// Set when a request found the session ended: nobody is logged in any more (`meProvider`), and the login screen says
/// why the person is there.
class SessionEnded extends Notifier<bool> {
  @override
  bool build() => false;

  void mark() => state = true;

  /// The login screen said it; the next visit to it is a plain login.
  void clear() => state = false;
}

final sessionEndedProvider = NotifierProvider<SessionEnded, bool>(SessionEnded.new);

/// Counts the changes the server refused with 404 or 409 (the shift is no longer mine, someone else has decided, the
/// period has closed) or 402 (the company's access has ended). What the screens show is out of date then, so everything
/// is read again (`PushEvents`), like the website's `reloadWhenOutdated`; otherwise they would go on offering what is no
/// longer there.
class Outdated extends Notifier<int> {
  @override
  int build() => 0;

  void mark() => state++;
}

final outdatedProvider = NotifierProvider<Outdated, int>(Outdated.new);

/// The server's address (built into the app; tests give their own).
final apiOriginProvider = Provider<String>((ref) => apiOrigin());

/// Tests answer requests themselves (`test/helpers.dart`); the app uses Dio's own connection.
final httpAdapterProvider = Provider<HttpClientAdapter?>((ref) => null);

final Provider<Dio> dioProvider = Provider<Dio>((ref) {
  final dio = Dio(
    BaseOptions(
      baseUrl: ref.watch(apiOriginProvider),
      connectTimeout: const Duration(seconds: 15),
      receiveTimeout: const Duration(seconds: 60),
    ),
  );
  dio.interceptors.add(
    SessionInterceptor(
      ref.watch(prefsProvider),
      // `meProvider` listens to it: nobody is logged in, so the router opens the login screen.
      onSessionEnded: () => ref.read(sessionEndedProvider.notifier).mark(),
      onOutdated: () => ref.read(outdatedProvider.notifier).mark(),
    ),
  );
  final adapter = ref.watch(httpAdapterProvider);
  if (adapter != null) dio.httpClientAdapter = adapter;
  return dio;
});

/// The generated API client (`swagger_parser.yaml`), one per app.
final Provider<GrafikomatApi> apiProvider = Provider<GrafikomatApi>((ref) => GrafikomatApi(ref.watch(dioProvider)));
