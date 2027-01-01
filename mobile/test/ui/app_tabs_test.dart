import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/app_tabs.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  /// Runs [read] where the phone's text is [textScale] times the usual size.
  Future<T> reading<T>(WidgetTester tester, double textScale, T Function(BuildContext context) read) async {
    late T result;
    await tester.pumpWidget(
      MediaQuery(
        data: MediaQueryData(textScaler: TextScaler.linear(textScale)),
        child: Builder(
          builder: (context) {
            result = read(context);
            return const SizedBox();
          },
        ),
      ),
    );
    return result;
  }

  // The tests' font is 1 em wide per letter: "Mój" is 36 px at 12 px, and 12 px of a tab are its edges.

  testWidgets('tab labels grow with the text size while all of them still fit next to each other', (tester) async {
    final roomy = await reading(tester, 1.3, (context) => bottomTabLayout(context, ['Mój', 'Ten'], 400));
    expect(roomy.scaler.scale(12), closeTo(12 * 1.3, 0.01));
    // 84 px for 72 px of letters: 84/72 of the size.
    final tight = await reading(tester, 1.3, (context) => bottomTabLayout(context, ['Mój', 'Ten'], 108));
    expect(tight.scaler.scale(12), closeTo(14, 0.01));
  });

  testWidgets('labels that do not fit get a little smaller, never below 85%', (tester) async {
    final layout = await reading(tester, 1, (context) => bottomTabLayout(context, ['Powiadomienia', 'Mój'], 120));
    expect(layout.scaler.scale(12), closeTo(12 * 0.85, 0.01));
    expect(layout.widths.reduce((a, b) => a + b), closeTo(120, 0.01));
  });

  testWidgets('a long label takes room from the short ones, which stay even', (tester) async {
    final even = await reading(tester, 1, (context) => bottomTabLayout(context, ['Mój', 'Ten', 'Tam'], 300));
    expect(even.widths, [100, 100, 100]);
    // "Powiadomienia" is 156 px and its edges 12.
    final long = await reading(tester, 1, (context) => bottomTabLayout(context, ['Powiadomienia', 'Mój', 'Ten'], 300));
    expect(long.widths, [168, 66, 66]);
  });

  testWidgets('on the bar at the left edge only the longest word has to fit, the words go on two lines', (
    tester,
  ) async {
    // "Oddane" and "zmiany" are 72 px each at 12 px; the bar's tab leaves 84 px, so 84/72 of the size.
    final scaler = await reading(tester, 2, (context) => railLabelScaler(context, ['Oddane zmiany']));
    expect(scaler.scale(12), closeTo(14, 0.01));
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
      return tester.getSize(find.byType(BottomTabs)).height;
    }

    expect(await barHeight(top: 59), await barHeight(top: 0));
  });
}
