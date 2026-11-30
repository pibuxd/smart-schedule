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
}
