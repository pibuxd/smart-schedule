// Who works with me on a shift: the website's `features/schedule/coworkers.ts`, with the same tests.

import 'dart:math' as math;

import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../shared/words.dart';
import 'hours.dart';

/// People who are on a shift with me for the same part of it ([title] "do 14:00", empty for the [whole] shift).
class CoworkerGroup {
  CoworkerGroup(this.title, this.people, this._order);

  final String title;
  final List<CoworkerOut> people;
  final (int, int) _order;

  bool get whole => title.isEmpty;
}

const _day = 24 * 60;

/// Hours as minutes from midnight of the day the shift starts on; an end at or before the start is the next day.
(int, int) _span(String start, String end) {
  final from = minutesOfDay(start);
  final to = minutesOfDay(end);
  return (from, to > from ? to : to + _day);
}

/// The same for a person on the shift with me: their hours come without a date, so the day with most time together
/// counts (somebody who starts at 1:00 on my shift 22:00–6:00 starts on the next day).
(int, int) _besideMine(CoworkerOut person, (int, int) mine) {
  final (start, end) = _span(person.startTime, person.endTime);
  int together(int by) => math.min(mine.$2, end + by) - math.max(mine.$1, start + by);
  final by = [0, _day, -_day].reduce((best, next) => together(next) > together(best) ? next : best);
  return (start + by, end + by);
}

/// Who works with me, in groups by how long: the whole shift, until some hour, from some hour. Somebody I meet for one
/// hour at the change of shifts is not the same as somebody I work with all day.
List<CoworkerGroup> coworkerGroups(MyShiftOut shift) {
  final mine = _span(shift.startTime, shift.endTime);
  final groups = <String, CoworkerGroup>{};
  for (final person in shift.coworkerShifts ?? const <CoworkerOut>[]) {
    final (start, end) = _besideMine(person, mine);
    final late = start > mine.$1;
    final early = end < mine.$2;
    final title = [
      if (late) 'od ${shortTime(person.startTime)}',
      if (early) 'do ${shortTime(person.endTime)}',
    ].join(' ');
    // First those of the whole shift, then those who leave earlier, then those who come later, each by the clock.
    final order = (late ? 2 : (early ? 1 : 0), late ? start : end);
    groups.putIfAbsent(title, () => CoworkerGroup(title, [], order)).people.add(person);
  }
  return groups.values.toList()
    ..sort((a, b) => a._order.$1 != b._order.$1 ? a._order.$1 - b._order.$1 : a._order.$2 - b._order.$2);
}

/// "Całą zmianę z Tobą (3)", "Do 14:00 (4)", "Od 13:00 (4)"
String groupTitle(CoworkerGroup group) {
  final words = group.whole ? 'Całą zmianę z Tobą' : group.title[0].toUpperCase() + group.title.substring(1);
  return '$words (${group.people.length})';
}

const _named = 3;

/// "Adam Szczepański, Halina Olszewska i 4 osoby do 14:00": first the names of those who are there the whole shift, then
/// how many more. A few names are enough to know who is around; everyone is in the list under it.
String coworkersText(List<CoworkerGroup> groups) {
  final whole = [
    for (final group in groups)
      if (group.whole)
        for (final person in group.people) person.name,
  ];
  final part = groups.where((group) => !group.whole).toList();
  final met = part.fold(0, (sum, group) => sum + group.people.length);
  // One person more than we name fits as well as "i 1 inna osoba".
  if (met == 0 && whole.length <= _named + 1) return whole.join(', ');
  if (whole.length > _named) {
    final others = countWords(whole.length - _named + met, 'inna osoba', 'inne osoby', 'innych osób');
    return '${whole.take(_named).join(', ')} i $others';
  }
  final rest = '${peopleWords(met)} ${part.length == 1 ? part.first.title : 'przez część zmiany'}';
  return whole.isEmpty ? rest : '${whole.join(', ')} i $rest';
}
