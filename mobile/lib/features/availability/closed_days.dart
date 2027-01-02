import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../router.dart';
import '../../shared/dates.dart';
import '../../ui/status.dart';

/// Why a day of the calendar cannot be changed, and what is said after a tap on it.
enum WhyClosed {
  access('Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz.'),
  past('Ten dzień już minął, więc go nie zmienisz.'),
  preparing('Kierownik układa już grafik na ten dzień. Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.'),
  published(
    'Grafik na ten dzień jest opublikowany. Jeśli masz wtedy zmianę, możesz ją oddać. Gdy coś Ci wypadło, skontaktuj '
    'się z kierownikiem.',
  ),
  leave('Na ten dzień masz urlop. Żeby go zmienić, najpierw wycofaj urlop w „Twoich urlopach” pod kalendarzem.');

  const WhyClosed(this.words);

  final String words;
}

/// Above the calendar: which days are closed and why, when the manager has arranged some of those on the screen. The
/// website's `ClosedNote`.
class ClosedNote extends StatelessWidget {
  const ClosedNote({
    super.key,
    required this.start,
    required this.end,
    required this.all,
    required this.published,
    required this.preparing,
    required this.readOnly,
  });

  final String start;
  final String end;

  /// No day of this month can be changed any more.
  final bool all;

  /// Some days are in a published schedule, some in one the manager is still arranging.
  final bool published;
  final bool preparing;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    final state = [if (published) 'opublikowany', if (preparing) 'w przygotowaniu'].join(' albo ');
    final closed = all
        ? 'Grafik na ${periodFor(start, end)} jest $state, więc tych dni już nie zmienisz.'
        : 'Dni z cienką ramką są zamknięte: grafik na nie jest $state.';
    final next = published && !readOnly
        ? ' Zmianę oddasz w Moim grafiku.'
        : preparing
        ? ' Zobaczysz go w Moim grafiku, gdy kierownik go opublikuje.'
        : '';
    return NoteBox(icon: Icons.lock_outline, small: true, child: Text('$closed$next'));
  }
}

/// The answer to a tap on a closed day: silence looked like a broken screen.
class ClosedAnswer extends StatelessWidget {
  const ClosedAnswer({super.key, required this.date, required this.why});

  final String date;
  final WhyClosed why;

  @override
  Widget build(BuildContext context) => NoteBox(
    icon: Icons.lock_outline,
    small: true,
    announce: true,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(why.words),
        if (why == WhyClosed.published) ...[
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: () => openLink(GoRouter.of(context), '/grafik?dzien=$date'),
            child: const Text('Zobacz „Mój grafik”'),
          ),
        ],
      ],
    ),
  );
}
