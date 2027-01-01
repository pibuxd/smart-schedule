import 'dart:math' as math;

import 'package:flutter/gestures.dart';
import 'package:flutter/rendering.dart';
import 'package:material_ui/material_ui.dart';

import '../../shared/dates.dart';
import '../../ui/theme.dart';
import 'marks.dart';
import 'state_look.dart';

/// The month as a squared-paper grid (the website's `AvailabilityCalendar`). A tap marks one day. A finger that starts
/// sideways marks every day it touches, also in other weeks it then goes to; one that starts up or down scrolls the
/// screen, so marking never fights scrolling. A screen reader reads each day with its state.
class AvailabilityCalendar extends StatefulWidget {
  const AvailabilityCalendar({
    super.key,
    required this.start,
    required this.end,
    this.from,
    required this.marks,
    required this.disabled,
    required this.locked,
    this.leave = const {},
    required this.onTapDay,
    required this.onClosedDay,
    required this.onStrokeDay,
    required this.onStrokeEnd,
  });

  final String start;
  final String end;

  /// The grid starts at this day's week: earlier weeks of the month are not shown.
  final String? from;
  final Marks marks;
  final bool disabled;

  /// Days that cannot be changed (past days, days with an arranged schedule): in a thin frame, nothing marks them.
  final Set<String> locked;

  /// Days of a waiting or approved leave: labelled, nothing marks them until it is withdrawn.
  final Set<String> leave;
  final ValueChanged<String> onTapDay;

  /// A tap on a day that cannot be changed: the screen says why.
  final ValueChanged<String> onClosedDay;

  /// A day under the finger in a stroke, as it passes and maybe more than once; [onStrokeEnd] when the finger is up.
  final ValueChanged<String> onStrokeDay;
  final VoidCallback onStrokeEnd;

  @override
  State<AvailabilityCalendar> createState() => _AvailabilityCalendarState();
}

class _AvailabilityCalendarState extends State<AvailabilityCalendar> {
  /// Points checked along the way between two moves, so a quick finger does not jump over a day.
  static const double _step = 16;

  /// A thumb moves in an arc: a stroke stays in its week until the finger is this far (in day heights) from its middle.
  static const double _weekReach = 0.85;

  Offset _finger = Offset.zero;
  ({double middle, double height})? _week;

  void _start(DragStartDetails details) {
    _finger = details.globalPosition;
    _week = null;
    _strokeTo(_finger);
  }

  void _strokeTo(Offset to) {
    final from = _finger;
    final steps = math.max(1, ((to - from).distance / _step).ceil());
    for (var i = 1; i <= steps; i++) {
      final at = Offset.lerp(from, to, i / steps)!;
      final week = _week;
      final inWeek = week != null && (at.dy - week.middle).abs() < week.height * _weekReach;
      final day = _dayAt(inWeek ? Offset(at.dx, week.middle) : at);
      if (day == null) continue;
      if (!inWeek) {
        _week = (middle: day.localToGlobal(day.size.center(Offset.zero)).dy, height: day.size.height);
      }
      final date = day.metaData as String;
      if (!widget.locked.contains(date)) widget.onStrokeDay(date);
    }
    _finger = to;
  }

  /// The day drawn at this point of the screen: not one hidden under the bar of states.
  RenderMetaData? _dayAt(Offset point) {
    final hits = HitTestResult();
    WidgetsBinding.instance.hitTestInView(hits, point, View.of(context).viewId);
    for (final hit in hits.path) {
      if (hit.target case final RenderMetaData cell when cell.metaData is String) return cell;
    }
    return null;
  }

  static const double _gap = 3;
  static const _headers = TextStyle(fontFamily: appFont, fontSize: 13, fontWeight: FontWeight.w600);

  @override
  Widget build(BuildContext context) {
    final AvailabilityCalendar(:start, :end, :from, :marks, :disabled, :locked, :leave) = widget;
    return Semantics(
      label: 'Kalendarz dni',
      container: true,
      child: GestureDetector(
        // The whole grid: a stroke may start beside the first day or on a locked one.
        behavior: HitTestBehavior.opaque,
        // A screen reader marks days one by one; a drag would be read out as scrolling.
        excludeFromSemantics: true,
        dragStartBehavior: DragStartBehavior.down,
        onHorizontalDragStart: disabled ? null : _start,
        onHorizontalDragUpdate: disabled ? null : (details) => _strokeTo(details.globalPosition),
        onHorizontalDragEnd: disabled ? null : (_) => widget.onStrokeEnd(),
        child: LayoutBuilder(
          builder: (context, box) {
            final weeks = calendarWeeks(start, end, from: from);
            final cell = (box.maxWidth - 6 * _gap) / 7 - 1;
            final headers = scalerThatFits(context, weekdayHeaders, _headers, cell);
            final numbers = scalerThatFits(context, const ['28'], _DayCell.numberStyle, cell);
            // The hours grow with the phone's text size, but only as far as "13:30–" still fits a day.
            final hours = scalerThatFits(
              context,
              [
                for (final date in weeks.expand((week) => week).nonNulls)
                  ...(leave.contains(date) ? 'urlop' : cellHours(markOf(marks, date)) ?? '').split(RegExp('(?<=[–/])')),
              ],
              _DayCell.hoursStyle,
              cell - 3,
            );
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ExcludeSemantics(
                  child: Row(
                    children: [
                      for (final (i, name) in weekdayHeaders.indexed) ...[
                        if (i > 0) const SizedBox(width: _gap),
                        Expanded(
                          child: Padding(
                            padding: const EdgeInsets.only(bottom: 2),
                            child: Text(
                              name,
                              textAlign: TextAlign.center,
                              textScaler: headers,
                              style: _headers.copyWith(color: i > 4 ? AppColors.ink : AppColors.inkMuted),
                            ),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
                for (final week in weeks)
                  Padding(
                    padding: const EdgeInsets.only(top: 4),
                    child: IntrinsicHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          for (final (i, date) in week.indexed) ...[
                            if (i > 0) const SizedBox(width: _gap),
                            Expanded(
                              child: date == null
                                  ? const SizedBox.shrink()
                                  : MetaData(
                                      metaData: date,
                                      child: _DayCell(
                                        key: ValueKey(date),
                                        date: date,
                                        mark: markOf(marks, date),
                                        disabled: disabled || locked.contains(date),
                                        onLeave: leave.contains(date),
                                        numberScaler: numbers,
                                        hoursScaler: hours,
                                        onTap: () => disabled || locked.contains(date) || leave.contains(date)
                                            ? widget.onClosedDay(date)
                                            : widget.onTapDay(date),
                                      ),
                                    ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
              ],
            );
          },
        ),
      ),
    );
  }
}

class _DayCell extends StatelessWidget {
  const _DayCell({
    super.key,
    required this.date,
    required this.mark,
    required this.disabled,
    required this.onLeave,
    required this.numberScaler,
    required this.hoursScaler,
    required this.onTap,
  });

  final String date;
  final Mark mark;
  final bool disabled;
  final bool onLeave;
  final TextScaler numberScaler;
  final TextScaler hoursScaler;
  final VoidCallback onTap;

  static const numberStyle = TextStyle(
    fontFamily: appFont,
    fontSize: 16,
    height: 1.2,
    fontWeight: FontWeight.w800,
    color: AppColors.ink,
    fontFeatures: appDigits,
  );
  static const hoursStyle = TextStyle(
    fontFamily: appFont,
    fontSize: 13,
    height: 1,
    fontWeight: FontWeight.w600,
    fontFeatures: appDigits,
  );

  @override
  Widget build(BuildContext context) {
    final day = parseDate(date);
    final hours = onLeave ? 'urlop' : cellHours(mark);
    final label =
        '${dayTitle(day)}: ${describeMark(mark)}${onLeave ? ', urlop' : ''}${disabled ? ', nie da się zmienić' : ''}';
    return Semantics(
      button: true,
      enabled: !disabled && !onLeave,
      label: label,
      excludeSemantics: true,
      onTap: onTap,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onTap,
        child: StateBox(
          state: mark.state,
          closed: disabled,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 64),
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 4),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '${day.day}',
                    textScaler: numberScaler,
                    style: disabled ? numberStyle.copyWith(color: AppColors.inkMuted) : numberStyle,
                  ),
                  StateIcon(state: mark.state, size: hours == null ? 20 : 16),
                  if (hours != null)
                    Text(
                      // Two windows ("6–10/16–22") may go on two lines.
                      hours.replaceAll('/', '/\u200b'),
                      textAlign: TextAlign.center,
                      textScaler: hoursScaler,
                      style: hoursStyle.copyWith(color: StateLook.of(mark.state).ink),
                    )
                  else
                    const SizedBox(height: 2),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
