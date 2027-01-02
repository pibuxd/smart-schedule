import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../shared/money.dart';
import '../../ui/beside_button.dart';
import '../../ui/card.dart';
import '../../ui/fold.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import 'give_away_sheet.dart';
import 'hours_sheet.dart';
import 'offers_to_take.dart';
import 'next_shift.dart';
import 'schedule_data.dart';
import 'shift_parts.dart';
import 'upcoming_list.dart';

/// "Mój grafik", the website's `MyScheduleScreen`. A tapped push notification opens it on what it is about
/// (`/grafik?dzien=…&oferta=…`, backend `push_path`): [focusDay] (a shift's day, or the first day of a new schedule)
/// outlines that day's shift, or the first day after it; [focusOffer] opens "Zmiany do wzięcia" on a shift someone
/// gives away. The screen's time moves at the start and end of each shift and when the app comes back to the front.
class ScheduleTab extends ConsumerStatefulWidget {
  const ScheduleTab({super.key, this.focusDay, this.focusOffer});

  final String? focusDay;
  final String? focusOffer;

  @override
  ConsumerState<ScheduleTab> createState() => _ScheduleTabState();
}

class _ScheduleTabState extends ConsumerState<ScheduleTab> {
  late DateTime _now = ref.read(clockProvider)();
  late final AppLifecycleListener _lifecycle;
  Timer? _tick;
  Object? _tickPlannedFor;
  // What a tapped notification is about: a day (its shift, a day off, a past shift) or a shift to take.
  final _dayKey = GlobalKey();
  final _offerKey = GlobalKey();
  bool _scrolled = false;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _resumed);
  }

  @override
  void dispose() {
    _tick?.cancel();
    _lifecycle.dispose();
    super.dispose();
  }

  void _resumed() {
    setState(() => _now = ref.read(clockProvider)());
    refreshSchedule(ProviderScope.containerOf(context, listen: false));
  }

  /// Wakes the screen when the next shift starts or ends and at midnight, so "Trwa Twoja zmiana", "jutro" and
  /// "Minione zmiany" follow the clock while the app stays open.
  void _planTick(List<MyShiftOut> shifts) {
    if (identical(_tickPlannedFor, shifts) && _tick != null) return;
    _tickPlannedFor = shifts;
    _tick?.cancel();
    const after = Duration(milliseconds: 1);
    var delay = addDays(_now, 1).difference(_now) + after;
    for (final shift in shifts) {
      for (final edge in [shift.startAt, shift.endAt]) {
        final until = edge.difference(_now) + after;
        if (!until.isNegative && until < delay) delay = until;
      }
    }
    _tick = Timer(delay, () {
      if (!mounted) return;
      _tick = null;
      setState(() => _now = ref.read(clockProvider)());
    });
  }

  void _scrollToFocus() {
    if (_scrolled) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final target = (widget.focusOffer != null ? _offerKey : _dayKey).currentContext ?? _dayKey.currentContext;
      if (_scrolled || target == null || !target.mounted) return;
      _scrolled = true;
      Scrollable.ensureVisible(target, alignment: 0.3, duration: const Duration(milliseconds: 250));
    });
  }

  Future<void> _refresh(String companyId) async {
    setState(() => _now = ref.read(clockProvider)());
    refreshSchedule(ProviderScope.containerOf(context, listen: false));
    await ref.read(myScheduleProvider(companyId).future);
  }

  @override
  Widget build(BuildContext context) {
    const title = 'Mój grafik';
    final session = ref.watch(sessionProvider);
    final company = session is SessionReady ? session.company : null;
    if (company == null) return const TabScreen(title: title, children: []);
    final schedule = ref.watch(myScheduleProvider(company.id));
    final data = schedule.value;
    final List<Widget> content;
    if (data != null) {
      _planTick(data.shifts);
      content = _content(data, company.id, company.readOnly);
      if (widget.focusDay != null || widget.focusOffer != null) _scrollToFocus();
    } else if (schedule.hasError) {
      content = [
        ErrorView(
          errorMessage(schedule.error, 'Nie udało się wczytać grafiku. Sprawdź internet i spróbuj jeszcze raz.'),
          onRetry: () => ref.invalidate(myScheduleProvider(company.id)),
        ),
      ];
    } else {
      content = const [LoadingView('Wczytuję Twój grafik…')];
    }
    return TabScreen(title: title, onRefresh: () => _refresh(company.id), children: content);
  }

  List<Widget> _content(MyScheduleOut data, String companyId, bool readOnly) {
    final now = _now;
    bool ahead(MyShiftOut shift) => shift.endAt.isAfter(now);
    final upcoming = data.shifts.where(ahead).toList();
    final next = upcoming.isEmpty ? null : upcoming.first;
    final rest = upcoming.skip(1).toList();
    // A shift that ended while the screen was open moves to "Minione zmiany" at once (newest first), so
    // "Zgłoś inne godziny" stays at hand right when the work ends.
    final known = {for (final shift in data.recent ?? <MyShiftOut>[]) shift.id};
    final justEnded = data.shifts.where((s) => !ahead(s) && s.canReport && !known.contains(s.id)).toList().reversed;
    final recent = [...justEnded, ...?data.recent];
    final todayIso = toIsoDate(now);
    void Function(MyShiftOut)? give = readOnly ? null : (shift) => showGiveAwaySheet(context, shift);
    void Function(MyShiftOut)? report = readOnly
        ? null
        : (shift) => showHoursSheet(context, shift, ref.read(clockProvider)());
    // "Zgłoś inne godziny" at today's or the running shift; earlier ones are in "Minione zmiany".
    // A report of a later shift (prepared by the assistant) can be changed or taken back at that shift.
    void Function(MyShiftOut)? reportNow(MyShiftOut shift) =>
        shift.canReport && (shift.report != null || shift.date == todayIso || !shift.startAt.isAfter(now))
        ? report
        : null;

    // Which part shows the day a notification is about: the nearest shift, a later day, or a past shift. A shift
    // that ended today is past too (the manager approved its hours after work), so it wins over the next day's shift.
    final focusDay = widget.focusDay;
    final pastOnDay =
        focusDay != null && focusDay.compareTo(todayIso) <= 0 && recent.any((shift) => shift.date == focusDay);
    final focusNext =
        focusDay != null &&
        next != null &&
        (next.date == focusDay ||
            (!pastOnDay && todayIso.compareTo(focusDay) <= 0 && focusDay.compareTo(next.date) < 0));
    final focusLater = focusDay != null && next != null && focusDay.compareTo(next.date) > 0 ? focusDay : null;
    final focusPast = pastOnDay && !focusNext ? focusDay : null;
    final publishedUntil = data.publishedUntil;

    const gap = SizedBox(height: 20);
    return [
      // The buttons are gone then: say why, as in "Kiedy mogę".
      if (readOnly) ...[
        const Text(
          'Firma ma teraz wstrzymany dostęp do aplikacji, więc nie oddasz zmiany ani nie zgłosisz innych godzin. Grafik '
          'nadal widać.',
          style: TextStyle(color: AppColors.inkMuted),
        ),
        gap,
      ],
      OffersToTake(companyId: companyId, readOnly: readOnly, focus: widget.focusOffer, focusKey: _offerKey),
      if (next != null)
        NextShift(
          key: focusNext ? _dayKey : null,
          shift: next,
          now: now,
          focused: focusNext,
          onGive: next.startAt.isAfter(now) ? give : null,
          onReport: reportNow(next),
        )
      else
        _noShift(data, recent, readOnly),
      if (next != null && (rest.isNotEmpty || (publishedUntil ?? next.date).compareTo(next.date) > 0)) ...[
        gap,
        UpcomingList(
          first: next,
          shifts: rest,
          earlier: recent,
          publishedUntil: publishedUntil,
          published: data.published,
          focusDay: focusLater,
          focusKey: _dayKey,
          onGive: give,
          onReport: reportNow,
        ),
      ] else if (publishedUntil != null) ...[
        gap,
        Text(
          'Grafik jest opublikowany do ${weekdayGenitive(parseDate(publishedUntil))} '
          '${dayAndMonth(parseDate(publishedUntil))}.',
          style: const TextStyle(color: AppColors.inkMuted),
        ),
      ],
      if ((data.preparing ?? []).isNotEmpty) ...[
        gap,
        Text(preparingText(data.preparing!, data.homeLocationName), style: const TextStyle(color: AppColors.inkMuted)),
      ],
      // "0 godz." tells nobody anything: a month counts from its first shift.
      for (final (i, month) in data.months.where((month) => month.hours > 0).indexed) ...[
        i == 0 ? gap : const SizedBox(height: 8),
        _MonthTotal(month: month),
      ],
      if (recent.isNotEmpty) ...[
        gap,
        _PastShifts(shifts: recent, onReport: report, focusDay: focusPast, focusKey: _dayKey),
      ],
    ];
  }

  /// No shift ahead: a new person sees where it will be, somebody who has worked here sees that there are no more now.
  Widget _noShift(MyScheduleOut data, List<MyShiftOut> recent, bool readOnly) {
    final iso = toIsoDate(_now);
    final published = (data.published ?? []).any(
      (days) => days.start.compareTo(iso) <= 0 && iso.compareTo(days.end) <= 0,
    );
    return BlankTicket(
      today: _now,
      state: recent.any((shift) => shift.date == iso)
          ? 'po pracy'
          : published
          ? 'wolne'
          : 'grafiku jeszcze nie ma',
      title: recent.isEmpty ? 'Tu będzie Twoja najbliższa zmiana' : 'Nie masz teraz kolejnej zmiany',
      text: data.publishedUntil != null
          ? 'W opublikowanym grafiku jej nie ma. Zobaczysz ją, gdy kierownik doda ją do grafiku.'
          : 'Zobaczysz ją, gdy kierownik opublikuje grafik.',
      readOnly: readOnly,
    );
  }
}

/// "Grafik od 1 grudnia jest w przygotowaniu": a schedule arranged but not published yet, so its days are locked in
/// "Kiedy mogę" while this screen shows nothing of it. Another location is named.
String preparingText(List<PreparingOut> preparing, String home) {
  final parts = [
    for (final p in preparing)
      'od ${dayAndMonth(parseDate(p.start))}${p.locationName == home ? '' : ' w lokalu ${p.locationName}'}',
  ];
  final when = parts.length > 1 ? '${parts.sublist(0, parts.length - 1).join(', ')} i ${parts.last}' : parts.first;
  return 'Grafik $when jest w przygotowaniu. Zobaczysz tu swoje zmiany, gdy kierownik go opublikuje.';
}

/// "Razem w listopadzie" and, once the manager has set rates, the pay for the month's published shifts.
class _MonthTotal extends StatelessWidget {
  const _MonthTotal({required this.month});

  final MonthHoursOut month;

  @override
  Widget build(BuildContext context) {
    final pay = month.pay;
    final unpriced = month.unpricedHours;
    final supplements = month.supplementsPay ?? 0;
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // The amount goes under its name where both do not fit on a line (large text on a narrow phone).
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 12,
              children: [
                Text('Razem ${inMonth(month.month)}'),
                Text(hoursText(month.hours), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
              ],
            ),
            if (pay != null) ...[
              const SizedBox(height: 4),
              Wrap(
                alignment: WrapAlignment.spaceBetween,
                spacing: 12,
                children: [
                  const Text('Wypłata brutto'),
                  Text(moneyText(pay), style: const TextStyle(fontWeight: FontWeight.w800)),
                ],
              ),
              if (supplements > 0) Text('W tym dodatki: ${moneyText(supplements)}.', style: shiftSmall),
              if (unpriced > 0)
                Text('Bez ${hoursText(unpriced)}, bo kierownik nie ustawił dla nich stawki.', style: shiftSmall),
            ],
          ],
        ),
      ),
    );
  }
}

/// The last two weeks: the hours that counted, and "Inne godziny" while I may still report them.
class _PastShifts extends StatelessWidget {
  const _PastShifts({required this.shifts, required this.onReport, required this.focusDay, required this.focusKey});

  final List<MyShiftOut> shifts;
  final void Function(MyShiftOut)? onReport;
  final String? focusDay;
  final GlobalKey focusKey;

  @override
  Widget build(BuildContext context) {
    final waiting = shifts.where((s) => s.report != null).length;
    String? focusId;
    for (final shift in shifts) {
      if (shift.date == focusDay) {
        focusId = shift.id;
        break;
      }
    }
    Widget row(MyShiftOut shift) {
      final details = MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(shiftHours(shift), style: const TextStyle(fontWeight: FontWeight.w600)),
            HoursNote(shift),
            Text('${shiftLine(shift)}${shift.away ? ', ${shift.locationName}' : ''}', style: shiftSmall),
          ],
        ),
      );
      final report = onReport;
      if (report == null || !shift.canReport) return details;
      return BesideButton(
        room: 208,
        button: TextButton(
          style: TextButton.styleFrom(
            padding: const EdgeInsets.symmetric(horizontal: 8),
            textStyle: const TextStyle(fontFamily: appFont, fontSize: 14, fontWeight: FontWeight.w600),
          ),
          onPressed: () => report(shift),
          child: const Text('Inne godziny'),
        ),
        child: details,
      );
    }

    return Fold(
      title: 'Minione zmiany',
      initiallyOpen: focusId != null,
      status: waiting > 0
          ? TextSpan(
              text: 'czeka: $waiting',
              style: const TextStyle(fontWeight: FontWeight.w600, color: AppColors.preferNot),
            )
          : null,
      description: 'Ostatnie dwa tygodnie. Gdy praca trwała dłużej albo krócej niż w grafiku, zgłoś to kierownikowi.',
      child: ListCard(
        children: [
          for (final shift in shifts)
            FocusOutline(
              key: shift.id == focusId ? focusKey : null,
              focused: shift.id == focusId,
              radius: 0,
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                child: Row(
                  children: [
                    DateCell(parseDate(shift.date)),
                    const SizedBox(width: 12),
                    Expanded(child: row(shift)),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}
