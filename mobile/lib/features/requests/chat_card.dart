import 'package:material_ui/material_ui.dart';

import '../../api/errors.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';

/// Small grey words inside a [ChatCard].
const cardSmall = TextStyle(fontSize: 14, color: AppColors.inkMuted);

/// Something the assistant prepared under its answer (a shift to give away or to take, days to mark): a frame with
/// a small heading. Nothing happens by itself, only with the card's button.
class ChatCard extends StatelessWidget {
  const ChatCard({super.key, required this.icon, required this.title, required this.children});

  final IconData icon;
  final String title;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: AppColors.surface,
      border: Border.all(color: AppColors.line),
      borderRadius: BorderRadius.circular(AppRadius.md),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Icon(icon, size: 16, color: AppColors.inkMuted),
            const SizedBox(width: 6),
            Flexible(
              child: Text(title, style: cardSmall.copyWith(fontWeight: FontWeight.w600)),
            ),
          ],
        ),
        const SizedBox(height: 8),
        ...children,
      ],
    ),
  );
}

/// The one button of a [ChatCard]: busy while [action] runs, and why it was refused under it.
class CardButton extends StatefulWidget {
  const CardButton({super.key, required this.label, required this.busyLabel, required this.action});

  final String label;
  final String busyLabel;
  final Future<void> Function() action;

  @override
  State<CardButton> createState() => _CardButtonState();
}

class _CardButtonState extends State<CardButton> {
  Object? _error;
  bool _busy = false;

  Future<void> _press() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.action();
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      const SizedBox(height: 8),
      Align(
        alignment: Alignment.centerLeft,
        child: FilledButton(onPressed: _busy ? null : _press, child: Text(_busy ? widget.busyLabel : widget.label)),
      ),
      if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
    ],
  );
}
