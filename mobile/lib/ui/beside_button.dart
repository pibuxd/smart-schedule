import 'package:material_ui/material_ui.dart';

/// Words with a button at their right edge. Where the two do not fit ([room] is the width they need at the normal
/// text size: a narrow phone, large text), the button goes under the words, which would break in the middle beside it.
class BesideButton extends StatelessWidget {
  const BesideButton({super.key, required this.room, required this.button, required this.child, this.gap = 0});

  final double room;
  final double gap;
  final Widget button;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, box) {
        if (box.maxWidth < widthForText(context, room)) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [child, const SizedBox(height: 4), button],
          );
        }
        return Row(
          children: [
            Expanded(child: child),
            SizedBox(width: gap),
            button,
          ],
        );
      },
    );
  }
}

/// [width], needed at the normal text size, at the phone's text size.
double widthForText(BuildContext context, double width) => width * MediaQuery.textScalerOf(context).scale(16) / 16;
