// The list under the nearest shift in "Mój grafik": the website's `features/schedule/rows.ts`, with the same tests.

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../shared/words.dart';

sealed class ScheduleRow {
  const ScheduleRow(this.key);
  final String key;
}

/// "Tydzień 16–22 listopada" at the start of each week.
class WeekRow extends ScheduleRow {
  const WeekRow(super.key, this.label, this.total);
  final String label;

  /// "5 zmian · 40 godz." of the whole week, also of its shifts that are not in the list; none without shifts.
  final String? total;
}

class ShiftRow extends ScheduleRow {
  ShiftRow(this.shift) : super(shift.id);
  final MyShiftOut shift;
}

class OffRow extends ScheduleRow {
  const OffRow(super.key, this.date);
  final DateTime date;
}

/// A run of days outside every published schedule: "grafiku jeszcze nie ma", never "Wolne".
class UnpublishedRow extends ScheduleRow {
  UnpublishedRow(super.key, this.from, this.to);
  final DateTime from;
  DateTime to;
}

/// Everything after the first shift up to the end of the published schedule (or the last shift, if later): shifts (a
/// second one on the same day too), days off, and a line at the start of each week. A free last day of the month is shown
/// too. A day without a shift is a day off only inside a published schedule ([published]); a run of days outside them is
/// one line saying the schedule is not out yet. [earlier]: shifts that are over, which count in the sum of this week.
List<ScheduleRow> buildRows(
  MyShiftOut first,
  List<MyShiftOut> shifts, {
  String? publishedUntil,
  List<DaysOut>? published,
  List<MyShiftOut> earlier = const [],
}) {
  final rows = <ScheduleRow>[];
  final byDate = <String, List<MyShiftOut>>{};
  for (final shift in shifts) {
    byDate.putIfAbsent(shift.date, () => []).add(shift);
  }
  final totals = _weekTotals([first, ...shifts, ...earlier]);
  final lastShift = parseDate((shifts.isEmpty ? first : shifts.last).date);
  final until = publishedUntil == null ? lastShift : parseDate(publishedUntil);
  final last = until.isAfter(lastShift) ? until : lastShift;
  bool isPublished(String iso) =>
      published == null || published.any((span) => span.start.compareTo(iso) <= 0 && iso.compareTo(span.end) <= 0);
  var week = '';
  UnpublishedRow? gap;
  // The nearest shift is on the card above, so its day is here only when it has another shift.
  var day = addDays(parseDate(first.date), byDate.containsKey(first.date) ? 0 : 1);
  while (!day.isAfter(last)) {
    final iso = toIsoDate(day);
    final todays = byDate[iso];
    if (todays == null && !isPublished(iso)) {
      if (gap != null) {
        gap.to = day;
      } else {
        gap = UnpublishedRow('u-$iso', day, day);
        rows.add(gap);
      }
      day = addDays(day, 1);
      continue;
    }
    gap = null;
    if (_mondayOf(day) != week) {
      week = _mondayOf(day);
      final monday = parseDate(week);
      rows.add(WeekRow('w-$iso', _weekLabel(monday, addDays(monday, 6)), totals[week]));
    }
    if (todays != null) {
      rows.addAll(todays.map(ShiftRow.new));
    } else {
      rows.add(OffRow('o-$iso', day));
    }
    day = addDays(day, 1);
  }
  return rows;
}

String _mondayOf(DateTime date) => toIsoDate(addDays(date, -weekdayIndex(date)));

/// "5 zmian · 40 godz." for each week (by its Monday) with a shift; a shift given twice counts once.
Map<String, String> _weekTotals(List<MyShiftOut> shifts) {
  final weeks = <String, List<MyShiftOut>>{};
  for (final shift in {for (final shift in shifts) shift.id: shift}.values) {
    weeks.putIfAbsent(_mondayOf(parseDate(shift.date)), () => []).add(shift);
  }
  return weeks.map(
    (monday, all) => MapEntry(
      monday,
      '${shiftsWords(all.length)} · ${hoursText(all.fold<num>(0, (sum, shift) => sum + shift.hours))}',
    ),
  );
}

String _weekLabel(DateTime monday, DateTime sunday) {
  if (monday.month == sunday.month) return 'Tydzień ${monday.day}–${dayAndMonth(sunday)}';
  return 'Tydzień ${dayAndMonth(monday)} – ${dayAndMonth(sunday)}';
}
