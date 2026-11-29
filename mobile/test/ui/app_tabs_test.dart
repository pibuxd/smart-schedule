import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/app_tabs.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  Future<TextScaler> scalerFor(WidgetTester tester, double textScale, List<String> labels, double tabWidth) async {
    late TextScaler scaler;
    await tester.pumpWidget(
      MediaQuery(
        data: MediaQueryData(textScaler: TextScaler.linear(textScale)),
        child: Builder(
          builder: (context) {
            scaler = tabLabelScaler(context, labels, tabWidth);
            return const SizedBox();
          },
        ),
      ),
    );
    return scaler;
  }

  testWidgets('tab labels grow with the text size while the longest still fits its tab', (tester) async {
    // The tests' font is 1 em wide per letter: "Mój" is 36 px at 12 px.
    expect((await scalerFor(tester, 1.3, ['Mój'], 200)).scale(12), 12 * 1.3);
    // 42 px of room (54 less the edges): the label may be 42/36 of its size.
    expect((await scalerFor(tester, 1.3, ['Mój'], 54)).scale(12), closeTo(14, 0.01));
  });

  testWidgets('a label that does not fit gets a little smaller, never below 85%', (tester) async {
    expect((await scalerFor(tester, 1, ['Powiadomienia'], 80)).scale(12), closeTo(12 * 0.85, 0.01));
  });

  testWidgets('on the bar at the left edge only the longest word has to fit, the words go on two lines', (
    tester,
  ) async {
    // "Oddane" and "zmiany" are 72 px each at 12 px; the bar's tab leaves 84 px, so 84/72 of the size.
    expect((await scalerFor(tester, 2, ['Oddane zmiany'], railWidth)).scale(12), closeTo(14, 0.01));
  });

  testWidgets('the bottom bar is as tall under a status bar as without one', (tester) async {
    tester.view.physicalSize = const Size(1179, 2556);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    Future<double> barHeight({required double top}) async {
      tester.view.padding = FakeViewPadding(top: top * 3, bottom: 34 * 3);
      await tester.pumpWidget(
        MaterialApp(
          theme: appTheme(),
          home: AppTabs(
            tabs: const [
              (label: 'Mój grafik', icon: Icon(Icons.home), selectedIcon: Icon(Icons.home)),
              (label: 'Prośby', icon: Icon(Icons.chat), selectedIcon: Icon(Icons.chat)),
            ],
            selected: 0,
            onSelected: (_) {},
            body: const SizedBox.expand(),
          ),
        ),
      );
      return tester.getSize(find.byType(NavigationBar)).height;
    }

    expect(await barHeight(top: 59), await barHeight(top: 0));
  });
}
