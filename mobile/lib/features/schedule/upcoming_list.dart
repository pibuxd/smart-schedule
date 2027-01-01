import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/card.dart';
import '../../ui/fold.dart';
import '../../ui/heading.dart';
import '../../ui/sheet.dart';
import '../../ui/tag.dart';
import '../../ui/theme.dart';
import 'coworkers.dart';
import 'day_line.dart';
import 'rows.dart';
import 'shift_parts.dart';

/// "Kolejne dni": a raised row for each shift, which opens to who works with me and what can be done about it, and a
/// thin strip for each day off, because there is nothing to tap in it. A week fits on one screen of a phone. The
/// website's `UpcomingList`.
class UpcomingList extends StatelessWidget {
  const UpcomingList({
    super.key,
    required this.first,
    required this.shifts,
    required this.earlier,
    required this.publishedUntil,
    required this.published,
    required this.focusDay,
    required this.focusKey,
    required this.onGive,
    required this.onReport,
  });

  final MyShiftOut first;
  final List<MyShiftOut> shifts;

  /// Shifts that are over: they count in the hours of this week.
  final List<MyShiftOut> earlier;
  final String? publishedUntil;
  final List<DaysOut>? published;
  final String? focusDay;
  final GlobalKey focusKey;
  final void Function(MyShiftOut)? onGive;

  /// What the button about other hours does for this shift, if it has one now.
  final void Function(MyShiftOut)? Function(MyShiftOut) onReport;

  /// The first day on or after the one a notification is about (its shift, or a day off).
  String? _focusRow(List<ScheduleRow> rows) {
    final day = focusDay;
    if (day == null) return null;
    for (final row in rows) {
      final last = switch (row) {
        WeekRow() => null,
        ShiftRow(:final shift) => shift.date,
        OffRow(:final date) => toIsoDate(date),
        UnpublishedRow(:final to) => toIsoDate(to),
      };
      if (last != null && last.compareTo(day) >= 0) return row.key;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final rows = buildRows(first, shifts, publishedUntil: publishedUntil, published: published, earlier: earlier);
    final focusRow = _focusRow(rows);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 12,
          children: [
            const SectionTitle('Kolejne dni'),
            if (publishedUntil case final until?) Text('grafik do ${dayAndMonth(parseDate(until))}', style: shiftSmall),
          ],
        ),
        for (final (i, row) in rows.indexed)
          Padding(
            key: ValueKey(row.key),
            padding: EdgeInsets.only(top: row is WeekRow ? (i == 0 ? 8 : 16) : 8),
            child: FocusOutline(
              key: row.key == focusRow ? focusKey : null,
              focused: row.key == focusRow,
              radius: row is ShiftRow ? AppRadius.md : AppRadius.sm,
              child: switch (row) {
                WeekRow() => _Week(row),
                UnpublishedRow() => _NotYet(row),
                OffRow(:final date) => _Off(date),
                ShiftRow(:final shift) => _Shift(
                  shift: shift,
                  initiallyOpen: row.key == focusRow,
                  onGive: onGive,
                  onReport: onReport(shift),
                ),
              },
            ),
          ),
      ],
    );
  }
}

class _Week extends StatelessWidget {
  const _Week(this.row);

  final WeekRow row;

  @override
  Widget build(BuildContext context) => DefaultTextStyle.merge(
    style: shiftSmall.copyWith(fontWeight: FontWeight.w600),
    child: MergeSemantics(
      child: Wrap(
        alignment: WrapAlignment.spaceBetween,
        spacing: 12,
        children: [Text(row.label), if (row.total case final total?) Text(total)],
      ),
    ),
  );
}

class _NotYet extends StatelessWidget {
  const _NotYet(this.row);

  final UnpublishedRow row;

  @override
  Widget build(BuildContext context) {
    final days = row.from == row.to ? dayAndMonth(row.from) : '${dayAndMonth(row.from)} – ${dayAndMonth(row.to)}';
    return CustomPaint(
      painter: const DashedFrame(radius: AppRadius.sm),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
        child: Text('$days: grafiku jeszcze nie ma.', style: shiftSmall),
      ),
    );
  }
}

/// A day off of a published schedule.
class _Off extends StatelessWidget {
  const _Off(this.date);

  final DateTime date;

  @override
  Widget build(BuildContext context) => Container(
    decoration: BoxDecoration(color: AppColors.dayOff, borderRadius: BorderRadius.circular(AppRadius.sm)),
    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
    child: Semantics(
      container: true,
      label: '${dayTitle(date)}: wolne',
      excludeSemantics: true,
      child: Row(
        children: [
          // As wide as the days of the shifts, so all words start at one line; "14 niedz" reaches over its sides.
          SizedBox(
            width: DateCell.width(context),
            child: OverflowBox(
              maxWidth: double.infinity,
              fit: OverflowBoxFit.deferToChild,
              child: Text('${date.day} ${weekdayShort(date)}', style: shiftSmall.copyWith(fontWeight: FontWeight.w600)),
            ),
          ),
          const SizedBox(width: 12),
          const Expanded(child: Text('Wolne', style: shiftSmall)),
        ],
      ),
    ),
  );
}

class _Shift extends StatelessWidget {
  const _Shift({required this.shift, required this.initiallyOpen, required this.onGive, required this.onReport});

  final MyShiftOut shift;
  final bool initiallyOpen;
  final void Function(MyShiftOut)? onGive;
  final void Function(MyShiftOut)? onReport;

  static const _hours = TextStyle(fontSize: 18, height: 1.3, fontWeight: FontWeight.w600);

  @override
  Widget build(BuildContext context) {
    final date = parseDate(shift.date);
    final status = shift.offerStatus;
    // One width for all hours, so the lines of all days stand one under another.
    final hoursWidth = textWidth(context, '00:00–00:00', _hours);
    final line = DayLine(start: shift.startTime, end: shift.endTime);
    return RowFold(
      initiallyOpen: initiallyOpen,
      summary: LayoutBuilder(
        builder: (context, box) {
          final cell = DateCell.width(context) + 12;
          // With enlarged text on a narrow phone the hours go under the date instead of breaking in the middle.
          final under = box.maxWidth < cell + hoursWidth;
          final room = box.maxWidth - (under ? 0 : cell);
          // Part of the row's sentence: a day with a stop of its own ([SpokenDay]) would be read after the hours.
          final day = Semantics(
            label: dayTitle(date),
            child: ExcludeSemantics(child: DateCell(date, inline: under)),
          );
          final hours = Text(shiftHours(shift), style: _hours);
          final words = Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (room >= hoursWidth + 12 + 40)
                Row(
                  children: [
                    SizedBox(width: hoursWidth, child: hours),
                    const SizedBox(width: 12),
                    Expanded(child: line),
                  ],
                )
              else ...[
                hours,
                line,
              ],
              HoursNote(shift),
              Text('${shiftLine(shift)}${shift.away ? ', ${shift.locationName}' : ''}', style: shiftSmall),
              if (status != null)
                Align(
                  alignment: Alignment.centerLeft,
                  child: Padding(
                    padding: const EdgeInsets.only(top: 2),
                    child: Tag(
                      status == MyShiftOutOfferStatus.claimed ? 'Oddajesz: decyduje kierownik' : 'Oddajesz tę zmianę',
                      tone: TagTone.wait,
                    ),
                  ),
                ),
            ],
          );
          return under
              ? Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [day, words])
              : Row(
                  children: [
                    day,
                    const SizedBox(width: 12),
                    Expanded(child: words),
                  ],
                );
        },
      ),
      child: Padding(
        // Under the hours, where the words of the row stand; on a very narrow phone names need the whole width.
        padding: EdgeInsets.only(
          left: MediaQuery.sizeOf(context).width < widthForText(context, 360) ? 0 : DateCell.width(context) + 12,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          spacing: 12,
          children: [
            CoworkerList(coworkerGroups(shift)),
            if (onGive case final onGive?) GiveAway(shift: shift, onGive: onGive),
            if (onReport case final onReport?) ReportHours(shift: shift, onReport: onReport),
          ],
        ),
      ),
    );
  }
}
