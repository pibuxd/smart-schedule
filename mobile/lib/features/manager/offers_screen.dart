import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../session/session.dart';
import '../../ui/refusal.dart';
import '../../ui/sheet.dart';
import '../../ui/status.dart';
import '../../ui/theme.dart';
import '../employee/employee_shell.dart';
import 'change_staffing.dart';
import 'manager_data.dart';

const _muted = TextStyle(color: AppColors.inkMuted);

String _status(ManagerOfferOut offer) {
  if (offer.autoApproved) return 'Wzięta bez zatwierdzania';
  final status = offer.status;
  if (status is! ManagerOfferOutStatusKnown) return 'Nieaktualna';
  return switch (status.value) {
    ManagerOfferOutStatusValue.open => 'Nikt się jeszcze nie zgłosił',
    ManagerOfferOutStatusValue.claimed => 'Czeka na Twoją decyzję',
    ManagerOfferOutStatusValue.approved => 'Zatwierdzona',
    ManagerOfferOutStatusValue.rejected => 'Zakończona przez kierownika',
    ManagerOfferOutStatusValue.cancelled => 'Wycofana przez pracownika',
    ManagerOfferOutStatusValue.expired => 'Nieaktualna',
  };
}

String _claimStatus(ClaimOut claim, {required bool autoApproved}) {
  final status = claim.status;
  if (status is! ClaimOutStatusKnown) return '';
  return switch (status.value) {
    ClaimOutStatusValue.pending => 'czeka',
    ClaimOutStatusValue.approved => autoApproved ? 'bierze' : 'zatwierdzona',
    ClaimOutStatusValue.rejected => 'odrzucona',
    ClaimOutStatusValue.withdrawn => 'wycofała się',
  };
}

bool _active(ManagerOfferOut offer) =>
    offer.status == ManagerOfferOutStatus.open || offer.status == ManagerOfferOutStatus.claimed;

/// "Oddane zmiany" (the website's `OffersScreen`): shifts employees give away in my locations. For each volunteer
/// ("Weź zmianę") the manager sees whether they can still take the shift (checked again by the server) and approves
/// one or rejects. Approving changes the published schedule at once and tells everyone involved. The manager can also
/// decide alone: pick any person for an offered shift, end the offer, or (below the list) change who works any
/// published shift ("Zmień obsadę sam"). A tapped notification about one offer ([focusOffer]) outlines it.
class OffersTab extends ConsumerStatefulWidget {
  const OffersTab({super.key, this.focusOffer});

  final String? focusOffer;

  @override
  ConsumerState<OffersTab> createState() => _OffersTabState();
}

class _OffersTabState extends ConsumerState<OffersTab> {
  final _focusKey = GlobalKey();
  bool _scrolled = false;

  void _scrollToFocus() {
    if (_scrolled || widget.focusOffer == null) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final target = _focusKey.currentContext;
      if (_scrolled || target == null || !target.mounted) return;
      _scrolled = true;
      Scrollable.ensureVisible(target, alignment: 0.2, duration: const Duration(milliseconds: 250));
    });
  }

  @override
  Widget build(BuildContext context) {
    const title = 'Oddane zmiany';
    final company = managedCompany(ref.watch(sessionProvider));
    if (company == null) return const TabScreen(title: title, manager: true, children: []);
    final offers = ref.watch(managerOffersProvider(company.id));
    final data = offers.value;

    final Widget content;
    if (data == null) {
      content = offers.hasError
          ? ErrorView(
              errorMessage(offers.error, 'Nie udało się wczytać oddanych zmian. Spróbuj jeszcze raz.'),
              onRetry: () => ref.invalidate(managerOffersProvider(company.id)),
            )
          : const LoadingView('Wczytuję oddane zmiany…');
    } else if (data.offers.isEmpty) {
      content = const EmptyView(
        title: 'Nikt nie oddaje teraz zmian',
        children: [Text('Gdy pracownik odda zmianę, zobaczysz ją tutaj razem z osobami, które chcą ją wziąć.')],
      );
    } else {
      final active = data.offers.where(_active).toList();
      final done = data.offers.where((offer) => !_active(offer)).toList();
      if (data.offers.any((offer) => offer.id == widget.focusOffer)) _scrollToFocus();
      Widget card(ManagerOfferOut offer, {required bool readOnly}) => Padding(
        padding: const EdgeInsets.only(bottom: 16),
        child: _OfferCard(
          key: offer.id == widget.focusOffer ? _focusKey : ValueKey(offer.id),
          companyId: company.id,
          offer: offer,
          readOnly: readOnly,
          focused: offer.id == widget.focusOffer,
        ),
      );
      content = Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (active.isEmpty)
            const Padding(
              padding: EdgeInsets.only(bottom: 16),
              child: Text('Nic nie czeka na decyzję.', style: _muted),
            ),
          for (final offer in active) card(offer, readOnly: company.readOnly),
          if (done.isNotEmpty) ...[
            const SizedBox(height: 8),
            Semantics(
              header: true,
              child: Text('Ostatnie dwa tygodnie', style: Theme.of(context).textTheme.titleMedium),
            ),
            const SizedBox(height: 12),
            for (final offer in done) card(offer, readOnly: true),
          ],
        ],
      );
    }

    return TabScreen(
      title: title,
      manager: true,
      onRefresh: () async {
        refreshManager(ProviderScope.containerOf(context, listen: false));
        await ref.read(managerOffersProvider(company.id).future);
      },
      children: [
        const Text('Gdy ktoś zgłosi się po oddaną zmianę, decydujesz tutaj.', style: _muted),
        const SizedBox(height: 16),
        content,
        const SizedBox(height: 16),
        ChangeStaffing(companyId: company.id, readOnly: company.readOnly),
      ],
    );
  }
}

class _OfferCard extends ConsumerStatefulWidget {
  const _OfferCard({
    super.key,
    required this.companyId,
    required this.offer,
    required this.readOnly,
    required this.focused,
  });

  final String companyId;
  final ManagerOfferOut offer;
  final bool readOnly;
  final bool focused;

  @override
  ConsumerState<_OfferCard> createState() => _OfferCardState();
}

class _OfferCardState extends ConsumerState<_OfferCard> {
  bool _busy = false;
  Object? _error;

  /// One decision; the lists are asked again after it (also when the card is gone by then).
  Future<void> _run(Future<void> Function() call) async {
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
        tellIfGone(messenger, this, error, () => container.read(managerOffersProvider(widget.companyId).future)),
      );
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final offer = widget.offer;
    final shift = offer.shift;
    final pending = offer.claims.where((c) => c.status == ClaimOutStatus.pending).toList();
    final decided = offer.claims.where((c) => c.status != ClaimOutStatus.pending).toList();
    final waiting = offer.status == ManagerOfferOutStatus.claimed;
    final api = ref.read(apiProvider);
    final readOnly = widget.readOnly;
    return FocusOutline(
      focused: widget.focused,
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: AppColors.surface,
          borderRadius: BorderRadius.circular(AppRadius.lg),
          // A waiting offer has a stripe at the left in the colour of "czeka"; a blue frame is what a button has.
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
            Text(
              '${shortDay(shift.date)}, ${timeRange(shift.startTime, shift.endTime)}',
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 2),
            Text(shiftLine(shift)),
            Text('Oddaje: ${offer.offeredByName}', style: const TextStyle(fontSize: 14, color: AppColors.inkMuted)),
            const SizedBox(height: 6),
            Text(
              _status(offer),
              style: TextStyle(fontWeight: FontWeight.w600, color: waiting ? AppColors.preferNot : AppColors.inkMuted),
            ),
            for (final claim in pending) ...[
              const SizedBox(height: 12),
              _ClaimRow(
                claim: claim,
                location: shift.locationName,
                disabled: readOnly || _busy,
                onApprove: () => _run(() => api.marketplace.approveClaim(claimId: claim.id)),
                onReject: () => _run(() => api.marketplace.rejectClaim(claimId: claim.id)),
              ),
            ],
            if (decided.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(
                [for (final c in decided) '${c.name} (${_claimStatus(c, autoApproved: offer.autoApproved)})']
                    .join(', '),
                style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
              ),
            ],
            if (_active(offer) && !readOnly) ...[
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  OutlinedButton(
                    onPressed: _busy
                        ? null
                        : () => showShiftChangeSheet(
                            context,
                            ShiftTarget(
                              id: offer.assignmentId,
                              shift: shift,
                              employeeName: offer.offeredByName,
                              started: false,
                              offerId: offer.id,
                            ),
                          ),
                    child: const Text('Wybierz osobę sam'),
                  ),
                  TextButton(
                    onPressed: _busy ? null : () => _run(() => api.marketplace.closeOffer(offerId: offer.id)),
                    child: const Text('Zakończ oddawanie'),
                  ),
                ],
              ),
            ],
            if (_error != null) ...[const SizedBox(height: 8), InlineError(errorMessage(_error, networkProblem))],
          ],
        ),
      ),
    );
  }
}

class _ClaimRow extends StatelessWidget {
  const _ClaimRow({
    required this.claim,
    required this.location,
    required this.disabled,
    required this.onApprove,
    required this.onReject,
  });

  final ClaimOut claim;
  final String location;
  final bool disabled;
  final VoidCallback onApprove;
  final VoidCallback onReject;

  @override
  Widget build(BuildContext context) {
    final possible = claim.problems.isEmpty;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.paper,
        borderRadius: BorderRadius.circular(AppRadius.md),
        border: Border.all(color: AppColors.line),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Chce wziąć: ${claim.name}', style: const TextStyle(fontWeight: FontWeight.w600)),
          if (claim.homeLocationName != location)
            Text(
              'Na co dzień: ${claim.homeLocationName}',
              style: const TextStyle(fontSize: 14, color: AppColors.inkMuted),
            ),
          for (final problem in claim.problems)
            Text(problem, style: const TextStyle(fontSize: 14, color: AppColors.cannot)),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              FilledButton(
                onPressed: disabled || !possible ? null : onApprove,
                child: Text('Zatwierdź: ${claim.name}'),
              ),
              OutlinedButton(
                onPressed: disabled ? null : onReject,
                child: Semantics(label: 'Odrzuć: ${claim.name}', excludeSemantics: true, child: const Text('Odrzuć')),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
