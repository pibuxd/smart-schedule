import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/errors.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import '../../ui/sheet.dart';
import '../../ui/slip.dart';
import '../../ui/status.dart';
import 'give_away_words.dart';
import 'schedule_data.dart';

/// "Oddaj tę zmianę": everyone who could take the shift gets a notification; the shift stays mine until the manager
/// approves someone (or, with the location's rule "bez zatwierdzania", until someone takes it). While it is being
/// given away, "Jednak nie oddaję" opens it to take the offer back.
Future<void> showGiveAwaySheet(BuildContext context, MyShiftOut shift) {
  return showAppSheet(
    context,
    title: shift.offerStatus != null ? 'Zatrzymać tę zmianę?' : 'Oddać tę zmianę?',
    description:
        '${dayTitle(parseDate(shift.date))}, ${shortTime(shift.startTime)}–${shortTime(shift.endTime)}, '
        '${shift.positionName}',
    builder: (context) => _GiveAway(shift: shift),
  );
}

class _GiveAway extends ConsumerStatefulWidget {
  const _GiveAway({required this.shift});

  final MyShiftOut shift;

  @override
  ConsumerState<_GiveAway> createState() => _GiveAwayState();
}

class _GiveAwayState extends ConsumerState<_GiveAway> {
  OfferMadeOut? _sent;
  Object? _error;
  bool _busy = false;

  Future<void> _run(Future<void> Function() action) async {
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      refreshSchedule(container);
    } catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final shift = widget.shift;
    final api = ref.read(apiProvider);
    final error = _error == null ? null : InlineError(errorMessage(_error, networkProblem));
    final sent = _sent;

    if (sent != null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Slip(
            word: 'Wysłane.',
            children: [
              Text(offerSentText(sent)),
              Text(stillMine(sent.atOnce), style: const TextStyle(fontWeight: FontWeight.w600)),
            ],
          ),
          const SizedBox(height: 16),
          FilledButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Rozumiem')),
        ],
      );
    }

    final offerId = shift.offerId;
    if (offerId != null) {
      final what = shift.offerStatus == MyShiftOutOfferStatus.claimed
          ? 'Ktoś chce ją wziąć i czeka na decyzję kierownika. Gdy ją zatrzymasz, to zgłoszenie przepadnie.'
          : 'Gdy ją zatrzymasz, nikt jej już nie weźmie.';
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('$what Przyjdź wtedy do pracy jak zwykle.'),
          if (error != null) ...[const SizedBox(height: 12), error],
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _busy
                ? null
                : () => _run(() async {
                    await api.marketplace.cancelMyOffer(offerId: offerId);
                    if (context.mounted) closeSheet(context);
                  }),
            child: const Text('Zatrzymaj zmianę'),
          ),
          const SizedBox(height: 8),
          TextButton(onPressed: () => closeSheet(context), child: const Text('Oddawaj dalej')),
        ],
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Powiadomienie dostaną osoby, które mogą wziąć tę zmianę (także z innych lokali firmy). '
          '${shift.handoverAtOnce ? 'Pierwsza osoba, która ją weźmie, dostaje ją od razu.' : 'Gdy ktoś się zgłosi, kierownik zdecyduje.'}',
        ),
        const SizedBox(height: 12),
        Text(stillMine(shift.handoverAtOnce), style: const TextStyle(fontWeight: FontWeight.w600)),
        if (error != null) ...[const SizedBox(height: 12), error],
        const SizedBox(height: 16),
        FilledButton(
          onPressed: _busy
              ? null
              : () => _run(() async {
                  final made = await api.marketplace.offerMyShift(assignmentId: shift.id);
                  if (mounted) setState(() => _sent = made);
                }),
          child: const Text('Oddaj zmianę'),
        ),
      ],
    );
  }
}
