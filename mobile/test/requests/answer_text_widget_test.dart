import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/requests/chat_parts.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  testWidgets('a list in the answer is drawn as a list, also with large text on a small phone', (tester) async {
    tester.view.physicalSize = const Size(320, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final semantics = tester.ensureSemantics();
    await tester.pumpWidget(
      MaterialApp(
        theme: appTheme(),
        home: MediaQuery(
          data: const MediaQueryData(textScaler: TextScaler.linear(1.6)),
          child: const Scaffold(
            body: SingleChildScrollView(
              child: AnswerText(
                'Jutro mogą przyjść:\n- Ewa Nowak: bez przeszkód\n- Jan Lis, Ola Zając: mają już zmianę tego dnia\n'
                '1. Otwórz „Grafik”.\nSprawdzisz to w „Grafik”.',
              ),
            ),
          ),
        ),
      ),
    );
    expect(tester.takeException(), isNull);
    expect(find.text('•'), findsNWidgets(2));
    expect(find.textContaining('- Ewa', findRichText: true), findsNothing);
    // A screen reader says an item as one sentence, without the dot.
    expect(find.bySemanticsLabel('Ewa Nowak: bez przeszkód'), findsOneWidget);
    expect(find.text('1.'), findsOneWidget);
    expect(tester.widget<Text>(find.text('Sprawdzisz to w „Grafik”.')).style?.color, AppColors.inkMuted);
    semantics.dispose();
  });
}
