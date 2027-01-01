import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/features/availability/marks.dart';
import 'package:grafikomat/shared/dates.dart';

// The website's `marks.test.ts` and the month helpers of `dates.ts`, with the same cases.

void main() {
  test('describes hours in plain words, including nights', () {
    expect(
      describeMark(const Mark(AvailabilityState.prefer, from: '22:00', to: '06:00')),
      'chętnie, tylko 22:00–06:00 (do rana)',
    );
    expect(describeMark(const Mark(AvailabilityState.cannot)), 'nie mogę');
    // "Nie mogę od 9 do 11" is marked as "mogę do 9:00 lub od 11:00" ("nie mogę" is always the whole day).
    const rest = Mark(AvailabilityState.neutral, from: '00:00', to: '09:00', from2: '11:00', to2: '00:00');
    expect(describeMark(rest), 'mogę, tylko do 09:00 lub od 11:00');
    expect(cellHours(rest), 'do 9/od 11');
    expect(describeMark(const Mark(AvailabilityState.prefer, from: '14:00', to: '00:00')), 'chętnie, tylko od 14:00');
    expect(cellHours(const Mark(AvailabilityState.prefer, from: '14:00', to: '22:30')), '14–22:30');
    expect(cellHours(Mark.neutral), isNull);
    const two = Mark(AvailabilityState.neutral, from: '06:00', to: '10:00', from2: '16:00', to2: '22:00');
    expect(describeMark(two), 'mogę, tylko 06:00–10:00 lub 16:00–22:00');
    const oneShift = Mark(
      AvailabilityState.neutral,
      from: '06:00',
      to: '10:00',
      from2: '16:00',
      to2: '22:00',
      oneShift: true,
    );
    expect(describeMark(oneShift), 'mogę, tylko 06:00–10:00 albo 16:00–22:00 (jedna zmiana)');
    expect(cellHours(two), '6–10/16–22');
  });

  test('lays the period out in Monday-first weeks', () {
    final weeks = calendarWeeks('2026-12-01', '2026-12-31');
    expect(weeks, hasLength(5));
    expect(weeks[0][0], isNull); // 1 December 2026 is a Tuesday
    expect(weeks[0][1], '2026-12-01');
    expect(weeks[4].nonNulls, ['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31']);
  });

  test('starts the month at the first day that can still be marked (Piotr, 30.11.2026)', () {
    Set<String> days(String from, String to) => {
      for (var d = int.parse(from.substring(8)); d <= int.parse(to.substring(8)); d++)
        '${from.substring(0, 8)}${'$d'.padLeft(2, '0')}',
    };
    // 30 November, nothing asked: November from today's week only (a Monday, so one row).
    final november = firstShownDay('2026-11-01', '2026-11-30', days('2026-11-01', '2026-11-29'), '2026-11-30');
    expect(november, '2026-11-30');
    expect(calendarWeeks('2026-11-01', '2026-11-30', from: november), [
      ['2026-11-30', null, null, null, null, null, null],
    ]);
    // The first half of December is already arranged and the manager asks for the rest: from 15 December's week.
    final december = firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-14'), '2026-11-20');
    expect(december, '2026-12-15');
    expect(firstGridDay('2026-12-01', december), '2026-12-14');
    expect(calendarWeeks('2026-12-01', '2026-12-31', from: december).first.first, '2026-12-14');
    // Nothing left to mark: today's week in this month, the whole of a later month.
    expect(firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-31'), '2026-12-10'), '2026-12-10');
    expect(firstShownDay('2026-12-01', '2026-12-31', days('2026-12-01', '2026-12-31'), '2026-11-30'), '2026-12-01');
    expect(firstGridDay('2026-12-01', '2026-12-03'), '2026-12-01');
    // Nothing locked: the whole month.
    final january = firstShownDay('2027-01-01', '2027-01-31', {}, '2026-11-30');
    expect(calendarWeeks('2027-01-01', '2027-01-31', from: january), hasLength(5));
  });

  test('knows when every asked day is arranged by another location', () {
    final all = {for (var d = 1; d <= 31; d++) '2026-12-${'$d'.padLeft(2, '0')}'};
    const week = (start: '2026-12-28', end: '2027-01-03');
    expect(nothingToMark(week, '2026-12-01', '2026-12-31', all), isTrue);
    expect(nothingToMark(week, '2026-12-01', '2026-12-31', all.difference({'2026-12-30'})), isFalse);
    // Days nobody asks about do not count, and without a period there is nobody to answer.
    expect(nothingToMark(week, '2026-12-01', '2026-12-31', all.difference({'2026-12-10'})), isTrue);
    expect(nothingToMark(null, '2026-12-01', '2026-12-31', all), isFalse);
  });

  test('sends a day the way the server takes it', () {
    expect(toDayIn('2026-12-01', const Mark(AvailabilityState.cannot)).toJson(), {
      'date': '2026-12-01',
      'state': 'cannot',
      'one_shift': false,
    });
    // A second window is sent only whole; "albo" only with one.
    const half = Mark(AvailabilityState.neutral, from: '06:00', to: '10:00', from2: '16:00', oneShift: true);
    expect(toDayIn('2026-12-01', half).toJson(), {
      'date': '2026-12-01',
      'state': 'neutral',
      'from_time': '06:00',
      'to_time': '10:00',
      'one_shift': false,
    });
  });

  test('names months and periods', () {
    expect(monthName('2026-12'), 'Grudzień 2026');
    expect(addMonths('2026-12', 1), '2027-01');
    expect(addMonths('2026-01', -1), '2025-12');
    expect(addMonths('2026-11', 12), '2027-11');
    expect(monthBounds('2027-02'), (start: '2027-02-01', end: '2027-02-28'));
    expect(periodWords('2026-12-01', '2026-12-31'), 'w grudniu');
    expect(periodWords('2026-12-07', '2026-12-13'), '7–13 grudnia');
    expect(periodWords('2026-12-28', '2027-01-03'), '28 grudnia – 3 stycznia');
    expect(periodFor('2027-02-01', '2027-02-28'), 'luty');
    expect(periodFor('2026-12-07', '2026-12-13'), '7–13 grudnia');
    expect(compactTime('14:00'), '14');
    expect(compactTime('06:30'), '6:30');
    expect(spanHours('20:00', '16:00'), 20);
    expect(spanHours('22:00', '06:30'), 8.5);
  });
}
