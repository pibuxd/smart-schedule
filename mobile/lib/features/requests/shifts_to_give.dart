import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../schedule/give_away_words.dart';
import 'chat_card.dart';
import 'requests_data.dart';

/// Shifts the person asked the assistant to give away. Nothing happens by itself: "Oddaj zmianę" is the same as in
/// "Mój grafik", where it can also be taken back.
class ShiftsToGive extends StatelessWidget {
  const ShiftsToGive({super.key, required this.shifts, this.readOnly = false});

  final List<ShiftToGiveOut> shifts;

  /// The company's access has expired (the chat opened to read): nothing can be given away.
  final bool readOnly;

  @override
  Widget build(BuildContext context) {
    if (shifts.isEmpty) return const SizedBox.shrink();
    return Semantics(
      label: 'Zmiany do oddania',
      container: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (i, shift) in shifts.indexed)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: _ShiftToGive(key: ValueKey(i), shift: shift, readOnly: readOnly),
            ),
        ],
      ),
    );
  }
}

String _ended(ShiftToGiveOutStatus status) => switch (status) {
  ShiftToGiveOutStatusKnown(value: ShiftToGiveOutStatusValue.claimed) =>
    'Ktoś chce wziąć tę zmianę. Teraz decyduje kierownik.',
  ShiftToGiveOutStatusKnown(value: ShiftToGiveOutStatusValue.given) => 'Ktoś inny wziął tę zmianę. Nie jest już Twoja.',
  ShiftToGiveOutStatusKnown(value: ShiftToGiveOutStatusValue.started) =>
    'Ta zmiana już się zaczęła, więc nie można jej oddać.',
  ShiftToGiveOutStatusKnown(value: ShiftToGiveOutStatusValue.gone) => 'Grafik się zmienił i nie masz już tej zmiany.',
  _ => 'Co się dzieje z tą zmianą, zobaczysz w „Mój grafik”.',
};

class _ShiftToGive extends ConsumerStatefulWidget {
  const _ShiftToGive({super.key, required this.shift, required this.readOnly});

  final ShiftToGiveOut shift;
  final bool readOnly;

  @override
  ConsumerState<_ShiftToGive> createState() => _ShiftToGiveState();
}

class _ShiftToGiveState extends ConsumerState<_ShiftToGive> {
  OfferMadeOut? _made;

  Future<void> _offer(String assignmentId) async {
    final container = ProviderScope.containerOf(context, listen: false);
    final made = await ref.read(apiProvider).marketplace.offerMyShift(assignmentId: assignmentId);
    // Its own answer is shown at once, without waiting for the messages to be read again.
    if (mounted) setState(() => _made = made);
    refreshAfterRequest(container, schedule: true);
  }

  @override
  void didUpdateWidget(_ShiftToGive old) {
    super.didUpdateWidget(old);
    // Taken back in "Mój grafik" since then: it can be given away again.
    if (old.shift.status != null && widget.shift.status == null) _made = null;
  }

  @override
  Widget build(BuildContext context) {
    final shift = widget.shift;
    final status = shift.status;
    final made = _made;
    final assignmentId = shift.assignmentId;
    final offered = status == ShiftToGiveOutStatus.open || (status == null && made != null);
    return ChatCard(
      icon: Icons.event_busy_outlined,
      title: 'Zmiana do oddania',
      children: [
        Text(
          '${dayTitle(parseDate(shift.date))}, ${shortTime(shift.startTime)}–${shortTime(shift.endTime)}',
          style: const TextStyle(fontWeight: FontWeight.w600),
        ),
        Text('${shift.positionName}, ${shift.locationName}', style: cardSmall),
        const SizedBox(height: 8),
        if (offered)
          Semantics(
            liveRegion: true,
            child: Text(
              '${made != null ? offerSentText(made) : 'Oddajesz tę zmianę. Jeszcze nikt się nie zgłosił.'} '
              '${stillMine(shift.atOnce)} Cofniesz to w „Mój grafik”.',
              style: const TextStyle(fontSize: 14),
            ),
          )
        else if (status != null)
          Text(_ended(status), style: cardSmall.copyWith(fontWeight: FontWeight.w600))
        else if (widget.readOnly)
          const Text('Firma ma teraz wstrzymany dostęp do aplikacji, więc tej zmiany nie oddasz.', style: cardSmall)
        else ...[
          Text(
            'Damy znać osobom, które mogą ją wziąć. ${stillMine(shift.atOnce)}',
            style: const TextStyle(fontSize: 14),
          ),
          if (assignmentId != null)
            CardButton(label: 'Oddaj zmianę', busyLabel: 'Oddaję…', action: () => _offer(assignmentId)),
        ],
      ],
    );
  }
}
