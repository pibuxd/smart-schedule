import 'package:material_ui/material_ui.dart';

import 'raised.dart';
import 'theme.dart';

/// A section folded under its heading, like the website's `<Section collapsible>`: the heading with a few words of
/// status, a chevron that turns, and the content (with its one-line description on top) only while open. For lists a
/// person rarely needs, so they do not push the screen's main content down.
class Fold extends StatefulWidget {
  const Fold({
    super.key,
    required this.title,
    required this.child,
    this.status,
    this.description,
    this.initiallyOpen = false,
  });

  final String title;
  final Widget child;

  /// A few words at the end of the folded heading ("2 zmiany · czeka na kierownika: 1").
  final InlineSpan? status;
  final String? description;

  /// Open at first, e.g. when a tapped notification is about something inside.
  final bool initiallyOpen;

  @override
  State<Fold> createState() => _FoldState();
}

class _FoldState extends State<Fold> {
  late bool _open = widget.initiallyOpen;

  @override
  Widget build(BuildContext context) {
    final heading = Theme.of(context).textTheme.titleMedium;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          button: true,
          expanded: _open,
          header: true,
          // A heading in a frame, with the arrow at the right: it looks like what it is, a button that opens the
          // list (once it looked like the plain headings around it).
          child: RaisedBox(
            onTap: () => setState(() => _open = !_open),
            padding: const EdgeInsets.fromLTRB(14, 8, 8, 8),
            child: Row(
              children: [
                Expanded(
                  child: Text.rich(
                    TextSpan(
                      children: [
                        TextSpan(text: widget.title, style: heading),
                        if (widget.status != null) ...[
                          const TextSpan(text: '  '),
                          TextSpan(style: const TextStyle(fontSize: 14), children: [widget.status!]),
                        ],
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 4),
                _Chevron(open: _open, size: 28),
              ],
            ),
          ),
        ),
        AnimatedSize(
          duration: const Duration(milliseconds: 150),
          alignment: Alignment.topCenter,
          child: _open
              ? Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (widget.description != null) ...[
                        Text(widget.description!, style: Theme.of(context).textTheme.bodySmall),
                        const SizedBox(height: 8),
                      ],
                      widget.child,
                    ],
                  ),
                )
              : const SizedBox(width: double.infinity),
        ),
      ],
    );
  }
}

/// A smaller fold inside a card, the website's plain `Disclosure`: [summary] in a frame with a chevron after it that
/// turns when open, and [child] under it only while open. A [brief] one is as wide as its words, not as the card. A
/// [helper] one is for what is rarely read: a low line like the helper button ([AppButtons.helper]).
class InlineFold extends StatefulWidget {
  const InlineFold({super.key, required this.summary, required this.child, this.brief = false, this.helper = false});

  final Widget summary;
  final Widget child;
  final bool brief;
  final bool helper;

  @override
  State<InlineFold> createState() => _InlineFoldState();
}

class _InlineFoldState extends State<InlineFold> {
  bool _open = false;

  void _toggle() => setState(() => _open = !_open);

  Widget _helperLine() => Align(
    alignment: Alignment.centerLeft,
    child: MergeSemantics(
      child: Semantics(
        expanded: _open,
        child: TextButton.icon(
          style: AppButtons.helper(),
          onPressed: _toggle,
          iconAlignment: IconAlignment.end,
          icon: _Chevron(open: _open, size: 18),
          label: widget.summary,
        ),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: widget.brief ? CrossAxisAlignment.start : CrossAxisAlignment.stretch,
      children: [
        if (widget.helper)
          _helperLine()
        else
          Semantics(
            // Its own stop for a screen reader: otherwise it swallows the text it stands in.
            container: true,
            button: true,
            expanded: _open,
            // Framed like a quiet button: grey words with an arrow read as a caption.
            child: RaisedBox(
              onTap: _toggle,
              padding: const EdgeInsets.fromLTRB(10, 4, 4, 4),
              child: Row(
                mainAxisSize: widget.brief ? MainAxisSize.min : MainAxisSize.max,
                children: [
                  if (widget.brief) Flexible(child: widget.summary) else Expanded(child: widget.summary),
                  const SizedBox(width: 4),
                  _Chevron(open: _open, size: 24),
                ],
              ),
            ),
          ),
        AnimatedSize(
          duration: const Duration(milliseconds: 150),
          alignment: Alignment.topCenter,
          child: _open ? widget.child : const SizedBox(width: double.infinity),
        ),
      ],
    );
  }
}

/// The arrow of a fold: down while closed, up while open, in the colour of what can be tapped.
class _Chevron extends StatelessWidget {
  const _Chevron({required this.open, required this.size});

  final bool open;
  final double size;

  @override
  Widget build(BuildContext context) {
    return AnimatedRotation(
      turns: open ? 0.5 : 0,
      duration: const Duration(milliseconds: 150),
      child: Icon(Icons.expand_more, size: size, color: AppColors.accent),
    );
  }
}
