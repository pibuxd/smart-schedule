// Changed hours of a shift (overtime, leaving early): the website's `features/schedule/hours.ts`, with the same tests.

import '../../api/generated/exports.dart';

final _time = RegExp(r'^([01]?\d|2[0-3]):([0-5]\d)$');

/// "06:00" / "6:00" is a time of day; "" or "25:00" is not.
bool isTime(String value) => _time.hasMatch(value.trim());

int _minutesOfDay(String value) {
  final match = _time.firstMatch(value.trim())!;
  return int.parse(match.group(1)!) * 60 + int.parse(match.group(2)!);
}

/// "6:00" or "06:00:00" -> "06:00", the form the server takes and sends.
String normalTime(String value) {
  final parts = value.trim().split(':');
  return '${parts[0].padLeft(2, '0')}:${parts[1].padLeft(2, '0')}';
}

/// Minutes from `start` to `end` (wall-clock times); an end before the start is the next day, as in the shift settings.
int minutesBetween(String start, String end) {
  final diff = _minutesOfDay(end) - _minutesOfDay(start);
  return diff > 0 ? diff : diff + 24 * 60;
}

/// 90 -> "1 h 30 min", 120 -> "2 h", 45 -> "45 min" (the sign is dropped).
String lengthText(int minutes) {
  final all = minutes.abs();
  final hours = all ~/ 60;
  final rest = all % 60;
  if (hours > 0 && rest > 0) return '$hours h $rest min';
  return hours > 0 ? '$hours h' : '$rest min';
}

/// +60 -> "nadgodziny: +1 h", -120 -> "krócej o 2 h", 0 -> "tyle samo godzin".
String differenceText(int minutes) {
  if (minutes > 0) return 'nadgodziny: +${lengthText(minutes)}';
  if (minutes < 0) return 'krócej o ${lengthText(minutes)}';
  return 'tyle samo godzin';
}

/// The same with a capital letter, for a line of its own.
String differenceSentence(int minutes) {
  final text = differenceText(minutes);
  return text[0].toUpperCase() + text.substring(1);
}

/// The new length of a shift that has not started: a new plan, so no word of overtime.
String planSentence(int minutes) {
  if (minutes == 0) return 'Tyle samo godzin, ile teraz.';
  return 'Zmiana ${minutes > 0 ? 'dłuższa' : 'krótsza'} o ${lengthText(minutes)}.';
}

String _pad(int value) => value.toString().padLeft(2, '0');

/// The wall-clock time of [moment] where the shift is ("Wychodzę teraz"), whatever zone the phone is in. A night shift
/// may begin in summer time and end in winter time: then the end's offset counts from the change on.
String locationClockTime(DateTime moment, MyShiftOut shift) {
  final offset = moment.isBefore(_clockChange(shift.startAt))
      ? _offsetMinutes(shift.startTime, shift.startAt)
      : _offsetMinutes(shift.endTime, shift.endAt);
  final there = moment.toUtc().add(Duration(minutes: offset));
  return '${_pad(there.hour)}:${_pad(there.minute)}';
}

/// How many minutes the location is ahead of UTC when its clock shows [time] ("06:00:00") at the moment [at].
int _offsetMinutes(String time, DateTime at) {
  final utc = at.toUtc();
  final offset = _minutesOfDay(shortTimeOf(time)) - (utc.hour * 60 + utc.minute);
  if (offset > 14 * 60) return offset - 24 * 60;
  return offset < -12 * 60 ? offset + 24 * 60 : offset;
}

/// In the EU the clocks change at 1:00 UTC: the first such moment after [start].
DateTime _clockChange(DateTime start) {
  final utc = start.toUtc();
  final change = DateTime.utc(utc.year, utc.month, utc.day, 1);
  return change.isAfter(utc) ? change : change.add(const Duration(days: 1));
}

/// "06:00:00" -> "06:00" (the seconds dropped, for [isTime]).
String shortTimeOf(String value) {
  final parts = value.split(':');
  return '${parts[0]}:${parts[1]}';
}
