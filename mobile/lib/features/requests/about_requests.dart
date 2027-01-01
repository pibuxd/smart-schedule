import 'package:material_ui/material_ui.dart';

import '../../ui/sheet.dart';
import '../../ui/theme.dart';

const _about = 'O prośbach i Twoich danych';

/// What to write in the chat and who reads it, in short parts under headings: one long paragraph was not read. The same
/// words as the website's `AboutRequests`.
List<({String title, String text})> aboutRequests({required bool assistantReads, required bool monthly}) => [
  (
    title: 'Co napisać',
    text:
        'W jednej wiadomości możesz zapytać o coś i napisać do pięciu próśb. Napisz też powód, jeśli jest ważny. '
        '${assistantReads ? 'Dyspozycje zaznacz w kalendarzu albo napisz tutaj, np. „zaznacz, że 5 i 6 nie mogę”.' : 'Dyspozycje zaznacz w kalendarzu.'}',
  ),
  if (assistantReads)
    (
      title: 'Co czyta asystent AI',
      text:
          'To zewnętrzna usługa. Czyta Twoją wiadomość, Twoje wcześniejsze prośby oraz imiona i nazwiska osób, '
          'nazwy zmian i nazwy Twoich lokali. Żeby odpowiedzieć, sprawdza to, co widzisz w aplikacji: Twój grafik, '
          'wypłatę, dyspozycje, prośby, zmiany do wzięcia i powiadomienia. Nie dostaje numerów telefonów. Niczego '
          'nie zmienia sam: nie układa grafiku i nie zmienia kalendarza.',
    ),
  (
    title: 'Kto to widzi',
    text: assistantReads
        ? 'Kierownik i jego asystent AI widzą Twoje dyspozycje, zapisane prośby (z pytaniami asystenta o nie) i to, '
              'co przekażesz kierownikowi. Reszty rozmowy nie widzą.'
        : 'Przeczyta to tylko kierownik.',
  ),
  (
    title: 'Jak długo',
    text:
        '${monthly ? 'Prośba dotyczy tego miesiąca. Kierownik weźmie ją pod uwagę, gdy będzie układać na niego grafik. ' : 'Prośba dotyczy tego okresu. '}'
        'Prośba „Na stałe” liczy się też w kolejnych miesiącach, dopóki jej nie zakończysz w „Twoich prośbach”. '
        'Pytania i odpowiedzi znikają po 180 dniach.',
  ),
  (
    title: 'Jak usunąć',
    text: 'Prośbę usuniesz w „Twoich prośbach”, dopóki grafik nie jest ułożony. Inną wiadomość usuniesz pod nią.',
  ),
];

/// The button under the field that tells it.
class AboutRequests extends StatelessWidget {
  const AboutRequests({super.key, required this.assistantReads, required this.monthly});

  final bool assistantReads;
  final bool monthly;

  @override
  Widget build(BuildContext context) => TextButton.icon(
    style: AppButtons.helper(),
    icon: const Icon(Icons.info_outline),
    label: const Text(_about),
    onPressed: () => showAppSheet<void>(
      context,
      title: _about,
      builder: (context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (i, (:title, :text)) in aboutRequests(
            assistantReads: assistantReads,
            monthly: monthly,
          ).indexed) ...[
            if (i > 0) const SizedBox(height: 12),
            Text.rich(
              TextSpan(
                children: [
                  TextSpan(
                    text: '$title\n',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  TextSpan(text: text),
                ],
              ),
            ),
          ],
        ],
      ),
    ),
  );
}
