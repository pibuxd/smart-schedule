import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// The six squares of the mark, in ink (the website's `MarkSquares`). [working]: they fill one after another, then empty
/// the same way (three of them stand filled when the phone asks for less motion). Otherwise they are empty: there is
/// nothing here yet. An ornament: the words always stand next to it.
class MarkSquares extends StatefulWidget {
  const MarkSquares({super.key, this.working = false, this.square = 7});

  final bool working;

  /// The side of one square.
  final double square;

  @override
  State<MarkSquares> createState() => _MarkSquaresState();
}

class _MarkSquaresState extends State<MarkSquares> with SingleTickerProviderStateMixin {
  late final _round = AnimationController(vsync: this, duration: const Duration(seconds: 3));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _run();
  }

  @override
  void didUpdateWidget(MarkSquares old) {
    super.didUpdateWidget(old);
    _run();
  }

  void _run() {
    if (widget.working && !MediaQuery.disableAnimationsOf(context)) {
      if (!_round.isAnimating) _round.repeat();
    } else {
      _round.stop();
    }
  }

  @override
  void dispose() {
    _round.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final gap = widget.square * 0.28;
    return ExcludeSemantics(
      child: RepaintBoundary(
        child: CustomPaint(
          size: Size(3 * widget.square + 2 * gap, 2 * widget.square + gap),
          painter: _Squares(_round, gap, working: widget.working),
        ),
      ),
    );
  }
}

class _Squares extends CustomPainter {
  _Squares(this.round, this.gap, {required this.working}) : super(repaint: round);

  final AnimationController round;
  final double gap;
  final bool working;

  /// Each square is full for half of the round, a quarter of a second after the one before it.
  bool _full(int index) => working && (round.isAnimating ? (round.value - index / 12) % 1 < 0.5 : index < 3);

  @override
  void paint(Canvas canvas, Size size) {
    final side = (size.width - 2 * gap) / 3;
    final line = side * 0.2;
    final frame = Paint()
      ..color = AppColors.ink
      ..style = PaintingStyle.stroke
      ..strokeWidth = line;
    final fill = Paint()..color = AppColors.ink;
    for (var i = 0; i < 6; i++) {
      final place = Offset(i % 3 * (side + gap), i ~/ 3 * (side + gap)) & Size.square(side);
      final box = RRect.fromRectAndRadius(place.deflate(line / 2), Radius.circular(side * 0.1));
      if (_full(i)) canvas.drawRRect(box, fill);
      canvas.drawRRect(box, frame);
    }
  }

  @override
  bool shouldRepaint(_Squares old) => old.working != working || old.gap != gap;
}
