import '../../api/generated/exports.dart';
import '../../router.dart';

/// Notifications about a shift that is (still) mine. After "Jedna zmiana mniej" there is only the schedule to see.
const _oneShift = {
  'claim_approved',
  'claim_taken',
  'offer_claimed',
  'offer_closed',
  'offer_expired',
  'offer_opened_for_you',
  'shift_assigned',
  'hours_approved',
  'hours_rejected',
  'hours_set',
};

/// The manager's screens by the end of their address: those of the app, and those only the website has.
const _managerScreens = {'oddane-zmiany': 'Oddane zmiany', 'urlopy': 'Urlopy', 'godziny': 'Godziny'};
const _websiteScreens = {
  'kierownik': 'Lokale',
  'grafik': 'Grafik',
  'dyspozycje': 'Dyspozycje',
  'pracownicy': 'Pracownicy',
  'historia': 'Historia zmian',
};

/// Where the one button under a notification leads and what it says (the website's `target.ts`): the server's `path`,
/// the same that a tap on the push opens, so "Zmiana do wzięcia" opens on that very shift. Null when there is nothing
/// to open.
({String to, String label})? targetOf(NotificationOut notification) {
  final path = notification.path;
  final address = path == null ? null : Uri.tryParse(path);
  if (path == null || address == null) return null;
  final kind = notification.kind;
  if (isManagerPath(address.path)) {
    final end = address.pathSegments.last;
    final screen = _managerScreens[end];
    if (screen != null) return (to: path, label: 'Otwórz „$screen”');
    final website = _websiteScreens[end];
    return (to: websiteRoute(path), label: website == null ? 'Zobacz na stronie' : 'Otwórz „$website” na stronie');
  }
  final asked = address.queryParameters;
  return switch (address.path) {
    '/grafik' => (
      to: path,
      label: asked.containsKey('oferta') || (asked.containsKey('dzien') && _oneShift.contains(kind))
          ? 'Zobacz tę zmianę'
          : 'Zobacz „Mój grafik”',
    ),
    // The manager has marked the days or decided about leave: there is something to look at, nothing to mark.
    '/kiedy-moge' => (
      to: path,
      label: kind == 'availability_requested' ? 'Zaznacz, kiedy możesz' : 'Zobacz „Kiedy mogę”',
    ),
    _ => null,
  };
}
