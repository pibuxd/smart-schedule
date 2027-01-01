import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../shared/dates.dart';
import '../../ui/refusal.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import 'automatic_leaves.dart';
import 'manager_data.dart';

const _muted = TextStyle(color: AppColors.inkMuted);

/// "Urlopy" (the website's `LeavesScreen`): days employees marked "nie mogę" before anyone asked for availability and
/// called leave. The manager agrees or refuses, or lets the location approve by itself ([AutomaticLeaves]); the calendar
/// says "nie mogę" either way, so no schedule changes here.
class LeavesTab extends ConsumerWidget {
  const LeavesTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    const title = 'Urlopy';
    final company = managedCompany(ref.watch(sessionProvider));
    if (company == null) return const TabScreen(title: title, manager: true, children: []);
    final leaves = ref.watch(managerLeavesProvider(company.id));
    final data = leaves.value;

    List<Widget> cards(List<ManagerLeaveOut> leaves, {required bool readOnly}) => [
      for (final leave in leaves)
        Padding(
          padding: const EdgeInsets.only(bottom: 12),
          // The status in the key: a decided leave starts afresh in its new list.
          child: _LeaveCard(
            key: ValueKey((leave.id, leave.status)),
            companyId: company.id,
            leave: leave,
            readOnly: readOnly,
          ),
        ),
    ];
    List<Widget> group(String title, List<ManagerLeaveOut> leaves, {required bool readOnly}) => [
      if (leaves.isNotEmpty) ...[
        const SizedBox(height: 12),
        Semantics(header: true, child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
        const SizedBox(height: 12),
        ...cards(leaves, readOnly: readOnly),
      ],
    ];

    final Widget content;
    if (data == null) {
      content = leaves.hasError
          ? ErrorView(
              errorMessage(leaves.error, 'Nie udało się wczytać urlopów. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(managerLeavesProvider(company.id)),
            )
          : const LoadingView('Wczytuję urlopy…');
    } else if (data.pending.isEmpty && data.approved.isEmpty && data.rejected.isEmpty) {
      content = const EmptyView(
        title: 'Nikt nie prosi teraz o urlop',
        children: [
          Text(
            'Gdy pracownik zaznaczy „nie mogę” na dni, o które nie było jeszcze prośby o dyspozycje, zapytamy go, czy '
            'to urlop. Jeśli tak, zobaczysz go tutaj.',
          ),
        ],
      );
    } else {
      content = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (data.pending.isEmpty)
            const Padding(
              padding: EdgeInsets.only(bottom: 12),
              child: Text('Nic nie czeka na decyzję.', style: _muted),
            ),
          ...cards(data.pending, readOnly: company.readOnly),
          ...group('Zatwierdzone', data.approved, readOnly: company.readOnly),
          ...group('Odrzucone w ostatnich dwóch tygodniach', data.rejected, readOnly: true),
        ],
      );
    }

    return TabScreen(
      title: title,
      manager: true,
      onRefresh: () async {
        refreshManager(ProviderScope.containerOf(context, listen: false));
        await ref.read(managerLeavesProvider(company.id).future);
      },
      children: [
        Text(leavesIntro(data?.locations ?? const []), style: _muted),
        const SizedBox(height: 16),
        content,
        if (data != null)
          AutomaticLeaves(companyId: company.id, locations: data.locations ?? const [], readOnly: company.readOnly),
      ],
    );
  }
}

class _LeaveCard extends ConsumerStatefulWidget {
  const _LeaveCard({super.key, required this.companyId, required this.leave, required this.readOnly});

  final String companyId;
  final ManagerLeaveOut leave;
  final bool readOnly;

  @override
  ConsumerState<_LeaveCard> createState() => _LeaveCardState();
}

class _LeaveCardState extends ConsumerState<_LeaveCard> {
  bool _busy = false;
  Object? _error;

  /// One decision; the lists are asked again after it (also when the card is gone by then).
  Future<void> _decide({required bool approve}) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final messenger = ScaffoldMessenger.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final api = ref.read(apiProvider).leave;
      final id = widget.leave.id;
      await (approve ? api.approveLeave(leaveId: id) : api.rejectLeave(leaveId: id));
      refreshManager(container);
    } catch (error) {
      if (mounted) setState(() => _error = error);
      unawaited(
        tellIfGone(messenger, this, error, () => container.read(managerLeavesProvider(widget.companyId).future)),
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// The person already knows the leave is approved, so a stray tap must not take it back.
  Future<void> _takeBack() async {
    final leave = widget.leave;
    final sure = await showAppSheet<bool>(
      context,
      title: 'Cofnąć zgodę na urlop?',
      description:
          '${leave.employeeName} dostanie powiadomienie. W kalendarzu dni ${dayRanges(leave.days)} zostaną „nie mogę”.',
      builder: (context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          FilledButton(onPressed: () => Navigator.of(context).pop(true), child: const Text('Cofnij zgodę')),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: () => Navigator.of(context).pop(false), child: const Text('Zostaw urlop')),
        ],
      ),
    );
    if (sure == true && mounted) await _decide(approve: false);
  }

  @override
  Widget build(BuildContext context) {
    final leave = widget.leave;
    final waiting = leave.status == ManagerLeaveOutStatus.pending;
    final days = leave.days.length;
    final asked = leave.ownDecision
        ? 'własny urlop kierownika'
        : 'prośba z ${shortDay(toIsoDate(leave.createdAt.toLocal()))}';
    final decided = leave.autoApproved
        ? ', zatwierdzony automatycznie'
        : !leave.ownDecision && leave.decidedByName.isNotEmpty
        ? ', decyzja: ${leave.decidedByName}'
        : '';
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(AppRadius.lg),
        // A waiting leave has a stripe at the left in the colour of "czeka", like a waiting offer.
        border: waiting
            ? const Border(
                left: BorderSide(color: AppColors.preferNot, width: 6),
                top: BorderSide(color: AppColors.preferNot),
                right: BorderSide(color: AppColors.preferNot),
                bottom: BorderSide(color: AppColors.preferNot),
              )
            : Border.all(color: AppColors.line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          MergeSemantics(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(leave.employeeName, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700)),
                const SizedBox(height: 2),
                Text('${dayRanges(leave.days)} ($days ${days == 1 ? 'dzień' : 'dni'})'),
                Text(
                  '${leave.locationName}, $asked$decided',
                  style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
                ),
              ],
            ),
          ),
          if (waiting && !widget.readOnly) ...[
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                FilledButton(
                  onPressed: _busy ? null : () => _decide(approve: true),
                  child: const Text('Zatwierdź urlop'),
                ),
                OutlinedButton(onPressed: _busy ? null : () => _decide(approve: false), child: const Text('Odrzuć')),
              ],
            ),
          ],
          if (leave.status == ManagerLeaveOutStatus.approved && !leave.ownDecision && !widget.readOnly) ...[
            const SizedBox(height: 12),
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: TextButton(onPressed: _busy ? null : _takeBack, child: const Text('Cofnij zgodę')),
            ),
          ],
          if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
        ],
      ),
    );
  }
}
