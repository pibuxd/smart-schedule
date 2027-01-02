import 'package:material_ui/material_ui.dart';

import '../../ui/heading.dart';
import '../../ui/theme.dart';

/// Example messages: the words on the button, and what it writes in the field (the person ends the sentence).
const _starters = [
  (icon: Icons.event_outlined, title: 'Kiedy mam następną zmianę?', text: 'Kiedy mam następną zmianę?'),
  (icon: Icons.event_busy_outlined, title: 'Oddaj moją zmianę', text: 'Oddaj moją zmianę w '),
  (icon: Icons.do_not_disturb_alt, title: 'Nie mogę w dniu…', text: 'Nie mogę w dniu '),
  (icon: Icons.beach_access_outlined, title: 'Poproś o urlop', text: 'Chcę urlop od '),
  (icon: Icons.wb_sunny_outlined, title: 'Wolę pracować rano', text: 'Wolę pracować rano.'),
  (icon: Icons.payments_outlined, title: 'Ile zarobię w tym miesiącu?', text: 'Ile zarobię w tym miesiącu?'),
];

/// The employee's chat before the first message (the website's `ChatStart`). Without the assistant a message is only a
/// request to the manager.
class ChatStart extends StatelessWidget {
  const ChatStart({super.key, required this.assistantReads, required this.onStart});

  final bool assistantReads;

  /// Writes an example in the field; nothing is sent by itself. Null when nothing can be written.
  final ValueChanged<String>? onStart;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SectionTitle(assistantReads ? 'W czym mogę pomóc?' : 'Co warto uwzględnić w Twoim grafiku?'),
        const SizedBox(height: 8),
        Text(
          assistantReads
              ? 'Zapytaj albo napisz prośbę. Prośby zapiszę w „Twoich prośbach”.'
              : 'Na przykład: „W piątki wolę pracować rano”. Prośba trafi do „Twoich próśb” i do kierownika.',
          style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
        ),
        if (onStart case final onStart? when assistantReads) ...[
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final (:icon, :title, :text) in _starters)
                TextButton.icon(
                  style: AppButtons.helper(),
                  onPressed: () => onStart(text),
                  icon: Icon(icon),
                  label: Text(title),
                ),
            ],
          ),
        ],
      ],
    );
  }
}
