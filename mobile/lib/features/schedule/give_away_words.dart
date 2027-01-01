import '../../api/generated/exports.dart';

// Words about a shift being given away, shared by "Mój grafik" and the assistant's chat.

String stillMine(bool atOnce) => atOnce
    ? 'Dopóki nikt jej nie weźmie, to nadal Twoja zmiana.'
    : 'Dopóki kierownik nie zdecyduje, to nadal Twoja zmiana.';

/// How giving the shift away goes. A location without approval has no "zgłosił się": the first person takes it.
String offerText(MyShiftOut shift) {
  if (shift.offerStatus == MyShiftOutOfferStatus.claimed) {
    return 'Oddajesz tę zmianę. Ktoś chce ją wziąć, decyduje kierownik.';
  }
  return 'Oddajesz tę zmianę. ${shift.handoverAtOnce ? 'Nikt jej jeszcze nie wziął.' : 'Nikt się jeszcze nie zgłosił.'}';
}

/// What happened after "Oddaj zmianę": who was told and what comes next.
String offerSentText(OfferMadeOut sent) {
  if (sent.notified == 0) {
    return 'Teraz nikt nie może wziąć tej zmiany: inni pracują, zaznaczyli „nie mogę” albo mają inne stanowisko. '
        'Zmiana czeka w „Zmiany do wzięcia”. Najlepiej porozmawiaj też z kierownikiem.';
  }
  final next = sent.atOnce
      ? 'Gdy ktoś ją weźmie, od razu będzie jego, a Ty dostaniesz powiadomienie.'
      : 'Gdy ktoś się zgłosi, dostaniesz powiadomienie. Potem zdecyduje kierownik.';
  return '${_toldText(sent.notified, sent.notifiedHere)} $next';
}

String _people(int count) => count == 1 ? 'jednej osoby' : '$count osób';

/// "Powiadomienie poszło do 38 osób: 2 z Twojego lokalu i 36 z innych lokali firmy."
String _toldText(int all, int here) {
  final elsewhere = all - here;
  if (elsewhere == 0) {
    return 'Powiadomienie poszło do ${_people(all)} z Twojego lokalu, '
        '${all == 1 ? 'która może' : 'które mogą'} wziąć tę zmianę.';
  }
  if (here == 0) {
    return 'Powiadomienie poszło do ${_people(all)} z innych lokali firmy. '
        'Z Twojego lokalu nikt nie może teraz jej wziąć.';
  }
  return 'Powiadomienie poszło do ${_people(all)}: $here z Twojego lokalu i $elsewhere z innych lokali firmy.';
}
