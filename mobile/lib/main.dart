import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'api/client.dart';
import 'api/errors.dart';
import 'app.dart';
import 'session/prefs.dart';
import 'session/legacy_android.dart';
import 'ui/status.dart';

/// Grafikomat on the phone (docs/mobile.md). The stored login is read before the first screen, so a restarted app
/// opens logged in.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // The bundled typeface's licence, with the other licences of the app.
  LicenseRegistry.addLicense(() async* {
    yield LicenseEntryWithLineBreaks([
      'Atkinson Hyperlegible Next',
    ], await rootBundle.loadString('assets/fonts/OFL.txt'));
  });
  await _start();
}

Future<void> _start() async {
  const store = SecureStore();
  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    try {
      await migrateLegacyAndroid(store);
    } catch (_) {
      runApp(
        MaterialApp(
          home: Scaffold(
            body: SafeArea(child: ErrorView('Nie udało się przenieść ustawień powiadomień.', onRetry: _start)),
          ),
        ),
      );
      return;
    }
  }
  final prefs = await Prefs.load(store);
  runApp(
    ProviderScope(overrides: [prefsProvider.overrideWithValue(prefs)], retry: retryDelay, child: const GrafikomatApp()),
  );
}
