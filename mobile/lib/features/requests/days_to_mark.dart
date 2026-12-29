import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../api/client.dart';
import '../../api/generated/exports.dart';
import 'chat_card.dart';
import 'requests_data.dart';

String _now(CalendarMarksOutStatus status) => switch (status) {
  CalendarMarksOutStatusKnown(value: CalendarMarksOutStatusValue.done) => 'Zapisane w „Kiedy mogę”.',
  CalendarMarksOutStatusKnown(value: CalendarMarksOutStatusValue.closed) =>
    'Tych dni nie można już zmienić: minęły albo ich grafik jest już ułożony.',
  CalendarMarksOutStatusKnown(value: CalendarMarksOutStatusValue.expired) =>
    'Ta propozycja wygasła po 24 godzinach. Napisz o tych dniach jeszcze raz.',
  _ => 'Co jest zaznaczone, zobaczysz w „Kiedy mogę”.',
};

/// Days the person asked the assistant to mark. Only "Zapisz w kalendarzu" saves them, as "Kiedy mogę" would.
class DaysToMark extends ConsumerStatefulWidget {
  const DaysToMark({super.key, required this.companyId, required this.marks, this.readOnly = false});

  final String companyId;
  final CalendarMarksOut marks;

  /// The company's access has expired (the chat opened to read): nothing can be saved.
  final bool readOnly;

  @override
  ConsumerState<DaysToMark> createState() => _DaysToMarkState();
}

class _DaysToMarkState extends ConsumerState<DaysToMark> {
  bool _saved = false;

  Future<void> _save() async {
    final container = ProviderScope.containerOf(context, listen: false);
    await ref
        .read(apiProvider)
        .availability
        .saveMyCalendar(
          body: CalendarIn(companyId: widget.companyId, days: widget.marks.days),
        );
    if (mounted) setState(() => _saved = true);
    refreshAfterRequest(container, calendar: true);
  }

  @override
  void didUpdateWidget(DaysToMark old) {
    super.didUpdateWidget(old);
    // Changed in "Kiedy mogę" since then: the days can be saved again.
    if (old.marks.status != null && widget.marks.status == null) _saved = false;
  }

  @override
  Widget build(BuildContext context) {
    final marks = widget.marks;
    final status = marks.status ?? (_saved ? CalendarMarksOutStatus.done : null);
    return Semantics(
      label: 'Dni do zaznaczenia',
      container: true,
      child: Padding(
        padding: const EdgeInsets.only(top: 8),
        child: ChatCard(
          icon: Icons.edit_calendar_outlined,
          title: 'Dni do zaznaczenia',
          children: [
            for (final line in marks.lines) Text(line, style: const TextStyle(fontWeight: FontWeight.w600)),
            if (status != null) ...[
              const SizedBox(height: 8),
              Semantics(
                liveRegion: true,
                child: Text(_now(status), style: cardSmall.copyWith(fontWeight: FontWeight.w600)),
              ),
            ] else if (widget.readOnly) ...[
              const SizedBox(height: 8),
              const Text(
                'Firma ma teraz wstrzymany dostęp do aplikacji, więc tych dni nie zapiszesz.',
                style: cardSmall,
              ),
            ] else
              CardButton(label: 'Zapisz w kalendarzu', busyLabel: 'Zapisuję…', action: _save),
          ],
        ),
      ),
    );
  }
}
