import 'package:material_ui/material_ui.dart';

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/status.dart';

/// What the manager is waiting for, or that the answer is already there: the website's `PeriodNote`. Nothing before the
/// manager asks.
class PeriodNote extends StatelessWidget {
  const PeriodNote({
    super.key,
    required this.period,
    required this.readOnly,
    required this.today,
    required this.onlyAnswer,
    required this.sentAt,
    required this.byManager,
  });

  final AvailabilityPeriodOut? period;
  final bool readOnly;
  final DateTime today;

  /// The asked days are all arranged in another of my locations: there is nothing to mark, only to answer.
  final bool onlyAnswer;
  final DateTime? sentAt;

  /// The manager answered for me.
  final bool byManager;

  @override
  Widget build(BuildContext context) {
    if (readOnly) {
      return const NoteBox(
        small: true,
        child: Text('Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz. Grafik nadal widać.'),
      );
    }
    final period = this.period;
    if (period == null) return const SizedBox.shrink();
    final when = periodWords(period.start, period.end);
    final deadline = parseDate(period.deadline);
    final late = toIsoDate(today).compareTo(period.deadline) > 0;
    final until = TextSpan(
      text: '${weekdayGenitive(deadline)} ${dayAndMonth(deadline)}',
      style: const TextStyle(fontWeight: FontWeight.w600),
    );
    if (sentAt case final at?) {
      final day = dayAndMonth(at.toLocal());
      return NoteBox(
        tone: NoteTone.done,
        small: true,
        child: Text.rich(
          TextSpan(
            text: byManager ? 'Kierownik wpisał Twoje dyspozycje $day. Nie musisz ich wysyłać. ' : 'Wysłane $day. ',
            children: [
              if (onlyAnswer)
                const TextSpan(text: 'Grafik na dni z tego ekranu jest już ułożony.')
              else if (late || byManager)
                const TextSpan(text: 'Dopóki kierownik nie ułoży grafiku, możesz jeszcze coś zmienić.')
              else ...[
                const TextSpan(text: 'Do '),
                until,
                const TextSpan(text: ' możesz jeszcze coś zmienić.'),
              ],
            ],
          ),
        ),
      );
    }
    return NoteBox(
      icon: Icons.event_outlined,
      small: true,
      child: Text.rich(
        onlyAnswer
            ? TextSpan(
                text:
                    'Kierownik pyta, kiedy możesz pracować $when, ale grafik na dni z tego ekranu jest już ułożony. '
                    'Wyślij odpowiedź bez zaznaczania.',
              )
            : late
            ? TextSpan(
                text:
                    'Termin minął ${dayAndMonth(deadline)}, ale do ułożenia grafiku możesz jeszcze zmieniać dni $when.',
              )
            // One sentence: the deadline is what the person needs.
            : TextSpan(
                text: 'Zaznacz, kiedy możesz pracować $when, do ',
                children: [
                  until,
                  const TextSpan(text: '.'),
                ],
              ),
      ),
    );
  }
}
