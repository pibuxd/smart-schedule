import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/card.dart';
import 'package:grafikomat/ui/heading.dart';
import 'package:grafikomat/ui/slip.dart';
import 'package:grafikomat/ui/squares.dart';
import 'package:grafikomat/ui/status.dart';
import 'package:grafikomat/ui/tag.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

Future<void> show(WidgetTester tester, Widget child, {bool still = false}) => tester.pumpWidget(
  MaterialApp(
    theme: appTheme(),
    home: Scaffold(
      body: Builder(
        builder: (context) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: still),
          child: SingleChildScrollView(child: child),
        ),
      ),
    ),
  ),
);

void main() {
  testWidgets('a slip says out loud what is done and goes away with "Zamknij"', (tester) async {
    var closed = 0;
    await show(tester, Slip(word: 'Wysłane.', onClose: () => closed++, children: const [Text('Do 3 osób.')]));
    await tester.pumpAndSettle();
    expect(tester.getSemantics(find.byType(Slip)), isSemantics(isLiveRegion: true));
    expect(tester.getSemantics(find.text('Wysłane.')), isSemantics(isHeader: true));
    expect(find.text('Do 3 osób.'), findsOneWidget);
    await tester.tap(find.byTooltip('Zamknij'));
    expect(closed, 1);
  });

  testWidgets('nothing moves when the phone asks for less motion', (tester) async {
    await show(
      tester,
      const Column(
        children: [
          Slip(word: 'Wysłane.'),
          LoadingView('Wczytuję…'),
        ],
      ),
      still: true,
    );
    expect(tester.hasRunningAnimations, isFalse);
    await show(tester, const LoadingView('Wczytuję…'));
    expect(tester.hasRunningAnimations, isTrue);
  });

  testWidgets('the squares of an empty screen stand still and the loading ones are one sentence', (tester) async {
    await show(tester, const EmptyView(title: 'Nic tu nie ma'));
    expect(find.byType(MarkSquares), findsOneWidget);
    expect(tester.hasRunningAnimations, isFalse);
    await show(tester, const LoadingView('Wczytuję…'));
    expect(tester.getSemantics(find.byType(LoadingView)), isSemantics(label: 'Wczytuję…', isLiveRegion: true));
  });

  testWidgets('a tag is read as words and a note says itself out loud', (tester) async {
    await show(
      tester,
      const AppCard(
        child: Column(
          children: [
            CardTitle('Zmiana'),
            Tag('Oddajesz tę zmianę', tone: TagTone.wait),
            NoteBox(tone: NoteTone.warn, announce: true, child: Text('Przeczytaj.')),
          ],
        ),
      ),
    );
    expect(find.bySemanticsLabel('Oddajesz tę zmianę'), findsOneWidget);
    expect(tester.getSemantics(find.text('Przeczytaj.')), isSemantics(isLiveRegion: true, isButton: false));
  });
}
