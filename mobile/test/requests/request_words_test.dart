import 'package:flutter_test/flutter_test.dart';
import 'package:grafikomat/api/generated/exports.dart';
import 'package:grafikomat/features/requests/request_words.dart';

// The website's `request-words.test.ts`, case by case.

const wish = RequestPartOut(summary: 'Chętniej rano w piątki.', calendarOnly: false, canLast: true);
const hours = RequestPartOut(summary: 'We wtorki nie możesz 9:00–11:00.', calendarOnly: true, canLast: false);

MyRequestOut request(List<RequestPartOut> parts, {bool lasting = false}) => MyRequestOut(
  id: 'r1',
  text: '',
  status: MyRequestOutStatus.interpreted,
  summary: null,
  reply: null,
  notes: const [],
  createdAt: DateTime.utc(2026, 11, 20, 10),
  parts: parts,
  lasting: lasting,
);

void main() {
  test('says that a wish counts when the schedule is arranged, and how long', () {
    expect(
      scheduleWords(request([wish]), marked: false),
      'Przy układaniu grafiku spróbuję to spełnić. Kalendarz się nie zmienia.',
    );
    expect(
      scheduleWords(request([wish], lasting: true), marked: false),
      'Przy układaniu grafiku spróbuję to spełnić, także w kolejnych miesiącach. Kalendarz się nie zmienia.',
    );
    // With a button for the calendar under it, "nothing changes" would say the opposite.
    expect(scheduleWords(request([wish]), marked: true), 'Przy układaniu grafiku spróbuję to spełnić.');
  });

  test('leaves the hours to the words above the button that marks them', () {
    expect(scheduleWords(request([hours]), marked: true), isNull);
    expect(
      scheduleWords(request([hours]), marked: false),
      'Godziny, w których nie możesz, liczą się tak, jak są w kalendarzu.',
    );
    expect(
      scheduleWords(request([wish, hours]), marked: true),
      'Przy układaniu grafiku spróbuję spełnić: chętniej rano w piątki.',
    );
  });

  test('marks the whole day when nothing of the own hours is left', () {
    const own = [WindowOut(start: '09:00', end: '11:00')];
    expect(
      cannotMarkWords(const CannotMarkOut(days: ['2027-02-02'], hours: own, own: own)),
      'W kalendarzu te dni mają godziny 9:00–11:00, a prośba mówi, że nie możesz 9:00–11:00. Poza tymi godzinami nic '
      'nie zostaje. Zaznaczę „Nie mogę” na cały dzień: 2.02.',
    );
  });
}
