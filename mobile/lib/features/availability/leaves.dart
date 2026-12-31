import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/refusal.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import 'availability_data.dart';

/// Waiting for the manager, or approved: its days do not change until the person withdraws it.
bool isActiveLeave(MyLeaveOut leave) =>
    leave.status == MyLeaveOutStatus.pending || leave.status == MyLeaveOutStatus.approved;

/// "Czy to urlop?", asked after marking "nie mogę" on days the manager has not asked about yet (the website's
/// `LeaveQuestion`). It stays with the brush and gathers the days, so somebody who taps them one by one answers once.
class LeaveQuestion extends ConsumerStatefulWidget {
  const LeaveQuestion({
    super.key,
    required this.companyId,
    required this.days,
    required this.needsApproval,
    required this.ready,
    required this.onAnswered,
  });

  final String companyId;
  final List<String> days;

  /// False for somebody who manages their own location: the leave is approved at once.
  final bool needsApproval;

  /// The marks are saved: the server takes only days that are "nie mogę" there.
  final bool ready;
  final VoidCallback onAnswered;

  @override
  ConsumerState<LeaveQuestion> createState() => _LeaveQuestionState();
}

class _LeaveQuestionState extends ConsumerState<LeaveQuestion> {
  bool _sending = false;
  Object? _error;

  Future<void> _ask() async {
    // Taken now: the calendars must hear of the leave also when this screen is gone by the time it is saved.
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await ref
          .read(apiProvider)
          .leave
          .requestMyLeave(
            body: LeaveIn(companyId: widget.companyId, days: widget.days),
          );
      container.invalidate(myCalendarProvider);
      if (mounted) widget.onAnswered();
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Semantics(
      container: true,
      child: Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: AppColors.surface,
          border: Border.all(color: AppColors.line),
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Semantics(
              liveRegion: true,
              child: Text.rich(
                TextSpan(
                  children: [
                    const TextSpan(
                      text: 'Czy to urlop?',
                      style: TextStyle(fontWeight: FontWeight.w800),
                    ),
                    TextSpan(text: ' Zaznaczasz „nie mogę”: ${dayRanges(widget.days)}.'),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton(
                  onPressed: widget.ready && !_sending ? _ask : null,
                  child: Text(widget.needsApproval ? 'Tak, poproś o urlop' : 'Tak, to urlop'),
                ),
                OutlinedButton(onPressed: _sending ? null : widget.onAnswered, child: const Text('Nie')),
              ],
            ),
            if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
          ],
        ),
      ),
    );
  }
}

/// "Twoje urlopy" under the calendar: what waits, what the manager decided, and "Wycofaj urlop".
class MyLeaves extends StatelessWidget {
  const MyLeaves({super.key, required this.leaves, required this.calendar, required this.readOnly});

  final List<MyLeaveOut> leaves;

  /// The month on screen, read again after a change.
  final ({String companyId, String month}) calendar;
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    if (leaves.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(header: true, child: Text('Twoje urlopy', style: Theme.of(context).textTheme.titleMedium)),
          for (final leave in leaves) ...[
            const SizedBox(height: 8),
            _LeaveRow(key: ValueKey(leave.id), leave: leave, calendar: calendar, readOnly: readOnly),
          ],
        ],
      ),
    );
  }
}

class _LeaveRow extends ConsumerStatefulWidget {
  const _LeaveRow({super.key, required this.leave, required this.calendar, required this.readOnly});

  final MyLeaveOut leave;
  final ({String companyId, String month}) calendar;
  final bool readOnly;

  @override
  ConsumerState<_LeaveRow> createState() => _LeaveRowState();
}

class _LeaveRowState extends ConsumerState<_LeaveRow> {
  bool _busy = false;
  Object? _error;

  Future<void> _withdraw() async {
    // The manager agreed to it already, so a stray tap must not take it back.
    final agreed = widget.leave.status == MyLeaveOutStatus.approved && !widget.leave.ownDecision;
    if (agreed && !await _sure()) return;
    if (!mounted) return;
    final container = ProviderScope.containerOf(context, listen: false);
    final messenger = ScaffoldMessenger.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(apiProvider).leave.cancelMyLeave(leaveId: widget.leave.id);
      container.invalidate(myCalendarProvider);
    } catch (error) {
      if (mounted) setState(() => _error = error);
      container.invalidate(myCalendarProvider);
      await tellIfGone(messenger, this, error, () => container.read(myCalendarProvider(widget.calendar).future));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<bool> _sure() async =>
      await showAppSheet<bool>(
        context,
        title: 'Wycofać zatwierdzony urlop?',
        description:
            'Kierownik się o tym dowie. Dni ${dayRanges(widget.leave.days)} zostaną „nie mogę”, dopóki ich nie '
            'zmienisz.',
        builder: (context) => Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            FilledButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Wycofaj urlop')),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Zostaw urlop')),
          ],
        ),
      ) ??
      false;

  @override
  Widget build(BuildContext context) {
    const muted = TextStyle(fontSize: 14, color: AppColors.inkMuted);
    final leave = widget.leave;
    final status = switch (leave.status) {
      MyLeaveOutStatus.pending => 'Czeka na kierownika',
      MyLeaveOutStatus.approved => 'Zatwierdzony',
      MyLeaveOutStatus.rejected => 'Niezatwierdzony',
      _ => 'Wycofany',
    };
    final words = MergeSemantics(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(dayRanges(leave.days), style: const TextStyle(fontWeight: FontWeight.w800)),
          Text(status, style: muted),
        ],
      ),
    );
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.line),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (isActiveLeave(leave) && !widget.readOnly)
            BesideButton(
              room: 300,
              button: OutlinedButton(onPressed: _busy ? null : _withdraw, child: const Text('Wycofaj urlop')),
              child: words,
            )
          else
            words,
          if (leave.status == MyLeaveOutStatus.rejected) ...[
            const SizedBox(height: 8),
            const Text('Te dni to nadal „nie mogę”. Jeśli możesz wtedy pracować, zmień je w kalendarzu.', style: muted),
          ],
          if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
        ],
      ),
    );
  }
}
