import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/ui/raised.dart';
import 'package:grafikomat/ui/theme.dart';
import 'package:material_ui/material_ui.dart';

// Buttons are boxes on an edge, not words (docs/spec.md "Przyciski odróżnione od tekstu", 25.12.2026).

void main() {
  final theme = appTheme();

  OutlinedBorder? shapeOf(ButtonStyle? style, [Set<WidgetState> states = const {}]) => style?.shape?.resolve(states);
  BorderSide? sideOf(ButtonStyle? style, [Set<WidgetState> states = const {}]) => style?.side?.resolve(states);

  test('every kind of button stands on an edge and sinks into it while pressed', () {
    for (final (name, style) in [
      ('filled', theme.filledButtonTheme.style),
      ('outlined', theme.outlinedButtonTheme.style),
      ('text', theme.textButtonTheme.style),
    ]) {
      final up = shapeOf(style);
      final down = shapeOf(style, {WidgetState.pressed});
      expect(up, isA<RaisedBorder>(), reason: name);
      expect((up! as RaisedBorder).sunk, 0, reason: name);
      expect((down! as RaisedBorder).sunk, 1, reason: name);
      expect((shapeOf(style, {WidgetState.disabled})! as RaisedBorder).edgeColor.a, 0, reason: '$name, disabled');
    }
  });

  test('a quiet button has a frame that is seen, and no underline', () {
    final style = theme.textButtonTheme.style;
    final side = sideOf(style)!;
    expect(side.color, AppColors.control);
    expect(side.width, 2);
    expect(style?.textStyle?.resolve({})?.decoration, isNot(TextDecoration.underline));
    // Only a link is underlined, without a frame.
    final link = AppButtons.link();
    expect(link.textStyle?.resolve({})?.decoration, TextDecoration.underline);
    expect(link.side?.resolve({}), BorderSide.none);
  });

  test('the frame of what can be tapped is 3:1 or more against white and the paper', () {
    double contrast(Color a, Color b) {
      final (x, y) = (a.computeLuminance(), b.computeLuminance());
      return (x > y ? x + 0.05 : y + 0.05) / (x > y ? y + 0.05 : x + 0.05);
    }

    expect(contrast(AppColors.control, AppColors.surface), greaterThanOrEqualTo(3));
    expect(contrast(AppColors.control, AppColors.paper), greaterThanOrEqualTo(3));
    // The light line is not enough for that: it is only for cards and dividers.
    expect(contrast(AppColors.line, AppColors.paper), lessThan(3));
  });

  test('the edge keeps the box its height and fills only the strip under the face', () {
    const rect = Rect.fromLTWH(0, 0, 100, 48);
    const up = RaisedBorder();
    const down = RaisedBorder(sunk: 1);
    expect(up.getOuterPath(rect).getBounds(), const Rect.fromLTRB(0, 0, 100, 48 - buttonEdge));
    expect(down.getOuterPath(rect).getBounds(), const Rect.fromLTRB(0, buttonEdge, 100, 48));
    final half = up.lerpTo(down, 0.5)! as RaisedBorder;
    expect(half.sunk, 0.5);
  });

  testWidgets('a label of two lines keeps to the face of the button, off its frame and edge', (tester) async {
    const words = 'Oddajesz, jeszcze nikt się nie zgłosił';
    for (final button in [
      FilledButton(onPressed: () {}, child: const Text(words)),
      OutlinedButton(onPressed: () {}, child: const Text(words)),
      TextButton(onPressed: () {}, child: const Text(words)),
    ]) {
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: Scaffold(
            body: Center(child: SizedBox(width: 380, child: button)),
          ),
        ),
      );
      final box = tester.getRect(find.byWidget(button));
      final label = tester.getRect(find.text(words));
      expect(label.height, greaterThan(30), reason: 'two lines');
      expect(label.top - box.top, greaterThanOrEqualTo(4), reason: '${button.runtimeType}');
      expect(box.bottom - buttonEdge - label.bottom, greaterThanOrEqualTo(4), reason: '${button.runtimeType}');
      // Pressed, the words go down with the face.
      final press = await tester.startGesture(tester.getCenter(find.text(words)));
      await tester.pumpAndSettle();
      expect(tester.getRect(find.text(words)).top, label.top + buttonEdge);
      await press.up();
      await tester.pumpAndSettle();
    }
  });

  testWidgets('a raised box sinks under the finger and taps', (tester) async {
    var taps = 0;
    await tester.pumpWidget(
      MaterialApp(
        theme: theme,
        home: Scaffold(
          body: Center(
            child: RaisedBox(onTap: () => taps++, child: const Text('Minione zmiany')),
          ),
        ),
      ),
    );
    RaisedBorder shape() => tester.widget<Material>(find.byType(Material).last).shape! as RaisedBorder;
    expect(shape().sunk, 0);
    final gesture = await tester.startGesture(tester.getCenter(find.text('Minione zmiany')));
    await tester.pump(const Duration(milliseconds: 200));
    expect(shape().sunk, 1);
    await gesture.up();
    await tester.pumpAndSettle();
    expect(taps, 1);
    expect(shape().sunk, 0);
  });
}
