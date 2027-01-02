import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/beside_button.dart';
import '../../ui/card.dart';
import '../../ui/heading.dart';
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
/// One line: a box covered the very days that were being marked.
class LeaveQuestion extends ConsumerStatefulWidget {
  const LeaveQuestion({
    super.key,
    required this.companyId,
    required this.days,
    required this.needsApproval,
    required this.saved,
    required this.saveFailed,
    required this.onAnswered,
  });

  final String companyId;
  final List<String> days;

  /// False when the leave is approved at once: the person manages their own location, or it approves automatically.
  final bool needsApproval;

  /// Waits for the marks being saved; the server takes only days that are "nie mogę" there.
  final Future<bool> Function() saved;

  /// The marks did not save: "Zapisz jeszcze raz" comes first.
  final bool saveFailed;

  /// With the leave the server made, or without one after "Nie".
  final ValueChanged<MyLeaveOut?> onAnswered;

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
      if (!await widget.saved() || !mounted) return;
      final leave = await ref
          .read(apiProvider)
          .leave
          .requestMyLeave(
            body: LeaveIn(companyId: widget.companyId, days: widget.days),
          );
      container.invalidate(myCalendarProvider);
      if (mounted) widget.onAnswered(leave);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    const small = ButtonStyle(
      minimumSize: WidgetStatePropertyAll(Size(48, touch)),
      padding: WidgetStatePropertyAll(EdgeInsets.symmetric(horizontal: 12)),
      textStyle: WidgetStatePropertyAll(TextStyle(fontFamily: appFont, fontSize: 14, fontWeight: FontWeight.w600)),
    );
    final yes = FilledButton(
      style: small,
      onPressed: _sending || widget.saveFailed ? null : _ask,
      child: Text(
        _sending
            ? 'Wysyłam…'
            : widget.needsApproval
            ? 'Poproś o urlop'
            : 'Tak, urlop',
      ),
    );
    final no = OutlinedButton(
      style: small,
      onPressed: _sending ? null : () => widget.onAnswered(null),
      child: const Text('Nie'),
    );
    return Semantics(
      container: true,
      child: AppCard(
        kind: CardKind.ask,
        padding: const EdgeInsets.all(8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            // The words wrap beside the buttons, and the buttons go under them only on the narrowest phones.
            BesideButton(
              room: 300,
              button: Wrap(spacing: 8, runSpacing: 8, children: [yes, no]),
              child: Padding(
                padding: const EdgeInsets.only(left: 4),
                child: Semantics(
                  liveRegion: true,
                  child: Text.rich(
                    TextSpan(
                      children: [
                        TextSpan(
                          text: '${dayRanges(widget.days)}:',
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                        const TextSpan(text: ' czy to urlop?'),
                      ],
                    ),
                    style: const TextStyle(fontSize: 14),
                  ),
                ),
              ),
            ),
            if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
          ],
        ),
      ),
    );
  }
}

/// What came of the answer, in the place of the question until the next tap. In the words of the server's answer: a
/// leave can wait for the manager also where they are approved automatically (a shift on those days, an earlier
/// refusal).
class LeaveAnswer extends StatelessWidget {
  const LeaveAnswer({super.key, required this.leave, required this.expectedAtOnce});

  final MyLeaveOut leave;
  final bool expectedAtOnce;

  @override
  Widget build(BuildContext context) {
    final days = dayRanges(leave.days);
    final waits = leave.status == MyLeaveOutStatus.pending;
    return NoteBox(
      tone: NoteTone.done,
      small: true,
      announce: true,
      child: Text.rich(
        TextSpan(
          children: [
            TextSpan(
              text: waits ? 'Wysłane.' : 'Zapisane.',
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
            TextSpan(
              text: !waits
                  ? ' Urlop $days jest zatwierdzony.'
                  : expectedAtOnce
                  ? ' Urlop $days musi zatwierdzić kierownik.'
                  : ' Prośba o urlop $days czeka na kierownika.',
            ),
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
          const SectionTitle('Twoje urlopy'),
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
          Text(dayRanges(leave.days), style: const TextStyle(fontWeight: FontWeight.w600)),
          Text(status, style: muted),
        ],
      ),
    );
    return AppCard(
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
