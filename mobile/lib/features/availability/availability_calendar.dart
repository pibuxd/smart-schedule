import 'package:material_ui/material_ui.dart';

import '../../shared/dates.dart';
import '../../ui/theme.dart';
import 'marks.dart';
import 'state_look.dart';

/// The month as a squared-paper grid (the website's `AvailabilityCalendar`). A tap marks one day; moving the finger
/// scrolls the screen, so marking never fights scrolling. A screen reader reads each day with its state.
class AvailabilityCalendar extends StatelessWidget {
  const AvailabilityCalendar({
    super.key,
    required this.start,
    required this.end,
    this.from,
    required this.marks,
    required this.disabled,
    required this.locked,
    required this.onTapDay,
  });

  final String start;
  final String end;

  /// The grid starts at this day's week: earlier weeks of the month are not shown.
  final String? from;
  final Marks marks;
  final bool disabled;

  /// Days that cannot be changed (past days, days with an arranged schedule): dimmed, taps do nothing.
  final Set<String> locked;
  final ValueChanged<String> onTapDay;

  static const double _gap = 3;
  static const _headers = TextStyle(fontFamily: appFont, fontSize: 12, fontWeight: FontWeight.w600);

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Kalendarz dni',
      container: true,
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
                ...(cellHours(markOf(marks, date)) ?? '').split(RegExp('(?<=[–/])')),
            ],
            _DayCell.hoursStyle,
            cell,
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
                                : _DayCell(
                                    key: ValueKey(date),
                                    date: date,
                                    mark: markOf(marks, date),
                                    disabled: disabled || locked.contains(date),
                                    numberScaler: numbers,
                                    hoursScaler: hours,
                                    onTap: () => onTapDay(date),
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
    );
  }
}

class _DayCell extends StatelessWidget {
  const _DayCell({
    super.key,
    required this.date,
    required this.mark,
    required this.disabled,
    required this.numberScaler,
    required this.hoursScaler,
    required this.onTap,
  });

  final String date;
  final Mark mark;
  final bool disabled;
  final TextScaler numberScaler;
  final TextScaler hoursScaler;
  final VoidCallback onTap;

  static const numberStyle = TextStyle(
    fontFamily: appFont,
    fontSize: 16,
    height: 1.2,
    fontWeight: FontWeight.w800,
    color: AppColors.ink,
    fontFeatures: [FontFeature.tabularFigures()],
  );
  static const hoursStyle = TextStyle(
    fontFamily: appFont,
    fontSize: 12,
    height: 1,
    fontWeight: FontWeight.w600,
    fontFeatures: [FontFeature.tabularFigures()],
  );

  @override
  Widget build(BuildContext context) {
    final day = parseDate(date);
    final hours = cellHours(mark);
    final label = '${dayTitle(day)}: ${describeMark(mark)}${disabled ? ', nie da się zmienić' : ''}';
    return Semantics(
      button: true,
      enabled: !disabled,
      label: label,
      excludeSemantics: true,
      onTap: disabled ? null : onTap,
      child: Opacity(
        opacity: disabled ? 0.45 : 1,
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: disabled ? null : onTap,
          child: StateBox(
            state: mark.state,
            radius: AppRadius.sm,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 64),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text('${day.day}', textScaler: numberScaler, style: numberStyle),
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
      ),
    );
  }
}
