import 'package:material_ui/material_ui.dart';

/// One line of the bar at the top. Where it has no room (a narrow phone, large text, a button beside it), it gets
/// smaller: cut, it would say only "Oddane zm…".
class BarLine extends StatelessWidget {
  const BarLine(this.text, {super.key, this.style});

  final String text;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    return FittedBox(
      fit: BoxFit.scaleDown,
      alignment: AlignmentDirectional.centerStart,
      child: Text(text, style: style),
    );
  }
}

/// A button with words beside the title of the bar: its text grows with the phone's only as far as the title does
/// (the bar stops it at 1.34), so it leaves the title room.
class BarButton extends StatelessWidget {
  const BarButton({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => MediaQuery.withClampedTextScaling(maxScaleFactor: 1.34, child: child);
}
