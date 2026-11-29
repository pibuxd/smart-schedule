import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/requests/chat_parts.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  for (final platform in [TargetPlatform.android, TargetPlatform.iOS]) {
    testWidgets('the field is as tall as the send button and level with it ($platform)', (tester) async {
      debugDefaultTargetPlatformOverride = platform;
      addTearDown(() => debugDefaultTargetPlatformOverride = null);
      tester.view.physicalSize = const Size(1179, 2556);
      tester.view.devicePixelRatio = 3;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          theme: appTheme(),
          home: Scaffold(
            body: Padding(
              padding: const EdgeInsets.all(gutter),
              child: ChatComposer(
                controller: TextEditingController(),
                onSend: () {},
                label: 'Twoja prośba',
                sendLabel: 'Wyślij prośbę',
                placeholder: 'Opisz swoją prośbę…',
              ),
            ),
          ),
        ),
      );
      final field = tester.getRect(find.byType(TextField));
      final button = tester.getRect(find.byType(FilledButton));
      expect(field.height, button.height);
      expect(field.top, button.top);
    });
  }
}
