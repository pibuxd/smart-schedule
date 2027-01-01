import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/card.dart';
import '../../ui/fold.dart';
import '../../ui/heading.dart';
import '../../ui/sheet.dart';
import '../../ui/slip.dart';
import '../../ui/theme.dart';
import 'coworkers.dart';
import 'day_line.dart';
import 'shift_parts.dart';

/// The top of a ticket: dark, not blue, because a blue bar with white words is what a button looks like.
class _TornBar extends StatelessWidget {
  const _TornBar(this.left, this.right);

  final String left;
  final String right;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Container(
        decoration: const BoxDecoration(
          color: AppColors.ink,
          borderRadius: BorderRadius.vertical(top: Radius.circular(AppRadius.lg - 1)),
        ),
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 5),
        child: DefaultTextStyle.merge(
          style: const TextStyle(color: AppColors.accentInk, fontWeight: FontWeight.w600),
          child: MergeSemantics(
            child: Wrap(alignment: WrapAlignment.spaceBetween, spacing: 16, children: [Text(left), Text(right)]),
          ),
        ),
      ),
      const TornEdge(),
    ],
  );
}

/// The face of a ticket: a day number to read at arm's length with [child] beside it, or under it where large text has
/// no room.
class _Face extends StatelessWidget {
  const _Face({required this.day, required this.child});

  final DateTime day;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 10, 16, 12),
      child: LayoutBuilder(
        builder: (context, box) {
          final number = Text(
            '${day.day}',
            style: const TextStyle(fontSize: 56, height: 0.95, fontWeight: FontWeight.w800),
          );
          final name = Text(
            '${weekdayLong(day)}\n${monthGenitive(day)}',
            textAlign: TextAlign.center,
            style: shiftSmall.copyWith(fontWeight: FontWeight.w600),
          );
          if (box.maxWidth < widthForText(context, 220)) {
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SpokenDay(
                  day: day,
                  child: Wrap(spacing: 12, crossAxisAlignment: WrapCrossAlignment.center, children: [number, name]),
                ),
                const SizedBox(height: 8),
                child,
              ],
            );
          }
          return Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              ConstrainedBox(
                constraints: const BoxConstraints(minWidth: 84),
                child: SpokenDay(
                  day: day,
                  child: Column(children: [number, const SizedBox(height: 4), name]),
                ),
              ),
              const SizedBox(width: 16),
              Expanded(child: child),
            ],
          );
        },
      ),
    );
  }
}

/// The nearest shift, drawn like a ticket: a big day number, the hours with the line of the day, and what can be done
/// about the shift on a stub to tear off. The website's `NextShift`.
class NextShift extends StatelessWidget {
  const NextShift({
    super.key,
    required this.shift,
    required this.now,
    required this.focused,
    required this.onGive,
    required this.onReport,
  });

  final MyShiftOut shift;
  final DateTime now;
  final bool focused;
  final void Function(MyShiftOut)? onGive;
  final void Function(MyShiftOut)? onReport;

  @override
  Widget build(BuildContext context) {
    final day = parseDate(shift.date);
    final groups = coworkerGroups(shift);
    return FocusOutline(
      focused: focused,
      child: Semantics(
        container: true,
        explicitChildNodes: true,
        child: AppCard(
          padding: EdgeInsets.zero,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _TornBar(shift.startAt.isAfter(now) ? 'Najbliższa zmiana' : 'Trwa Twoja zmiana', relativeDay(day, now)),
              _Face(
                day: day,
                child: MergeSemantics(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        shiftHours(shift),
                        style: const TextStyle(fontSize: 24, height: 1.12, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 8),
                      DayLine(start: shift.startTime, end: shift.endTime, hours: true),
                      const SizedBox(height: 8),
                      HoursNote(shift),
                      Text(shiftLine(shift), style: const TextStyle(fontWeight: FontWeight.w600)),
                      Text('${shift.locationName}${shift.away ? ' (inny lokal)' : ''}', style: shiftSmall),
                    ],
                  ),
                ),
              ),
              // Under both columns: beside the date a list of names has no room.
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                child: groups.isEmpty
                    ? const Text(nobodyElse, style: shiftSmall)
                    : InlineFold(
                        summary: Text('Z Tobą: ${coworkersText(groups)}', style: const TextStyle(fontSize: 14)),
                        child: Padding(padding: const EdgeInsets.fromLTRB(12, 10, 12, 0), child: CoworkerList(groups)),
                      ),
              ),
              if (onGive != null || onReport != null) ...[
                const Perforation(),
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    spacing: 8,
                    children: [
                      if (onGive case final onGive?) GiveAway(shift: shift, onGive: onGive),
                      if (onReport case final onReport?) ReportHours(shift: shift, onReport: onReport),
                    ],
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// The same ticket without a shift on it: the first screen of a new person, who sees at once where the shift will be.
/// [state] stands beside "Dzisiaj": why there is none. The button leads to the one thing that can be done meanwhile.
class BlankTicket extends StatelessWidget {
  const BlankTicket({
    super.key,
    required this.today,
    required this.state,
    required this.title,
    required this.text,
    required this.readOnly,
  });

  final DateTime today;
  final String state;
  final String title;
  final String text;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: EdgeInsets.zero,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _TornBar('Dzisiaj', state),
          _Face(
            day: today,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                CardTitle(title),
                const SizedBox(height: 4),
                Text(text, style: const TextStyle(color: AppColors.inkMuted)),
              ],
            ),
          ),
          if (!readOnly) ...[
            const SizedBox(height: 4),
            const Perforation(),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
              child: FilledButton(
                onPressed: () => context.go('/kiedy-moge'),
                child: const Text('Zaznacz, kiedy możesz pracować', textAlign: TextAlign.center),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
