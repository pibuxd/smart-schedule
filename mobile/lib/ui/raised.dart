import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// Something other than a button that can be tapped (a fold's heading, a tile to choose), drawn like the quiet button:
/// a white box in a grey frame ([AppColors.control]), standing on an edge it sinks into under the finger
/// ([RaisedBorder]). [frame] and [color] change for a chosen tile.
class RaisedBox extends StatefulWidget {
  const RaisedBox({
    super.key,
    required this.onTap,
    required this.child,
    this.padding = const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
    this.frame = AppColors.control,
    this.edge,
    this.color = AppColors.surface,
    this.minHeight = touch,
    this.excludeFromSemantics = false,
  });

  final VoidCallback? onTap;
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color frame;

  /// The edge's colour; the frame's by default.
  final Color? edge;
  final Color color;
  final double minHeight;

  /// For a box whose meaning a [Semantics] around it already gives.
  final bool excludeFromSemantics;

  @override
  State<RaisedBox> createState() => _RaisedBoxState();
}

class _RaisedBoxState extends State<RaisedBox> {
  bool _down = false;

  @override
  Widget build(BuildContext context) {
    final enabled = widget.onTap != null;
    final shape = RaisedBorder(
      side: BorderSide(color: enabled ? widget.frame : AppColors.line, width: 2),
      edgeColor: enabled ? (widget.edge ?? widget.frame) : const Color(0x00000000),
      sunk: _down ? 1 : 0,
    );
    return Material(
      color: widget.color,
      shape: shape,
      animationDuration: const Duration(milliseconds: 80),
      child: InkWell(
        customBorder: shape,
        onTap: widget.onTap,
        excludeFromSemantics: widget.excludeFromSemantics,
        onHighlightChanged: (down) => setState(() => _down = down),
        child: ConstrainedBox(
          constraints: BoxConstraints(minHeight: widget.minHeight),
          // The edge takes the bottom of the box: the content keeps to the face above it.
          child: Padding(
            padding: widget.padding.add(const EdgeInsets.only(bottom: buttonEdge)),
            child: widget.child,
          ),
        ),
      ),
    );
  }
}
