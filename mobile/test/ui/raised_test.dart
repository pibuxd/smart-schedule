import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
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

  testWidgets('a helper button is low and thin, still a box on an edge with 48 px for a finger', (tester) async {
    final style = AppButtons.helper();
    expect(sideOf(style)!.color, AppColors.control);
    expect(sideOf(style)!.width, 1);
    expect((shapeOf(style)! as RaisedBorder).depth, helperEdge);
    expect((shapeOf(style, {WidgetState.pressed})! as RaisedBorder).sunk, 1);
    var taps = 0;
    await tester.pumpWidget(
      MaterialApp(
        theme: theme,
        home: Center(
          child: TextButton.icon(
            style: style,
            onPressed: () => taps++,
            icon: const Icon(Icons.info_outline),
            label: const Text('Jak działa asystent'),
          ),
        ),
      ),
    );
    final box = find.descendant(of: find.byType(TextButton), matching: find.byType(Material));
    expect(tester.getSize(box).height, 36);
    expect(tester.getSize(find.byType(TextButton)).height, 48);
    await tester.tapAt(tester.getTopLeft(find.byType(TextButton)) + const Offset(20, 2));
    expect(taps, 1);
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

  test('the edge belongs to the box, which goes down when pressed and is only the face without an edge', () {
    const rect = Rect.fromLTWH(0, 0, 100, 48);
    const up = RaisedBorder();
    const down = RaisedBorder(sunk: 1);
    const flat = RaisedBorder(edgeColor: Color(0x00000000));
    expect(up.getOuterPath(rect).getBounds(), rect);
    expect(down.getOuterPath(rect).getBounds(), const Rect.fromLTRB(0, buttonEdge, 100, 48));
    expect(flat.getOuterPath(rect).getBounds(), const Rect.fromLTRB(0, 0, 100, 48 - buttonEdge));
    final half = up.lerpTo(down, 0.5)! as RaisedBorder;
    expect(half.sunk, 0.5);
  });

  // What is seen, not only the style: Material cuts a framed or quiet button to its outline, and the edge was lost there.
  testWidgets('the edge under every kind of button is painted', (tester) async {
    for (final (button, edge) in [
      (FilledButton(onPressed: () {}, child: const Text('Zapisz')), AppColors.accentEdge),
      (OutlinedButton(onPressed: () {}, child: const Text('Oddaj tę zmianę')), AppColors.accent),
      (TextButton(onPressed: () {}, child: const Text('Oddaj')), AppColors.control),
      (IconButton(style: AppButtons.icon(), onPressed: () {}, icon: const Icon(Icons.chevron_left)), AppColors.control),
      (RaisedBox(onTap: () {}, child: const Text('Minione zmiany')), AppColors.control),
    ]) {
      final boundary = GlobalKey();
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: Scaffold(
            body: Center(
              child: RepaintBoundary(key: boundary, child: button),
            ),
          ),
        ),
      );
      final box = boundary.currentContext!.findRenderObject()! as RenderRepaintBoundary;
      Future<Color> under() async {
        late final Color color;
        await tester.runAsync(() async {
          final image = await box.toImage();
          final bytes = (await image.toByteData(format: ui.ImageByteFormat.rawStraightRgba))!;
          // The middle of the strip, half way along the button; an icon button has room to tap around its box.
          final shape = tester.getRect(
            find.descendant(of: find.byKey(boundary), matching: find.byType(Material)).first,
          );
          final at = shape.bottomCenter - box.localToGlobal(Offset.zero) - const Offset(0, buttonEdge / 2);
          final pixel = (at.dy.floor() * image.width + at.dx.floor()) * 4;
          color = Color.fromARGB(
            bytes.getUint8(pixel + 3),
            bytes.getUint8(pixel),
            bytes.getUint8(pixel + 1),
            bytes.getUint8(pixel + 2),
          );
          image.dispose();
        });
        return color;
      }

      expect(await under(), edge, reason: '${button.runtimeType}');
    }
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
