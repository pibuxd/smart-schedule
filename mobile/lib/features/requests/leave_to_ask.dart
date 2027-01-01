import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import '../../shared/dates.dart';
import 'chat_card.dart';
import 'requests_data.dart';

String _now(LeaveAskOutStatus status) => switch (status) {
  LeaveAskOutStatusKnown(value: LeaveAskOutStatusValue.done) =>
    'Gotowe. Ten urlop znajdziesz w „Kiedy mogę”, w części „Twoje urlopy”.',
  LeaveAskOutStatusKnown(value: LeaveAskOutStatusValue.closed) =>
    'O urlop na te dni już tu nie poprosisz: minęły, kierownik zbiera na nie dyspozycje albo ich grafik jest ułożony.',
  LeaveAskOutStatusKnown(value: LeaveAskOutStatusValue.expired) =>
    'Ta propozycja wygasła po 24 godzinach. Napisz o urlopie jeszcze raz.',
  _ => 'Co stało się z tą prośbą, zobaczysz w „Kiedy mogę”, w części „Twoje urlopy”.',
};

/// A leave the person asked the assistant for. Only the button asks: it marks the days "nie mogę" and sends the
/// request, the two things "Kiedy mogę" does after "Tak, poproś o urlop".
class LeaveToAsk extends ConsumerStatefulWidget {
  const LeaveToAsk({super.key, required this.companyId, required this.leave, this.readOnly = false});

  final String companyId;
  final LeaveAskOut leave;

  /// The company's access has expired (the chat opened to read): nothing can be sent.
  final bool readOnly;

  @override
  ConsumerState<LeaveToAsk> createState() => _LeaveToAskState();
}

class _LeaveToAskState extends ConsumerState<LeaveToAsk> {
  bool _sent = false;

  Future<void> _ask() async {
    // Taken now: the request follows the marks, and the screens hear of both, also when the chat is gone by then.
    final container = ProviderScope.containerOf(context, listen: false);
    final api = ref.read(apiProvider);
    final leave = widget.leave;
    try {
      if (leave.mark.isNotEmpty) {
        await api.availability.saveMyCalendar(
          body: CalendarIn(companyId: widget.companyId, days: leave.mark),
        );
      }
      await api.leave.requestMyLeave(
        body: LeaveIn(companyId: widget.companyId, days: leave.days),
      );
      if (mounted) setState(() => _sent = true);
    } finally {
      refreshAfterRequest(container, calendar: true);
    }
  }

  @override
  void didUpdateWidget(LeaveToAsk old) {
    super.didUpdateWidget(old);
    // The leave was withdrawn in "Kiedy mogę" since then: the days can be asked for again.
    if (old.leave.status != null && widget.leave.status == null) _sent = false;
  }

  @override
  Widget build(BuildContext context) {
    final leave = widget.leave;
    final own = !leave.needsApproval;
    final status = leave.status ?? (_sent ? LeaveAskOutStatus.done : null);
    final count = leave.days.length == 1 ? '1 dzień' : '${leave.days.length} dni';
    return Semantics(
      label: 'Prośba o urlop',
      container: true,
      child: Padding(
        padding: const EdgeInsets.only(top: 8),
        child: ChatCard(
          icon: Icons.beach_access_outlined,
          title: own ? 'Urlop' : 'Prośba o urlop',
          children: [
            Text('${dayRanges(leave.days)} ($count)', style: const TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: 8),
            if (status != null)
              Semantics(
                liveRegion: true,
                child: Text(_now(status), style: cardSmall.copyWith(fontWeight: FontWeight.w600)),
              )
            else if (widget.readOnly)
              const Text(
                'Firma ma teraz wstrzymany dostęp do aplikacji, więc o urlop tu nie poprosisz.',
                style: cardSmall,
              )
            else ...[
              Text(
                own
                    ? 'Te dni będą „nie mogę”. Nikt nie musi zatwierdzać tego urlopu.'
                    : 'Te dni będą „nie mogę”, a prośbę dostanie kierownik.',
                style: cardSmall,
              ),
              CardButton(label: own ? 'Zapisz urlop' : 'Poproś o urlop', busyLabel: 'Wysyłam…', action: _ask),
            ],
          ],
        ),
      ),
    );
  }
}
