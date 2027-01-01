import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'coworkers.dart';
import 'give_away_words.dart';
import 'hours.dart';

// Parts of a shift of "Mój grafik", the same on the nearest one, in "Kolejne dni" and in "Minione zmiany": the website's
// `ShiftParts.tsx`.

const shiftSmall = TextStyle(fontSize: 14, height: 1.4, color: AppColors.inkMuted);

String shiftHours(MyShiftOut shift) => timeRange(shift.startTime, shift.endTime);

/// "Sprzedawca, ranna"
String shiftLine(MyShiftOut shift) {
  final kind = shift.shiftTypeName.isEmpty ? '' : ', ${shift.shiftTypeName.toLowerCase()}';
  return '${shift.positionName}$kind';
}

/// A day drawn in pieces ("28", "pon"), which a screen reader says whole: "poniedziałek 28 grudnia".
class SpokenDay extends StatelessWidget {
  const SpokenDay({super.key, required this.day, required this.child});

  final DateTime day;
  final Widget child;

  @override
  Widget build(BuildContext context) =>
      Semantics(container: true, label: dayTitle(day), excludeSemantics: true, child: child);
}

/// "2" over "wt", or [inline] beside each other where the day has a line of its own.
class DateCell extends StatelessWidget {
  const DateCell(this.date, {super.key, this.inline = false});

  final DateTime date;
  final bool inline;

  static const _number = TextStyle(fontSize: 20, height: 1.2, fontWeight: FontWeight.w800);
  static const _weekday = TextStyle(fontSize: 13, height: 1.35, fontWeight: FontWeight.w600, color: AppColors.inkMuted);

  /// Wide enough for "28" and "niedz" also in large text.
  static double width(BuildContext context) =>
      math.max(52, math.max(textWidth(context, '28', _number), textWidth(context, 'niedz', _weekday)));

  @override
  Widget build(BuildContext context) {
    final number = Text('${date.day}', style: _number);
    final weekday = Text(weekdayShort(date), style: _weekday);
    if (inline) {
      return SpokenDay(
        day: date,
        child: Text.rich(
          TextSpan(
            children: [
              TextSpan(text: '${date.day} ', style: _number),
              TextSpan(text: weekdayShort(date), style: _weekday),
            ],
          ),
        ),
      );
    }
    return SizedBox(
      width: width(context),
      child: SpokenDay(
        day: date,
        child: Column(children: [number, weekday]),
      ),
    );
  }
}

/// Under a shift: its hours before a change (overtime, a shorter shift), and my report waiting for the manager.
class HoursNote extends StatelessWidget {
  const HoursNote(this.shift, {super.key});

  final MyShiftOut shift;

  @override
  Widget build(BuildContext context) {
    final before = shift.changedFrom;
    final report = shift.report;
    if (before == null && report == null) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (before != null)
          Text(
            'Wcześniej ${timeRange(before.startTime, before.endTime)}, '
            '${differenceText(before.differenceMinutes)} (${before.byManager ? 'od kierownika' : 'zatwierdzone'})',
            style: shiftSmall,
          ),
        if (report != null)
          Text(
            'Zgłoszone ${timeRange(report.startTime, report.endTime)}: czeka na kierownika',
            style: shiftSmall.copyWith(fontWeight: FontWeight.w600, color: AppColors.preferNot),
          ),
      ],
    );
  }
}

const nobodyElse = 'Na tej zmianie nie ma nikogo więcej.';

/// Everyone on the shift with me (Piotr, 30.11.2026: he wanted to see all of them), in groups by how long.
class CoworkerList extends StatelessWidget {
  const CoworkerList(this.groups, {super.key});

  final List<CoworkerGroup> groups;

  @override
  Widget build(BuildContext context) {
    if (groups.isEmpty) return const Text(nobodyElse, style: shiftSmall);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (i, group) in groups.indexed) ...[
          if (i > 0) const SizedBox(height: 12),
          Semantics(
            header: true,
            child: Text(
              groupTitle(group),
              style: const TextStyle(
                fontSize: 13,
                height: 1.35,
                fontWeight: FontWeight.w600,
                color: AppColors.inkMuted,
              ),
            ),
          ),
          for (final person in group.people)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text.rich(
                TextSpan(
                  text: person.name,
                  children: [TextSpan(text: ' · ${person.positionName}', style: shiftSmall)],
                ),
                style: const TextStyle(fontSize: 14, height: 1.4),
              ),
            ),
        ],
      ],
    );
  }
}

/// A button as wide as its card, lower than the one thing a screen is for.
final _wide = OutlinedButton.styleFrom(minimumSize: const Size(double.infinity, touch));

/// "Oddaj tę zmianę", or how the giving away goes and a way to keep the shift after all.
class GiveAway extends StatelessWidget {
  const GiveAway({super.key, required this.shift, required this.onGive});

  final MyShiftOut shift;
  final void Function(MyShiftOut) onGive;

  @override
  Widget build(BuildContext context) {
    final status = shift.offerStatus;
    if (status == null) {
      return OutlinedButton(style: _wide, onPressed: () => onGive(shift), child: const Text('Oddaj tę zmianę'));
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      spacing: 8,
      children: [
        NoteBox(
          tone: NoteTone.warn,
          icon: Icons.hourglass_empty,
          small: true,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(offerText(shift), style: const TextStyle(fontWeight: FontWeight.w600)),
              Text(stillMine(shift.handoverAtOnce && status != MyShiftOutOfferStatus.claimed)),
            ],
          ),
        ),
        OutlinedButton(style: _wide, onPressed: () => onGive(shift), child: const Text('Jednak nie oddaję')),
      ],
    );
  }
}

/// Other hours than the schedule says: to report, or a report that can still be changed or taken back.
class ReportHours extends StatelessWidget {
  const ReportHours({super.key, required this.shift, required this.onReport});

  final MyShiftOut shift;
  final void Function(MyShiftOut) onReport;

  @override
  Widget build(BuildContext context) => OutlinedButton(
    style: _wide,
    onPressed: () => onReport(shift),
    child: Text(
      shift.report != null ? 'Zmień albo wycofaj zgłoszone godziny' : 'Zgłoś inne godziny',
      textAlign: TextAlign.center,
    ),
  );
}
