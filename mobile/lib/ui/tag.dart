import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// What a tag says: a plain fact, something that waits or needs a look, something done, a problem. One state has one tone
/// on every screen.
enum TagTone {
  fact(AppColors.markFact),
  wait(AppColors.markWait),
  done(AppColors.markDone),
  problem(AppColors.markProblem);

  const TagTone(this.mark);

  final Color mark;
}

/// A few words about the thing beside it ("Oddajesz tę zmianę"), as if somebody ran a highlighter over them: the
/// website's `Tag`. Words in ink, never colour alone. No blue, no frame and no round corners, which are what a button
/// has (docs/spec.md "Przyciski odróżnione od tekstu").
class Tag extends StatelessWidget {
  const Tag(this.text, {super.key, this.tone = TagTone.fact, this.semanticsLabel});

  final String text;
  final TagTone tone;
  final String? semanticsLabel;

  @override
  Widget build(BuildContext context) {
    return CustomPaint(
      painter: _Highlighter(tone.mark),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 1),
        child: Text(
          text,
          semanticsLabel: semanticsLabel,
          style: const TextStyle(fontSize: 14, height: 1.4, fontWeight: FontWeight.w600, color: AppColors.ink),
        ),
      ),
    );
  }
}

/// One stroke with slanted ends.
class _Highlighter extends CustomPainter {
  const _Highlighter(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    const slant = 5.0;
    canvas.drawPath(
      Path()..addPolygon([
        const Offset(slant, 0),
        Offset(size.width, 0),
        Offset(size.width - slant, size.height),
        Offset(0, size.height),
      ], true),
      Paint()..color = color,
    );
  }

  @override
  bool shouldRepaint(_Highlighter old) => old.color != color;
}
