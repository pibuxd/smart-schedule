import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/prefs.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../ui/card.dart';
import '../../ui/fold.dart';
import '../../ui/heading.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import '../requests/requests_data.dart';
import '../requests/requests_window.dart';
import '../schedule/schedule_data.dart';
import 'availability_bar.dart';
import 'availability_calendar.dart';
import 'availability_data.dart';
import 'brush.dart';
import 'closed_days.dart';
import 'day_hours_sheet.dart';
import 'leaves.dart';
import 'marks.dart';
import 'pending_days.dart';
import 'period_note.dart';

const _title = 'Kiedy mogę';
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
      pager: ({Future<bool> Function()? leave}) => _MonthPager(
        month: month,
        onChange: (month) async {
          if (leave != null && !await leave()) return;
          if (mounted) setState(() => _chosen = (company: company.id, month: month));
        },
        canGoBack: month.compareTo(thisMonth) > 0,
        canGoForward: month.compareTo(lastMonth) < 0,
      ),
    );
  }
}

/// [leave] says whether the month may change: it waits for the marks being saved and asks about those that did not save.
typedef _PagerBuilder = Widget Function({Future<bool> Function()? leave});

/// The month with an arrow on each side. Where there is no further month there is no arrow.
class _MonthPager extends StatelessWidget {
  const _MonthPager({required this.month, required this.onChange, required this.canGoBack, required this.canGoForward});

  final String month;
  final ValueChanged<String> onChange;
  final bool canGoBack;
  final bool canGoForward;

  @override
  Widget build(BuildContext context) {
    Widget arrow(IconData icon, String label, bool visible, int by) => Visibility(
      visible: visible,
      maintainState: true,
      maintainAnimation: true,
      maintainSize: true,
      child: IconButton.outlined(
        tooltip: label,
        onPressed: visible ? () => onChange(addMonths(month, by)) : null,
        style: AppButtons.icon(),
        icon: Icon(icon, size: 26),
      ),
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
          pager(),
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
    _whenSaved?.complete(false);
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

  /// Done when the save on its way ends, with whether the server has every mark.
  Completer<bool>? _whenSaved;

  /// For a button that needs the marked days on the server: a tap while the last ones are still being saved waits for
  /// them, instead of a button that fades for a moment after every marked day. When the save fails, the tap is
  /// forgotten: the screen then asks to save again.
  Future<bool> _saved() =>
      _status == _SaveStatus.saving ? (_whenSaved ??= Completer()).future : Future.value(_status == _SaveStatus.saved);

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

  /// What the strip at the bottom answers to the last tap: why this day is closed, or what came of the question about
  /// leave. Until the next mark.
  String? _closedDay;
  ({MyLeaveOut leave, bool expectedAtOnce})? _leaveAnswer;

  void _forgetAnswer() {
    _closedDay = null;
    _leaveAnswer = null;
  }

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
          _whenSaved?.complete(_status == _SaveStatus.saved);
          _whenSaved = null;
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
      _forgetAnswer();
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
    if (hours != null && mounted) _chooseBrush(Brush.withHours(hours));
  }

  void _chooseBrush(Brush brush) {
    setState(_forgetAnswer);
    widget.onBrush(brush);
  }

  WhyClosed _whyClosed(String date, String today) {
    if (widget.readOnly) return WhyClosed.access;
    if (date.compareTo(today) < 0) return WhyClosed.past;
    if (_unpublished.contains(date)) return WhyClosed.preparing;
    return _locked.contains(date) ? WhyClosed.published : WhyClosed.leave;
  }

  Future<void> _submit(AvailabilityPeriodOut period) async {
    widget.onUsed();
    setState(() {
      _submitting = true;
      _submitError = null;
    });
    try {
      if (!await _saved() || !mounted) return;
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

  Future<bool>? _leaving;

  /// Another month starts from what the server has, so marks that did not save would be dropped: ask first. Those on
  /// their way are waited for; an arrow tapped again meanwhile waits for the same answer, or each tap would open a
  /// question of its own. "Zapisz jeszcze raz" stays on this month; changing it anyway is allowed, so a save the server
  /// keeps refusing never traps the screen.
  Future<bool> _leaveUnsaved() => _leaving ??= _mayLeave().whenComplete(() => _leaving = null);

  Future<bool> _mayLeave() async {
    if (await _saved()) return true;
    if (!mounted) return false;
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
    final failed = _status == _SaveStatus.failed;
    final byManager = _submittedAt == initial.submittedAt && initial.submittedByManager;
    // A leave withdrawn meanwhile opens its days again.
    final closedDay = editable && !_locked.contains(_closedDay) && !_leave.contains(_closedDay) ? null : _closedDay;

    final answers = [
      if (_letGo case final reason?) InlineError(reason),
      if (failed) InlineError(_saveError ?? networkProblem),
      if (closedDay != null) ClosedAnswer(date: closedDay, why: _whyClosed(closedDay, todayIso)),
      if (widget.maybeLeave.isNotEmpty)
        LeaveQuestion(
          companyId: widget.companyId,
          days: widget.maybeLeave,
          needsApproval: initial.leaveNeedsApproval,
          saved: _saved,
          saveFailed: failed,
          onAnswered: (leave) {
            widget.onMaybeLeave(const []);
            setState(() {
              _forgetAnswer();
              if (leave != null) _leaveAnswer = (leave: leave, expectedAtOnce: !initial.leaveNeedsApproval);
            });
          },
        )
      else if (_leaveAnswer case final answer?)
        LeaveAnswer(leave: answer.leave, expectedAtOnce: answer.expectedAtOnce),
    ];
    final place = BarPlace.of(context);
    final bar = editable || onlyAnswer || answers.isNotEmpty
        ? AvailabilityBar(
            place: place,
            children: [
              ...answers,
              if (editable)
                BrushPicker(
                  place: place,
                  mark: widget.brush.mark,
                  onState: (state) => _chooseBrush(widget.brush.withState(state)),
                  onHours: _chooseHours,
                ),
              if (failed)
                OutlinedButton(onPressed: () => _send(Map.of(_failed)), child: const Text('Zapisz jeszcze raz'))
              // One filled button at a time: first the question about leave.
              else if (period != null && (editable || onlyAnswer) && widget.maybeLeave.isEmpty)
                SendToManager(
                  period: period,
                  sent: _submittedAt != null,
                  byManager: byManager,
                  sending: _submitting,
                  error: _submitError == null ? null : errorMessage(_submitError, networkProblem),
                  onSend: () => _submit(period),
                ),
            ],
          )
        : null;

    return TabScreen(
      title: _title,
      onRefresh: _refresh,
      bottom: place == BarPlace.bottom ? bar : null,
      side: place == BarPlace.side ? bar : null,
      children: [
        widget.pager(leave: _leaveUnsaved),
        // Nothing to say before the manager asks: marking days needs no explanation (Piotr, 30.11.2026).
        if (period != null || widget.readOnly) ...[
          gap,
          PeriodNote(
            period: period,
            readOnly: widget.readOnly,
            today: widget.today,
            onlyAnswer: onlyAnswer,
            sentAt: _submittedAt,
            byManager: byManager,
          ),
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
        if (arranged || preparing) ...[
          gap,
          ClosedNote(
            start: initial.start,
            end: initial.end,
            all: open.isEmpty,
            published: arranged,
            preparing: preparing,
            readOnly: widget.readOnly,
          ),
        ],
        gap,
        if (place == BarPlace.inline && bar != null) ...[bar, const SizedBox(height: 12)],
        AvailabilityCalendar(
          start: initial.start,
          end: initial.end,
          from: from,
          marks: _marks,
          disabled: !editable,
          locked: _locked,
          leave: _leave,
          onTapDay: _tapDay,
          onClosedDay: (date) => setState(() {
            _forgetAnswer();
            _closedDay = date;
          }),
          onStrokeDay: _strokeDay,
          onStrokeEnd: _endStroke,
        ),
        _DaysWithHours(marks: _marks, dates: shown, locked: _locked, editable: editable, onOpen: _openDay),
        if (open.isNotEmpty) ...[
          gap,
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Semantics(
                  liveRegion: true,
                  child: Wrap(
                    spacing: 14,
                    runSpacing: 4,
                    children: [
                      for (final state in [
                        AvailabilityState.prefer,
                        AvailabilityState.neutral,
                        AvailabilityState.cannot,
                      ])
                        Text.rich(
                          TextSpan(
                            text: '${state.label}: ',
                            children: [
                              TextSpan(
                                text: '${counts[state]}',
                                style: const TextStyle(fontWeight: FontWeight.w800, color: AppColors.ink),
                              ),
                            ],
                          ),
                          style: muted,
                        ),
                    ],
                  ),
                ),
              ),
              if (editable) ...[
                const SizedBox(width: 14),
                _SaveIndicator(status: _letGo != null && _status == _SaveStatus.saved ? _SaveStatus.failed : _status),
              ],
            ],
          ),
        ],
        if (editable) ...[
          gap,
          const Text('Wszystko zapisuje się samo. Dni, których nie ruszysz, zostają jako „Mogę”.', style: muted),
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

/// Beside the counts, right above the strip: whether the server already has them.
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
    return Semantics(liveRegion: true, child: content);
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
    final list = ListCard(
      children: [
        for (final date in withHours)
          Padding(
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
              children: [const CardTitle('Dni z godzinami'), const SizedBox(height: 8), list],
            ),
    );
  }
}
