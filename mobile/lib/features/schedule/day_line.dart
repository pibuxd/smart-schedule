import 'package:material_ui/material_ui.dart';

import '../../ui/theme.dart';
import 'hours.dart';

/// The filled parts of the line of the day, in minutes from midnight. A shift over midnight goes to the right end and
/// comes back at the left one.
List<(int, int)> dayLineParts(String start, String end) {
  const day = 24 * 60;
  final from = minutesOfDay(start);
  final to = minutesOfDay(end);
  if (to > from) return [(from, to)];
  return [(from, day), if (to > 0) (0, to)];
}

/// The line of the day ("kreska doby"), the website's `DayLine`: 24 hours from the left to the right with the hours of
/// a shift filled in, so a morning shift lies on the left and an evening one on the right before any digit is read
/// (docs/spec.md "Mój grafik"). Always in ink: blue is for what can be tapped, green and red for availability. The hours
/// stand beside it in words, so a screen reader skips it. [hours] writes 6, 12 and 18 under it.
class DayLine extends StatelessWidget {
  const DayLine({super.key, required this.start, required this.end, this.hours = false});

  final String start;
  final String end;
  final bool hours;

  static const _bar = 14.0;
  static const _hourStyle = TextStyle(fontFamily: appFont, fontSize: 13, height: 1, color: AppColors.inkMuted);

  @override
  Widget build(BuildContext context) {
    final scaler = MediaQuery.textScalerOf(context);
    return ExcludeSemantics(
      child: CustomPaint(
        size: Size(double.infinity, hours ? _bar + 4 + scaler.scale(13) : _bar),
        painter: _Line(dayLineParts(start, end), hours ? scaler : null),
      ),
    );
  }
}

class _Line extends CustomPainter {
  const _Line(this.parts, this.scaler);

  final List<(int, int)> parts;

  /// Of the hours under the line; null without them.
  final TextScaler? scaler;

  @override
  void paint(Canvas canvas, Size size) {
    double at(int minutes) => size.width * minutes / (24 * 60);
    const top = 3.0;
    const bottom = DayLine._bar - 3;
    const round = Radius.circular((bottom - top) / 2);
    canvas.drawRRect(RRect.fromLTRBR(0, top, size.width, bottom, round), Paint()..color = AppColors.grid);
    // Thin marks cut the day into four parts.
    for (final hour in [6, 12, 18]) {
      canvas.drawRect(Rect.fromLTWH(at(hour * 60), 0, 1, DayLine._bar), Paint()..color = AppColors.control);
      if (scaler case final scaler?) {
        final text = TextPainter(
          text: TextSpan(text: '$hour', style: DayLine._hourStyle),
          textDirection: TextDirection.ltr,
          textScaler: scaler,
        )..layout();
        text.paint(canvas, Offset(at(hour * 60) - text.width / 2, DayLine._bar + 4));
        text.dispose();
      }
    }
    for (final (from, to) in parts) {
      // Cut straight at midnight when the shift goes over it.
      final left = parts.length > 1 && from == 0 ? Radius.zero : round;
      final right = parts.length > 1 && from > 0 ? Radius.zero : round;
      canvas.drawRRect(
        RRect.fromLTRBAndCorners(
          at(from),
          top,
          at(to),
          bottom,
          topLeft: left,
          bottomLeft: left,
          topRight: right,
          bottomRight: right,
        ),
        Paint()..color = AppColors.ink,
      );
    }
  }

  @override
  bool shouldRepaint(_Line old) => old.parts != parts || old.scaler != scaler;
}
