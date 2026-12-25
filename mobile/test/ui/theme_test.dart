import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

void main() {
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
    final files = Directory('lib').listSync(recursive: true).whereType<File>();
    final sources = files.where((f) => f.path.endsWith('.dart') && !f.path.contains('api/generated'));
    var found = 0;
    for (final file in sources) {
      for (final match in replaces.allMatches(file.readAsStringSync())) {
        found++;
        expect(match[0], contains('fontFamily: appFont'), reason: file.path);
      }
    }
    expect(found, greaterThan(3));
  });
}
