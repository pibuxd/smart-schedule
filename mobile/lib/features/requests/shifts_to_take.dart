import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import 'chat_card.dart';
import 'requests_data.dart';

/// Shifts others give away that the person asked the assistant for. Nothing happens by itself: "Weź zmianę" is the
/// same as in "Zmiany do wzięcia". The card itself says what the tap does, so it does not ask again.
class ShiftsToTake extends StatelessWidget {
  const ShiftsToTake({super.key, required this.shifts, this.readOnly = false});

  final List<ShiftToTakeOut> shifts;

  /// The company's access has expired (the chat opened to read): nothing can be taken.
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    if (shifts.isEmpty) return const SizedBox.shrink();
    return Semantics(
      label: 'Zmiany do wzięcia',
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final shift in shifts)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: _ShiftToTake(key: ValueKey(shift.offerId), shift: shift, readOnly: readOnly),
            ),
        ],
      ),
    );
  }
}

String _now(ShiftToTakeOutStatus status) => switch (status) {
  ShiftToTakeOutStatusKnown(value: ShiftToTakeOutStatusValue.waiting) =>
    'Zgłoszone. Kierownik musi to zatwierdzić. Dostaniesz powiadomienie. Cofniesz to w „Mój grafik”.',
  ShiftToTakeOutStatusKnown(value: ShiftToTakeOutStatusValue.mine) =>
    'Ta zmiana jest Twoja. Zobaczysz ją w „Mój grafik”.',
  ShiftToTakeOutStatusKnown(value: ShiftToTakeOutStatusValue.rejected) => 'Kierownik nie zgodził się na to zgłoszenie.',
  ShiftToTakeOutStatusKnown(value: ShiftToTakeOutStatusValue.started) =>
    'Ta zmiana już się zaczęła, więc nie można jej wziąć.',
  ShiftToTakeOutStatusKnown(value: ShiftToTakeOutStatusValue.gone) =>
    'Tej zmiany nie można już wziąć: ma ją inna osoba albo nikt jej już nie oddaje.',
  _ => 'Co się dzieje z tą zmianą, zobaczysz w „Mój grafik”.',
};

class _ShiftToTake extends ConsumerStatefulWidget {
  const _ShiftToTake({super.key, required this.shift, required this.readOnly});

  final ShiftToTakeOut shift;
  final bool readOnly;

  @override
  ConsumerState<_ShiftToTake> createState() => _ShiftToTakeState();
}

class _ShiftToTakeState extends ConsumerState<_ShiftToTake> {
  /// The server's own answer to the tap, shown at once, without waiting for the messages to be read again.
  ShiftToTakeOutStatus? _taken;

  Future<void> _take() async {
    final container = ProviderScope.containerOf(context, listen: false);
    final claimed = await ref.read(apiProvider).marketplace.claimOffer(offerId: widget.shift.offerId);
    if (mounted) {
      setState(
        () => _taken = claimed.myClaimStatus == AvailableOfferOutMyClaimStatus.approved
            ? ShiftToTakeOutStatus.mine
            : ShiftToTakeOutStatus.waiting,
      );
    }
    refreshAfterRequest(container, schedule: true);
  }

  @override
  void didUpdateWidget(_ShiftToTake old) {
    super.didUpdateWidget(old);
    // Withdrawn in "Mój grafik" since then: it can be taken again.
    if (old.shift.status != null && widget.shift.status == null) _taken = null;
  }

  @override
  Widget build(BuildContext context) {
    final shift = widget.shift;
    final status = shift.status ?? _taken;
    return ChatCard(
      icon: Icons.event_available_outlined,
      title: 'Zmiana do wzięcia',
      children: [
        Text(
          '${dayTitle(parseDate(shift.date))}, ${shortTime(shift.startTime)}–${shortTime(shift.endTime)}',
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
        Text('${shift.positionName}, ${shift.locationName}. Oddaje: ${shift.offeredByName}', style: cardSmall),
        const SizedBox(height: 8),
        if (status != null)
          Semantics(
            liveRegion: true,
            child: Text(_now(status), style: cardSmall.copyWith(fontWeight: FontWeight.w600)),
          )
        else if (widget.readOnly)
          const Text('Firma ma teraz wstrzymany dostęp do aplikacji, więc tej zmiany nie weźmiesz.', style: cardSmall)
        else ...[
          Text(
            shift.atOnce
                ? 'Od razu będzie Twoja i trzeba będzie na nią przyjść.'
                : 'Zmiana będzie Twoja dopiero, gdy kierownik się zgodzi.',
            style: const TextStyle(fontSize: 14),
          ),
          CardButton(label: 'Weź zmianę', busyLabel: 'Zgłaszam…', action: _take),
        ],
      ],
    );
  }
}
