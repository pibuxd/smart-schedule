import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/fold.dart';
import '../../ui/refusal.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../schedule/hours.dart';
import '../schedule/hours_sheet.dart';
import '../schedule/schedule_data.dart';
import 'change_staffing.dart';
import 'manager_data.dart';

const _small = TextStyle(fontSize: 14, color: AppColors.inkMuted);
const _reasonMax = 300;

String _decision(HoursChangeOut change) {
  final who = change.decidedByName.isEmpty ? '' : ' (${change.decidedByName})';
  if (change.byManager) return 'Zmienione przez kierownika$who';
  return change.status == HoursChangeOutStatus.approved ? 'Zatwierdzone$who' : 'Odrzucone$who';
}

/// "Zgłoszone godziny" (the website's `HoursReports`): overtime and shorter shifts waiting for a decision, and what
/// was decided lately (folded).
class HoursReports extends ConsumerWidget {
  const HoursReports({super.key, required this.companyId, required this.readOnly});

  final String companyId;
  final bool readOnly;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final changes = ref.watch(managerHoursProvider(companyId));
    final data = changes.value;
    final Widget content;
    if (data == null) {
      content = changes.hasError
          ? ErrorView(
              errorMessage(changes.error, 'Nie udało się wczytać zgłoszonych godzin. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(managerHoursProvider(companyId)),
            )
          : const LoadingView('Wczytuję zgłoszone godziny…');
    } else {
      final many =
          {
            for (final c in [...data.pending, ...data.recent]) c.locationId,
          }.length >
          1;
      content = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (data.pending.isEmpty)
            const Text('Nikt nie czeka na decyzję o godzinach.', style: TextStyle(color: AppColors.inkMuted))
          else
            for (final change in data.pending) ...[
              _PendingReport(
                key: ValueKey(change.id),
                companyId: companyId,
                change: change,
                showLocation: many,
                readOnly: readOnly,
              ),
              const SizedBox(height: 8),
            ],
          if (data.recent.isNotEmpty) ...[
            const SizedBox(height: 8),
            Fold(
              title: 'Ostatnie decyzje',
              status: TextSpan(
                text: '${data.recent.length}',
                style: const TextStyle(color: AppColors.inkMuted),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  for (final change in data.recent) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppColors.surface,
                        borderRadius: BorderRadius.circular(AppRadius.md),
                        border: Border.all(color: AppColors.line),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text.rich(
                            TextSpan(
                              style: const TextStyle(fontSize: 14),
                              children: [
                                TextSpan(
                                  text: change.employeeName,
                                  style: const TextStyle(fontWeight: FontWeight.w700),
                                ),
                                TextSpan(
                                  text:
                                      ', ${shortDay(change.date)}: ${timeRange(change.startTime, change.endTime)} '
                                      'zamiast ${timeRange(change.plannedStartTime, change.plannedEndTime)} '
                                      '(${differenceText(change.differenceMinutes)})',
                                ),
                              ],
                            ),
                          ),
                          Text(
                            '${_decision(change)}${many ? ' · ${change.locationName}' : ''}',
                            style: TextStyle(
                              fontSize: 14,
                              color: change.status == HoursChangeOutStatus.approved
                                  ? AppColors.prefer
                                  : AppColors.inkMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 8),
                  ],
                ],
              ),
            ),
          ],
        ],
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(header: true, child: Text('Zgłoszone godziny', style: Theme.of(context).textTheme.titleMedium)),
        const SizedBox(height: 12),
        content,
      ],
    );
  }
}

class _PendingReport extends ConsumerStatefulWidget {
  const _PendingReport({
    super.key,
    required this.companyId,
    required this.change,
    required this.showLocation,
    required this.readOnly,
  });

  final String companyId;
  final HoursChangeOut change;
  final bool showLocation;
  final bool readOnly;

  @override
  ConsumerState<_PendingReport> createState() => _PendingReportState();
}

class _PendingReportState extends ConsumerState<_PendingReport> {
  bool _busy = false;
  Object? _error;

  Future<void> _decide(Future<void> Function() call) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final messenger = ScaffoldMessenger.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await call();
      refreshManager(container);
    } catch (error) {
      if (mounted) setState(() => _error = error);
      unawaited(
        tellIfGone(messenger, this, error, () => container.read(managerHoursProvider(widget.companyId).future)),
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final change = widget.change;
    final api = ref.read(apiProvider);
    final disabled = widget.readOnly || _busy;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.ink, width: 2),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(change.employeeName, style: const TextStyle(fontWeight: FontWeight.w700)),
          Text(
            '${shortDay(change.date)}, ${change.positionName}${widget.showLocation ? ', ${change.locationName}' : ''}',
            style: _small,
          ),
          const SizedBox(height: 6),
          Text.rich(
            TextSpan(
              children: [
                TextSpan(
                  text: timeRange(change.startTime, change.endTime),
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
                TextSpan(text: ' zamiast ${timeRange(change.plannedStartTime, change.plannedEndTime)}: '),
                TextSpan(
                  text: differenceText(change.differenceMinutes),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              ],
            ),
          ),
          if (change.reason.isNotEmpty) Text('Powód: ${change.reason}', style: const TextStyle(fontSize: 14)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              FilledButton.icon(
                onPressed: disabled ? null : () => _decide(() => api.worktime.approveHoursChange(changeId: change.id)),
                icon: const Icon(Icons.check, size: 18),
                label: Semantics(
                  label: 'Zatwierdź: ${change.employeeName}',
                  excludeSemantics: true,
                  child: const Text('Zatwierdź'),
                ),
              ),
              OutlinedButton.icon(
                onPressed: disabled ? null : () => _decide(() => api.worktime.rejectHoursChange(changeId: change.id)),
                icon: const Icon(Icons.close, size: 18),
                label: Semantics(
                  label: 'Odrzuć: ${change.employeeName}',
                  excludeSemantics: true,
                  child: const Text('Odrzuć'),
                ),
              ),
            ],
          ),
          if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
        ],
      ),
    );
  }
}

/// One person on one published shift: what the schedule says, what counts, a waiting report.
class HoursTarget {
  HoursTarget.of(ManagerShiftOut row)
    : assignmentId = row.id,
      employeeId = row.employeeId!,
      name = row.employeeName,
      date = row.shift.date,
      plannedStart = row.shift.startTime,
      plannedEnd = row.shift.endTime,
      worked = row.worked,
      report = row.hoursReport;

  final String assignmentId;

  /// The person shown: saving fails (409) when the shift went to someone else meanwhile.
  final String employeeId;
  final String name;
  final String date;
  final String plannedStart;
  final String plannedEnd;
  final WorkedOut? worked;
  final WaitingHoursOut? report;
}

/// "Zmień godziny sam" (folded): pick a location, a month, a day and a person on a published shift, and set the
/// hours they really worked. Also after the fact, with no time limit.
class ChangeHours extends StatelessWidget {
  const ChangeHours({super.key, required this.companyId, required this.readOnly});

  final String companyId;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    return Fold(
      title: 'Zmień godziny sam',
      description: 'Ktoś został dłużej albo wyszedł wcześniej i nic nie zgłosił? Wpisz prawdziwe godziny pracy. Także po fakcie.',
      child: LocationChoice(
        companyId: companyId,
        builder: (locationId) => _LocationMonths(locationId: locationId, readOnly: readOnly),
      ),
    );
  }
}

class _LocationMonths extends ConsumerStatefulWidget {
  const _LocationMonths({required this.locationId, required this.readOnly});

  final String locationId;
  final bool readOnly;

  @override
  ConsumerState<_LocationMonths> createState() => _LocationMonthsState();
}

class _LocationMonthsState extends ConsumerState<_LocationMonths> {
  /// The month picked with the arrows; null = this month (see `HoursTab`).
  String? _picked;

  @override
  Widget build(BuildContext context) {
    final today = toIsoDate(ref.read(clockProvider)());
    final thisMonth = monthOf(today);
    final month = _picked ?? thisMonth;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        MonthSwitch(
          month: month,
          onChange: (value) => setState(() => _picked = value == thisMonth ? null : value),
          before: 'Zmiany z poprzedniego miesiąca',
          after: 'Zmiany z następnego miesiąca',
          small: true,
        ),
        const SizedBox(height: 8),
        _MonthShifts(
          key: ValueKey(month),
          locationId: widget.locationId,
          month: month,
          today: today,
          readOnly: widget.readOnly,
        ),
      ],
    );
  }
}

/// "‹ Listopad 2026 ›": the arrows move a month back or ahead; [before] and [after] are what they say to a screen
/// reader.
class MonthSwitch extends StatelessWidget {
  const MonthSwitch({
    super.key,
    required this.month,
    required this.onChange,
    this.before = 'Poprzedni miesiąc',
    this.after = 'Następny miesiąc',
    this.small = false,
  });

  final String month;
  final ValueChanged<String> onChange;
  final String before;
  final String after;
  final bool small;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        IconButton(
          tooltip: before,
          onPressed: () => onChange(addMonths(month, -1)),
          icon: const Icon(Icons.chevron_left),
        ),
        Expanded(
          child: Text(
            monthName(month),
            textAlign: TextAlign.center,
            style: small
                ? const TextStyle(fontWeight: FontWeight.w600)
                : const TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
          ),
        ),
        IconButton(
          tooltip: after,
          onPressed: () => onChange(addMonths(month, 1)),
          icon: const Icon(Icons.chevron_right),
        ),
      ],
    );
  }
}

/// The published shifts of one month (older ones too: the manager corrects hours with no time limit).
class _MonthShifts extends ConsumerStatefulWidget {
  const _MonthShifts({
    super.key,
    required this.locationId,
    required this.month,
    required this.today,
    required this.readOnly,
  });

  final String locationId;
  final String month;
  final String today;
  final bool readOnly;

  @override
  ConsumerState<_MonthShifts> createState() => _MonthShiftsState();
}

class _MonthShiftsState extends ConsumerState<_MonthShifts> {
  String? _day;

  @override
  Widget build(BuildContext context) {
    final key = (locationId: widget.locationId, month: widget.month);
    final shifts = ref.watch(handoverShiftsProvider(key));
    final all = shifts.value;
    if (all == null) {
      return shifts.hasError
          ? ErrorView(
              errorMessage(shifts.error, 'Nie udało się wczytać zmian. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(handoverShiftsProvider(key)),
            )
          : const LoadingView('Wczytuję zmiany…');
    }
    final rows = all.where((s) => s.employeeId != null).toList();
    final days = {for (final s in rows) s.shift.date}.toList()..sort();
    if (days.isEmpty) return const Text('W tym miesiącu ten lokal nie ma opublikowanego grafiku.', style: _small);
    final today = widget.today;
    final shown = days.contains(_day)
        ? _day!
        : days.contains(today)
        ? today
        : days.where((d) => d.compareTo(today) < 0).lastOrNull ?? days.first;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ChoiceField(
          label: 'Dzień',
          value: shown,
          options: [for (final d in days) (value: d, text: shortDay(d))],
          onChanged: (day) => setState(() => _day = day),
        ),
        const SizedBox(height: 12),
        for (final s in rows.where((s) => s.shift.date == shown)) ...[
          Container(
            padding: const EdgeInsets.fromLTRB(12, 8, 8, 8),
            decoration: BoxDecoration(
              color: AppColors.surface,
              borderRadius: BorderRadius.circular(AppRadius.md),
              border: Border.all(color: AppColors.line),
            ),
            child: BesideButton(
              room: 280,
              gap: 8,
              button: OutlinedButton(
                onPressed: widget.readOnly ? null : () => showWorkedHoursSheet(context, HoursTarget.of(s)),
                child: Semantics(
                  label: 'Zmień godziny: ${s.employeeName}',
                  excludeSemantics: true,
                  child: const Text('Zmień godziny'),
                ),
              ),
              child: MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(s.employeeName, style: const TextStyle(fontWeight: FontWeight.w700)),
                    Text(
                      '${s.worked != null ? '${timeRange(s.worked!.startTime, s.worked!.endTime)} '
                                '(w grafiku ${timeRange(s.shift.startTime, s.shift.endTime)})' : timeRange(s.shift.startTime, s.shift.endTime)}'
                      ', ${s.shift.positionName}',
                      style: _small,
                    ),
                    if (s.hoursReport != null)
                      Text(
                        'Zgłasza ${timeRange(s.hoursReport!.startTime, s.hoursReport!.endTime)}: czeka na decyzję',
                        style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.preferNot),
                      ),
                  ],
                ),
              ),
            ),
          ),
          const SizedBox(height: 8),
        ],
      ],
    );
  }
}

/// "Godziny: Anna Wróbel": the hours a person really works on a published shift, saved at once (also after the
/// fact). The schedule's own hours bring the plan back. A waiting report of the shift is answered by this.
Future<void> showWorkedHoursSheet(BuildContext context, HoursTarget target) => showAppSheet<void>(
  context,
  title: 'Godziny: ${target.name}',
  description: shortDay(target.date),
  builder: (context) => _WorkedHoursForm(target: target),
);

class _WorkedHoursForm extends ConsumerStatefulWidget {
  const _WorkedHoursForm({required this.target});

  final HoursTarget target;

  @override
  ConsumerState<_WorkedHoursForm> createState() => _WorkedHoursFormState();
}

class _WorkedHoursFormState extends ConsumerState<_WorkedHoursForm> {
  HoursTarget get _target => widget.target;
  String get _countedStart => normalTime(_target.worked?.startTime ?? _target.plannedStart);
  String get _countedEnd => normalTime(_target.worked?.endTime ?? _target.plannedEnd);
  late final _start = TextEditingController(text: _countedStart);
  late final _end = TextEditingController(text: _countedEnd);
  final _reason = TextEditingController();
  bool _busy = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _start.addListener(_changed);
    _end.addListener(_changed);
  }

  void _changed() => setState(() {});

  @override
  void dispose() {
    _start.dispose();
    _end.dispose();
    _reason.dispose();
    super.dispose();
  }

  Future<void> _save(String from, String to) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref
          .read(apiProvider)
          .worktime
          .setShiftHours(
            assignmentId: _target.assignmentId,
            body: SetHoursIn(
              employeeId: _target.employeeId,
              startTime: normalTime(from),
              endTime: normalTime(to),
              reason: _reason.text.trim(),
            ),
          );
      refreshManager(container);
      if (mounted) closeSheet(context);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final target = _target;
    final start = _start.text;
    final end = _end.text;
    final valid = isTime(start) && isTime(end);
    final planned = minutesBetween(shortTimeOf(target.plannedStart), shortTimeOf(target.plannedEnd));
    final difference = valid ? minutesBetween(start, end) - planned : 0;
    final same = valid && normalTime(start) == _countedStart && normalTime(end) == _countedEnd && target.report == null;
    final worked = target.worked;
    final report = target.report;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'W grafiku ${timeRange(target.plannedStart, target.plannedEnd)}.'
          '${worked != null ? ' Liczą się ${timeRange(worked.startTime, worked.endTime)}.' : ''}',
        ),
        if (report != null) ...[
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: AppColors.paper, borderRadius: BorderRadius.circular(AppRadius.md)),
            child: Text(
              '${target.name} zgłasza ${timeRange(report.startTime, report.endTime)} '
              '(${differenceText(report.differenceMinutes)})'
              '${report.reason.trim().isNotEmpty ? '. Powód: ${withStop(report.reason)}' : '.'} '
              'Twoje godziny zastąpią to zgłoszenie, a te same godziny je zatwierdzą.',
            ),
          ),
        ],
        const SizedBox(height: 16),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: TimeField(label: 'Od', controller: _start),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: TimeField(label: 'Do', controller: _end),
            ),
          ],
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _reason,
          maxLength: _reasonMax,
          textCapitalization: TextCapitalization.sentences,
          decoration: const InputDecoration(labelText: 'Powód (nie musisz pisać)', counterText: ''),
        ),
        const SizedBox(height: 12),
        Semantics(
          liveRegion: true,
          child: Text(
            !valid
                ? 'Wpisz godziny od i do.'
                : same
                ? 'To te same godziny, które liczą się teraz.'
                : differenceSentence(difference),
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
        ),
        if (_error != null) ...[const SizedBox(height: 12), InlineError(errorMessage(_error, networkProblem))],
        const SizedBox(height: 16),
        FilledButton(
          onPressed: _busy || !valid || same ? null : () => _save(start, end),
          child: Text(_busy ? 'Zapisuję…' : 'Zapisz godziny'),
        ),
        if (worked != null) ...[
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: _busy ? null : () => _save(shortTimeOf(target.plannedStart), shortTimeOf(target.plannedEnd)),
            child: const Text('Przywróć godziny z grafiku'),
          ),
        ],
        const SizedBox(height: 12),
        Text('Zapisane godziny liczą się od razu. ${target.name} dostanie powiadomienie.', style: _small),
      ],
    );
  }
}

/// The person's reason as the end of a sentence: no second full stop after their own.
String withStop(String text) {
  final trimmed = text.trim();
  return RegExp(r'[.!?…]$').hasMatch(trimmed) ? trimmed : '$trimmed.';
}
