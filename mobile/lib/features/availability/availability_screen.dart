import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/prefs.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../ui/fold.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import '../requests/requests_data.dart';
import '../requests/requests_window.dart';
import '../schedule/schedule_data.dart';
import 'availability_calendar.dart';
import 'availability_data.dart';
import 'brush.dart';
import 'day_hours_sheet.dart';
import 'leaves.dart';
import 'marks.dart';
import 'pending_days.dart';
import 'state_look.dart';

const _title = 'Kiedy mogę pracować';
const _loadFailed = 'Nie udało się wczytać kalendarza. Sprawdź internet i spróbuj jeszcze raz.';

/// How many months ahead of the current one the calendar reaches.
const _monthsAhead = 3;

/// How far a notification may open the calendar (the server takes marks up to a year ahead).
const _linkMonthsAhead = 12;

/// Why marks on days closed meanwhile were let go.
const _arrangedMeanwhile = 'Grafik na te dni jest już ułożony. Jeśli coś się zmieniło, powiedz kierownikowi.';
const _onLeave = 'Na te dni masz urlop. Żeby je zmienić, najpierw wycofaj urlop.';
const _overMeanwhile = 'Dni, które już minęły, nie da się zmienić.';

/// "Kiedy mogę", the website's `AvailabilityScreen`: always open, the employee marks days month by month, also before
/// the manager asks. When the manager has asked for a period, the screen opens on it and shows the deadline and
/// "Wyślij kierownikowi". [month] ("2026-12", from a notification) opens that month instead.
class AvailabilityTab extends ConsumerStatefulWidget {
  const AvailabilityTab({super.key, this.month});

  final String? month;

  @override
  ConsumerState<AvailabilityTab> createState() => _AvailabilityTabState();
}

class _AvailabilityTabState extends ConsumerState<AvailabilityTab> {
  /// The month chosen with the arrows or begun to be marked, in this company: another period asked about meanwhile
  /// must not turn the page under the person's finger.
  ({String company, String month})? _chosen;

  /// What a finger marks. Kept here, so the hours chosen in one month also mark the next one.
  Brush _brush = const Brush();

  /// Days just marked "nie mogę" that may be leave ("Czy to urlop?"), in this company. Kept here, so a leave over two
  /// months is one question.
  ({String company, List<String> days}) _maybeLeave = (company: '', days: const []);

  /// The month a notification opened.
  late String? _linked = widget.month;

  /// The day the two are for: the tab lives as long as the app, and next week it should open on what is asked then.
  late String _day = toIsoDate(ref.read(clockProvider)());
  late final AppLifecycleListener _lifecycle;

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _resumed);
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  void _resumed() {
    final day = toIsoDate(ref.read(clockProvider)());
    if (day == _day) return;
    _day = day;
    final session = ref.read(sessionProvider);
    final chosen = _chosen;
    if (chosen != null && session is SessionReady) {
      // Marks that did not save stay in view.
      final owner = (person: session.me.id, company: chosen.company, month: chosen.month);
      if (ref.read(pendingDaysProvider(owner)).value?.marks.isNotEmpty ?? false) return;
    }
    setState(() {
      _chosen = null;
      _linked = null;
      _brush = const Brush();
    });
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(sessionProvider);
    final company = session is SessionReady ? session.company : null;
    if (session is! SessionReady || company == null) return const TabScreen(title: _title, children: []);
    final today = ref.read(clockProvider)();
    final thisMonth = monthOf(toIsoDate(today));
    final wanted = _linked;
    // A notification about a later period (March while December is still open) links past the usual reach: the
    // month opens when the employee has an open period there, else the screen falls back as usual.
    final far =
        wanted != null &&
            wanted.compareTo(addMonths(thisMonth, _monthsAhead)) > 0 &&
            wanted.compareTo(addMonths(thisMonth, _linkMonthsAhead)) <= 0
        ? wanted
        : null;
    final availability = ref.watch(myAvailabilityProvider(company.id));
    final farCalendar = far == null ? null : ref.watch(myCalendarProvider((companyId: company.id, month: far)));

    final data = availability.value;
    if (data == null || (farCalendar != null && farCalendar.isLoading && !farCalendar.hasValue)) {
      return TabScreen(
        title: _title,
        children: [
          if (availability.hasError)
            ErrorView(
              errorMessage(availability.error, _loadFailed),
              onRetry: () => ref.invalidate(myAvailabilityProvider(company.id)),
            )
          else
            const LoadingView('Wczytuję kalendarz…'),
        ],
      );
    }
    final period = data.period;
    final farPeriod = farCalendar?.value?.period;
    final todayIso = toIsoDate(today);
    final requested = period == null ? null : monthOf(period.start.compareTo(todayIso) < 0 ? todayIso : period.start);
    final lastMonth = ([
      addMonths(thisMonth, _monthsAhead),
      period == null ? thisMonth : monthOf(period.end),
      farPeriod == null ? thisMonth : monthOf(farPeriod.end),
    ]..sort()).last;
    final linked = wanted != null && wanted.compareTo(thisMonth) >= 0 && wanted.compareTo(lastMonth) <= 0
        ? wanted
        : null;
    final chosen = _chosen;
    final month = chosen != null && chosen.company == company.id && chosen.month.compareTo(thisMonth) >= 0
        ? chosen.month
        : linked ?? requested ?? thisMonth;

    return _MonthEditor(
      key: ValueKey('${session.me.id}:${company.id}:$month'),
      person: session.me.id,
      companyId: company.id,
      month: month,
      readOnly: company.readOnly,
      today: today,
      assistantReads: data.assistantReads,
      onUsed: () => _chosen = (company: company.id, month: month),
      brush: _brush,
      onBrush: (brush) => setState(() => _brush = brush),
      maybeLeave: _maybeLeave.company == company.id ? _maybeLeave.days : const [],
      onMaybeLeave: (days) => setState(() => _maybeLeave = (company: company.id, days: days)),
      pager: ({required bool busy, Future<bool> Function()? leave}) => _MonthPager(
        month: month,
        onChange: (month) async {
          if (leave != null && !await leave()) return;
          if (mounted) setState(() => _chosen = (company: company.id, month: month));
        },
        canGoBack: !busy && month.compareTo(thisMonth) > 0,
        canGoForward: !busy && month.compareTo(lastMonth) < 0,
      ),
    );
  }
}

/// [busy]: a save is running, so the arrows wait. [leave]: some marks did not save; it asks before they are dropped
/// and says whether to change the month.
typedef _PagerBuilder = Widget Function({required bool busy, Future<bool> Function()? leave});

class _MonthPager extends StatelessWidget {
  const _MonthPager({required this.month, required this.onChange, required this.canGoBack, required this.canGoForward});

  final String month;
  final ValueChanged<String> onChange;
  final bool canGoBack;
  final bool canGoForward;

  @override
  Widget build(BuildContext context) {
    Widget arrow(IconData icon, String label, bool enabled, int by) => IconButton.outlined(
      tooltip: label,
      onPressed: enabled ? () => onChange(addMonths(month, by)) : null,
      style: AppButtons.icon(),
      icon: Icon(icon, size: 26),
    );
    return Row(
      children: [
        arrow(Icons.chevron_left, 'Poprzedni miesiąc', canGoBack, -1),
        Expanded(
          child: Semantics(
            header: true,
            liveRegion: true,
            child: Text(
              monthName(month),
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
            ),
          ),
        ),
        arrow(Icons.chevron_right, 'Następny miesiąc', canGoForward, 1),
      ],
    );
  }
}

class _MonthEditor extends ConsumerWidget {
  const _MonthEditor({
    super.key,
    required this.person,
    required this.companyId,
    required this.month,
    required this.readOnly,
    required this.today,
    required this.assistantReads,
    required this.onUsed,
    required this.brush,
    required this.onBrush,
    required this.maybeLeave,
    required this.onMaybeLeave,
    required this.pager,
  });

  final String person;
  final String companyId;
  final String month;
  final bool readOnly;
  final DateTime today;
  final bool assistantReads;

  /// The person marks or sends something in this month, or writes in "Twoje prośby": the screen stays on it.
  final VoidCallback onUsed;
  final Brush brush;
  final ValueChanged<Brush> onBrush;
  final List<String> maybeLeave;
  final ValueChanged<List<String>> onMaybeLeave;
  final _PagerBuilder pager;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final key = (companyId: companyId, month: month);
    final calendar = ref.watch(myCalendarProvider(key));
    final owner = (person: person, company: companyId, month: month);
    final pending = ref.watch(pendingDaysProvider(owner));
    final initial = calendar.value;
    if (initial == null || !pending.hasValue) {
      return TabScreen(
        title: _title,
        children: [
          pager(busy: false),
          const SizedBox(height: 16),
          if (pending.hasError)
            ErrorView(
              'Nie udało się odczytać niezapisanych zmian.',
              onRetry: () => ref.invalidate(pendingDaysProvider(owner)),
            )
          else if (calendar.hasError)
            ErrorView(errorMessage(calendar.error, _loadFailed), onRetry: () => ref.invalidate(myCalendarProvider(key)))
          else
            const LoadingView('Wczytuję kalendarz…'),
        ],
      );
    }
    // A fresh read (pull to refresh, or a day marked from "Twoje prośby") brings in what the server has; the editor
    // stays, so days still saving or not saved keep the employee's choice ([_EditorState.didUpdateWidget]).
    return _Editor(
      pendingDays: pending.requireValue,
      companyId: companyId,
      month: month,
      readOnly: readOnly,
      today: today,
      assistantReads: assistantReads,
      initial: initial,
      onUsed: onUsed,
      brush: brush,
      onBrush: onBrush,
      maybeLeave: maybeLeave,
      onMaybeLeave: onMaybeLeave,
      pager: pager,
    );
  }
}

enum _SaveStatus { saved, saving, failed }

class _Editor extends ConsumerStatefulWidget {
  const _Editor({
    required this.pendingDays,
    required this.companyId,
    required this.month,
    required this.readOnly,
    required this.today,
    required this.assistantReads,
    required this.initial,
    required this.onUsed,
    required this.brush,
    required this.onBrush,
    required this.maybeLeave,
    required this.onMaybeLeave,
    required this.pager,
  });

  final String companyId;
  final String month;
  final bool readOnly;
  final DateTime today;
  final bool assistantReads;
  final MyCalendarOut initial;
  final VoidCallback onUsed;
  final Brush brush;
  final ValueChanged<Brush> onBrush;
  final List<String> maybeLeave;
  final ValueChanged<List<String>> onMaybeLeave;
  final PendingDays pendingDays;
  final _PagerBuilder pager;

  @override
  ConsumerState<_Editor> createState() => _EditorState();
}

class _EditorState extends ConsumerState<_Editor> {
  Marks _marks = {};
  DateTime? _submittedAt;
  Set<String> _locked = {};
  // Days of my waiting or approved leaves: they change only after "Wycofaj urlop".
  Set<String> _leave = {};
  // Days of a schedule the manager has arranged but not published yet: "Mój grafik" does not show them.
  Set<String> _unpublished = {};
  List<String> _dates = [];

  // Marks that did not save are sent again when the person comes back to the app (often with a signal again).
  late final AppLifecycleListener _lifecycle;

  @override
  void initState() {
    super.initState();
    _marks = Map.of(widget.pendingDays.marks);
    _failed.addAll(_marks);
    if (_failed.isNotEmpty) _status = _SaveStatus.failed;
    _load(widget.initial);
    _resendAfterFrame();
    _lifecycle = AppLifecycleListener(onResume: _resume);
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    super.dispose();
  }

  // A GET started before a PUT may finish after it. Keep edits from that interval for this refresh.
  Marks? _resumeMarks;

  void _resume() {
    _resumeMarks = {
      for (final date in {..._failed.keys, ..._sending.keys, ..._stroke.keys}) date: markOf(_marks, date),
    };
    final key = (companyId: widget.companyId, month: widget.month);
    ref.invalidate(myAvailabilityProvider(widget.companyId));
    ref.invalidate(myCalendarProvider(key));
    _resendFailed();
  }

  void _resendAfterFrame() {
    if (_failed.isEmpty) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _resendFailed();
    });
  }

  void _resendFailed() {
    if (widget.readOnly) return;
    if (_status == _SaveStatus.failed && _pending == 0 && _failed.isNotEmpty) _send(Map.of(_failed));
  }

  @override
  void didUpdateWidget(_Editor oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.initial, widget.initial)) _load(widget.initial);
  }

  /// What the server has, except the days being marked, still on their way or not saved: those keep what the employee
  /// chose.
  void _load(MyCalendarOut initial) {
    _locked = initial.locked.toSet();
    _leave = {
      for (final leave in initial.leaves ?? const <MyLeaveOut>[])
        if (isActiveLeave(leave)) ...leave.days,
    };
    _letGoOfClosedDays();
    final kept = {
      for (final date in {..._failed.keys, ..._sending.keys, ..._stroke.keys}) date: markOf(_marks, date),
    };
    _marks = {...marksFromServer(initial.days), ...?_resumeMarks, ...kept};
    _resumeMarks = null;
    _submittedAt = initial.submittedAt;
    _unpublished = (initial.unpublished ?? const []).toSet();
    _dates = [
      for (var day = parseDate(initial.start); !day.isAfter(parseDate(initial.end)); day = addDays(day, 1))
        toIsoDate(day),
    ];
  }

  /// Days closed meanwhile (the manager has arranged them): the server would refuse their marks every time, so they go
  /// back to what it has, and the rest is saved. The same for days of a leave asked for meanwhile (on another phone).
  void _letGoOfClosedDays() {
    final closed = {
      for (final mark in _failed.entries)
        if (_locked.contains(mark.key) || _opensLeave(mark.key, mark.value)) mark.key: mark.value,
    };
    if (closed.isEmpty) return;
    for (final date in closed.keys) {
      _failed.remove(date);
      _resumeMarks?.remove(date);
    }
    widget.pendingDays.discard(closed).ignore();
    final today = toIsoDate(widget.today);
    _letGo = closed.entries.any((mark) => _opensLeave(mark.key, mark.value))
        ? _onLeave
        : closed.keys.any((date) => date.compareTo(today) >= 0)
        ? _arrangedMeanwhile
        : _overMeanwhile;
    if (_pending > 0) return;
    if (_failed.isEmpty) {
      _status = _SaveStatus.saved;
    } else {
      _resendAfterFrame();
    }
  }

  bool _opensLeave(String date, Mark mark) => _leave.contains(date) && mark.state != AvailabilityState.cannot;

  _SaveStatus _status = _SaveStatus.saved;
  String? _saveError;

  /// Why the last marks were let go: their days got closed before they were saved.
  String? _letGo;
  int _pending = 0;
  final Marks _failed = {};
  // Days with a write on its way (how many), kept like [_failed] when the calendar is read again meanwhile.
  final Map<String, int> _sending = {};

  /// Days the finger has touched in the stroke under way, as they were before it.
  final Marks _stroke = {};

  bool _submitting = false;
  Object? _submitError;

  bool get _editable => !widget.readOnly && _locked.length < _dates.length;

  void _send(Marks changes) {
    if (changes.isEmpty) return;
    _pending += 1;
    for (final date in changes.keys) {
      _sending[date] = (_sending[date] ?? 0) + 1;
    }
    setState(() => _status = _SaveStatus.saving);
    final api = ref.read(apiProvider);
    final prefs = ref.read(prefsProvider);
    final session = prefs.get(Prefs.sessionKey);
    final company = widget.companyId;
    final pendingDays = widget.pendingDays;
    () async {
      try {
        await pendingDays.save(changes, (current) async {
          if (session == null || prefs.get(Prefs.sessionKey) != session) {
            throw StateError('Sesja się zmieniła.');
          }
          await api.availability.saveMyCalendar(
            body: CalendarIn(companyId: company, days: [for (final e in current.entries) toDayIn(e.key, e.value)]),
          );
        });
        for (final date in changes.keys) {
          _failed.remove(date);
        }
      } catch (error) {
        for (final date in changes.keys) {
          _failed[date] = markOf(_marks, date);
        }
        _saveError = errorMessage(error, networkProblem);
        // Refused as out of date: the manager has arranged these days meanwhile.
        if (errorStatus(error) == 409 && mounted) {
          ref.invalidate(myAvailabilityProvider(company));
          ref.invalidate(myCalendarProvider((companyId: company, month: widget.month)));
        }
      } finally {
        for (final date in changes.keys) {
          final left = (_sending[date] ?? 1) - 1;
          if (left > 0) {
            _sending[date] = left;
          } else {
            _sending.remove(date);
          }
        }
        _pending -= 1;
        if (_pending == 0 && mounted) {
          setState(() => _status = _failed.isEmpty ? _SaveStatus.saved : _SaveStatus.failed);
        }
      }
    }();
  }

  /// What the person has just marked: saved, and "nie mogę" on days nobody has asked about may be leave.
  void _changed(Marks changes) {
    _send(changes);
    final askable = (widget.initial.leaveAskable ?? const []).toSet();
    final days = {
      ...widget.maybeLeave.where((date) => !changes.containsKey(date)),
      for (final MapEntry(key: date, value: mark) in changes.entries)
        if (mark.state == AvailabilityState.cannot && askable.contains(date)) date,
    }.toList()..sort();
    if (days.isNotEmpty || widget.maybeLeave.isNotEmpty) widget.onMaybeLeave(days);
  }

  /// Shows the mark at once; [_send] saves it.
  void _apply(String date, Mark mark) {
    widget.onUsed();
    _resumeMarks?[date] = mark;
    setState(() {
      _marks = {..._marks, date: mark};
      _letGo = null;
    });
  }

  void _strokeDay(String date) {
    if (!_editable || _locked.contains(date) || _leave.contains(date) || _stroke.containsKey(date)) return;
    final before = markOf(_marks, date);
    _stroke[date] = before;
    if (!widget.brush.covers(before)) _apply(date, widget.brush.mark);
  }

  /// All the days of one stroke go in one save.
  void _endStroke() {
    final touched = Map.of(_stroke);
    _stroke.clear();
    final changes = {
      for (final MapEntry(key: date, value: before) in touched.entries)
        if (markOf(_marks, date) != before) date: markOf(_marks, date),
    };
    // A tap on a day that already is what the brush marks opens it: its hours can be seen and changed.
    if (changes.isEmpty && touched.length == 1) {
      _openDay(touched.keys.single);
      return;
    }
    _changed(changes);
  }

  void _tapDay(String date) {
    _strokeDay(date);
    _endStroke();
  }

  Future<void> _openDay(String date) async {
    widget.onUsed();
    final mark = await showDayHoursSheet(context, date: date, mark: markOf(_marks, date));
    if (mark == null || !mounted || mark == markOf(_marks, date)) return;
    _apply(date, mark);
    _changed({date: mark});
  }

  Future<void> _chooseHours() async {
    final hours = await showHoursSheet(context, mark: widget.brush.hours);
    if (hours != null && mounted) widget.onBrush(Brush.withHours(hours));
  }

  Future<void> _submit(AvailabilityPeriodOut period) async {
    widget.onUsed();
    setState(() {
      _submitting = true;
      _submitError = null;
    });
    try {
      final sent = await ref
          .read(apiProvider)
          .availability
          .submitMyAvailability(
            body: PeriodRefIn(companyId: widget.companyId, periodId: period.id),
          );
      if (mounted) setState(() => _submittedAt = sent.submittedAt);
    } catch (error) {
      if (mounted) setState(() => _submitError = error);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  /// Another month starts from what the server has, so marks that did not save would be dropped: ask first. "Zapisz
  /// jeszcze raz" stays on this month; changing it anyway is allowed, so a save the server keeps refusing never traps
  /// the screen.
  Future<bool> _leaveUnsaved() async {
    final leave = await showAppSheet<bool>(
      context,
      title: 'Zmiany się nie zapisały',
      description: 'Jeśli zmienisz miesiąc, te zaznaczenia przepadną.',
      builder: (context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          FilledButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Zapisz jeszcze raz')),
          const SizedBox(height: 8),
          OutlinedButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Zmień miesiąc bez zapisu'),
          ),
        ],
      ),
    );
    if (leave == false && mounted) _send(Map.of(_failed));
    if (leave == true && mounted) {
      try {
        await widget.pendingDays.discard(Map.of(_failed));
      } catch (_) {
        if (mounted) setState(() => _saveError = 'Nie udało się usunąć niezapisanych zmian.');
        return false;
      }
    }
    return leave ?? false;
  }

  Future<void> _refresh() async {
    // Unsaved marks would be lost: they are written first ("Zapisz jeszcze raz"), and the pull says why it waits.
    if (_status != _SaveStatus.saved) {
      final failed = _status == _SaveStatus.failed;
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(
            content: Text(
              failed ? 'Masz niezapisane zmiany. Zapisz je, zanim odświeżysz.' : 'Jeszcze zapisuję. Odśwież za chwilę.',
            ),
            backgroundColor: failed ? AppColors.cannot : null,
            behavior: SnackBarBehavior.floating,
            action: failed
                ? SnackBarAction(
                    label: 'Zapisz jeszcze raz',
                    textColor: AppColors.accentInk,
                    onPressed: () => _send(Map.of(_failed)),
                  )
                : null,
          ),
        );
      return;
    }
    ref.invalidate(myAvailabilityProvider(widget.companyId));
    final key = (companyId: widget.companyId, month: widget.month);
    ref.invalidate(myCalendarProvider(key));
    await ref.read(myCalendarProvider(key).future);
  }

  @override
  Widget build(BuildContext context) {
    final initial = widget.initial;
    final period = initial.period;
    final editable = _editable;
    final asked = period == null ? null : (start: period.start, end: period.end);
    final onlyAnswer = !widget.readOnly && nothingToMark(asked, initial.start, initial.end, _locked);
    final open = _dates.where((date) => !_locked.contains(date)).toList();
    final counts = countStates(_marks, open);
    final todayIso = toIsoDate(ref.read(clockProvider)());
    // The calendar starts at the first day that can still be marked (the requested period, or today).
    final from = firstShownDay(initial.start, initial.end, _locked, todayIso);
    final gridFrom = firstGridDay(initial.start, from);
    final shown = _dates.where((date) => date.compareTo(gridFrom) >= 0).toList();
    final arranged = shown.any(
      (date) => _locked.contains(date) && date.compareTo(todayIso) >= 0 && !_unpublished.contains(date),
    );
    final preparing = shown.any(_unpublished.contains);
    const muted = TextStyle(fontSize: 14, color: AppColors.inkMuted);
    const gap = SizedBox(height: 16);
    const autosave = Text('Wszystko zapisuje się samo. Dni, których nie ruszysz, zostają jako „Mogę”.', style: muted);

    final place = stateBarPlace(context);
    Widget stateBar() => StateBar(
      place: place,
      mark: widget.brush.mark,
      onState: (state) => widget.onBrush(widget.brush.withState(state)),
      onHours: _chooseHours,
      above: widget.maybeLeave.isEmpty
          ? null
          : LeaveQuestion(
              companyId: widget.companyId,
              days: widget.maybeLeave,
              needsApproval: widget.initial.leaveNeedsApproval,
              ready: _status == _SaveStatus.saved,
              onAnswered: () => widget.onMaybeLeave(const []),
            ),
    );

    return TabScreen(
      title: _title,
      onRefresh: _refresh,
      bottom: editable && place == StateBarPlace.bottom ? stateBar() : null,
      side: editable && place == StateBarPlace.side ? stateBar() : null,
      children: [
        widget.pager(busy: _status == _SaveStatus.saving, leave: _status == _SaveStatus.failed ? _leaveUnsaved : null),
        // Nothing to say before the manager asks: marking days needs no explanation (Piotr, 30.11.2026).
        if (period != null || widget.readOnly) ...[
          gap,
          _PeriodNote(
            period: period,
            readOnly: widget.readOnly,
            today: widget.today,
            onlyAnswer: onlyAnswer,
            sent: _submittedAt != null,
          ),
        ],
        if (editable) ...[
          const SizedBox(height: 8),
          _SaveIndicator(status: _letGo != null && _status == _SaveStatus.saved ? _SaveStatus.failed : _status),
        ],
        if (initial.locationNames.length > 1) ...[
          gap,
          Text(
            'Pracujesz w kilku lokalach (${initial.locationNames.join(', ')}). Dyspozycje są wspólne: widzą je '
            'kierownicy każdego z nich, a „Wyślij kierownikowi” wysyła je do wszystkich, które o nie proszą w tych '
            'dniach.',
            style: muted,
          ),
        ],
        if (preparing) ...[
          gap,
          Text(
            'Grafik na ${arranged ? 'część szarych dni' : 'szare dni'} jest w przygotowaniu. Zobaczysz go w Moim '
            'grafiku, gdy kierownik go opublikuje.${arranged ? '' : ' Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.'}',
            style: muted,
          ),
        ],
        if (arranged) ...[
          gap,
          Text(
            '${preparing ? 'Na pozostałe szare dni grafik jest już opublikowany.' : 'Na szare dni grafik jest już opublikowany.'} '
            '${widget.readOnly ? 'Jeśli coś Ci wypadło, skontaktuj się z kierownikiem.' : 'Jeśli masz opublikowaną zmianę, która jeszcze się nie zaczęła, możesz ją oddać w Moim grafiku. W pozostałych przypadkach skontaktuj się z kierownikiem.'}',
            style: muted,
          ),
        ],
        if (_letGo case final reason?) ...[gap, InlineError(reason)],
        if (_status == _SaveStatus.failed) ...[
          gap,
          InlineError(_saveError ?? networkProblem),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: () => _send(Map.of(_failed)), child: const Text('Zapisz jeszcze raz')),
        ],
        gap,
        if (editable && place == StateBarPlace.inline) ...[stateBar(), const SizedBox(height: 12)],
        AvailabilityCalendar(
          start: initial.start,
          end: initial.end,
          from: from,
          marks: _marks,
          disabled: !editable,
          locked: _locked,
          leave: _leave,
          onTapDay: _tapDay,
          onStrokeDay: _strokeDay,
          onStrokeEnd: _endStroke,
        ),
        _DaysWithHours(marks: _marks, dates: shown, locked: _locked, editable: editable, onOpen: _openDay),
        if (open.isNotEmpty) ...[
          gap,
          Semantics(
            liveRegion: true,
            child: Wrap(
              spacing: 14,
              runSpacing: 4,
              children: [
                for (final state in [AvailabilityState.prefer, AvailabilityState.neutral, AvailabilityState.cannot])
                  Text.rich(
                    TextSpan(
                      text: '${state.label}: ',
                      children: [
                        TextSpan(
                          text: '${counts[state]}',
                          style: const TextStyle(
                            fontWeight: FontWeight.w800,
                            color: AppColors.ink,
                            fontFeatures: [FontFeature.tabularFigures()],
                          ),
                        ),
                      ],
                    ),
                    style: muted,
                  ),
              ],
            ),
          ),
        ],
        if (editable || onlyAnswer) ...[
          gap,
          if (period == null)
            autosave
          else if (_submittedAt != null)
            _Sent(
              at: _submittedAt!,
              byManager: _submittedAt == widget.initial.submittedAt && widget.initial.submittedByManager,
              changeable: !onlyAnswer,
            )
          else ...[
            FilledButton(
              onPressed: _submitting || _status != _SaveStatus.saved ? null : () => _submit(period),
              child: const Text('Wyślij kierownikowi'),
            ),
            if (editable) ...[const SizedBox(height: 8), autosave],
            if (_submitError != null) ...[
              const SizedBox(height: 8),
              InlineError(errorMessage(_submitError, networkProblem)),
            ],
          ],
        ],
        MyLeaves(
          leaves: initial.leaves ?? const [],
          calendar: (companyId: widget.companyId, month: widget.month),
          readOnly: widget.readOnly,
        ),
        const SizedBox(height: 24),
        Listener(onPointerDown: (_) => widget.onUsed(), child: _requests(period, todayIso)),
      ],
    );
  }

  /// "Twoje prośby": of the period the manager asked for when it covers this month, else of the month itself.
  Widget _requests(AvailabilityPeriodOut? period, String todayIso) {
    final initial = widget.initial;
    final readOnly = widget.readOnly;
    final ofPeriod =
        period != null && period.start.compareTo(initial.end) <= 0 && period.end.compareTo(initial.start) >= 0;
    return RequestsWindow(
      key: ValueKey('${widget.companyId}:${ofPeriod ? period.id : initial.start}'),
      companyId: widget.companyId,
      scope: ofPeriod
          ? ChatScope(companyId: widget.companyId, periodId: period.id, editable: !readOnly && period.editable)
          : ChatScope(
              companyId: widget.companyId,
              month: initial.start,
              editable: !readOnly && initial.end.compareTo(todayIso) >= 0,
            ),
      start: ofPeriod ? period.start : initial.start,
      end: ofPeriod ? period.end : initial.end,
      assistantReads: widget.assistantReads,
    );
  }
}

/// What the manager is waiting for, if anything.
class _PeriodNote extends StatelessWidget {
  const _PeriodNote({
    required this.period,
    required this.readOnly,
    required this.today,
    required this.onlyAnswer,
    required this.sent,
  });

  final AvailabilityPeriodOut? period;
  final bool readOnly;
  final DateTime today;

  /// See [nothingToMark].
  final bool onlyAnswer;
  final bool sent;

  @override
  Widget build(BuildContext context) {
    final period = this.period;
    final InlineSpan text;
    if (readOnly) {
      text = const TextSpan(
        text: 'Firma ma teraz wstrzymany dostęp do aplikacji, więc nic nie zaznaczysz. Grafik nadal widać.',
      );
    } else if (period == null) {
      return const SizedBox.shrink();
    } else if (onlyAnswer) {
      text = TextSpan(
        text:
            'Kierownik pyta, kiedy możesz pracować ${periodWords(period.start, period.end)}, ale na szare dni grafik '
            'jest już ułożony.${sent ? '' : ' Wyślij mu odpowiedź bez zaznaczania.'}',
      );
    } else {
      // One sentence: the deadline is what the person needs.
      final deadline = parseDate(period.deadline);
      final when = periodWords(period.start, period.end);
      text = toIsoDate(today).compareTo(period.deadline) > 0
          ? TextSpan(
              text: 'Termin minął ${dayAndMonth(deadline)}, ale do ułożenia grafiku możesz jeszcze zmieniać dni $when.',
            )
          : TextSpan(
              children: [
                TextSpan(text: 'Zaznacz, kiedy możesz pracować $when, do '),
                TextSpan(
                  text: '${weekdayGenitive(deadline)} ${dayAndMonth(deadline)}',
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                ),
                const TextSpan(text: '.'),
              ],
            );
    }
    // A note with a stripe: a pale blue box looked like a button that says "Zaznacz…".
    return NoteBox(
      icon: Icons.event_outlined,
      child: Text.rich(text, style: const TextStyle(fontSize: 14)),
    );
  }
}

class _SaveIndicator extends StatelessWidget {
  const _SaveIndicator({required this.status});

  final _SaveStatus status;

  @override
  Widget build(BuildContext context) {
    final Widget content = switch (status) {
      _SaveStatus.saving => const Text('Zapisuję…', style: TextStyle(fontSize: 14, color: AppColors.inkMuted)),
      _SaveStatus.failed => const Text(
        'Nie zapisano',
        style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.cannot),
      ),
      _SaveStatus.saved => const Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(Icons.check, size: 16, color: AppColors.prefer),
          SizedBox(width: 4),
          Text(
            'Zapisane',
            style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.prefer),
          ),
        ],
      ),
    };
    return Semantics(
      liveRegion: true,
      child: Align(alignment: Alignment.centerRight, child: content),
    );
  }
}

/// "Wysłane do kierownika 20 listopada…" after "Wyślij kierownikowi".
class _Sent extends StatelessWidget {
  const _Sent({required this.at, required this.byManager, required this.changeable});

  final DateTime at;

  /// The manager entered them for the person: nothing was sent and nothing is waited for.
  final bool byManager;

  /// Some asked day can still be marked.
  final bool changeable;

  @override
  Widget build(BuildContext context) {
    final day = dayAndMonth(at.toLocal());
    final said = byManager
        ? 'Kierownik wpisał Twoje dyspozycje $day. Nie musisz ich wysyłać.'
        : 'Wysłane do kierownika $day.';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      decoration: BoxDecoration(
        color: AppColors.preferSoft,
        border: Border.all(color: AppColors.prefer, width: 2),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Padding(
            padding: EdgeInsets.only(top: 2),
            child: Icon(Icons.check, size: 22, color: AppColors.prefer),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              '$said'
              '${changeable ? ' Dopóki kierownik nie ułoży grafiku, możesz jeszcze coś zmienić. Zapisuje się samo.' : ''}',
              style: const TextStyle(color: AppColors.prefer),
            ),
          ),
        ],
      ),
    );
  }
}

/// Where "Nie mogę / Mogę / Chętnie / Godziny" goes: at the bottom of the screen while the calendar scrolls, so what
/// is chosen is always in sight; beside the column on a wide screen (it would cover the last weeks there); in the list
/// right above the calendar on a phone on its side, where a fixed bar would leave no room for the calendar.
enum StateBarPlace { bottom, side, inline }

StateBarPlace stateBarPlace(BuildContext context) => hasRoomBeside(context)
    ? StateBarPlace.side
    : isLowScreen(context)
    ? StateBarPlace.inline
    : StateBarPlace.bottom;

/// What a tap or a stroke marks ([StateBarPlace]): the website's `BrushPicker`. The line above says what to do now ("w
/// bok", because a finger that goes up or down scrolls); a short screen shows it only with hours, which are not written
/// anywhere else, and gets lower buttons.
class StateBar extends StatelessWidget {
  const StateBar({
    super.key,
    required this.mark,
    required this.onState,
    required this.onHours,
    this.place = StateBarPlace.bottom,
    this.above,
  });

  /// What the brush marks now.
  final Mark mark;
  final ValueChanged<AvailabilityState> onState;
  final VoidCallback onHours;
  final StateBarPlace place;

  /// A question about what was just marked ("Czy to urlop?").
  final Widget? above;

  @override
  Widget build(BuildContext context) {
    final compact = MediaQuery.sizeOf(context).height < 800 && place != StateBarPlace.side;
    final hours = cellHours(mark);
    return Container(
      decoration: BoxDecoration(
        color: AppColors.paper,
        border: place == StateBarPlace.bottom ? const Border(top: BorderSide(color: AppColors.line)) : null,
      ),
      padding: switch (place) {
        // Above the system's gesture bar where no tab bar takes it (a tablet: the tabs are at the left edge).
        StateBarPlace.bottom => columnPadding(
          context,
          top: compact ? 6 : 8,
          bottom: (compact ? 6 : 10) + MediaQuery.paddingOf(context).bottom,
        ),
        StateBarPlace.side => const EdgeInsets.symmetric(horizontal: gutter, vertical: 8),
        StateBarPlace.inline => EdgeInsets.zero,
      },
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (above case final question?) ...[question, const SizedBox(height: 10)],
          if (hours != null || !compact) ...[
            Text(
              hours == null
                  ? 'Wybierz i stuknij dni albo przejedź po nich w bok:'
                  : '${mark.state.label} $hours: przejedź w bok po dniach',
              style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 6),
          ],
          StateButtons(
            value: hours == null ? mark.state : null,
            onChanged: onState,
            onHours: onHours,
            compact: compact,
          ),
        ],
      ),
    );
  }
}

/// Days marked with hours, written out, so the hours can be read and changed without hunting in the grid.
class _DaysWithHours extends StatelessWidget {
  const _DaysWithHours({
    required this.marks,
    required this.dates,
    required this.locked,
    required this.editable,
    required this.onOpen,
  });

  final Marks marks;
  final List<String> dates;
  final Set<String> locked;
  final bool editable;
  final ValueChanged<String> onOpen;

  /// One stroke can put hours on a whole month: a longer list folds, so it does not push the rest of the screen away.
  static const _shownAtOnce = 4;

  @override
  Widget build(BuildContext context) {
    final withHours = dates.where((date) => hasHours(markOf(marks, date))).toList();
    if (withHours.isEmpty) return const SizedBox.shrink();
    final list = Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.line),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (i, date) in withHours.indexed)
            Container(
              decoration: BoxDecoration(
                border: i == 0 ? null : const Border(top: BorderSide(color: AppColors.grid)),
              ),
              padding: const EdgeInsets.fromLTRB(14, 6, 6, 6),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(dayTitle(parseDate(date)), style: const TextStyle(fontWeight: FontWeight.w600)),
                        Text(
                          describeMark(markOf(marks, date)),
                          style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
                        ),
                      ],
                    ),
                  ),
                  if (editable && !locked.contains(date))
                    TextButton(onPressed: () => onOpen(date), child: const Text('Zmień')),
                ],
              ),
            ),
        ],
      ),
    );
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: withHours.length > _shownAtOnce
          ? InlineFold(
              summary: Text(
                'Dni z godzinami (${withHours.length})',
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
              child: Padding(padding: const EdgeInsets.only(top: 8), child: list),
            )
          : Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Semantics(
                  header: true,
                  child: const Text('Dni z godzinami', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
                ),
                const SizedBox(height: 8),
                list,
              ],
            ),
    );
  }
}
