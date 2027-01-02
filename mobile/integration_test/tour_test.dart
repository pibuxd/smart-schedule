// A tour of the main screens in the real app on a simulator or emulator, against a running server (docs/mobile.md,
// "Przegląd ekranów"). Not part of `flutter test`: `tool/tour.py` runs it, reads the login code from
// the server's log and takes each screenshot of the whole phone screen (status bar included).
import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/client.dart';
import 'package:grafikomat/api/errors.dart';
import 'package:grafikomat/app.dart';
import 'package:grafikomat/native/phone.dart';
import 'package:grafikomat/session/prefs.dart';
import 'package:grafikomat/ui/app_tabs.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';

/// `tool/tour.py` as the phone sees it (the Mac itself for an iOS simulator, 10.0.2.2 for an Android emulator).
const _helper = String.fromEnvironment('TOUR_HELPER', defaultValue: 'http://localhost:8098');

/// Nine digits of a Polish number, as typed on the login screen.
const _phone = String.fromEnvironment('TOUR_PHONE', defaultValue: '600100001');
const _manager = bool.fromEnvironment('TOUR_MANAGER');

/// The system's question about notifications covers the screen and no tap from here can answer it, so the tour
/// answers "no" for the system unless asked to show it.
const _askPush = bool.fromEnvironment('TOUR_ASK_PUSH');

/// Also take the first two tabs lying down. The app turns itself (SystemChrome); when the system does not let it,
/// `tool/tour.py` turns the device, or asks the person to and the tour waits [_manualTurn] seconds.
const _rotate = bool.fromEnvironment('TOUR_ROTATE');
const _manualTurn = int.fromEnvironment('TOUR_MANUAL_TURN', defaultValue: 30);

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('tour of the main screens', (tester) async {
    const store = SecureStore();
    for (final key in [Prefs.sessionKey, Prefs.companyKey]) {
      await store.write(key, null);
    }
    // The assistant's consent of an earlier tour too, so the tour shows the question every time.
    for (final key in (await const FlutterSecureStorage().readAll()).keys) {
      if (key.startsWith('grafikomat.ai-consent.')) await store.write(key, null);
    }
    final prefs = await Prefs.load(store);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          prefsProvider.overrideWithValue(prefs),
          if (!_askPush) phoneBridgeProvider.overrideWith((ref) => _NoPushQuestion()),
        ],
        retry: retryDelay,
        child: const GrafikomatApp(),
      ),
    );

    // Upright first: a Pixel Tablet starts lying down. The app stays upright after the shots lying down (an iPhone
    // simulator turned on its side would otherwise turn the app back), until the tour ends.
    if (_rotate) {
      addTearDown(() => SystemChrome.setPreferredOrientations([]));
      await _turn(tester, landscape: false);
    }
    await _until(tester, find.text('Wyślij kod SMS'));
    await _shot(tester, '0-logowanie');
    await tester.enterText(find.byType(TextField), _phone);
    await _helperCall('mark');
    await tester.tap(find.text('Wyślij kod SMS'));
    await _until(tester, find.text('Wpisz kod z SMS-a'));
    await _shot(tester, '0-kod-sms');
    await tester.enterText(find.byType(TextField), await _helperCall('code'));

    final tabs = _manager
        ? ['Oddane zmiany', 'Urlopy', 'Godziny', 'Powiadomienia']
        : ['Mój grafik', 'Kiedy mogę', 'Powiadomienia'];
    await _until(tester, _tab(tabs.first), seconds: 30);
    for (final (index, tab) in tabs.indexed) {
      await tester.tap(_tab(tab));
      await _shot(tester, '${index + 1}-${_fileName(tab)}');
    }

    if (_rotate && await _turn(tester, landscape: true)) {
      for (final (index, tab) in tabs.take(2).indexed) {
        await tester.tap(_tab(tab));
        await _shot(tester, 'poziom-${index + 1}-${_fileName(tab)}');
      }
      await _turn(tester, landscape: false);
    }

    final chat = [_tab('Asystent'), _tab('Prośby')].firstWhere((tab) => tab.evaluate().isNotEmpty);
    await tester.tap(chat);
    // The question before the first message to the model (not asked when the assistant is off on the server).
    await _wait(tester, 1);
    if (find.text('Zgadzam się').evaluate().isNotEmpty) {
      await _shot(tester, '${tabs.length + 1}-zgoda');
      await tester.tap(find.text('Zgadzam się'));
    }
    await _shot(tester, '${tabs.length + 1}-asystent');
  }, timeout: const Timeout(Duration(minutes: 5)));
}

bool _lyingDown(WidgetTester tester) => tester.view.physicalSize.width > tester.view.physicalSize.height;

/// Turns the screen and waits until it has turned: the app asks the system first, then `tool/tour.py` (adb, the
/// Simulator's menu, or the person). False when it did not turn.
Future<bool> _turn(WidgetTester tester, {required bool landscape}) async {
  Future<bool> turned(double seconds) async {
    final end = DateTime.now().add(Duration(milliseconds: (seconds * 1000).round()));
    while (_lyingDown(tester) != landscape) {
      if (DateTime.now().isAfter(end)) return false;
      await _wait(tester, 0.2);
    }
    await _wait(tester, 1);
    return true;
  }

  await SystemChrome.setPreferredOrientations(
    landscape ? [DeviceOrientation.landscapeLeft, DeviceOrientation.landscapeRight] : [DeviceOrientation.portraitUp],
  );
  var done = await turned(4);
  if (!done) {
    final helper = await _helperCall('rotate?to=${landscape ? 'landscape' : 'portrait'}');
    if (helper == 'ok' || helper == 'manual') done = await turned(helper == 'manual' ? _manualTurn.toDouble() : 6);
  }
  if (!done) debugPrint('Ekran się nie obrócił; dalej bez zrzutów w poziomie.');
  return done;
}

Finder _tab(String label) => find.descendant(
  of: find.byWidgetPredicate((w) => w is BottomTabs || w is NavigationRail),
  matching: find.text(label),
);

String _fileName(String label) =>
    label.toLowerCase().replaceAll('ó', 'o').replaceAll('ę', 'e').replaceAll('ą', 'a').replaceAll(' ', '-');

/// Frames go on in real time: the server answers while the tour waits.
Future<void> _wait(WidgetTester tester, double seconds) async {
  final end = DateTime.now().add(Duration(milliseconds: (seconds * 1000).round()));
  while (DateTime.now().isBefore(end)) {
    await tester.pump();
    await Future<void>.delayed(const Duration(milliseconds: 100));
  }
}

Future<void> _until(WidgetTester tester, Finder finder, {int seconds = 20}) async {
  final end = DateTime.now().add(Duration(seconds: seconds));
  while (finder.evaluate().isEmpty) {
    if (DateTime.now().isAfter(end)) throw TestFailure('Nie widać: $finder');
    await _wait(tester, 0.2);
  }
}

/// A screenshot once the screen has loaded (no spinner) and its animations have ended.
Future<void> _shot(WidgetTester tester, String name) async {
  final end = DateTime.now().add(const Duration(seconds: 15));
  await _wait(tester, 0.5);
  while (find.byType(CircularProgressIndicator).evaluate().isNotEmpty && DateTime.now().isBefore(end)) {
    await _wait(tester, 0.2);
  }
  await _wait(tester, 1.5);
  await _helperCall('shot?name=${Uri.encodeQueryComponent(name)}');
}

Future<String> _helperCall(String path) async {
  final client = HttpClient();
  try {
    final request = await client.getUrl(Uri.parse('$_helper/$path'));
    final response = await request.close();
    final body = await response.transform(utf8.decoder).join();
    if (response.statusCode != 200 && response.statusCode != 501) {
      throw TestFailure('tool/tour.py: $path → ${response.statusCode} $body');
    }
    return body.trim();
  } finally {
    client.close();
  }
}

class _NoPushQuestion extends ChannelBridge {
  @override
  Future<PushPermission> askPushPermission() async => PushPermission.denied;
}
