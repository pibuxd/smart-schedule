import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// What a card is for, which decides its frame (docs/plan.md 107).
enum CardKind {
  normal,

  /// Waits for a decision: a question before something happens, somebody's request.
  ask,

  /// Put aside: what has ended, was refused or is not here yet. Readable, but it does not lie with the rest.
  aside,
}

/// A sheet of paper on the worktop: every card of the app, the website's `Card`. One corner, one padding, one soft
/// shadow. No cards in cards: inside one, parts are divided with a [CardLine].
class AppCard extends StatelessWidget {
  const AppCard({super.key, required this.child, this.kind = CardKind.normal, this.padding = const EdgeInsets.all(16)});

  final Widget child;
  final CardKind kind;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final inside = Padding(padding: padding, child: child);
    if (kind == CardKind.aside) return CustomPaint(foregroundPainter: const DashedFrame(), child: inside);
    final ask = kind == CardKind.ask;
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: ask ? AppColors.ink : AppColors.line, width: ask ? 2 : 1),
        borderRadius: BorderRadius.circular(AppRadius.lg),
        boxShadow: cardShadow,
      ),
      child: inside,
    );
  }
}

/// A card of rows, which have their own padding and reach its edges, with a thin line between them. [total] is their
/// sum, under a thick line like the last row of the website's tables.
class ListCard extends StatelessWidget {
  const ListCard({super.key, required this.children, this.total});

  final List<Widget> children;
  final Widget? total;

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: EdgeInsets.zero,
      child: ClipRRect(
        borderRadius: BorderRadius.circular(AppRadius.lg - 1),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final (i, row) in children.indexed) ...[if (i > 0) const CardLine(), row],
            if (total != null) ...[const Divider(height: 2, thickness: 2, color: AppColors.ink), total!],
          ],
        ),
      ),
    );
  }
}

/// A thin line between the parts of a card.
class CardLine extends StatelessWidget {
  const CardLine({super.key});

  @override
  Widget build(BuildContext context) => const Divider(height: 1, thickness: 1, color: AppColors.grid);
}

/// A dashed frame in the colour of controls, for what is put aside or not here yet.
class DashedFrame extends CustomPainter {
  const DashedFrame({this.radius = AppRadius.lg});

  final double radius;

  @override
  void paint(Canvas canvas, Size size) {
    final pen = Paint()
      ..color = AppColors.control
      ..style = PaintingStyle.stroke;
    final edge = Path()
      ..addRRect(RRect.fromRectAndRadius((Offset.zero & size).deflate(0.5), Radius.circular(radius - 0.5)));
    for (final part in edge.computeMetrics()) {
      for (var at = 0.0; at < part.length; at += 6) {
        canvas.drawPath(part.extractPath(at, at + 3), pen);
      }
    }
  }

  @override
  bool shouldRepaint(DashedFrame old) => old.radius != radius;
}

/// A hollow in the paper, inside a sheet or a card: what is worked out from the fields above it.
class Hollow extends StatelessWidget {
  const Hollow({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
    decoration: BoxDecoration(color: AppColors.paperDeep, borderRadius: BorderRadius.circular(AppRadius.sm)),
    child: child,
  );
}
