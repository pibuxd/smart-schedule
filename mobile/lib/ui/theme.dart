import 'dart:math' as math;
import 'dart:ui' show lerpDouble;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

/// The Grafikomat look in the app: the colours of the website (`frontend/src/styles/tokens.css`, docs/plan.md 107 with
/// the table of contrasts). `theme_test.dart` compares the two files, so a colour changes in both or the test fails.
abstract final class AppColors {
  /// The worktop under everything, and a hollow in it ([paperDeep]): what is worked out from the fields above it.
  static const paper = Color(0xFFF5F1E8);
  static const paperDeep = Color(0xFFEBE6DA);

  /// The sheets that lie on it: cards, windows, bars.
  static const surface = Color(0xFFFFFFFF);
  static const ink = Color(0xFF17212F);
  static const inkMuted = Color(0xFF465062);

  /// The edge of a sheet, and the lines in it ([grid]).
  static const line = Color(0xFFD4CEC0);
  static const grid = Color(0xFFE8E3D8);

  /// Only for what can be tapped. [accentSoft] says "chosen".
  static const accent = Color(0xFF1E44B8);
  static const accentStrong = Color(0xFF163590);
  static const accentInk = Color(0xFFFFFFFF);
  static const accentSoft = Color(0xFFE5EBFA);
  static const cannot = Color(0xFFB3261E);
  static const cannotSoft = Color(0xFFFCE9E7);
  static const preferNot = Color(0xFF7A5300);
  static const prefer = Color(0xFF12663F);
  static const preferFill = Color(0xFFB4E0C4);
  static const can = Color(0xFF2F7D55);

  /// The frame of a "Mogę" day: paler than 3:1 on purpose (docs/spec.md "UX i wygląd"), or the month is a heavy lattice.
  static const canLine = Color(0xFF6FAE8C);
  static const canSoft = Color(0xFFEDF8F0);

  /// A day off inside a published schedule ("Wolne"): lavender, so it is not read as a state of availability.
  static const dayOff = Color(0xFFE8E3F2);

  /// The strokes of a highlighter under a tag ([Tag]), always with words in ink.
  static const markFact = Color(0xFFE4E1D8);
  static const markWait = Color(0xFFFFE58A);
  static const markDone = Color(0xFFC4ECD2);
  static const markProblem = Color(0xFFFBD3CF);

  /// The frame of what can be tapped (a quiet button, a field, a fold, a tile to choose): 4.5:1 on white and 4:1 on
  /// [paper], where [line] (1.6:1) is not seen by everyone (WCAG 1.4.11). [line] stays for cards and dividers.
  static const control = Color(0xFF6F7886);

  /// The darker edge under a main (filled) button and, only in the app, under a red one.
  static const accentEdge = Color(0xFF0E1F5B);
  static const cannotEdge = Color(0xFF6E140F);
}

/// Digits of one width stand in even columns, and this typeface gives them a "1" with a foot. Every style of the theme
/// has them, and a style that only adds to it keeps them.
const appDigits = [FontFeature.tabularFigures()];

/// A sheet lies on the worktop with a soft shadow; a button stands on a hard edge ([RaisedBorder]). Never the other way
/// round.
const cardShadow = [
  BoxShadow(color: Color(0x1417212F), offset: Offset(0, 1)),
  BoxShadow(color: Color(0x2917212F), offset: Offset(0, 3), blurRadius: 8, spreadRadius: -4),
];

/// What moves only for a moment: the website's `--dur-*`.
abstract final class AppMotion {
  /// A button or a tile sits down on its edge.
  static const press = Duration(milliseconds: 80);

  /// A small change: a chevron turns, a fold opens.
  static const quick = Duration(milliseconds: 140);

  /// Shown once to confirm: the slip.
  static const slow = Duration(milliseconds: 360);
}

/// How tall the edge under a button is: it stands on it like a key, and sinks into it under the finger.
const double buttonEdge = 3;

/// The lower edge under a helper button ([AppButtons.helper]).
const double helperEdge = 2;

/// The shape of every button and of everything else that can be tapped ([RaisedBox]): a rounded box standing on a darker
/// edge along its bottom, which sinks into it while pressed ([sunk] 1). Older people took flat blue words for text
/// (Piotr's father, 25.12.2026, docs/spec.md "Przyciski odróżnione od tekstu"). The box keeps its whole height, so
/// nothing around it moves.
class RaisedBorder extends OutlinedBorder {
  const RaisedBorder({
    super.side,
    this.edgeColor = AppColors.control,
    this.sunk = 0,
    this.radius = AppRadius.md,
    this.depth = buttonEdge,
  });

  final Color edgeColor;

  /// 0 standing on the edge, 1 pressed all the way down.
  final double sunk;
  final double radius;

  /// How tall the edge is ([helperEdge] under a helper button).
  final double depth;

  Rect _face(Rect rect) => Rect.fromLTRB(
    rect.left,
    rect.top + depth * sunk,
    rect.right,
    math.max(rect.top + depth * sunk, rect.bottom - depth * (1 - sunk)),
  );

  RRect _round(Rect rect) => RRect.fromRectAndRadius(rect, Radius.circular(radius));

  @override
  EdgeInsetsGeometry get dimensions => EdgeInsets.all(side.strokeInset);

  @override
  Path getInnerPath(Rect rect, {TextDirection? textDirection}) =>
      Path()..addRRect(_round(_face(rect)).deflate(side.strokeInset));

  /// The face with its edge: Material clips a framed or a quiet button to this outline (it does so as soon as a button
  /// has a `foregroundBuilder`), so an edge left out of it would not be seen.
  @override
  Path getOuterPath(Rect rect, {TextDirection? textDirection}) {
    final face = _face(rect);
    return Path()
      ..addRRect(_round(edgeColor.a > 0 ? Rect.fromLTRB(face.left, face.top, face.right, rect.bottom) : face));
  }

  @override
  void paint(Canvas canvas, Rect rect, {TextDirection? textDirection}) {
    final face = _face(rect);
    if (sunk < 1 && edgeColor.a > 0) {
      // Where the face would be when pressed, less where it is now: a crescent along the bottom.
      final down = Rect.fromLTRB(rect.left, rect.top + depth, rect.right, rect.bottom);
      final edge = Path.combine(
        PathOperation.difference,
        Path()..addRRect(_round(down)),
        Path()..addRRect(_round(face)),
      );
      canvas.drawPath(edge, Paint()..color = edgeColor);
    }
    if (side.style != BorderStyle.none) {
      RoundedRectangleBorder(side: side, borderRadius: BorderRadius.circular(radius)).paint(canvas, face);
    }
  }

  @override
  RaisedBorder copyWith({BorderSide? side, Color? edgeColor, double? sunk}) => RaisedBorder(
    side: side ?? this.side,
    edgeColor: edgeColor ?? this.edgeColor,
    sunk: sunk ?? this.sunk,
    radius: radius,
    depth: depth,
  );

  @override
  ShapeBorder scale(double t) =>
      RaisedBorder(side: side.scale(t), edgeColor: edgeColor, sunk: sunk, radius: radius * t, depth: depth * t);

  @override
  ShapeBorder? lerpFrom(ShapeBorder? a, double t) {
    if (a is RaisedBorder) {
      return RaisedBorder(
        side: BorderSide.lerp(a.side, side, t),
        edgeColor: Color.lerp(a.edgeColor, edgeColor, t)!,
        sunk: lerpDouble(a.sunk, sunk, t)!,
        radius: lerpDouble(a.radius, radius, t)!,
        depth: lerpDouble(a.depth, depth, t)!,
      );
    }
    return super.lerpFrom(a, t);
  }

  @override
  ShapeBorder? lerpTo(ShapeBorder? b, double t) {
    if (b is RaisedBorder) return b.lerpFrom(this, t);
    return super.lerpTo(b, t);
  }

  @override
  bool operator ==(Object other) =>
      other is RaisedBorder &&
      other.side == side &&
      other.edgeColor == edgeColor &&
      other.sunk == sunk &&
      other.radius == radius &&
      other.depth == depth;

  @override
  int get hashCode => Object.hash(side, edgeColor, sunk, radius, depth);
}

/// [RaisedBorder] for a button's states: down while pressed, flat (no edge) while it cannot be used.
WidgetStateProperty<OutlinedBorder> raisedShape({Color edge = AppColors.control, double depth = buttonEdge}) {
  return WidgetStateProperty.resolveWith((states) {
    if (states.contains(WidgetState.disabled)) return RaisedBorder(edgeColor: const Color(0x00000000), depth: depth);
    return RaisedBorder(edgeColor: edge, sunk: states.contains(WidgetState.pressed) ? 1 : 0, depth: depth);
  });
}

/// Keeps a button's words on its face: [RaisedBorder] takes the edge off the box, which the button's padding does not
/// know, so a label of two lines would run into the frame. They go down with the face ([sunk]: a chosen tile's).
ButtonLayerBuilder raisedLabel({bool sunk = false, double depth = buttonEdge}) => (context, states, child) {
  final down = sunk || (states.contains(WidgetState.pressed) && !states.contains(WidgetState.disabled));
  return Padding(
    padding: EdgeInsets.only(top: down ? 4 + depth : 4, bottom: down ? 4 : 4 + depth),
    child: child,
  );
};

/// The look of the three kinds of buttons, for a screen that changes one of their colours (a red button) or puts the
/// quiet look on another widget.
abstract final class AppButtons {
  /// A red main button ("Usuń konto"): the filled button with a dark red edge.
  static ButtonStyle dangerFilled() => FilledButton.styleFrom(
    backgroundColor: AppColors.cannot,
    foregroundColor: AppColors.accentInk,
  ).copyWith(shape: raisedShape(edge: AppColors.cannotEdge));

  /// A red framed button.
  static ButtonStyle dangerOutlined() => OutlinedButton.styleFrom(
    foregroundColor: AppColors.cannot,
    side: const BorderSide(color: AppColors.cannot, width: 2),
  ).copyWith(shape: raisedShape(edge: AppColors.cannot));

  /// A button with only an arrow ("Poprzedni miesiąc"): the quiet button's frame and edge around the icon.
  static ButtonStyle icon() =>
      IconButton.styleFrom(
        foregroundColor: AppColors.accent,
        backgroundColor: AppColors.surface,
        disabledBackgroundColor: AppColors.surface,
        minimumSize: const Size.square(touch),
        animationDuration: AppMotion.press,
      ).copyWith(
        shape: raisedShape(),
        side: WidgetStateProperty.resolveWith(
          (states) =>
              BorderSide(color: states.contains(WidgetState.disabled) ? AppColors.line : AppColors.control, width: 2),
        ),
      );

  /// A helper button: an example question for the assistant, "Jak działa asystent" (docs/spec.md "Przyciski odróżnione
  /// od tekstu"). Still a box on an edge, but low, thin and with black words, so it does not compete with what the
  /// screen is for. For a [TextButton]; a finger still gets the theme's 48 px, as unseen room above and under it.
  static ButtonStyle helper() =>
      TextButton.styleFrom(
        minimumSize: const Size(0, 36),
        padding: const EdgeInsets.symmetric(horizontal: 10),
        foregroundColor: AppColors.ink,
        iconColor: AppColors.accent,
        iconSize: 16,
        textStyle: const TextStyle(
          fontFamily: appFont,
          fontSize: 14,
          fontWeight: FontWeight.w400,
          fontFeatures: appDigits,
        ),
        tapTargetSize: MaterialTapTargetSize.padded,
        foregroundBuilder: raisedLabel(depth: helperEdge),
      ).copyWith(
        shape: raisedShape(depth: helperEdge),
        side: WidgetStateProperty.resolveWith(
          (states) => BorderSide(color: states.contains(WidgetState.disabled) ? AppColors.line : AppColors.control),
        ),
      );

  /// A link in the run of text that opens another page ("Polityka prywatności"): underlined words, the only thing
  /// that may look so. Never for an action on this screen.
  static ButtonStyle link({Color color = AppColors.accent}) => TextButton.styleFrom(
    foregroundColor: color,
    backgroundColor: const Color(0x00000000),
    side: BorderSide.none,
    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.sm)),
    padding: const EdgeInsets.symmetric(horizontal: 4),
    foregroundBuilder: (_, _, child) => child!,
    textStyle: const TextStyle(
      fontFamily: appFont,
      fontSize: 16,
      fontWeight: FontWeight.w600,
      fontFeatures: appDigits,
      decoration: TextDecoration.underline,
    ),
  );
}

/// Every control is at least [touch] tall, the main action of a screen [touchMain].
const double touch = 44;
const double touchMain = 48;

/// Side margin of every screen.
const double gutter = 16;

/// The widest a screen's content gets, gutters included: the website's `--column` (560 px). On an iPad or a phone on
/// its side the content keeps a phone's line length in the middle, while the bars, the background and scrolling use
/// the whole screen.
const double column = 560;

/// Side margin that keeps a screen's content within [column]: the [gutter] on a phone, more on a wide screen.
double sideGutter(BuildContext context) => math.max(gutter, (MediaQuery.sizeOf(context).width - column) / 2 + gutter);

/// Space before a page's title, so it starts where the content's column does (an iPad, a phone on its side). With a
/// back arrow ([back], 56 wide) before it, on a phone it keeps the usual space after the arrow.
double columnTitleSpacing(BuildContext context, {required bool back}) {
  final side = sideGutter(context);
  return back ? math.max(gutter, side - 56) : side;
}

/// A phone on its side: so little height that bars get lower and fixed panels scroll with the content.
bool isLowScreen(BuildContext context) => MediaQuery.sizeOf(context).height < 500;

/// A screen wide enough for a panel beside the column (an iPad or a tablet on its side, the tabs at the left).
bool hasRoomBeside(BuildContext context) => MediaQuery.sizeOf(context).width >= column + 2 * sidePanelWidth;

/// Width of a panel beside the column ([hasRoomBeside]).
const double sidePanelWidth = 300;

/// A screen whose shorter side is at least this wide is a tablet's (an iPad), not a phone's.
const double tabletFrom = 600;

/// Padding of a screen's content (a scrolling list, a chat's composer): [sideGutter] at the sides.
EdgeInsets columnPadding(BuildContext context, {double top = 0, double bottom = 0}) {
  final side = sideGutter(context);
  return EdgeInsets.fromLTRB(side, top, side, bottom);
}

/// Width of [text] on one line in [style], as a `Text` at [context] draws it; without [scaler] at the phone's text size.
double textWidth(BuildContext context, String text, TextStyle style, {TextScaler? scaler}) {
  final painter = TextPainter(
    // With what it inherits (the theme's letter spacing).
    text: TextSpan(text: text, style: DefaultTextStyle.of(context).style.merge(style)),
    textDirection: TextDirection.ltr,
    textScaler: scaler ?? MediaQuery.textScalerOf(context),
    maxLines: 1,
  )..layout();
  final width = painter.width;
  painter.dispose();
  return width;
}

/// The phone's text size, but only as far as the widest of [words] in [style] still fits [room], so that none breaks
/// in the middle. On a very narrow phone they may get a little smaller than normal rather than be cut.
TextScaler scalerThatFits(BuildContext context, Iterable<String> words, TextStyle style, double room) {
  final widest = words.fold(0.0, (max, word) {
    return math.max(max, textWidth(context, word, style, scaler: TextScaler.noScaling));
  });
  final scaler = MediaQuery.textScalerOf(context);
  if (widest == 0) return scaler;
  return scaler.clamp(minScaleFactor: 0.85, maxScaleFactor: math.max(0.85, room / widest));
}

/// The shape says what something is: sharp is a field, a cell or a note (what is filled in and read), medium a key to
/// press, soft a sheet (cards, sheets, windows).
abstract final class AppRadius {
  static const sm = 6.0;
  static const md = 10.0;
  static const lg = 14.0;
}

/// The website's typeface (`--font-sans` in `tokens.css`; Piotr 12.11.2026, and for the app 30.11.2026): made to be
/// easy to read, with I, l and 1 told apart. Bundled in `assets/fonts` (SIL Open Font License, `OFL.txt`), so the app
/// looks the same on an iPhone and on Android. Every style the theme sets names it: a style without a family would
/// fall back to the phone's own font.
///
/// Three weights, as on the website: 400 text, 600 labels, buttons, hours and what stands out in a sentence, 800
/// headings, the number of a day and sums. Hours are never 800: there the slashed "0" of this typeface fills up and looks
/// like an "8".
const appFont = 'AtkinsonHyperlegibleNext';

ThemeData appTheme() {
  const scheme = ColorScheme(
    brightness: Brightness.light,
    primary: AppColors.accent,
    onPrimary: AppColors.accentInk,
    primaryContainer: AppColors.accentSoft,
    onPrimaryContainer: AppColors.accentStrong,
    secondary: AppColors.accent,
    onSecondary: AppColors.accentInk,
    secondaryContainer: AppColors.accentSoft,
    onSecondaryContainer: AppColors.ink,
    error: AppColors.cannot,
    onError: AppColors.accentInk,
    errorContainer: AppColors.cannotSoft,
    onErrorContainer: AppColors.cannot,
    surface: AppColors.surface,
    onSurface: AppColors.ink,
    onSurfaceVariant: AppColors.inkMuted,
    surfaceContainerLowest: AppColors.surface,
    surfaceContainerLow: AppColors.paper,
    surfaceContainer: AppColors.paper,
    surfaceContainerHigh: AppColors.grid,
    // `outline` is for edges that tell what can be tapped, `outlineVariant` only for decoration.
    outline: AppColors.control,
    outlineVariant: AppColors.line,
  );
  final base = ThemeData(colorScheme: scheme, useMaterial3: true, fontFamily: appFont);
  TextStyle? role(TextStyle? of, {double? size, double? height, FontWeight? weight, Color? color}) =>
      of?.copyWith(fontSize: size, height: height, fontWeight: weight, color: color, fontFeatures: appDigits);
  final given = base.textTheme.apply(bodyColor: AppColors.ink, displayColor: AppColors.ink);
  // Headings have one size for each role: [PageTitle], [SectionTitle] (also a sheet's title), [CardTitle].
  final text = given.copyWith(
    headlineSmall: role(given.headlineSmall, size: 24, height: 1.12, weight: FontWeight.w800),
    titleLarge: role(given.titleLarge, size: 20, height: 1.2, weight: FontWeight.w800),
    titleMedium: role(given.titleMedium, size: 18, height: 1.3, weight: FontWeight.w800),
    titleSmall: role(given.titleSmall, weight: FontWeight.w600),
    bodyLarge: role(given.bodyLarge, size: 16, height: 1.45),
    bodyMedium: role(given.bodyMedium, size: 16, height: 1.45),
    bodySmall: role(given.bodySmall, size: 14, height: 1.4, color: AppColors.inkMuted),
    labelLarge: role(given.labelLarge, size: 16, weight: FontWeight.w600),
    labelMedium: role(given.labelMedium, weight: FontWeight.w600),
    labelSmall: role(given.labelSmall, weight: FontWeight.w600),
  );
  const buttonSize = Size(64, touchMain);
  const buttonText = TextStyle(fontFamily: appFont, fontSize: 16, fontWeight: FontWeight.w600, fontFeatures: appDigits);
  // A shape change (pressing) takes this long; Material's default is a slow 200 ms.
  const press = AppMotion.press;
  return base.copyWith(
    scaffoldBackgroundColor: AppColors.paper,
    textTheme: text,
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.paper,
      foregroundColor: AppColors.ink,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      scrolledUnderElevation: 1,
      systemOverlayStyle: SystemUiOverlayStyle.dark,
      titleTextStyle: TextStyle(
        fontFamily: appFont,
        fontSize: 24,
        fontWeight: FontWeight.w800,
        fontFeatures: appDigits,
        color: AppColors.ink,
      ),
    ),
    // Three kinds of buttons, all boxes on an edge (docs/spec.md "Przyciski odróżnione od tekstu"): the main one
    // filled, a framed one, and a quiet one with a grey frame (a TextButton, once only underlined words).
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: buttonSize,
        textStyle: buttonText,
        animationDuration: press,
        foregroundBuilder: raisedLabel(),
      ).copyWith(shape: raisedShape(edge: AppColors.accentEdge)),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style:
          OutlinedButton.styleFrom(
            minimumSize: buttonSize,
            foregroundColor: AppColors.accent,
            backgroundColor: AppColors.surface,
            textStyle: buttonText,
            animationDuration: press,
            foregroundBuilder: raisedLabel(),
          ).copyWith(
            shape: raisedShape(edge: AppColors.accent),
            side: WidgetStateProperty.resolveWith(
              (states) => BorderSide(
                color: states.contains(WidgetState.disabled) ? AppColors.line : AppColors.accent,
                width: 2,
              ),
            ),
          ),
    ),
    textButtonTheme: TextButtonThemeData(
      style:
          TextButton.styleFrom(
            minimumSize: const Size(48, touch),
            foregroundColor: AppColors.accent,
            backgroundColor: AppColors.surface,
            disabledBackgroundColor: AppColors.surface,
            padding: const EdgeInsets.symmetric(horizontal: 12),
            textStyle: buttonText,
            animationDuration: press,
            foregroundBuilder: raisedLabel(),
          ).copyWith(
            shape: raisedShape(),
            side: WidgetStateProperty.resolveWith(
              (states) => BorderSide(
                color: states.contains(WidgetState.disabled) ? AppColors.line : AppColors.control,
                width: 2,
              ),
            ),
          ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: AppColors.surface,
      contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.sm),
        borderSide: const BorderSide(color: AppColors.control),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.sm),
        borderSide: const BorderSide(color: AppColors.control),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.sm),
        borderSide: const BorderSide(color: AppColors.accent, width: 2),
      ),
      hintStyle: const TextStyle(fontFamily: appFont, color: AppColors.inkMuted),
      helperMaxLines: 3,
      errorMaxLines: 3,
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: AppColors.surface,
      indicatorColor: AppColors.accentSoft,
      labelTextStyle: WidgetStateProperty.resolveWith(
        (states) => TextStyle(
          fontFamily: appFont,
          fontSize: 12,
          fontWeight: FontWeight.w600,
          color: states.contains(WidgetState.selected) ? AppColors.accent : AppColors.inkMuted,
        ),
      ),
      iconTheme: WidgetStateProperty.resolveWith(
        (states) => IconThemeData(
          size: 26,
          color: states.contains(WidgetState.selected) ? AppColors.accent : AppColors.inkMuted,
        ),
      ),
    ),
    dividerTheme: const DividerThemeData(color: AppColors.line, space: 1),
    progressIndicatorTheme: const ProgressIndicatorThemeData(color: AppColors.accent),
  );
}
