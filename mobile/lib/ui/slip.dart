import 'package:material_ui/material_ui.dart';

import 'heading.dart';
import 'theme.dart';

/// The confirmation slip ("odcinek"), the website's `Slip`: something the person asked for is done. [word] is one word or
/// a few with a full stop ("Wysłane."), the [children] what it means in a fact. It is paper torn off along its top edge, not
/// a button and not a [NoteBox]: a note says something about the screen, a slip answers a tap. [onClose] shows "Zamknij".
class Slip extends StatefulWidget {
  const Slip({super.key, required this.word, this.children = const [], this.onClose});

  final String word;
  final List<Widget> children;
  final VoidCallback? onClose;

  @override
  State<Slip> createState() => _SlipState();
}

class _SlipState extends State<Slip> with SingleTickerProviderStateMixin {
  /// It comes out in steps, as paper from a printer.
  late final _out = AnimationController(vsync: this, duration: AppMotion.slow);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_out.isCompleted || _out.isAnimating) return;
    if (MediaQuery.disableAnimationsOf(context)) {
      _out.value = 1;
    } else {
      _out.forward();
    }
  }

  @override
  void dispose() {
    _out.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const corner = Radius.circular(AppRadius.lg);
    final close = widget.onClose;
    return Semantics(
      container: true,
      liveRegion: true,
      child: AnimatedBuilder(
        animation: _out,
        builder: (context, child) => ClipRect(clipper: _Printed((_out.value * 5).ceil() / 5), child: child),
        child: CustomPaint(
          foregroundPainter: const _TornTop(),
          child: Container(
            padding: const EdgeInsets.all(16),
            decoration: const BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.vertical(bottom: corner),
              boxShadow: cardShadow,
            ),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 22,
                  height: 22,
                  margin: const EdgeInsets.only(top: 1),
                  decoration: BoxDecoration(color: AppColors.prefer, borderRadius: BorderRadius.circular(AppRadius.sm)),
                  child: const ExcludeSemantics(child: Icon(Icons.check, size: 18, color: AppColors.surface)),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      CardTitle(widget.word),
                      for (final (i, child) in widget.children.indexed) ...[SizedBox(height: i == 0 ? 4 : 8), child],
                    ],
                  ),
                ),
                if (close != null) ...[
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Zamknij',
                    style: AppButtons.icon(),
                    icon: const Icon(Icons.close, size: 20),
                    onPressed: close,
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// How much of the slip is out: from the top, with room around it for its shadow.
class _Printed extends CustomClipper<Rect> {
  const _Printed(this.part);

  final double part;

  @override
  Rect getClip(Size size) =>
      part >= 1 ? (Offset.zero & size).inflate(20) : Rect.fromLTRB(-20, -20, size.width + 20, size.height * part);

  @override
  bool shouldReclip(_Printed old) => old.part != part;
}

/// The frame of a slip: thin at the sides and the bottom, dashes where it was torn off.
class _TornTop extends CustomPainter {
  const _TornTop();

  @override
  void paint(Canvas canvas, Size size) {
    const r = Radius.circular(AppRadius.lg - 0.5);
    final right = size.width - 0.5;
    final bottom = size.height - 0.5;
    canvas.drawPath(
      Path()
        ..moveTo(0.5, 0)
        ..lineTo(0.5, bottom - r.y)
        ..arcToPoint(Offset(0.5 + r.x, bottom), radius: r, clockwise: false)
        ..lineTo(right - r.x, bottom)
        ..arcToPoint(Offset(right, bottom - r.y), radius: r, clockwise: false)
        ..lineTo(right, 0),
      Paint()
        ..color = AppColors.line
        ..style = PaintingStyle.stroke,
    );
    _dashes(canvas, size.width, 1);
  }

  @override
  bool shouldRepaint(_TornTop old) => false;
}

void _dashes(Canvas canvas, double width, double y) {
  final pen = Paint()
    ..color = AppColors.control
    ..strokeWidth = 2;
  for (var x = 0.0; x < width; x += 9) {
    canvas.drawLine(Offset(x, y), Offset((x + 6).clamp(0, width), y), pen);
  }
}

/// The tear-off line of a ticket, the website's `Perforation`: dashes and a half-round notch bitten out of each side.
/// Put it straight inside an [AppCard] without padding: the notches cover the card's own side lines.
class Perforation extends StatelessWidget {
  const Perforation({super.key});

  @override
  Widget build(BuildContext context) => const ExcludeSemantics(
    child: CustomPaint(size: Size(double.infinity, 2), painter: _Perforated()),
  );
}

class _Perforated extends CustomPainter {
  const _Perforated();

  static const _notch = 8.0;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.save();
    canvas.translate(_notch + 4, 0);
    _dashes(canvas, size.width - 2 * (_notch + 4), size.height / 2);
    canvas.restore();
    // The card's border lies outside this line, so the notches reach one pixel over its edges.
    final middle = size.height / 2;
    final edge = Paint()
      ..color = AppColors.line
      ..style = PaintingStyle.stroke;
    for (final (x, side) in [(-1.0, 1), (size.width + 1, -1)]) {
      final circle = Rect.fromCircle(center: Offset(x, middle), radius: _notch);
      canvas
        ..save()
        ..clipRect(Rect.fromLTRB(side > 0 ? x : x - _notch, circle.top, side > 0 ? x + _notch : x, circle.bottom))
        ..drawOval(circle, Paint()..color = AppColors.paper)
        ..drawOval(circle.deflate(0.5), edge)
        ..restore();
    }
  }

  @override
  bool shouldRepaint(_Perforated old) => false;
}

/// The bottom of the dark strip at the top of a ticket, torn from a roll: small teeth of the sheet bite into it. Put it
/// right under the strip.
class TornEdge extends StatelessWidget {
  const TornEdge({super.key, this.color = AppColors.ink});

  /// The strip's colour.
  final Color color;

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: CustomPaint(size: const Size(double.infinity, 7), painter: _Teeth(color)),
  );
}

class _Teeth extends CustomPainter {
  const _Teeth(this.color);

  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    // One pixel higher, so no hairline parts it from the strip.
    final strip = Path()..addRect(Rect.fromLTRB(0, -1, size.width, size.height));
    final teeth = Path();
    for (var x = 7.0; x - 5 < size.width; x += 14) {
      teeth.addOval(Rect.fromCircle(center: Offset(x, size.height), radius: 4.75));
    }
    canvas
      ..clipRect(Rect.fromLTRB(0, -1, size.width, size.height))
      ..drawPath(Path.combine(PathOperation.difference, strip, teeth), Paint()..color = color);
  }

  @override
  bool shouldRepaint(_Teeth old) => old.color != color;
}
