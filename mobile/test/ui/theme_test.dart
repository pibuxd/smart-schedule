import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

/// "preferNot" → "prefer-not"
String _token(String name) => name.replaceAllMapped(RegExp('[A-Z]'), (m) => '-${m[0]!.toLowerCase()}');

/// The app's own code, without the generated API client.
Iterable<File> _sources() =>
    Directory('lib')
        .listSync(recursive: true)
        .whereType<File>()
        .where((file) => file.path.endsWith('.dart') && !file.path.contains('api/generated'));

void main() {
  final tokens = File('../frontend/src/styles/tokens.css').readAsStringSync();

  test('the colours are the website\'s', () {
    final website = {
      for (final m in RegExp(r'--color-([a-z-]+): #([0-9a-f]{6});').allMatches(tokens)) m[1]!: m[2]!.toUpperCase(),
    };
    final app = {
      for (final m in RegExp(
        r'static const (\w+) = Color\(0xFF([0-9A-F]{6})\);',
      ).allMatches(File('lib/ui/theme.dart').readAsStringSync()))
        _token(m[1]!): m[2]!,
    };
    expect(app.length, greaterThan(25));
    // The edge under a red filled button: the website has no such button.
    expect(app.remove('cannot-edge'), isNotNull);
    for (final MapEntry(key: name, value: color) in app.entries) {
      expect(color, website[name], reason: '$name: lib/ui/theme.dart and frontend/src/styles/tokens.css differ');
    }
    // The window behind Flutter on Android, seen for a moment when the phone turns or the keyboard opens.
    final android = File('android/app/src/main/res/values/colors.xml').readAsStringSync();
    expect(android, contains('<color name="grafikomat_screen">#${website['paper']}</color>'));
  });

  test('the radii and the sizes of headings are the ones the website has on a phone', () {
    String token(String name) => RegExp('--$name: ([0-9.]+)px').allMatches(tokens).last[1]!;
    expect(AppRadius.sm, double.parse(token('radius-sm')));
    expect(AppRadius.md, double.parse(token('radius-md')));
    expect(AppRadius.lg, double.parse(token('radius-lg')));
    final text = appTheme().textTheme;
    expect(text.headlineSmall?.fontSize, double.parse(token('text-2xl')));
    expect(appTheme().appBarTheme.titleTextStyle?.fontSize, double.parse(token('text-2xl')));
    expect(text.titleLarge?.fontSize, double.parse(token('text-xl')));
    expect(text.titleMedium?.fontSize, double.parse(token('text-lg')));
  });

  test('no screen has a colour, a weight or a frame of its own', () {
    for (final file in _sources()) {
      if (file.path.endsWith('ui/theme.dart')) continue;
      final code = file.readAsStringSync();
      expect(RegExp(r'FontWeight\.(w(?!400|600|800)\d+|bold|normal)').firstMatch(code)?[0], isNull, reason: file.path);
      // `Color(0x00000000)` is nothing at all.
      expect(RegExp(r'\bColor\(0x(?!00000000)\w+\)').firstMatch(code)?[0], isNull, reason: file.path);
      if (file.path.contains('lib/ui/')) continue;
      // A card is an `AppCard` or a `ListCard`, a tinted box a `NoteBox`.
      expect(
        RegExp(r'Border\.all\(color: AppColors\.line\)|color: AppColors\.(cannot|preferNot)Soft').firstMatch(code)?[0],
        isNull,
        reason: file.path,
      );
    }
  });

  test('every style the theme sets uses the website\'s typeface, not the phone\'s own', () {
    final theme = appTheme();
    final styles = <String, TextStyle?>{
      'body': theme.textTheme.bodyMedium,
      'title': theme.textTheme.titleLarge,
      'app bar': theme.appBarTheme.titleTextStyle,
      'button': theme.filledButtonTheme.style?.textStyle?.resolve({}),
      'outlined button': theme.outlinedButtonTheme.style?.textStyle?.resolve({}),
      'text button': theme.textButtonTheme.style?.textStyle?.resolve({}),
      'hint': theme.inputDecorationTheme.hintStyle,
      'tab label': theme.navigationBarTheme.labelTextStyle?.resolve({}),
    };
    for (final MapEntry(:key, :value) in styles.entries) {
      expect(value?.fontFamily, appFont, reason: key);
    }
  });

  test('a button or a list to choose from with its own style keeps that typeface too', () {
    // These styles take the place of the theme's instead of adding to it; a [Text]'s own style only adds.
    final replaces = RegExp(r'(textStyle: |DropdownButtonFormField<[^(]*\([^;]*?\bstyle: )(const )?TextStyle\([^)]*');
    var found = 0;
    for (final file in _sources()) {
      for (final match in replaces.allMatches(file.readAsStringSync())) {
        found++;
        expect(match[0], contains('fontFamily: appFont'), reason: file.path);
      }
    }
    expect(found, greaterThan(3));
  });
}
